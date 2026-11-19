"""What-if scenarios (PLAN.md steps 6 and 16): sites stop, a whole country stops, or demand rises.

Model, kept deliberately simple and stated so a reviewer can challenge it:
- A stopped site stays registered (approved), so SC-C1 still counts it; it supplies nothing while
  stopped. Its volume is spread over the other sites of the same step and material in proportion to
  their current shares, so the class is recomputed with the new shares (SC-C3 may now apply).
- Supply lost for a group: for each step and material, the shares of the stopped sites are added;
  the largest of these is lost, since every step is needed in series. No extra capacity at the
  other sites is assumed (conservative).
- Demand surge (step 16): demand rises by a percentage for the period. It does not change market
  shares or classes; it only uses up stock faster.
- Shortfall per month = normal demand x (lost share + demand increase). Stock lasts
  on_hand / shortfall months. If that is shorter than the period, the group's countries are
  affected and its tender contracts are at risk.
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
    lost_share_pct: float  # share of supply lost while the sites are stopped
    steps: list[str]  # steps where a stopped site has volume
    on_hand_units: int | None
    monthly_demand_units: int | None
    cover_months: float | None  # how long stock lasts at the reduced supply; None = no stock data
    gap_months: float  # months without enough supply (0 = stock bridges the period)
    countries: list[str]  # countries where the group is sold
    class_before: str
    class_after: str
    supply_before: str
    supply_after: str
    demand_increase_pct: float = 0.0

    @property
    def shortage_expected(self) -> bool:
        return self.gap_months > 0


@dataclass
class WhatIfResult:
    site_id: str  # the stopped site(s), comma-separated; '' for a demand-only scenario
    site_name: str  # a short description of the scenario
    months: float
    affected: list[AffectedGroup] = field(default_factory=list)
    registered_only: list[str] = field(default_factory=list)  # stopped site registered here but no volume
    tenders_at_risk: list[dict] = field(default_factory=list)
    countries_at_risk: list[str] = field(default_factory=list)
    stopped_sites: list[str] = field(default_factory=list)
    demand_increase_pct: float = 0.0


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
    return run_scenario(
        ds, results, union_list, cfg, as_of, [site_id], months, label=site.get("name", site_id)
    )


def country_stops(
    ds: Dataset,
    results: dict[str, dict],
    union_list: UnionList,
    cfg: dict,
    as_of: date,
    country: str,
    months: float,
) -> WhatIfResult:
    """Every site in one country stops (for example an export ban or a regional disaster)."""
    sites = sorted(s["site_id"] for s in ds.tables.get("sites", []) if s["country"] == country)
    return run_scenario(ds, results, union_list, cfg, as_of, sites, months, label=f"all sites in {country}")


def demand_surge(
    ds: Dataset,
    results: dict[str, dict],
    union_list: UnionList,
    cfg: dict,
    as_of: date,
    increase_pct: float,
    months: float,
    groups: list[str] | None = None,
) -> WhatIfResult:
    """Demand rises by increase_pct for the period, for the given groups (default: all in scope)."""
    label = f"demand +{increase_pct:g}%" + (f" for {', '.join(groups)}" if groups else " for every product")
    return run_scenario(ds, results, union_list, cfg, as_of, [], months, increase_pct, groups, label=label)


def run_scenario(
    ds: Dataset,
    results: dict[str, dict],
    union_list: UnionList,
    cfg: dict,
    as_of: date,
    stopped_sites: list[str],
    months: float,
    demand_increase_pct: float = 0.0,
    demand_groups: list[str] | None = None,
    label: str = "",
) -> WhatIfResult:
    """The general scenario: some sites stop and/or demand rises, for a number of months."""
    stopped = set(stopped_sites)
    after = assess_dataset(_without_sites(ds, stopped), union_list, cfg, as_of) if stopped else results
    stock = {s["product_group_id"]: s for s in ds.tables.get("stock_positions", [])}
    channels = ds.tables.get("sales_channels", [])
    links = [lk for lk in ds.tables.get("supply_links", []) if lk["site_id"] in stopped]
    surge_groups = (
        {g for g, r in results.items() if r.get("in_scope") and (demand_groups is None or g in demand_groups)}
        if demand_increase_pct
        else set()
    )

    out = WhatIfResult(
        site_id=", ".join(sorted(stopped)),
        site_name=label,
        months=months,
        stopped_sites=sorted(stopped),
        demand_increase_pct=demand_increase_pct,
    )
    for gid in sorted({lk["product_group_id"] for lk in links} | surge_groups):
        mine = [lk for lk in links if lk["product_group_id"] == gid]
        lost = _lost_share(mine)
        surge = demand_increase_pct if gid in surge_groups else 0.0
        if lost <= 0 and surge <= 0:
            out.registered_only.append(gid)  # stopped sites are registered here but supply nothing
            continue
        st = stock.get(gid, {})
        on_hand, demand = st.get("on_hand_units"), st.get("avg_monthly_demand_units")
        shortfall = demand * (lost + surge) / 100 if demand else None
        cover = on_hand / shortfall if on_hand is not None and shortfall else None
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
                demand_increase_pct=surge,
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


def _lost_share(links: list[dict]) -> float:
    """Largest share lost at any step: shares of stopped sites at the same step and material add up."""
    per_step: dict[tuple[str, str], float] = {}
    for lk in links:
        key = (lk["step_code"], lk["material"])
        per_step[key] = per_step.get(key, 0.0) + (lk["volume_share_pct"] or 0)
    return min(100.0, max(per_step.values(), default=0.0))


def _without_sites(ds: Dataset, site_ids: set[str]) -> Dataset:
    """A copy of the dataset where the sites are stopped: share 0, not active, others scaled up."""
    scenario = copy.deepcopy(ds)
    links = scenario.tables.get("supply_links", [])
    affected = {
        (lk["product_group_id"], lk["step_code"], lk["material"]) for lk in links if lk["site_id"] in site_ids
    }
    for key in affected:
        same_step = [lk for lk in links if (lk["product_group_id"], lk["step_code"], lk["material"]) == key]
        others = [lk for lk in same_step if lk["site_id"] not in site_ids]
        total_others = sum(lk["volume_share_pct"] or 0 for lk in others)
        total = sum(lk["volume_share_pct"] or 0 for lk in same_step)
        for lk in same_step:
            if lk["site_id"] in site_ids:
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
