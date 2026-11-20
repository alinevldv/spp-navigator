"""Supplier confirmations (PLAN.md step 40). Application layer, pure functions.

External sites (contract manufacturers, suppliers, logistics) confirm the supply data that concerns
them from time to time. Each one gets a personal link by e-mail; the answer becomes a list of
proposed changes that someone at the company accepts or rejects. Nothing a supplier enters changes
the data directly (owner's decision, 20 Nov 2026).

How often, how long to answer and when to remind are company policy (config supplier_confirmations).
"""

from dataclasses import dataclass
from dataclasses import field as dc_field  # 'field' is also an attribute name below
from datetime import date, timedelta

from .company_data import CHOICES
from .constructor import VULNERABILITY_TYPES
from .loaders import Dataset
from .views import STEP_NAMES

OPEN, ANSWERED, EXPIRED = "open", "answered", "expired"
SITE_FIELDS = ("name", "city", "country", "gmp_status")
SUB_TIER_FIELDS = ("material", "input", "input_type", "source_name", "source_city", "source_country")
SUB_TIER_EDITABLE = ("input_type", "source_city", "source_country", "single_source")
CONTACT_FIELDS = ("name", "email", "phone")


@dataclass
class Action:
    """Something the reminder run should do now."""

    kind: str  # new (send a request), reminder (remind about an open one), expire (close an old link)
    site_id: str
    request_id: int | None = None


@dataclass
class Proposal:
    """One change a supplier's answer proposes; a person at the company accepts or rejects it."""

    kind: str  # edit (change one value), add_row (a new row), signal (a planned interruption)
    table: str
    row_key: str
    field: str = ""
    old: str = ""
    new: str = ""
    row: dict = dc_field(default_factory=dict)  # for add_row: the whole row
    label: str = ""  # plain-language description shown to the reviewer


def external_sites(ds: Dataset) -> list[dict]:
    """Sites run by another company (not 'own'), with their contact, if any, sorted by ID."""
    contacts = {c["site_id"]: c for c in ds.tables.get("supplier_contacts", [])}
    return [
        {**s, "contact": contacts.get(s["site_id"])}
        for s in sorted(ds.tables.get("sites", []), key=lambda s: s["site_id"])
        if (s.get("relationship") or "").lower() != "own"
    ]


def interval_days(contact: dict | None, cfg: dict) -> int:
    """Days between confirmations: the contact's own setting, else the company default."""
    own = (contact or {}).get("confirm_every_days")
    return int(own) if own else cfg["supplier_confirmations"]["interval_days"]


def due_actions(ds: Dataset, requests: list[dict], today: date, cfg: dict) -> list[Action]:
    """What to send today. requests: every stored request of the dataset (newest last is fine).

    - A site with a contact and no open request gets a new request when it never answered, or when
      its last answer is older than its interval.
    - An open request gets a reminder every reminder_every_days, up to max_reminders.
    - An open request older than link_valid_days expires (a new one follows on the next run).
    """
    s = cfg["supplier_confirmations"]
    actions = []
    for site in external_sites(ds):
        if not site["contact"] or not site["contact"].get("email"):
            continue
        sid = site["site_id"]
        mine = [r for r in requests if r["site_id"] == sid]
        open_ = next((r for r in mine if r["status"] == OPEN), None)
        if open_:
            age = (today - open_["created_at"].date()).days
            last = (open_["last_reminder_at"] or open_["created_at"]).date()
            if age > s["link_valid_days"]:
                actions.append(Action("expire", sid, open_["id"]))
            elif (
                open_["reminders_sent"] < s["max_reminders"]
                and (today - last).days >= s["reminder_every_days"]
            ):
                actions.append(Action("reminder", sid, open_["id"]))
            continue
        answered = [r["answered_at"].date() for r in mine if r["status"] == ANSWERED and r["answered_at"]]
        if not answered or (today - max(answered)).days >= interval_days(site["contact"], cfg):
            actions.append(Action("new", sid))
    return actions


