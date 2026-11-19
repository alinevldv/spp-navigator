"""Geo signals: which sites a public alert touches, and what that could mean (PLAN.md step 26).

Application layer, pure functions. Company assumptions (config geo_signals), not EMA rules:
- Natural hazards (GDACS): an alert at or above min_alert_level affects a site within radius_km of
  the event centre (by hazard type), or every site in an affected country for whole-country
  hazards such as droughts. Sites near a hazard are assumed to stop for disruption_months (by alert
  level), and the what-if model (whatif.run_scenario) shows the products, stock cover and
  shortages expected. Country-wide hazards only raise a regional watch: they rarely stop a plant.
- Drug recalls (openFDA): a quality-related recall (configured classes and keywords, recent) in a
  country where we have active-substance sites is a regional quality watch on those sites and the
  products they supply. It does not stop a site, so no what-if is run.
These are signals for a person to judge, not predictions.
"""

import math
from dataclasses import dataclass, field
from datetime import date, timedelta

from .feeds import HAZARD_NAMES, GeoEvent
from .loaders import Dataset
from .reference import UnionList
from .whatif import run_scenario

LEVEL_ORDER = {"Green": 0, "Orange": 1, "Red": 2}


@dataclass
class SiteHit:
    site_id: str
    name: str
    city: str
    country: str
    distance_km: float | None
    reason: str


@dataclass
class GeoSignal:
    event: GeoEvent
    kind: (
        str  # hazard (site stop and what-if), regional watch (country-wide hazard) or quality watch (recall)
    )
    sites: list[SiteHit] = field(default_factory=list)
    months: float = 0.0  # assumed stop (hazards only)
    products: list[dict] = field(
        default_factory=list
    )  # group, inn, final class, lost %, cover, gap, shortage
    shortage_expected: list[str] = field(default_factory=list)


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points (haversine)."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def hazard_hits(event: GeoEvent, sites: list[dict], cfg: dict) -> list[SiteHit]:
    """Sites a natural-hazard alert touches (empty if the alert is below the minimum level)."""
    g = cfg["geo_signals"]
    if LEVEL_ORDER.get(event.level, -1) < LEVEL_ORDER[g["min_alert_level"]]:
        return []
    hits = []
    for s in sites:
        if event.kind in g.get("whole_country", []):
            if s["country"] in event.countries:
                hits.append(
                    _hit(s, None, f"{HAZARD_NAMES.get(event.kind, event.kind)} affects {s['country']}")
                )
            continue
        radius = g["radius_km"].get(event.kind)
        if radius is None or event.latitude is None or s.get("latitude") is None:
            continue
        d = distance_km(event.latitude, event.longitude, s["latitude"], s["longitude"])
        if d <= radius:
            hits.append(
                _hit(
                    s,
                    d,
                    f"{d:.0f} km from the {HAZARD_NAMES.get(event.kind, event.kind)} (limit {radius} km)",
                )
            )
    return hits


def recall_hits(
    event: GeoEvent, sites: list[dict], api_sites: set[str], cfg: dict, as_of: date
) -> list[SiteHit]:
    """Active-substance sites in the country of a recent, quality-related recall."""
    r = cfg["geo_signals"]["recalls"]
    reason = event.detail.lower()
    if event.level not in r["classes"] or not any(k in reason for k in r["keywords"]):
        return []
    if event.start is None or event.start < as_of - timedelta(days=r["window_days"]):
        return []
    return [
        _hit(s, None, f"active-substance site in {s['country']}, where the recalled product was made")
        for s in sites
        if s["site_id"] in api_sites and s["country"] in event.countries
    ]


def geo_signals(
    events: list[GeoEvent],
    ds: Dataset,
    results: dict[str, dict],
    union_list: UnionList,
    cfg: dict,
    as_of: date,
) -> list[GeoSignal]:
    """Every event that touches at least one site, with what it could mean; most serious first."""
    sites = ds.tables.get("sites", [])
    links = ds.tables.get("supply_links", [])
    api_sites = {
        lk["site_id"] for lk in links if lk["step_code"] == "ActSub" and (lk["volume_share_pct"] or 0) > 0
    }
    out = []
    for ev in events:
        if ev.kind == "RECALL":
            hits = recall_hits(ev, sites, api_sites, cfg, as_of)
            if not hits:
                continue
            ids = {h.site_id for h in hits}
            groups = sorted({lk["product_group_id"] for lk in links if lk["site_id"] in ids})
            products = [_product(results, g) for g in groups if results.get(g, {}).get("in_scope")]
            out.append(GeoSignal(ev, "quality watch", hits, 0.0, products, []))
            continue
        hits = hazard_hits(ev, sites, cfg)
        if not hits:
            continue
        if ev.kind in cfg["geo_signals"].get("whole_country", []):
            # Country-wide hazards (droughts) rarely stop a plant: flag sites and products, no site stop.
            ids = {h.site_id for h in hits}
            groups = sorted({lk["product_group_id"] for lk in links if lk["site_id"] in ids})
            products = [_product(results, g) for g in groups if results.get(g, {}).get("in_scope")]
            out.append(GeoSignal(ev, "regional watch", hits, 0.0, products, []))
            continue
        months = float(cfg["geo_signals"]["disruption_months"].get(ev.level, 1))
        w = run_scenario(
            ds, results, union_list, cfg, as_of, [h.site_id for h in hits], months, label=ev.title
        )
        products = [
            {
                **_product(results, a.group_id),
                "lost_share_pct": a.lost_share_pct,
                "cover_months": a.cover_months,
                "gap_months": a.gap_months,
                "shortage_expected": a.shortage_expected,
            }
            for a in w.affected
        ]
        out.append(
            GeoSignal(
                ev, "hazard", hits, months, products, [a.group_id for a in w.affected if a.shortage_expected]
            )
        )
    return sorted(
        out,
        key=lambda s: (
            -len(s.shortage_expected),
            -sum(p.get("final_class") == "HIGH" for p in s.products),
            s.kind != "hazard",
            s.event.event_id,
        ),
    )


def _hit(site: dict, d: float | None, reason: str) -> SiteHit:
    return SiteHit(site["site_id"], site["name"], site["city"], site["country"], d, reason)


def _product(results: dict[str, dict], gid: str) -> dict:
    r = results.get(gid, {})
    final = r.get("final_class")
    return {
        "group_id": gid,
        "inn": r.get("inn", ""),
        "final_class": getattr(final, "value", "") if final else "",
    }
