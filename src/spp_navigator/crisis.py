"""Crisis and preparedness actions and their deadlines (PLAN.md step 53). Application layer, pure.

The rules (R-CR-1 to R-CR-8) are in docs/PROPOSAL_ROLES_CRISIS_NOTIFICATIONS.md, approved by the owner:
- R-CR-1: an action records its type, legal basis, the authority's reference and launch date; its
  products are listed by product group or matched by ATC code (and route, if given).
- R-CR-2: PMS master data must be correct within 2 weeks of launch (ESMP guide for MAHs §3.1).
- R-CR-3: every other deadline and update interval comes only from the request. An action without
  one is flagged "deadline not recorded" (needs_review); the tool never assumes one.
- R-CR-4: products in scope need the crisis-list block CL-01 to CL-05 (pipeline.py applies it).
- R-CR-5: forecasts cover 6 months from the announced start month (ESMP guide §3.4.5).
- R-CR-6: a stock warning or an ongoing shortage of a product in scope must be reported immediately.
- R-CR-7: every submission is kept, with who sent what and when, and whether it was on time.
- R-CR-8: times are stored in UTC and shown in Brussels time.
"""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .loaders import Dataset

SUBMITTED, LATE, OVERDUE, DUE_SOON, OPEN = "submitted", "submitted late", "overdue", "due soon", "open"
PMS_ID = "PMS"  # the fixed clock of R-CR-2, kept apart from deadlines entered from the request


@dataclass
class Submission:
    submitted_utc: datetime
    submitted_by: str
    what_sent: str
    for_due_utc: datetime  # the due date this submission answered
    on_time: bool


@dataclass
class Deadline:
    action_id: str
    deadline_id: str
    what: str
    due_utc: datetime  # the next (or last, once done) due moment
    due_local: str  # the same in Brussels time, for display
    fixed: bool  # True: a clock the guidance fixes (R-CR-2); False: entered from the request
    source: str
    owner_role: str
    repeat_days: int | None
    status: str  # submitted, submitted late, overdue, due soon, open
    hours_left: float  # negative when overdue
    submissions: list[Submission] = field(default_factory=list)


@dataclass
class ActionView:
    action_id: str
    name: str
    action_type: str
    legal_basis: str
    reference: str
    launched_on: date | None
    active: bool
    rehearsal: bool
    groups: list[str]
    forecast_months: list[str]
    deadlines: list[Deadline]
    needs_review: bool
    review_reason: str
    immediate: list[tuple[str, str]] = field(default_factory=list)  # (group, why), R-CR-6


def split_list(text: str | None) -> list[str]:
    """IDs or codes separated by ';', ',' or spaces."""
    return [part for part in (text or "").replace(",", ";").replace(" ", ";").split(";") if part]


def groups_in_scope(ds: Dataset, action: dict) -> list[str]:
    """R-CR-1: the listed product groups, plus groups with a product whose ATC code starts with one of
    the action's ATC codes (and, if routes are given, that shares a route)."""
    groups = set(split_list(action.get("product_group_ids")))
    atcs = [a.upper() for a in split_list(action.get("atc_codes"))]
    routes = {r.strip().lower() for r in (action.get("routes") or "").split(";") if r.strip()}
    if atcs:
        for p in ds.tables.get("products", []):
            if not any((p.get("atc") or "").upper().startswith(a) for a in atcs):
                continue
            product_routes = {r.strip().lower() for r in (p.get("routes") or "").split(";") if r.strip()}
            if routes and not routes & product_routes:
                continue
            groups.add(p["product_group_id"])
    return sorted(groups)


def is_active(action: dict, as_of: date) -> bool:
    """Launched on or before as_of and not closed by then."""
    launched, closed = action.get("launched_on"), action.get("closed_on")
    return launched is not None and launched <= as_of and (closed is None or closed > as_of)


def crisis_groups(ds: Dataset, as_of: date) -> dict[str, list[str]]:
    """{product group: names of the active crisis actions that cover it}."""
    found: dict[str, list[str]] = {}
    for action in ds.tables.get("crisis_actions", []):
        if is_active(action, as_of):
            for gid in groups_in_scope(ds, action):
                found.setdefault(gid, []).append(action["name"])
    return found


def forecast_months(start_month: str | None, cfg: dict) -> list[str]:
    """R-CR-5: the months forecasts must cover, from the announced start month ('YYYY-MM')."""
    if not start_month:
        return []
    year, month = (int(x) for x in start_month.split("-"))
    months = []
    for _ in range(cfg["crisis"]["forecast_months"]):
        months.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


def pms_due(launched_on: date, cfg: dict) -> datetime:
    """R-CR-2: end of the day, Brussels time, two weeks after launch; returned in UTC."""
    zone = ZoneInfo(cfg["crisis"]["time_zone"])
    day = launched_on + timedelta(days=cfg["crisis"]["pms_master_data_days"])
    return datetime.combine(day, time(23, 59), zone).astimezone(UTC)


def local_text(moment: datetime, cfg: dict) -> str:
    """R-CR-8: a UTC moment shown in Brussels time, e.g. '20 Nov 2026, 10:00 Brussels time'."""
    local = moment.astimezone(ZoneInfo(cfg["crisis"]["time_zone"]))
    city = cfg["crisis"]["time_zone"].split("/")[-1].replace("_", " ")
    return f"{local.day} {local:%b %Y, %H:%M} {city} time"


