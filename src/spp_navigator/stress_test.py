"""Stress test: time to survive against time to recover, for every site (PLAN.md step 46).
Application layer, pure.

For each product and each site that supplies it now: if that site stopped,
- time to survive = months until the product's stock runs out, given the planned receipts cut by
  the site's share of the volume (its largest share at any step, as in the what-if, step 6);
- time to recover = months until the lost volume can come from elsewhere: the fastest registered
  site that is switched off or submitted for approval for the same step and material, else a new
  site (regulatory lead times, step 45). Other active sites are assumed to keep their current volume.
If recovery takes longer than survival, a shortage is expected for the difference; units short is
what the projection (step 46) cannot supply while the site is down. Sites are ranked by the HIGH
products, then all products, they would leave short. Company analysis, not an EMA rule; it uses no
prices, so it reports units, not revenue.
"""

from dataclasses import dataclass, field
from datetime import date

from .early_warning import seasonal_factors
from .lead_times import months_until_supply, new_site_months
from .loaders import Dataset
from .projection import months_until_stockout, project


@dataclass
class Exposure:
    site_id: str
    group_id: str
    final_class: str
    lost_share_pct: float
    survive_months: float | None  # None: stock lasts beyond the horizon
    recover_months: float
    recovery_route: str
    gap_months: float  # recover - survive, 0 when stock lasts long enough
    short_units: int


@dataclass
class SiteStress:
    site_id: str
    name: str
    country: str
    groups: int
    groups_short: list[str] = field(default_factory=list)
    high_short: list[str] = field(default_factory=list)
    worst_gap_months: float = 0.0
    short_units: int = 0


def stress_test(ds: Dataset, results: dict[str, dict], as_of: date, cfg: dict) -> dict:
    """{'sites': [SiteStress] ranked, 'exposures': [Exposure] worst first, 'horizon_months': n}."""
    horizon = cfg["projection"]["horizon_months"]
    shape = seasonal_factors(ds)
    sites = {s["site_id"]: s for s in ds.tables.get("sites", [])}
    exposures: list[Exposure] = []
    for gid, r in sorted(results.items()):
        if not r.get("in_scope"):
            continue
        base = project(ds, gid, as_of, cfg, factors=shape)
        if base is None:
            continue
        links = ds.rows_for_group("supply_links", gid)
        active = [lk for lk in links if lk["active"] and lk["approval_status"] == "approved"]
        for sid in sorted({lk["site_id"] for lk in active}):
            mine = [lk for lk in active if lk["site_id"] == sid]
            lost = max((lk["volume_share_pct"] or 0) for lk in mine) / 100
            if lost <= 0:
                continue
            recover, route = _time_to_recover(sid, mine, links, cfg)
            survive = months_until_stockout(project(ds, gid, as_of, cfg, lost, horizon, shape))
            stopped = project(ds, gid, as_of, cfg, lost, recover, shape)
            gap = max(0.0, recover - survive) if survive is not None else 0.0
            exposures.append(
                Exposure(
                    sid,
                    gid,
                    getattr(r.get("final_class"), "value", ""),
                    round(lost * 100, 1),
                    survive,
                    round(recover, 1),
                    route,
                    round(gap, 1),
                    max(0, stopped.short_units - base.short_units),
                )
            )
    by_site: dict[str, SiteStress] = {}
    for e in exposures:
        s = by_site.setdefault(
            e.site_id,
            SiteStress(
                e.site_id,
                sites.get(e.site_id, {}).get("name", ""),
                sites.get(e.site_id, {}).get("country", ""),
                0,
            ),
        )
        s.groups += 1
        if e.gap_months > 0 or e.short_units > 0:
            s.groups_short.append(e.group_id)
            if e.final_class == "HIGH":
                s.high_short.append(e.group_id)
        s.worst_gap_months = max(s.worst_gap_months, e.gap_months)
        s.short_units += e.short_units
    ranked = sorted(
        by_site.values(), key=lambda s: (-len(s.high_short), -len(s.groups_short), -s.short_units, s.site_id)
    )
    exposures.sort(key=lambda e: (-(e.gap_months > 0), e.final_class != "HIGH", -e.short_units, e.site_id))
    return {"sites": ranked, "exposures": exposures, "horizon_months": horizon}


def _time_to_recover(site_id: str, mine: list[dict], links: list[dict], cfg: dict) -> tuple[float, str]:
    """The slowest step to replace (every step the site does must be back), using the fastest way per step."""
    worst, route = 0.0, ""
    for lk in mine:
        options = []
        for other in links:
            if other["site_id"] == site_id or (other["step_code"], other["material"]) != (
                lk["step_code"],
                lk["material"],
            ):
                continue
            if other["active"] and other["approval_status"] == "approved":
                continue  # already supplying: assumed to keep its current volume
            kind, months, _ = months_until_supply(other, False, cfg)
            options.append((months, f"{other['site_id']} ({kind}) for {lk['step_code']}"))
        if not options:
            options.append(
                (
                    new_site_months(lk["step_code"], cfg),
                    f"a new site for {lk['step_code']} (company estimate)",
                )
            )
        best = min(options)
        if best[0] >= worst:
            worst, route = best
    return worst, route
