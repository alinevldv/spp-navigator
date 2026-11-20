"""Running supplier confirmations (PLAN.md step 40). Application layer.

Combines the rules in suppliers.py with the stored requests (database) and e-mail delivery
(mailer): one 'round' sends the requests and reminders that are due and closes old links.
The API runs a round on a timer for every dataset whose programme is switched on, and on demand.
"""

from datetime import date, datetime, timedelta

from . import database as db
from .loaders import Dataset
from .mailer import deliver
from .suppliers import Action, due_actions, email_text, external_sites


def company_name(ds: Dataset, fallback: str) -> str:
    """The MAH's name as suppliers know it: the EU MAH legal entity, else the first one."""
    entities = ds.tables.get("legal_entities", [])
    mah = next(
        (e for e in entities if (e.get("role") or "").upper() == "EU MAH"), entities[0] if entities else None
    )
    return mah["name"] if mah else fallback


def run_round(
    engine, dataset_id: int, ds: Dataset, cfg: dict, now: datetime, base_url: str, user: str, company: str
) -> dict[str, int]:
    """Send what is due now. Returns {'new': n, 'reminder': n, 'expire': n}."""
    counts = {"new": 0, "reminder": 0, "expire": 0}
    sites = {s["site_id"]: s for s in external_sites(ds)}
    requests = db.list_supplier_requests(engine, dataset_id)
    for action in due_actions(ds, requests, now.date(), cfg):
        _do(engine, dataset_id, action, sites[action.site_id], requests, cfg, now, base_url, user, company)
        counts[action.kind] += 1
    return counts


def send_now(
    engine,
    dataset_id: int,
    ds: Dataset,
    site_id: str,
    cfg: dict,
    now: datetime,
    base_url: str,
    user: str,
    company: str,
) -> dict:
    """Ask one supplier now, whatever the schedule. An open request is closed and replaced."""
    site = next((s for s in external_sites(ds) if s["site_id"] == site_id), None)
    if site is None:
        raise KeyError(f"{site_id} is not an external site")
    if not site["contact"] or not site["contact"].get("email"):
        raise ValueError(f"{site_id} has no contact e-mail: add one under Company data → Supplier contacts")
    for r in db.list_supplier_requests(engine, dataset_id):
        if r["site_id"] == site_id and r["status"] == "open":
            db.expire_supplier_request(engine, r["id"])
    return _new_request(engine, dataset_id, site, cfg, now, base_url, user, company)


def link(base_url: str, token: str) -> str:
    return f"{base_url.rstrip('/')}/supplier/{token}"


def _do(engine, dataset_id, action: Action, site, requests, cfg, now, base_url, user, company) -> None:
    if action.kind == "new":
        _new_request(engine, dataset_id, site, cfg, now, base_url, user, company)
    elif action.kind == "expire":
        db.expire_supplier_request(engine, action.request_id)
    else:
        request = next(r for r in requests if r["id"] == action.request_id)
        _send(engine, dataset_id, "reminder", site, request, base_url, company, now)
        db.mark_reminded(engine, request["id"], now)


def _new_request(engine, dataset_id, site, cfg, now, base_url, user, company) -> dict:
    due: date = now.date() + timedelta(days=cfg["supplier_confirmations"]["response_days"])
    request = db.create_supplier_request(engine, dataset_id, site["site_id"], site["contact"], due, user, now)
    _send(engine, dataset_id, "request", site, request, base_url, company, now)
    return request


def _send(engine, dataset_id, kind, site, request, base_url, company, now) -> None:
    contact = {"name": request["contact_name"], "email": request["contact_email"]}
    subject, body = email_text(
        kind, company, contact, site, link(base_url, request["token"]), request["due_on"]
    )
    delivery = deliver(contact["name"], contact["email"], subject, body)
    message = {
        "to_name": contact["name"],
        "to_address": contact["email"],
        "subject": subject,
        "body": body,
        "kind": kind,
        "request_id": request["id"],
    }
    db.add_outbox(engine, dataset_id, message, delivery, now)
