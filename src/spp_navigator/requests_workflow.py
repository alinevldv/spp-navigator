"""The "request received" workflow (PLAN.md step 22). Application layer, pure functions.

R-G-2: SPPs are sent only when an authority (an NCA, EMA or the Commission) asks. R-G-3: after a
request the MAH has two days. This module turns a request into a deadline and a checklist:
- export blockers (R-G-8, R-MM-1) block the submission;
- open "needs review" cases (Q2) and missing sign-offs are listed as to-dos for their owners but do
  not block (company policy: the plan can go out on time; the to-dos are recorded with it).
Each item names the owning role from config 'signoffs'.
"""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from .decisions import review_open
from .loaders import Dataset
from .spp_document import export_blockers
from .views import signoff_status

FIELD = re.compile(r"\b(P-\d{2}|M-\d{2}|CL-\d{2}|SC-MAP)\b")


@dataclass
class ChecklistItem:
    group_id: str
    kind: str  # blocker, review, sign-off
    text: str
    owner_role: str
    blocking: bool


def deadline(received_at: datetime, cfg: dict) -> datetime:
    """R-G-3: two calendar days after the request was received (weekends are not excluded)."""
    return received_at + timedelta(days=cfg.get("requests", {}).get("deadline_days", 2))


def hours_left(deadline_at: datetime, now: datetime) -> float:
    """Hours until the deadline; negative once it has passed."""
    return (deadline_at - now).total_seconds() / 3600


def checklist(ds: Dataset, results: dict[str, dict], group_ids: list[str], cfg: dict) -> list[ChecklistItem]:
    """What must (blockers) or should (reviews, sign-offs) be done before the plan is sent."""
    owners = {s["section"]: s["owner_role"] for s in cfg.get("signoffs", [])}
    items = []
    for problem in export_blockers(group_ids, ds, results):
        gid, _, text = problem.partition(": ")
        if not text:  # problems not tied to one group (for example R-G-4 grouping)
            gid, text = ",".join(group_ids), problem
        items.append(ChecklistItem(gid, "blocker", text, _owner_for(text, owners), blocking=True))
    for gid in group_ids:
        r = results.get(gid)
        if not r or not r.get("in_scope"):
            continue
        if review_open(r):
            items.append(
                ChecklistItem(
                    gid,
                    "review",
                    "supply chain risk needs a reviewer decision (a case EMA's rules leave open)",
                    owners.get("Supply chain map", ""),
                    blocking=False,
                )
            )
        for s in signoff_status(ds, cfg, gid):
            if not s["signed"]:
                items.append(
                    ChecklistItem(
                        gid, "sign-off", f"{s['section']} not signed off", s["owner_role"], blocking=False
                    )
                )
    return items


def can_submit(items: list[ChecklistItem]) -> bool:
    return not any(i.blocking for i in items)


def _owner_for(text: str, owners: dict[str, str]) -> str:
    """The role that owns the field a blocker names (section 1: Product details, and so on)."""
    found = FIELD.search(text)
    field_id = found.group(1) if found else ""
    if field_id.startswith(("M-", "CL-")):
        return owners.get("Management measures", "")
    if field_id.startswith("SC") or "supply chain map" in text:
        return owners.get("Supply chain map", "")
    return owners.get("Product details", "")
