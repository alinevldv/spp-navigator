"""Trends (PLAN.md step 51): delivery performance over time and how risk classes moved month by
month. Application layer, pure.

Delivery performance, from the deliveries table: fill rate (delivered / ordered), on time in full
(on-time units / ordered) and backorders, per month and per product group (last 3 months against
the 3 before). Class history: the same rules rerun with each past month-end as the assessment date,
on the shortage data as it was known then (known_at), so a class moves when a notification starts
or stops counting or the market share window moves. Reviewer decisions are not applied to past months. Company analysis, not an EMA rule.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

from .loaders import Dataset
from .pipeline import assess_dataset
from .reference import UnionList


@dataclass
class MonthKpi:
    month: str
    ordered: int
    delivered: int
    on_time: int
    backorders: int
    fill_rate_pct: float | None
    otif_pct: float | None


@dataclass
class GroupKpi:
    group_id: str
    inn: str
    fill_rate_last3: float | None
    fill_rate_prev3: float | None
    otif_last3: float | None
    backorders_last3: int


@dataclass
class ClassMonth:
    month: str  # YYYY-MM, assessed at its last day
    counts: dict[str, int] = field(default_factory=dict)  # HIGH, MEDIUM, LOW, OUT OF SCOPE


def _pct(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def delivery_kpis(ds: Dataset) -> dict:
    """{'months': [MonthKpi], 'groups': [GroupKpi] worst fill rate first}."""
    by_month: dict[str, list[int]] = {}
    by_group: dict[str, dict[str, list[int]]] = {}
    for r in ds.tables.get("deliveries", []):
        o, d, t, b = (
            r[c] or 0 for c in ("ordered_units", "delivered_units", "on_time_units", "backorder_units")
        )
        for acc in (
            by_month.setdefault(r["month"], [0, 0, 0, 0]),
            by_group.setdefault(r["product_group_id"], {}).setdefault(r["month"], [0, 0, 0, 0]),
        ):
            acc[0] += o
            acc[1] += d
            acc[2] += t
            acc[3] += b
    months = [MonthKpi(m, *v, _pct(v[1], v[0]), _pct(v[2], v[0])) for m, v in sorted(by_month.items())]
    names = {g["product_group_id"]: g["inn"] for g in ds.tables.get("product_groups", [])}
    groups = []
    for gid, per in sorted(by_group.items()):
        ordered = sorted(per)
        last3, prev3 = ordered[-3:], ordered[-6:-3]

        def total(ms: list[str], i: int, per: dict = per) -> int:
            return sum(per[m][i] for m in ms)

        groups.append(
            GroupKpi(
                gid,
                names.get(gid, ""),
                _pct(total(last3, 1), total(last3, 0)),
                _pct(total(prev3, 1), total(prev3, 0)),
                _pct(total(last3, 2), total(last3, 0)),
                total(last3, 3),
            )
        )
    groups.sort(key=lambda g: (g.fill_rate_last3 if g.fill_rate_last3 is not None else 101, g.group_id))
    return {"months": months, "groups": groups}


def month_ends(as_of: date, n: int) -> list[date]:
    """The last day of each of the n months before as_of's month, oldest first, plus as_of itself."""
    ends, first = [], as_of.replace(day=1)
    for _ in range(n):
        end = first - timedelta(days=1)
        ends.append(end)
        first = end.replace(day=1)
    return [*reversed(ends), as_of]


def known_at(ds: Dataset, day: date) -> Dataset:
    """The shortage data as it was known on a past day: shortages that had started, notifications
    already sent, and an end date only once it had passed (an ongoing shortage has none). Market
    data needs no filter: the market share window already ends before the assessment month."""
    t = dict(ds.tables)
    t["shortage_events"] = [
        {**e, "end_date": e["end_date"] if e["end_date"] and e["end_date"] <= day else None}
        for e in ds.tables.get("shortage_events", [])
        if e["start_date"] and e["start_date"] <= day
    ]
    t["shortage_notifications"] = [
        n for n in ds.tables.get("shortage_notifications", []) if n["notified_on"] and n["notified_on"] <= day
    ]
    return Dataset(tables=t, issues=list(ds.issues))


def class_history(ds: Dataset, union_list: UnionList, cfg: dict, as_of: date, months: int = 12) -> dict:
    """{'months': [ClassMonth], 'changes': [{group_id, inn, month, from, to}]} over the past months."""
    history: list[ClassMonth] = []
    previous: dict[str, str] = {}
    changes = []
    names = {g["product_group_id"]: g["inn"] for g in ds.tables.get("product_groups", [])}
    for end in month_ends(as_of, months):
        results = assess_dataset(known_at(ds, end), union_list, cfg, end)
        label = end.strftime("%Y-%m") + (" (now)" if end == as_of else "")
        classes = {
            g: (getattr(r.get("final_class"), "value", "") if r["in_scope"] else "OUT OF SCOPE")
            for g, r in results.items()
        }
        counts: dict[str, int] = {}
        for c in classes.values():
            counts[c] = counts.get(c, 0) + 1
        history.append(ClassMonth(label, counts))
        for g, c in classes.items():
            if g in previous and previous[g] != c:
                changes.append(
                    {"group_id": g, "inn": names.get(g, ""), "month": label, "from": previous[g], "to": c}
                )
            previous[g] = c
    return {"months": history, "changes": changes}
