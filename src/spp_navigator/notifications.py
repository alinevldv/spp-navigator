"""Notification assistant (PLAN.md step 54). Application layer, pure.

It prepares; a person sends. The rules (R-NT-1 to R-NT-8) are in docs/PROPOSAL_ROLES_CRISIS_NOTIFICATIONS.md,
approved by the owner:
- R-NT-1: notice periods come from config with their legal source and the date they apply from: today
  2 months (Directive 2001/83/EC Art. 23a; Regulation 726/2004 Art. 13(4)); under the new Regulation
  12 months for a cessation or withdrawal and 6 for a suspension, switched off until a date is set.
- R-NT-2: every impacted country's authority is notified, and EMA too for centrally authorised products.
- R-NT-3: a national period is used only when its entry names a source and who verified it, and when;
  otherwise the EU rule applies, with a warning.
- R-NT-4: a draft's minimum fields must be filled or marked "not yet known" before it is ready.
- R-NT-5: the assistant never sends; recording a sent notification adds a shortage_notifications row.
- R-NT-6: nothing here ever advises against notifying: alternatives or a higher risk class change nothing.
- R-NT-7: updates and resumption of supply are follow-ups until the event is closed.
- R-NT-8: under the new Regulation, a cessation of a critical product first needs a public statement
  offering a transfer of the marketing authorisation or a letter of access.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

from .loaders import Dataset

NOT_YET_KNOWN = "not yet known"
NOTIFIED, OVERDUE, DUE_SOON, PLANNED, CANCELLED = "notified", "overdue", "due soon", "planned", "cancelled"
OPEN_STATUSES = ("Potential", "Actual")  # ESMP statuses of a shortage that is not resolved
CESSATION_KINDS = ("permanent cessation", "withdrawal")


@dataclass
class Clock:
    months: int
    source: str
    regime: str  # "current rules" or "new Regulation"
    warning: str = ""  # why a national period was not used (R-NT-3)


@dataclass
class MarketActionView:
    market_action_id: str
    product_id: str
    group_id: str
    trade_name: str
    country: str
    authority: str
    kind: str
    effective_on: date | None
    notify_by: date | None
    clock: Clock
    status: str  # notified, overdue, due soon, planned, cancelled
    days_left: int | None
    before_notifying: list[str] = field(default_factory=list)  # R-NT-8


@dataclass
class EventGap:
    event_id: str
    group_id: str
    status: str
    start_date: date | None
    missing: list[tuple[str, str]]  # (country, authority) still to notify
    notified: list[str]  # countries already notified
    crisis: bool  # in an active crisis action: report immediately (R-CR-6)


@dataclass
class FollowUp:
    event_id: str
    group_id: str
    kind: str  # update or resumption
    text: str


@dataclass
class DraftField:
    label: str
    value: str
    minimum: bool
    source: str


@dataclass
class Draft:
    event_id: str
    group_id: str
    country: str
    authority: str
    fields: list[DraftField]
    missing_minimum: list[str]
    ready: bool


def regime(cfg: dict, on: date) -> tuple[str, dict]:
    """R-NT-1: which notice periods apply on a day; the new Regulation only once its date is set."""
    n = cfg["notification_assistant"]
    starts = n.get("new_regulation_applies_from")
    if starts and on >= date.fromisoformat(str(starts)):
        return "new Regulation", n["new_regulation"]
    return "current rules", n["today"]


def national_rule(country: str, rules: list[dict]) -> tuple[dict | None, str]:
    """R-NT-3: the country's entry if its national period may be used, else (None, the warning)."""
    row = next((r for r in rules if r["country"] == country), None)
    if row is None or row.get("notice_months") is None:
        return None, ""  # no national period recorded: the EU rule simply applies
    if not (row.get("legal_source") and row.get("verified_by") and row.get("verified_on")):
        return None, (
            f"{country}'s national period of {row['notice_months']:g} months is not verified "
            "(source, who and when), so the EU rule is used."
        )
    return row, ""


