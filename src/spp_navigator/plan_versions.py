"""Plan versions and the review calendar (PLAN.md step 21). Application layer, pure functions.

Each exported plan is stored with a snapshot of the inputs behind it (see database.save_plan_version).
A snapshot holds, per product group, what the plan says and what it rests on: the scores and their
criteria, the supply chain sites, the management measures, the shortages and the procedures cited.
Comparing two snapshots lists what changed. Comparing the latest plan's snapshot with today's data
shows whether the plan is out of date.

Review calendar: the next review is due a configured number of months after the last plan
(config review_calendar, company policy aligned with the annual product quality review, R-G-6).
A change since the last plan brings the review forward to now (R-G-7).
"""

from dataclasses import dataclass
from datetime import date, datetime

from .loaders import Dataset

SCORE_FIELDS = (
    "pi1",
    "pi2",
    "pi3",
    "sc_level",
    "final_class",
    "union_list_match",
    "notification_count",
    "sc_c1",
    "sc_c2",
    "sc_c3",
    "sc_c4",
    "limited_vulnerabilities",
    "on_crisis_list",
    "review_status",
)
OK, DUE_SOON, OVERDUE, CHANGED, NO_PLAN = (
    "ok",
    "due soon",
    "overdue",
    "changed since last plan",
    "no plan stored",
)


@dataclass
class Difference:
    group_id: str
    area: str  # scores, sites, measures, shortages, procedures, market share
    item: str
    before: str
    after: str


@dataclass
class CalendarEntry:
    group_id: str
    inn: str
    final_class: str
    last_plan_id: int | None
    last_plan_on: date | None
    next_review: date | None
    status: str
    changes: int  # differences between the last plan and today's data


def plan_snapshot(ds: Dataset, results: dict[str, dict], group_ids: list[str]) -> dict:
    """What the plan for these groups says and rests on, as plain JSON-ready values."""
    t = ds.tables
    procedures = {p["procedure_id"]: p["doc_ref"] for p in t.get("procedures", [])}
    snap = {}
    for gid in group_ids:
        r = results[gid]
        measures = [m for m in t.get("management_measures", []) if m["product_group_id"] == gid]
        snap[gid] = {
            "scores": {f: _plain(r.get(f)) for f in SCORE_FIELDS if f in r},
            "market_share": {
                "eu_share_pct": round(r.get("eu_share_pct") or 0, 1),
                "max_country": r.get("max_country", ""),
                "max_country_share_pct": round(r.get("max_country_share_pct") or 0, 1),
            },
            "sites": {
                f"{lk['step_code']} | {lk['material']} | {lk['site_id']}": (
                    f"{lk['volume_share_pct']:g}% {lk['approval_status']}"
                    + ("" if lk["active"] else " inactive")
                )
                for lk in t.get("supply_links", [])
                if lk["product_group_id"] == gid
            },
            "measures": {
                m["measure_code"]: f"in place={_plain(m['in_place'])}; {m.get('description') or ''}; "
                f"procedure={m.get('procedure_id') or ''}"
                for m in measures
            },
            "shortages": sorted(
                e["event_id"] for e in t.get("shortage_events", []) if e["product_group_id"] == gid
            ),
            "procedures": {
                m["procedure_id"]: procedures.get(m["procedure_id"], "")
                for m in measures
                if m.get("procedure_id")
            },
        }
    return snap


def compare_snapshots(old: dict, new: dict) -> list[Difference]:
    """Everything that differs between two snapshots, group by group."""
    out = []
    for gid in sorted(set(old) | set(new)):
        a, b = old.get(gid), new.get(gid)
        if a is None or b is None:
            out.append(
                Difference(
                    gid,
                    "plan",
                    "product group",
                    "absent" if a is None else "present",
                    "absent" if b is None else "present",
                )
            )
            continue
        for area in ("scores", "market_share", "sites", "measures", "procedures"):
            for item in sorted(set(a[area]) | set(b[area])):
                before, after = a[area].get(item, "—"), b[area].get(item, "—")
                if before != after:
                    out.append(Difference(gid, area.replace("_", " "), item, str(before), str(after)))
        for event in sorted(set(b["shortages"]) - set(a["shortages"])):
            out.append(Difference(gid, "shortages", event, "—", "new shortage"))
        for event in sorted(set(a["shortages"]) - set(b["shortages"])):
            out.append(Difference(gid, "shortages", event, "recorded", "removed"))
    return out


def review_calendar(
    results: dict[str, dict], versions: list[dict], current: dict, as_of: date, cfg: dict
) -> list[CalendarEntry]:
    """Next review per in-scope group. versions: stored plans, newest first, each with id, created_at,
    group_ids and snapshot. current: plan_snapshot of today's data for every in-scope group."""
    settings = cfg.get("review_calendar", {})
    interval, soon = settings.get("interval_months", 12), settings.get("due_soon_days", 30)
    out = []
    for gid, r in sorted(results.items()):
        if not r.get("in_scope"):
            continue
        last = next((v for v in versions if gid in v["group_ids"]), None)
        entry = CalendarEntry(gid, r["inn"], _plain(r["final_class"]), None, None, None, NO_PLAN, 0)
        if last is not None:
            made = _date(last["created_at"])
            changes = compare_snapshots({gid: last["snapshot"][gid]}, {gid: current[gid]})
            next_review = _add_months(made, interval)
            entry.last_plan_id, entry.last_plan_on, entry.changes = last["id"], made, len(changes)
            if changes:
                entry.next_review, entry.status = as_of, CHANGED  # R-G-7: a change brings the review forward
            elif next_review < as_of:
                entry.next_review, entry.status = next_review, OVERDUE
            elif (next_review - as_of).days <= soon:
                entry.next_review, entry.status = next_review, DUE_SOON
            else:
                entry.next_review, entry.status = next_review, OK
        out.append(entry)
    order = {OVERDUE: 0, CHANGED: 1, NO_PLAN: 2, DUE_SOON: 3, OK: 4}
    return sorted(out, key=lambda e: (order[e.status], e.group_id))


def _plain(value: object) -> object:
    if hasattr(value, "value"):
        return value.value
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def _date(value: object) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _add_months(d: date, months: int) -> date:
    index = d.year * 12 + d.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(d.day, 28))