def site_status(site: dict, requests: list[dict], today: date, cfg: dict) -> dict:
    """For the company's overview: last confirmed, next due, and a plain status."""
    s = cfg["supplier_confirmations"]
    mine = [r for r in requests if r["site_id"] == site["site_id"]]
    answered = sorted(r["answered_at"].date() for r in mine if r["status"] == ANSWERED and r["answered_at"])
    open_ = next((r for r in mine if r["status"] == OPEN), None)
    last = answered[-1] if answered else None
    next_due = last + timedelta(days=interval_days(site["contact"], cfg)) if last else None
    if not site["contact"]:
        status = "no contact"
    elif open_ and open_["due_on"] < today and open_["reminders_sent"] >= s["max_reminders"]:
        status = "overdue"
    elif open_:
        status = "waiting for answer"
    elif last is None:
        status = "never confirmed"
    elif next_due <= today:
        status = "due"
    else:
        status = "confirmed"
    return {"last_confirmed": last, "next_due": next_due, "status": status, "open_request": open_}


def confirmation_form(ds: Dataset, site_id: str) -> dict:
    """Everything a supplier is asked to confirm: its site, the materials it supplies us, the key
    inputs it supplies, open issues at its site, and its contact details."""
    t = ds.tables
    site = next(s for s in t.get("sites", []) if s["site_id"] == site_id)
    groups = {g["product_group_id"]: g for g in t.get("product_groups", [])}
    links = []
    for lk in t.get("supply_links", []):
        if lk["site_id"] != site_id:
            continue
        g = groups.get(lk["product_group_id"], {})
        links.append(
            {
                "row_key": f"{lk['product_group_id']} | {lk['step_code']} | {lk['material']} | {site_id}",
                "group_id": lk["product_group_id"],
                "product": f"{g.get('inn', '')} {g.get('pharmaceutical_form', '')}".strip(),
                "step_code": lk["step_code"],
                "step": STEP_NAMES.get(lk["step_code"], lk["step_code"]),
                "material": lk["material"],
                "active": "Y" if lk["active"] else "N",
                "activation_time_days": ""
                if lk["activation_time_days"] is None
                else str(lk["activation_time_days"]),
            }
        )
    inputs = [
        {"group_id": k["product_group_id"], "material": k["material"], "input_type": k["input_type"]}
        for k in t.get("key_inputs", [])
        if k["supplier_site_id"] == site_id
    ]
    issues = [
        {
            "vulnerability_id": v["vulnerability_id"],
            "type": v["type"],
            "description": v["description"],
            "mitigation": v["mitigation"] or "",
            "status": v["status"],
        }
        for v in t.get("vulnerabilities", [])
        if v.get("site_id") == site_id
    ]
    contact = next((c for c in t.get("supplier_contacts", []) if c["site_id"] == site_id), {})
    return {
        "site": {f: site.get(f) or "" for f in ("site_id", *SITE_FIELDS)},
        "materials": links,
        "key_inputs": inputs,
        "issues": issues,
        "contact": {f: contact.get(f) or "" for f in CONTACT_FIELDS},
        "sub_tier": [  # step 44: where this supplier gets its inputs
            {
                "row_key": f"{r['site_id']} | {r['material']} | {r['input']} | {r['source_name']}",
                **{f: r.get(f) or "" for f in SUB_TIER_FIELDS},
                "single_source": "Y" if r.get("single_source") else "N",
            }
            for r in t.get("sub_tier_sources", [])
            if r["site_id"] == site_id
        ],
        "sub_tier_materials": sorted({m["material"] for m in links}),
        "input_types": list(CHOICES[("sub_tier_sources", "input_type")]),
        "documents": [  # step 49
            {
                "row_key": f"{d['site_id']} | {d['doc_type']} | {d['reference']}",
                "doc_type": d["doc_type"],
                "reference": d["reference"],
                "issued_on": d["issued_on"].isoformat() if d["issued_on"] else "",
                "valid_until": d["valid_until"].isoformat() if d["valid_until"] else "",
            }
            for d in t.get("supplier_documents", [])
            if d["site_id"] == site_id
        ],
        "doc_types": list(CHOICES[("supplier_documents", "doc_type")]),
        "vulnerability_types": list(VULNERABILITY_TYPES),
        "root_causes": list(CHOICES[("shortage_events", "root_cause_code")]),  # ESMP codes, section 7
    }