def notice_clock(kind: str, country: str, effective_on: date, rules: list[dict], cfg: dict) -> Clock:
    """The notice period for one market action: the EU period, or a longer verified national one."""
    name, periods = regime(cfg, effective_on)
    clock = Clock(int(periods["months"][kind]), periods["source"], name)
    national, warning = national_rule(country, rules)
    clock.warning = warning
    if national and national["notice_months"] > clock.months:
        clock = Clock(
            int(round(national["notice_months"])), national["legal_source"], f"{country} national rule"
        )
    return clock


def months_before(day: date, months: int) -> date:
    """The same day of the month, months earlier (the month's last day if it is shorter)."""
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    month += 1
    last = (date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)).day
    return date(year, month, min(day.day, last))


def authority_of(country: str, rules: list[dict]) -> str:
    """The country's authority from the national rules table, or a plain description."""
    row = next((r for r in rules if r["country"] == country), None)
    return (row or {}).get("authority") or f"competent authority of {country}"


def market_action_views(ds: Dataset, results: dict, as_of: date, cfg: dict) -> list[MarketActionView]:
    """Every planned market action with its latest notification date, most urgent first."""
    rules = ds.tables.get("national_notification_rules", [])
    products = {p["product_id"]: p for p in ds.tables.get("products", [])}
    soon = cfg["notification_assistant"]["due_soon_days"]
    views = []
    for a in ds.tables.get("market_actions", []):
        p = products.get(a["product_id"], {})
        gid = p.get("product_group_id", "")
        effective = a.get("effective_on")
        clock = (
            notice_clock(a["kind"], a["country"], effective, rules, cfg)
            if effective and a.get("kind")
            else Clock(0, "", "")
        )
        notify_by = months_before(effective, clock.months) if effective and clock.months else None
        days = (notify_by - as_of).days if notify_by else None
        if (a.get("status") or "") == CANCELLED:
            status = CANCELLED
        elif a.get("notified_on") or a.get("status") == NOTIFIED:
            status = NOTIFIED
        elif days is not None and days < 0:
            status = OVERDUE
        elif days is not None and days <= soon:
            status = DUE_SOON
        else:
            status = PLANNED
        before = []
        result = results.get(gid, {})
        if (
            clock.regime == "new Regulation"
            and a.get("kind") in CESSATION_KINDS
            and result.get("union_list_match")
        ):
            before.append(  # R-NT-8
                "Publish a statement offering a transfer of the marketing authorisation or a letter of access"
            )
        views.append(
            MarketActionView(
                a["market_action_id"], a["product_id"], gid, p.get("trade_name", ""), a["country"],
                authority_of(a["country"], rules), a.get("kind") or "", effective, notify_by, clock, status, days,
                before,
            )
        )  # fmt: skip
    order = {OVERDUE: 0, DUE_SOON: 1, PLANNED: 2, NOTIFIED: 3, CANCELLED: 4}
    views.sort(key=lambda v: (order[v.status], v.notify_by or date.max))
    return views


def impacted_countries(ds: Dataset, gid: str, cfg: dict) -> list[str]:
    """The group's markets that are in scope (EU/EEA); non-EEA markets have no NCA here."""
    scope = set(cfg["scope"]["countries"])
    return sorted(
        {
            c.strip()
            for p in ds.rows_for_group("products", gid)
            for c in (p.get("markets") or "").split(";")
            if c.strip() in scope
        }
    )


def is_centralised(ds: Dataset, gid: str, cfg: dict) -> bool:
    procedures = {p.lower() for p in cfg["notification_assistant"]["ema_procedures"]}
    return any(
        (p.get("ma_procedure") or "").lower() in procedures for p in ds.rows_for_group("products", gid)
    )


