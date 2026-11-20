"""Stock projection (PLAN.md step 46). Application layer, pure.

Month by month from the assessment date: stock at the start, planned receipts (supply_plan),
demand (average monthly demand from stock_positions, shaped by the product's usual seasonal
pattern, step 17), stock at the end and months of cover. Unmet demand is not carried forward:
stock never goes below zero, and what could not be supplied is reported as units short.
Company planning, not an EMA rule.
"""

from dataclasses import dataclass, field
from datetime import date

from .early_warning import _coming_months, seasonal_factors
from .loaders import Dataset


@dataclass
class Month:
    month: str  # YYYY-MM
    start_units: int
    receipts: int
    demand: int
    end_units: int
    short_units: int  # demand that could not be met this month
    cover_months: float | None  # end stock / next month's demand
    below_target: bool


@dataclass
class Projection:
    group_id: str
    on_hand: int
    monthly_demand: int
    target_months: float
    months: list[Month] = field(default_factory=list)
    first_below_target: str | None = None
    first_stockout: str | None = None
    short_units: int = 0


def project(
    ds: Dataset,
    gid: str,
    as_of: date,
    cfg: dict,
    lost_share: float = 0.0,
    stop_months: float = 0.0,
    factors: dict | None = None,
) -> Projection | None:
    """The projection for one group, or None without stock data.

    lost_share and stop_months model a site stop (stress test): for the first stop_months months the
    planned receipts are cut by lost_share (0.4 = the site made 40% of the volume), then they are back;
    a partly stopped month is cut in proportion.
    """
    stock = ds.rows_for_group("stock_positions", gid)
    if not stock:
        return None
    on_hand = sum(s["on_hand_units"] or 0 for s in stock)
    demand = sum(s["avg_monthly_demand_units"] or 0 for s in stock)
    target = max((s["safety_stock_target_months"] or 0) for s in stock)
    months = _coming_months(as_of, cfg["projection"]["horizon_months"])
    shape = (factors if factors is not None else seasonal_factors(ds)).get(gid, {})
    plan: dict[str, int] = {}
    for r in ds.rows_for_group("supply_plan", gid):
        plan[r["month"]] = plan.get(r["month"], 0) + (r["planned_units"] or 0)

    out = Projection(gid, on_hand, demand, target)
    units = float(on_hand)
    demands = [demand * shape.get(int(m[-2:]), 1.0) for m in months]
    for i, m in enumerate(months):
        start = units
        # The part of this month the site is down (a two-week stop cuts half a month's receipts).
        down = min(1.0, max(0.0, stop_months - i))
        receipts = plan.get(m, 0) * (1 - lost_share * down)
        need = demands[i]
        available = start + receipts
        short = max(0.0, need - available)
        units = max(0.0, available - need)
        next_need = demands[i + 1] if i + 1 < len(demands) else need
        cover = round(units / next_need, 1) if next_need else None
        below = cover is not None and cover < target
        out.months.append(
            Month(m, round(start), round(receipts), round(need), round(units), round(short), cover, below)
        )
        if below and out.first_below_target is None:
            out.first_below_target = m
        if short > 0 and out.first_stockout is None:
            out.first_stockout = m
        out.short_units += round(short)
    return out


def months_until_stockout(p: Projection) -> float | None:
    """How long stock lasts in this projection, in months (fractional), or None if it lasts the horizon."""
    for i, m in enumerate(p.months):
        if m.short_units > 0:
            covered = (m.start_units + m.receipts) / m.demand if m.demand else 1.0
            return round(i + min(1.0, covered), 1)
    return None