def local_to_utc(local: str, cfg: dict) -> datetime:
    """A time typed in Brussels time ('YYYY-MM-DDTHH:MM') as a UTC moment."""
    moment = datetime.fromisoformat(local)
    return moment.replace(tzinfo=ZoneInfo(cfg["crisis"]["time_zone"])).astimezone(UTC)


def deadline_state(
    first_due: datetime, repeat_days: int | None, submissions: list[dict], now: datetime, cfg: dict
) -> tuple[datetime, str, list[Submission]]:
    """(next due, status, submissions with the due each answered). R-CR-7.

    A one-off deadline is done by its first submission. A repeating one (updates every N days, as the
    request says) moves on by N days with each submission; it stays open while the action runs."""
    due = first_due
    kept: list[Submission] = []
    for s in sorted(submissions, key=lambda s: s["submitted_utc"]):
        kept.append(
            Submission(s["submitted_utc"], s["submitted_by"], s["what_sent"], due, s["submitted_utc"] <= due)
        )
        if not repeat_days:
            return due, SUBMITTED if kept[0].on_time else LATE, kept
        due = due + timedelta(days=repeat_days)
    hours = (due - now).total_seconds() / 3600
    if hours < 0:
        status = OVERDUE
    elif hours <= cfg["crisis"]["due_soon_hours"]:
        status = DUE_SOON
    else:
        status = OPEN
    return due, status, kept


def stock_or_shortage(ds: Dataset, gid: str, warned: set[str], as_of: date) -> str | None:
    """R-CR-6: why a product in scope must be reported to EMA now, or None."""
    if gid in warned:
        return "stock warning"
    for ev in ds.rows_for_group("shortage_events", gid):
        start, end = ev.get("start_date"), ev.get("end_date")
        if start and start <= as_of and (end is None or end >= as_of):
            return f"shortage {ev['event_id']} ongoing"
    return None


def action_views(
    ds: Dataset, now: datetime, cfg: dict, warned_groups: set[str] | None = None
) -> list[ActionView]:
    """Every crisis action with its deadlines, active ones first. now: an aware UTC moment;
    warned_groups: product groups with a stock warning (early_warning.stock_warnings)."""
    as_of = now.astimezone(ZoneInfo(cfg["crisis"]["time_zone"])).date()
    views = []
    for a in ds.tables.get("crisis_actions", []):
        aid = a["action_id"]
        subs = [
            s
            for s in ds.tables.get("crisis_submissions", [])
            if s["action_id"] == aid and s.get("submitted_utc")
        ]
        deadlines = []
        if a.get("launched_on"):  # R-CR-2
            first = pms_due(a["launched_on"], cfg)
            due, status, kept = deadline_state(
                first, None, [s for s in subs if s["deadline_id"] == PMS_ID], now, cfg
            )
            what = "PMS master data correct for the products in scope"
            source = "ESMP implementation guide for MAHs, 2 weeks from launch"
            hours = (due - now).total_seconds() / 3600
            deadlines.append(
                Deadline(aid, PMS_ID, what, due, local_text(due, cfg), True, source, "Regulatory Affairs",
                         None,
                         status, hours, kept)
            )  # fmt: skip
        entered = [d for d in ds.tables.get("crisis_deadlines", []) if d["action_id"] == aid]
        for d in entered:
            if d.get("due_utc") is None:
                continue  # flagged below
            mine = [s for s in subs if s["deadline_id"] == d["deadline_id"]]
            due, status, kept = deadline_state(d["due_utc"], d.get("repeat_days"), mine, now, cfg)
            deadlines.append(
                Deadline(aid, d["deadline_id"], d["what"], due, local_text(due, cfg), False,
                         d.get("source_reference") or "", d.get("owner_role") or "SPP coordinator",
                         d.get("repeat_days"), status, (due - now).total_seconds() / 3600, kept)
            )  # fmt: skip
        # R-CR-3: never a default deadline; say what is missing instead.
        reason = ""
        if not entered:
            reason = (
                "Deadline not recorded: enter the deadlines the request sets. The tool never assumes one."
            )
        elif any(d.get("due_utc") is None for d in entered):
            reason = "Deadline not recorded for " + ", ".join(
                d["deadline_id"] for d in entered if d.get("due_utc") is None
            )
        groups = groups_in_scope(ds, a)
        active = is_active(a, as_of)
        immediate = []
        if active:
            for gid in groups:
                why = stock_or_shortage(ds, gid, warned_groups or set(), as_of)
                if why:
                    immediate.append((gid, why))
        months = forecast_months(a.get("reporting_start_month"), cfg)
        deadlines.sort(key=lambda d: d.due_utc)
        views.append(
            ActionView(aid, a["name"], a.get("action_type") or "", a.get("legal_basis") or "",
                       a.get("reference") or "", a.get("launched_on"), active, bool(a.get("rehearsal")),
                       groups, months, deadlines, bool(reason), reason, immediate)
        )  # fmt: skip
    views.sort(key=lambda v: (not v.active, v.launched_on or date.min), reverse=False)
    return views


def now_for(as_of: date, cfg: dict, real_now: datetime | None = None) -> datetime:
    """The moment the board counts from: the real time when as_of is today, otherwise noon (Brussels
    time) on as_of, so a demo date gives the same countdowns every time."""
    real_now = real_now or datetime.now(UTC)
    zone = ZoneInfo(cfg["crisis"]["time_zone"])
    if real_now.astimezone(zone).date() == as_of:
        return real_now
    return datetime.combine(as_of, time(12, 0), zone).astimezone(UTC)