def notification_gaps(ds: Dataset, cfg: dict, crisis_groups: set[str] | None = None) -> list[EventGap]:
    """R-NT-2: open shortages (Potential or Actual) and the authorities not yet notified of them.
    R-NT-6: every impacted country is listed, whatever alternatives exist."""
    rules = ds.tables.get("national_notification_rules", [])
    gaps = []
    for ev in ds.tables.get("shortage_events", []):
        if ev.get("status") not in OPEN_STATUSES:
            continue
        gid = ev["product_group_id"]
        done = {
            n["country"]
            for n in ds.tables.get("shortage_notifications", [])
            if n["event_id"] == ev["event_id"]
        }
        wanted = [(c, authority_of(c, rules)) for c in impacted_countries(ds, gid, cfg)]
        if is_centralised(ds, gid, cfg):
            wanted.append(("EU", "EMA"))
        missing = [(c, a) for c, a in wanted if c not in done]
        if missing:
            gaps.append(
                EventGap(ev["event_id"], gid, ev["status"], ev.get("start_date"), missing, sorted(done),
                         gid in (crisis_groups or set()))
            )  # fmt: skip
    return gaps


def follow_ups(ds: Dataset, as_of: date, cfg: dict) -> list[FollowUp]:
    """R-NT-7: a notified shortage still open needs updates until it is closed; one that ended recently
    (config notification_assistant.resumption_within_days) needs a resumption notice if none was sent."""
    window = cfg["notification_assistant"]["resumption_within_days"]
    out = []
    for ev in ds.tables.get("shortage_events", []):
        sent = [n for n in ds.tables.get("shortage_notifications", []) if n["event_id"] == ev["event_id"]]
        if not sent:
            continue
        gid, end = ev["product_group_id"], ev.get("end_date")
        if ev.get("status") in OPEN_STATUSES and (end is None or end >= as_of):
            last = max((n["notified_on"] for n in sent if n.get("notified_on")), default=None)
            out.append(
                FollowUp(
                    ev["event_id"], gid, "update", f"Keep the authorities informed; last notification {last}."
                )
            )
        elif end is not None and 0 <= (as_of - end).days <= window:
            if not any(n.get("notified_on") and n["notified_on"] >= end for n in sent):
                out.append(
                    FollowUp(
                        ev["event_id"],
                        gid,
                        "resumption",
                        f"Supply resumed on {end}: send a resumption notice.",
                    )
                )
    return out