def proposals_from_answer(form: dict, answer: dict, today: date, request_id: int) -> list[Proposal]:
    """Compare a supplier's answer with the current data; every difference becomes a proposal.

    answer: {"site": {field: value}, "materials": {row_key: {"active", "activation_time_days"}},
             "issues": {vulnerability_id: {"status", "mitigation"}},
             "new_issue": {"description", "type", "step_code"} | None,
             "interruption": {"from", "to", "root_cause_code", "note"} | None,
             "contact": {field: value}}
    """
    out: list[Proposal] = []
    sid = form["site"]["site_id"]
    for f in SITE_FIELDS:
        new = str(answer.get("site", {}).get(f, form["site"][f])).strip()
        if new != form["site"][f]:
            out.append(
                Proposal(
                    "edit",
                    "sites",
                    sid,
                    f,
                    form["site"][f],
                    new,
                    label=f"Site {f}: '{form['site'][f]}' → '{new}'",
                )
            )
    by_key = {m["row_key"]: m for m in form["materials"]}
    for key, given in answer.get("materials", {}).items():
        m = by_key.get(key)
        if m is None:
            continue
        for f in ("active", "activation_time_days"):
            new = str(given.get(f, m[f])).strip()
            if new != m[f]:
                what = "supplies now" if f == "active" else "days to restart supply"
                out.append(
                    Proposal(
                        "edit",
                        "supply_links",
                        key,
                        f,
                        m[f],
                        new,
                        label=f"{m['material']} for {m['group_id']} ({m['step']}): {what} '{m[f]}' → '{new}'",
                    )
                )
    issues = {i["vulnerability_id"]: i for i in form["issues"]}
    for vid, given in answer.get("issues", {}).items():
        i = issues.get(vid)
        if i is None:
            continue
        for f in ("status", "mitigation"):
            new = str(given.get(f, i[f])).strip()
            if new != i[f]:
                out.append(
                    Proposal(
                        "edit",
                        "vulnerabilities",
                        vid,
                        f,
                        i[f],
                        new,
                        label=f"Issue {vid} {f}: '{i[f]}' → '{new}'",
                    )
                )
    new_issue = answer.get("new_issue") or {}
    if (new_issue.get("description") or "").strip():
        groups = sorted({m["group_id"] for m in form["materials"]}) or [""]
        for n, gid in enumerate(groups, start=1):
            row = {
                "vulnerability_id": f"V-{sid}-{request_id}-{n}",
                "product_group_id": gid,
                "site_ref": sid,
                "step_code": new_issue.get("step_code")
                or (form["materials"][0]["step_code"] if form["materials"] else ""),
                "type": new_issue.get("type") or "V-OTHER",
                "description": new_issue["description"].strip(),
                "identified_on": today.isoformat(),
                "mitigation": "",
                "status": "open",
            }
            out.append(
                Proposal(
                    "add_row",
                    "vulnerabilities",
                    row["vulnerability_id"],
                    row=row,
                    label=f"New issue at {sid} for {gid}: {row['description']}",
                )
            )
    stop = answer.get("interruption") or {}
    if stop.get("from"):
        affected = sorted({(m["group_id"], m["step_code"]) for m in form["materials"] if m["active"] == "Y"})
        for n, (gid, step) in enumerate(affected, start=1):
            row = {
                "event_id": f"SUP-{request_id}-{n}",
                "product_group_id": gid,
                "start_date": stop["from"],
                "end_date": stop.get("to") or "",
                "status": "Potential",  # ESMP status: not yet a shortage (section 7)
                "root_cause_code": stop.get("root_cause_code") or "Other",
                "point_in_supply_chain_code": step,
                "mitigation_codes": "",
                "notes": f"Planned interruption reported by supplier {sid} on {today.isoformat()}. {stop.get('note', '')}".strip(),
            }
            out.append(
                Proposal(
                    "signal",
                    "shortage_events",
                    row["event_id"],
                    row=row,
                    label=f"Planned interruption at {sid} from {stop['from']} to {stop.get('to') or 'unknown'}: possible shortage of {gid}",
                )
            )
    for f in CONTACT_FIELDS:
        new = str(answer.get("contact", {}).get(f, form["contact"][f])).strip()
        if new != form["contact"][f]:
            out.append(
                Proposal(
                    "edit",
                    "supplier_contacts",
                    sid,
                    f,
                    form["contact"][f],
                    new,
                    label=f"Contact {f}: '{form['contact'][f]}' → '{new}'",
                )
            )
    out += _sub_tier_proposals(form, answer, today)
    for d in answer.get("new_documents") or []:  # step 49: the file itself is stored by the API
        if not (d.get("doc_type") and (d.get("reference") or "").strip()):
            continue
        row = {
            "site_id": sid,
            "doc_type": d["doc_type"],
            "reference": d["reference"].strip(),
            "issued_on": d.get("issued_on") or "",
            "valid_until": d.get("valid_until") or "",
            "issued_by": d.get("issued_by") or "",
            "note": "sent by the supplier",
        }
        until = f", valid until {row['valid_until']}" if row["valid_until"] else ""
        out.append(
            Proposal(
                "add_row",
                "supplier_documents",
                document_key(row),
                row=row,
                label=f"New document: {row['doc_type']} {row['reference']}{until}",
            )
        )
    return out


