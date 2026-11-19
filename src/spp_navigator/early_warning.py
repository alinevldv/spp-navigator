"""Stock and tender early warning (PLAN.md step 17). Application layer, pure functions.

Supports measure M-02 (early detection of supply disruptions) with data the company already has:
- Stock: months of cover against each product's safety-stock target, and a seasonal outlook.
- Tenders: hospital tender contracts with penalty clauses, stock obligations and end dates.

Company policy (config early_warning): red below N months of cover, amber below the product's own
target. The seasonal outlook is an average, not a forecast model: for each coming calendar month,
demand is scaled by that month's average in the market data relative to the overall monthly average.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from .loaders import Dataset

RED, AMBER, OK = "red", "amber", "ok"


@dataclass
class StockWarning:
    group_id: str
    inn: str
    final_class: str
    on_hand_units: int
    monthly_demand_units: int
    cover_months: float  # as recorded in stock_positions
    target_months: float  # safety-stock target
    level: str  # red, amber or ok
    seasonal_cover_months: float | None  # how long stock lasts with seasonal demand; None = no demand
    seasonal_factors: dict[str, float]  # coming month 'YYYY-MM' -> demand relative to average


@dataclass
class TenderContract:
    group_id: str
    country: str
    customer_id: str
    customer_name: str
    share_of_country_volume_pct: float
    contract_end: date | None
    penalty_clause: bool
    stock_obligation_months: float
    cover_months: float | None
    meets_stock_obligation: bool | None  # None when there is no stock data
    renews_within_12_months: bool


def stock_warnings(ds: Dataset, results: dict[str, dict], as_of: date, cfg: dict) -> list[StockWarning]:
    """One warning row per in-scope group with stock data, red first, then amber, then ok."""
    settings = cfg.get("early_warning", {})
    red_below = settings.get("red_below_months", 1)
    horizon = settings.get("outlook_months", 6)
    factors = seasonal_factors(ds)
    out = []
    for st in ds.tables.get("stock_positions", []):
        gid = st["product_group_id"]
        r = results.get(gid, {})
        if not r.get("in_scope"):
            continue
        cover, target = st["months_of_cover"] or 0.0, st["safety_stock_target_months"] or 0.0
        level = RED if cover < red_below else AMBER if cover < target else OK
        coming = _coming_months(as_of, horizon)
        group_factors = {m: factors.get(gid, {}).get(int(m[-2:]), 1.0) for m in coming}
        out.append(
            StockWarning(
                group_id=gid,
                inn=r.get("inn", ""),
                final_class=getattr(r.get("final_class"), "value", ""),
                on_hand_units=st["on_hand_units"] or 0,
                monthly_demand_units=st["avg_monthly_demand_units"] or 0,
                cover_months=cover,
                target_months=target,
                level=level,
                seasonal_cover_months=_months_until_empty(
                    st["on_hand_units"] or 0,
                    st["avg_monthly_demand_units"] or 0,
                    list(group_factors.values()),
                ),
                seasonal_factors=group_factors,
            )
        )
    order = {RED: 0, AMBER: 1, OK: 2}
    return sorted(out, key=lambda w: (order[w.level], w.cover_months, w.group_id))


def tender_contracts(ds: Dataset, as_of: date) -> list[TenderContract]:
    """Every tender contract with its stock-obligation check and whether it renews within a year."""
    customers = {c["customer_id"]: c for c in ds.tables.get("customers", [])}
    cover = {s["product_group_id"]: s["months_of_cover"] for s in ds.tables.get("stock_positions", [])}
    year_later = date(as_of.year + 1, as_of.month, min(as_of.day, 28))
    out = []
    for c in ds.tables.get("sales_channels", []):
        if c["contract_type"] != "tender":
            continue
        gid = c["product_group_id"]
        obligation = c["stock_obligation_months"] or 0.0
        group_cover = cover.get(gid)
        out.append(
            TenderContract(
                group_id=gid,
                country=c["country"],
                customer_id=c["customer_id"],
                customer_name=customers.get(c["customer_id"], {}).get("name", ""),
                share_of_country_volume_pct=c["share_of_country_volume_pct"] or 0.0,
                contract_end=c["contract_end"],
                penalty_clause=bool(c["penalty_clause"]),
                stock_obligation_months=obligation,
                cover_months=group_cover,
                meets_stock_obligation=None if group_cover is None else group_cover >= obligation,
                renews_within_12_months=bool(c["contract_end"] and as_of <= c["contract_end"] <= year_later),
            )
        )
    return sorted(
        out, key=lambda t: (t.meets_stock_obligation is not False, t.contract_end or date.max, t.group_id)
    )


def seasonal_factors(ds: Dataset) -> dict[str, dict[int, float]]:
    """{group: {calendar month 1-12: own units in that month / average month}} from market_volumes.

    Months with restricted supply are left out for the group concerned."""
    per_month: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    restricted = {
        (r["product_group_id"], r["month"])
        for r in ds.tables.get("market_volumes", [])
        if r["restricted_supply"]
    }
    for r in ds.tables.get("market_volumes", []):
        # Months with restricted supply show what could be delivered, not what was needed, so they are
        # left out, as R-PI-2 (S1 footnote 6) does for market share.
        if (r["product_group_id"], r["month"]) in restricted:
            continue
        per_month[r["product_group_id"]][r["month"]] += r["own_units"] or 0
    out: dict[str, dict[int, float]] = {}
    for gid, months in per_month.items():
        overall = sum(months.values()) / len(months) if months else 0
        by_calendar: dict[int, list[int]] = defaultdict(list)
        for month, units in months.items():
            by_calendar[int(month[-2:])].append(units)
        out[gid] = {m: (sum(v) / len(v)) / overall if overall else 1.0 for m, v in by_calendar.items()}
    return out


def _coming_months(as_of: date, n: int) -> list[str]:
    """The n calendar months after as_of's month, as 'YYYY-MM'."""
    months = []
    year, month = as_of.year, as_of.month
    for _ in range(n):
        month += 1
        if month > 12:
            year, month = year + 1, 1
        months.append(f"{year:04d}-{month:02d}")
    return months


def _months_until_empty(on_hand: float, demand: float, factors: list[float]) -> float | None:
    """Months the stock lasts when demand follows the factors; beyond the horizon, the plain rate."""
    if demand <= 0:
        return None  # no demand: stock never runs out
    stock, months = float(on_hand), 0.0
    for f in factors:
        need = demand * f
        if stock < need:
            return months + stock / need
        stock -= need
        months += 1
    return months + stock / demand