def draft(
    ds: Dataset,
    results: dict,
    event_id: str,
    country: str,
    cfg: dict,
    not_yet_known: list[str] | None = None,
    alternatives: str = "",
) -> Draft:
    """R-NT-4: a notification draft for one authority, filled from the tool's data. Minimum fields
    (config notification_assistant.minimum_fields) must be filled or marked 'not yet known' before it is ready."""
    ev = next((e for e in ds.tables.get("shortage_events", []) if e["event_id"] == event_id), None)
    if ev is None:
        raise KeyError(f"Shortage event {event_id} not found")
    gid = ev["product_group_id"]
    products = ds.rows_for_group("products", gid)
    ids = {p["product_id"] for p in products}
    packs = sorted(
        {
            f"{pk['pack_size']} {pk['unit']}"
            for pk in ds.tables.get("pack_sizes", [])
            if pk["product_id"] in ids and pk["country"] == country
        }
    )
    entities = {e["entity_id"]: e for e in ds.tables.get("legal_entities", [])}
    mah = entities.get(products[0].get("mah_entity_id", ""), {}) if products else {}
    contact = ", ".join(
        x for x in (mah.get("ispoc_name"), mah.get("ispoc_email"), mah.get("ispoc_phone")) if x
    )
    r = results.get(gid, {})
    share = (r.get("market_share_by_country") or {}).get(country)
    stock = next(iter(ds.rows_for_group("stock_positions", gid)), None)
    m01 = next(
        (m for m in ds.rows_for_group("management_measures", gid) if m["measure_code"] == "M-01"), None
    )
    told = sorted(
        {
            f"{n['authority']} ({n['country']}) on {n['notified_on']}"
            for n in ds.tables.get("shortage_notifications", [])
            if n["event_id"] == event_id and n["country"] != country
        }
    )

    def join(column: str) -> str:
        return "; ".join(sorted({str(p.get(column) or "") for p in products if p.get(column)}))

    rows = [
        ("Product name", join("trade_name"), "products"),
        ("Procedure type", join("ma_procedure"), "products"),
        ("Marketing authorisation number", join("ma_numbers"), "products"),
        ("ATC code", join("atc"), "products"),
        ("Active substance", join("inn"), "products"),
        ("Pharmaceutical form", join("pharmaceutical_form"), "products"),
        ("Strength", join("strength"), "products"),
        ("Routes", join("routes"), "products"),
        ("Pack sizes", ", ".join(packs), "pack sizes"),
        ("Country", country, "your choice"),
        ("Start date", str(ev.get("start_date") or ""), "shortage event"),
        ("Expected end date", str(ev.get("end_date") or ""), "shortage event"),
        ("Status", ev.get("status") or "", "shortage event"),
        ("Reason", ev.get("root_cause_code") or "", "shortage event (root cause)"),
        ("Point in the supply chain", ev.get("point_in_supply_chain_code") or "", "shortage event"),
        ("Impacted countries", ", ".join(impacted_countries(ds, gid, cfg)), "the product's markets"),
        ("Other authorities notified", "; ".join(told), "shortage notifications"),
        ("Market share in this country", f"{share:.1f}%" if share is not None else "", "market volumes"),
        (
            "Stock in the supply chain",
            f"{stock['on_hand_units']} units, {stock['months_of_cover']:g} months of cover" if stock else "",
            "stock positions",
        ),
        (
            "Proposed mitigation",
            "; ".join(x for x in ((m01 or {}).get("description"), ev.get("mitigation_codes")) if x),
            "measure M-01 and the event's mitigation",
        ),
        ("Alternatives", alternatives.strip(), "entered by a person; the tool does not judge alternatives"),
        ("Contact", contact, "the MAH's single point of contact"),
    ]
    minimum = set(cfg["notification_assistant"]["minimum_fields"])
    unknown = set(not_yet_known or [])
    fields = [
        DraftField(
            label, NOT_YET_KNOWN if (not value and label in unknown) else value, label in minimum, source
        )
        for label, value, source in rows
    ]
    missing = [f.label for f in fields if f.minimum and not f.value]
    authority = (
        "EMA" if country == "EU" else authority_of(country, ds.tables.get("national_notification_rules", []))
    )
    return Draft(event_id, gid, country, authority, fields, missing, not missing)


def assistant_tasks(
    actions: list[MarketActionView], gaps: list[EventGap], follow: list[FollowUp], red_groups: list[str]
) -> list[tuple[str, str, str, str]]:
    """(priority, group, title, detail) for My tasks. Nothing here ever advises against notifying (R-NT-6)."""
    out = []
    for a in actions:
        for step in a.before_notifying:  # R-NT-8
            out.append(
                ("urgent", a.group_id, f"{a.market_action_id}: {step}", f"before notifying {a.authority}")
            )
        if a.status == OVERDUE:
            out.append(("urgent", a.group_id, f"Notify {a.authority} of the {a.kind} of {a.product_id} in {a.country}",
                        f"latest date was {a.notify_by}; notify now"))  # fmt: skip
        elif a.status == DUE_SOON:
            out.append(("soon", a.group_id, f"Notify {a.authority} of the {a.kind} of {a.product_id} in {a.country}",
                        f"by {a.notify_by}"))  # fmt: skip
    for g in gaps:  # as early as possible once confirmed; immediately for a crisis product
        names = ", ".join(a for _, a in g.missing) if len(g.missing) <= 3 else f"{len(g.missing)} authorities"
        when = "immediately: the product is in a crisis action" if g.crisis else "as early as possible"
        countries = ", ".join(c for c, _ in g.missing)
        out.append(
            ("urgent", g.group_id, f"Notify {names} of shortage {g.event_id}", f"{when} ({countries})")
        )
    for f in follow:
        what = "an update" if f.kind == "update" else "a resumption notice"
        out.append(("soon", f.group_id, f"Shortage {f.event_id}: send {what}", f.text))
    for gid in red_groups:  # trigger 3: stock below one month of cover
        out.append(
            ("soon", gid, f"Stock of {gid} is red: is this a shortage to notify?", "check and notify if so")
        )
    return out
