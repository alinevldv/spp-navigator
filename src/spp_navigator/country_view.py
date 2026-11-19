"""Everything about one Member State in one place (PLAN.md step 19). Application layer, pure.

Authorities ask per country, so this gathers for one country: the products marketed there with their
classes, the company's local market share (R-PI-2 inputs, EU countries only), the country's national
critical lists, tenders, shortages notified to its authority, and months of stock cover.
"""

from dataclasses import dataclass, field
from datetime import date

from .early_warning import TenderContract, tender_contracts
from .loaders import Dataset


@dataclass
class CountryProduct:
    group_id: str
    inn: str
    form: str
    in_scope: bool
    final_class: str
    legal_status: str  # e.g. Rx, OTC (from products' legal status in this country)
    local_share_pct: float | None  # None outside the EU-27 (R-PI-2 counts EU countries only, Q11)
    local_share_above_threshold: bool  # above the single-country threshold (R-PI-2, 50%)
    national_lists: list[str]
    cover_months: float | None


@dataclass
class CountryShortage:
    event_id: str
    group_id: str
    start_date: date | None
    end_date: date | None
    status: str
    authority: str
    notified_on: date | None
    open: bool  # no end date yet


@dataclass
class CountryView:
    country: str
    in_eu: bool
    in_scope_area: bool  # EU/EEA (R-G-1 scope countries)
    products: list[CountryProduct] = field(default_factory=list)
    national_lists: list[dict] = field(default_factory=list)
    tenders: list[TenderContract] = field(default_factory=list)
    shortages: list[CountryShortage] = field(default_factory=list)


def country_view(ds: Dataset, results: dict[str, dict], country: str, as_of: date, cfg: dict) -> CountryView:
    """The country page for one Member State (or any market in the data)."""
    t = ds.tables
    threshold = cfg["market_share"]["single_country_above_pct"]
    lists = [n for n in t.get("national_critical_lists", []) if n["country"] == country]
    cover = {s["product_group_id"]: s["months_of_cover"] for s in t.get("stock_positions", [])}
    view = CountryView(
        country=country,
        in_eu=country in cfg["market_share"]["eu_countries"],
        in_scope_area=country in cfg["scope"]["countries"],
        national_lists=lists,
        tenders=[c for c in tender_contracts(ds, as_of) if c.country == country],
    )

    for gid, r in sorted(results.items()):
        products = [p for p in t.get("products", []) if p["product_group_id"] == gid]
        status = sorted(
            {
                part.split(":", 1)[1].strip()
                for p in products
                for part in (p.get("legal_status_by_country") or "").split(";")
                if part.strip().startswith(f"{country}:")
            }
        )
        if not status:
            continue  # not marketed in this country
        share = r.get("market_share_by_country", {}).get(country) if r.get("in_scope") else None
        view.products.append(
            CountryProduct(
                group_id=gid,
                inn=r["inn"],
                form=r["pharmaceutical_form"],
                in_scope=r["in_scope"],
                final_class=getattr(r.get("final_class"), "value", "") if r["in_scope"] else "OUT OF SCOPE",
                legal_status=", ".join(status),
                local_share_pct=share,
                local_share_above_threshold=share is not None and share > threshold,
                national_lists=[n["list_name"] for n in lists if n["atc"] == r["atc"]],
                cover_months=cover.get(gid),
            )
        )

    events = {e["event_id"]: e for e in t.get("shortage_events", [])}
    for n in t.get("shortage_notifications", []):
        e = events.get(n["event_id"])
        if n["country"] != country or e is None:
            continue
        view.shortages.append(
            CountryShortage(
                e["event_id"],
                e["product_group_id"],
                e["start_date"],
                e["end_date"],
                e["status"],
                n["authority"],
                n["notified_on"],
                open=e["end_date"] is None,
            )
        )
    view.shortages.sort(key=lambda s: (not s.open, -(s.start_date or date.min).toordinal()))
    return view