def document_key(row: dict) -> str:
    """The row key of a supplier document (database.KEY_COLUMNS order)."""
    return f"{row['site_id']} | {row['doc_type']} | {row['reference']}"


def _sub_tier_proposals(form: dict, answer: dict, today: date) -> list[Proposal]:
    """Step 44: changes to the supplier's own sources. answer["sub_tier"]: {row_key: {fields, "remove"}};
    answer["new_sub_tier"]: [rows]. Identifying fields (material, input, company) cannot change: a
    different company is a removal plus a new source."""
    out: list[Proposal] = []
    sid = form["site"]["site_id"]
    current = {r["row_key"]: r for r in form.get("sub_tier", [])}
    for key, given in (answer.get("sub_tier") or {}).items():
        r = current.get(key)
        if r is None:
            continue
        what = f"{r['input']} from {r['source_name']}"
        if given.get("remove"):
            out.append(
                Proposal(
                    "delete_row", "sub_tier_sources", key, row=dict(r), label=f"Source no longer used: {what}"
                )
            )
            continue
        for f in SUB_TIER_EDITABLE:
            new = str(given.get(f, r[f])).strip()
            if new != r[f]:
                out.append(
                    Proposal(
                        "edit",
                        "sub_tier_sources",
                        key,
                        f,
                        r[f],
                        new,
                        label=f"Source {what}: {f} '{r[f]}' → '{new}'",
                    )
                )
    # A source left unchanged needs no review: the answer's date records that it was confirmed.
    for given in answer.get("new_sub_tier") or []:
        if not (given.get("input") or "").strip() or not (given.get("source_name") or "").strip():
            continue
        row = {
            "site_id": sid,
            "material": given.get("material") or (form.get("sub_tier_materials") or [""])[0],
            "input": given["input"].strip(),
            "input_type": given.get("input_type") or "other",
            "source_name": given["source_name"].strip(),
            "source_city": (given.get("source_city") or "").strip(),
            "source_country": (given.get("source_country") or "").strip().upper(),
            "single_source": "Y" if given.get("single_source") in ("Y", True) else "N",
            "confirmed_on": today.isoformat(),
        }
        out.append(
            Proposal(
                "add_row",
                "sub_tier_sources",
                f"{sid} | {row['material']} | {row['input']} | {row['source_name']}",
                row=row,
                label=f"New source: {row['input']} for {row['material']} from {row['source_name']} ({row['source_country']})",
            )
        )
    return out


def email_text(
    kind: str, company: str, contact: dict, site: dict, link: str, due_on: date
) -> tuple[str, str]:
    """Subject and body of a request or reminder e-mail."""
    first = "Reminder: " if kind == "reminder" else ""
    subject = f"{first}{company}: please confirm your supply data for {site['name']} by {due_on.isoformat()}"
    body = (
        f"Dear {contact.get('name') or 'colleague'},\n\n"
        f"{company} keeps a shortage prevention plan for its medicines, as EU rules require. "
        f"Part of it is the supply data that concerns your site {site['name']} ({site['site_id']}).\n\n"
        f"Please check it and confirm or correct it by {due_on.isoformat()} using your personal link:\n{link}\n\n"
        "It takes a few minutes. If nothing has changed, one click confirms it. Planned interruptions are "
        "especially important to tell us about early.\n\n"
        "The link is personal; please do not forward it. No sign-in is needed.\n\n"
        f"Thank you,\nSupply Chain, {company}\n\n"
        "(Fictional data. Not for regulatory use.)"
    )
    return subject, body
