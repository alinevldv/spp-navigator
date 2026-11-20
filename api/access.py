"""Access control for every change made through the API (PLAN.md step 52).

The web app sends who is signed in: X-Person (a person's ID, or "test" for "I'm here to test") and
X-User (the name). This demo sign-in is not security: real use would take the person and their
roles from company sign-in (single sign-on), which is planned; the checks below would stay the same.

Calls without X-Person (tests, scripts, the Streamlit app on your own machine) are trusted, unless
SPP_REQUIRE_SIGN_IN=true, which a shared server should set. Reading is always allowed; every change
is checked against the person's roles (spp_navigator.roles), and a sign-off also against four eyes.
"""

import os
import re
from dataclasses import dataclass
from urllib.parse import unquote

from fastapi import HTTPException, Request

from spp_navigator import database as db
from spp_navigator.roles import TEST_ROLES, allowed, four_eyes_problem


@dataclass
class Actor:
    name: str
    roles: list[str]
    person_id: int | None  # None for the test user


# Changes that only calculate or produce a file: anyone signed in may do them, viewers included.
_COMPUTE = [
    r"/datasets/\d+/what-if$",
    r"/datasets/\d+/constructor/(evaluate|whatif)$",
    r"/constructor/rebalance$",
    r"/datasets/\d+/export$",
    r"/datasets/\d+/batch-export$",
]


def actor_of(request: Request) -> Actor | None:
    """Who is signed in, or None for a trusted local call without sign-in."""
    pid = request.headers.get("x-person")
    if not pid:
        if os.environ.get("SPP_REQUIRE_SIGN_IN", "").lower() == "true":
            raise HTTPException(401, "Sign in first.")
        return None
    if pid == "test":
        return Actor(
            unquote(request.headers.get("x-user", "")) or "Test user", list(TEST_ROLES), None
        )  # URL-encoded: any letters
    found = db.person(request.app.state.engine.db, int(pid)) if pid.isdigit() else None
    if found is None or not found["active"]:
        raise HTTPException(401, "Your sign-in is no longer valid. Please sign in again.")
    return Actor(found["name"], found["roles"], found["id"])


def _action(method: str, path: str, body: dict, request: Request) -> str | None:
    """Which permission a change needs; None for one that needs only a signed-in person."""
    e = request.app.state.engine
    if method == "PATCH" and re.fullmatch(r"/datasets/\d+/records", path):
        return f"edit:{body.get('table', '')}"
    if m := re.fullmatch(r"/datasets/\d+/tables/(\w+)/(rows|bulk)", path):
        if m.group(2) == "bulk" and not body.get("apply"):
            return "compute"  # a preview changes nothing
        return f"edit:{m.group(1)}"
    if m := re.fullmatch(r"/datasets/(\d+)/imports/(\d+)/apply", path):
        batch = next(
            (b for b in db.list_import_batches(e.db, int(m.group(1))) if b["id"] == int(m.group(2))), None
        )
        profile = next(
            (
                p
                for p in db.list_import_profiles(e.db, int(m.group(1)))
                if batch and p["id"] == batch["profile_id"]
            ),
            None,
        )
        return f"edit:{profile['table']}" if profile else None
    if m := re.fullmatch(r"/datasets/(\d+)/supplier-proposals/(\d+)", path):
        if not body.get("accept"):
            return "work"
        proposal = next(
            (p for p in db.list_supplier_proposals(e.db, int(m.group(1))) if p["id"] == int(m.group(2))), None
        )
        return f"edit:{proposal['table_name']}" if proposal else None
    if re.fullmatch(r"/datasets/\d+/supplier-documents", path):
        return "edit:supplier_documents"
    if re.fullmatch(r"/datasets/\d+/constructor/apply", path):
        return "edit:supply_links"
    if re.fullmatch(r"/datasets/\d+/groups/\w+/data-gaps", path):
        return "edit:data_gaps"
    if m := re.fullmatch(r"/datasets/\d+/crisis-actions(/[^/]+/deadlines(/[^/]+/submit)?)?", path):
        table = "crisis_submissions" if m.group(2) else "crisis_deadlines" if m.group(1) else "crisis_actions"
        return f"edit:{table}"
    if re.fullmatch(r"/datasets/\d+/crisis-rehearsal", path):
        return "requests"  # the SPP coordinator runs rehearsals
    if re.fullmatch(r"/datasets/\d+/notifications/record", path):
        return "edit:shortage_notifications"  # R-NT-5: a person records what they sent
    if re.fullmatch(r"/datasets/\d+/notifications/draft(-file)?", path):
        return "compute"  # a draft changes nothing
    if re.fullmatch(r"/datasets/\d+/market-actions/[^/]+/notified", path):
        return "edit:market_actions"
    if re.fullmatch(r"/datasets/\d+/signoffs", path):
        return f"signoff:{body.get('section', '')}"
    if re.fullmatch(r"/datasets/\d+/groups/\w+/review-decision", path):
        return "decide_review"
    if re.fullmatch(r"/datasets/\d+/requests(/\d+/submit)?", path):
        return "requests"
    if re.fullmatch(r"/datasets/\d+/oversight", path):
        return "oversight"
    admin = [
        r"/datasets",
        r"/datasets/import",
        r"/datasets/\d+",
        r"/datasets/\d+/copy",
        r"/union-lists(/\d+/activate)?",
        r"/datasets/\d+/people(/\d+)?",
    ]
    if any(re.fullmatch(a, path) for a in admin):
        return "admin"
    if any(re.fullmatch(c, path) for c in _COMPUTE):
        return "compute"
    return "work"


async def guard(request: Request) -> None:
    """Checks every change against the signed-in person's roles (step 52)."""
    path = request.url.path
    if request.method in ("GET", "HEAD", "OPTIONS") or path.startswith("/supplier/"):
        return
    actor = actor_of(request)
    if actor is None:
        return
    try:
        body = (
            await request.json()
            if request.headers.get("content-type", "").startswith("application/json")
            else {}
        )
    except ValueError:
        body = {}
    body = body if isinstance(body, dict) else {}
    named = body.get("user") or request.query_params.get("user")
    if named and named != actor.name:  # R-RO-1: changes are recorded under the signed-in name
        raise HTTPException(
            403, f"You are signed in as {actor.name}; changes are recorded under your own name."
        )
    action = _action(request.method, path, body, request)
    if action in (None, "compute"):
        return
    cfg = request.app.state.engine.cfg
    ok, reason = allowed(actor.roles, action, cfg)
    if not ok:
        raise HTTPException(403, reason)
    if action.startswith("signoff:") and cfg["roles"].get("four_eyes", True):
        m = re.fullmatch(r"/datasets/(\d+)/signoffs", path)
        section = action[8:]
        tables = next((s.get("tables", []) for s in cfg["signoffs"] if s["section"] == section), [])
        editors = db.section_editors_since(
            request.app.state.engine.db, int(m.group(1)), body.get("group_id", ""), section, tables
        )
        problem = four_eyes_problem(actor.name, editors)
        if problem:
            raise HTTPException(403, problem)
