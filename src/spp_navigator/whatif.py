"""What-if: "site X stops for N months" (PLAN.md step 6).

Model, kept deliberately simple and stated so a reviewer can challenge it:
- The site stays registered (approved), so SC-C1 still counts it; it supplies nothing while stopped.
- Its volume is spread over the other sites of the same step and material in proportion to their
  current shares, so the class is recomputed with the new shares (SC-C3 may now apply).
- Supply lost for a group = the site's largest share at any step: every step is needed in series.
  No extra capacity at the other sites is assumed (conservative).
- Stock lasts on_hand / (lost share x monthly demand) months. If that is shorter than the stop,
  the group's countries are affected and its tender contracts are at risk.
"""

import copy
from dataclasses import dataclass, field
from datetime import date

from .loaders import Dataset
from .pipeline import assess_dataset
from .reference import UnionList


@dataclass
class AffectedGroup:
    group_id: str
    inn: str
    lost_share_pct: float  # share of supply lost while the site is stopped
    steps: list[str]  # steps where the site has volume
    on_hand_units: int | None
    monthly_demand_units: int | None
    cover_months: float | None  # how long stock lasts at the reduced supply; None = no stock data
    gap_months: float  # months without enough supply (0 = stock bridges the stop)
    countries: list[str]  # countries where the group is sold
    class_before: str
    class_after: str
    supply_before: str
    supply_after: str

    @property
    def shortage_expected(self) -> bool:
        return self.gap_months > 0


@dataclass
class WhatIfResult:
    site_id: str
    site_name: str
    months: float
    affected: list[AffectedGroup] = field(default_factory=list)
    registered_only: list[str] = field(default_factory=list)  # site registered here but no volume (backup)
    tenders_at_risk: list[dict] = field(default_factory=list)
    countries_at_risk: list[str] = field(default_factory=list)


def site_stops(
    ds: Dataset,
    results: dict[str, dict],
    union_list: UnionList,
    cfg: dict,
    as_of: date,
    site_id: str,
    months: float,
) -> WhatIfResult:
    """What happens if site_id supplies nothing for the given number of months."""
    site = next((s for s in ds.tables.get("sites", []) if s["site_id"] == site_id), {})
    scenario = _without_site(ds, site_id)
    after = assess_dataset(scenario, union_list, cfg, as_of)
    stock = {s["product_group_id"]: s for s in ds.tables.get("stock_positions", [])}
    channels = ds.tables.get("sales_channels", [])

    out = WhatIfResult(site_id=site_id, site_name=site.get("name", site_id), months=months)
    links = [lk for lk in ds.tables.get("supply_links", []) if lk["site_id"] == site_id]
    for gid in sorted({lk["product_group_id"] for lk in links}):
        mine = [lk for lk in links if lk["product_group_id"] == gid]
        lost = max((lk["volume_share_pct"] or 0) for lk in mine)
        if lost <= 0:
            out.registered_only.append(gid)
            continue
        st = stock.get(gid, {})
        on_hand, demand = st.get("on_hand_units"), st.get("avg_monthly_demand_units")
        cover = on_hand / (demand * lost / 100) if on_hand is not None and demand else None
        gap = max(0.0, months - cover) if cover is not None else float(months)
        before, now = results.get(gid, {}), after.get(gid, {})
        out.affected.append(
            AffectedGroup(
                group_id=gid,
                inn=before.get("inn", ""),
                lost_share_pct=lost,
                steps=sorted({lk["step_code"] for lk in mine if (lk["volume_share_pct"] or 0) > 0}),
                on_hand_units=on_hand,
                monthly_demand_units=demand,
                cover_months=cover,
                gap_months=gap,
                countries=sorted({c["country"] for c in channels if c["product_group_id"] == gid}),
                class_before=_level(before, "final_class"),
                class_after=_level(now, "final_class"),
                supply_before=_level(before, "sc_level"),
                supply_after=_level(now, "sc_level"),
            )
        )

    short = {a.group_id: a for a in out.affected if a.shortage_expected}
    out.countries_at_risk = sorted({c for a in short.values() for c in a.countries})
    out.tenders_at_risk = sorted(
        (
            {**c, "gap_months": short[c["product_group_id"]].gap_months}
            for c in channels
            if c["product_group_id"] in short and c["contract_type"] == "tender"
        ),
        key=lambda c: (not c["penalty_clause"], c["product_group_id"], c["country"]),
    )
    return out


def _without_site(ds: Dataset, site_id: str) -> Dataset:
    """A copy of the dataset where site_id is stopped: share 0, not active, others scaled up to cover."""
    scenario = copy.deepcopy(ds)
    links = scenario.tables.get("supply_links", [])
    stopped = {
        (lk["product_group_id"], lk["step_code"], lk["material"]) for lk in links if lk["site_id"] == site_id
    }
    for key in stopped:
        same_step = [lk for lk in links if (lk["product_group_id"], lk["step_code"], lk["material"]) == key]
        others = [lk for lk in same_step if lk["site_id"] != site_id]
        total_others = sum(lk["volume_share_pct"] or 0 for lk in others)
        total = sum(lk["volume_share_pct"] or 0 for lk in same_step)
        for lk in same_step:
            if lk["site_id"] == site_id:
                lk["volume_share_pct"], lk["active"] = 0.0, False
            elif total_others > 0:
                lk["volume_share_pct"] = (lk["volume_share_pct"] or 0) * total / total_others
    return scenario


def _level(result: dict, key: str) -> str:
    if not result:
        return ""
    if not result.get("in_scope"):
        return "OUT OF SCOPE"
    return getattr(result.get(key), "value", str(result.get(key, "")))
