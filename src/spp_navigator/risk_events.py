"""Risk-event register (PLAN.md step 48): events the company records or imports itself (no outside
feeds), matched to its sites, with what they would do to supply. Application layer, pure.

An event hits the sites it names; if it names none, the sites in its city; if it gives no city, every
site in its country. For each product supplied by a hit site, the stress test (step 46) gives the
share lost, how long stock lasts (survive) and how long a backup or a new site takes (recover).
Supply is back after the event ends or the backup is ready, whichever comes first; if that is later
than stock lasts, a shortage is expected for the difference. Company analysis, not an EMA rule.
"""

from dataclasses import dataclass, field
from datetime import date

from .early_warning import seasonal_factors
from .lead_times import DAYS_PER_MONTH
from .loaders import Dataset
from .projection import project
from .stress_test import stress_test

OPEN = ("watching", "active")


@dataclass
class EventImpact:
    group_id: str
    final_class: str
    site_id: str
    lost_share_pct: float
    survive_months: float | None
    back_after_months: float
    how_back: str  # "event ends" or the recovery route
    gap_months: float
    short_units: int


@dataclass
class EventView:
    event_id: str
    title: str
    kind: str
    severity: str
    status: str
    starts_on: date | None
    expected_end: date | None
    months: float  # how long it lasts from today (or from its start, if later)
    matched_by: str  # named sites, city, country
    sites: list[str] = field(default_factory=list)
    impacts: list[EventImpact] = field(default_factory=list)

    @property
    def expected_shortage(self) -> bool:
        """Stock runs out before supply is back, or the projection cannot meet demand meanwhile."""
        return any(i.gap_months > 0 or i.short_units > 0 for i in self.impacts)


def affected_sites(event: dict, sites: list[dict]) -> tuple[list[str], str]:
    """The sites an event hits, and how they were matched."""
    named = [s.strip() for s in (event.get("site_ids") or "").split(";") if s.strip()]
    if named:
        return sorted(named), "named sites"
    country = (event.get("country") or "").upper()
    city = (event.get("city") or "").strip().lower()
    if city:
        return sorted(
            s["site_id"]
            for s in sites
            if s["city"].strip().lower() == city and s["country"].upper() == country
        ), "city"
    if country:
        return sorted(s["site_id"] for s in sites if s["country"].upper() == country), "country"
    return [], "nothing to match"


def event_views(ds: Dataset, results: dict[str, dict], as_of: date, cfg: dict) -> list[EventView]:
    """Every event with its sites and, for open ones, its effect on supply. Open events first, worst first."""
    horizon = cfg["projection"]["horizon_months"]
    stress = stress_test(ds, results, as_of, cfg)
    by_site: dict[str, list] = {}
    for e in stress["exposures"]:
        by_site.setdefault(e.site_id, []).append(e)
    shape = seasonal_factors(ds)
    out = []
    for ev in ds.tables.get("risk_events", []):
        sites, how = affected_sites(ev, ds.tables.get("sites", []))
        start = max(ev["starts_on"] or as_of, as_of)
        end = ev["expected_end"]
        months = horizon if end is None else max(0.0, (end - start).days / DAYS_PER_MONTH)
        view = EventView(
            ev["event_id"],
            ev["title"],
            ev["kind"],
            ev["severity"],
            ev["status"],
            ev["starts_on"],
            end,
            round(months, 1),
            how,
            sites,
        )
        if ev["status"] in OPEN and months > 0:
            for sid in sites:
                for x in by_site.get(sid, []):
                    back = min(months, x.recover_months)
                    how_back = "event ends" if months <= x.recover_months else x.recovery_route
                    gap = max(0.0, back - x.survive_months) if x.survive_months is not None else 0.0
                    base = project(ds, x.group_id, as_of, cfg, factors=shape)
                    hit = project(ds, x.group_id, as_of, cfg, x.lost_share_pct / 100, back, shape)
                    view.impacts.append(
                        EventImpact(
                            x.group_id,
                            x.final_class,
                            sid,
                            x.lost_share_pct,
                            x.survive_months,
                            round(back, 1),
                            how_back,
                            round(gap, 1),
                            max(0, hit.short_units - base.short_units),
                        )
                    )
        view.impacts.sort(key=lambda i: (-i.gap_months, i.final_class != "HIGH", i.group_id))
        out.append(view)
    order = {"active": 0, "watching": 1, "closed": 2}
    severity = {"high": 0, "medium": 1, "low": 2}
    out.sort(
        key=lambda v: (
            order.get(v.status, 3),
            not v.expected_shortage,
            severity.get(v.severity, 3),
            v.event_id,
        )
    )
    return out
