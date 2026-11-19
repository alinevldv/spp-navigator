"""Public alert feeds for the geo signals (PLAN.md step 26). Data layer.

Reads two public, machine-readable sources and turns both into one list of GeoEvent:
- GDACS (UN Global Disaster Alert and Coordination System): earthquakes, cyclones, floods,
  volcanoes, droughts and wildfires, with coordinates, affected countries and an alert level.
- openFDA drug enforcement: drug recalls with the manufacturer's city and country.

Privacy: requests are generic (the same for every user); no company, product or site data is sent.
Matching against sites happens locally (geo_signals.py).
"""

from dataclasses import dataclass, field
from datetime import date, datetime

# Country names used by openFDA -> ISO 2-letter codes (sites use ISO codes).
COUNTRY_CODES = {
    "Austria": "AT",
    "Belgium": "BE",
    "Bulgaria": "BG",
    "Croatia": "HR",
    "Cyprus": "CY",
    "Czech Republic": "CZ",
    "Czechia": "CZ",
    "Denmark": "DK",
    "Estonia": "EE",
    "Finland": "FI",
    "France": "FR",
    "Germany": "DE",
    "Greece": "GR",
    "Hungary": "HU",
    "Ireland": "IE",
    "Italy": "IT",
    "Latvia": "LV",
    "Lithuania": "LT",
    "Luxembourg": "LU",
    "Malta": "MT",
    "Netherlands": "NL",
    "Poland": "PL",
    "Portugal": "PT",
    "Romania": "RO",
    "Slovakia": "SK",
    "Slovenia": "SI",
    "Spain": "ES",
    "Sweden": "SE",
    "Iceland": "IS",
    "Liechtenstein": "LI",
    "Norway": "NO",
    "Switzerland": "CH",
    "United Kingdom": "GB",
    "United States": "US",
    "China": "CN",
    "India": "IN",
    "Japan": "JP",
    "Korea, Republic of": "KR",
    "South Korea": "KR",
    "Canada": "CA",
    "Israel": "IL",
    "Singapore": "SG",
    "Taiwan": "TW",
    "Mexico": "MX",
    "Brazil": "BR",
    "Chile": "CL",
}
HAZARD_NAMES = {
    "EQ": "earthquake",
    "TC": "tropical cyclone",
    "FL": "flood",
    "VO": "volcano",
    "DR": "drought",
    "WF": "wildfire",
}


@dataclass
class GeoEvent:
    source: str  # gdacs or openfda
    event_id: str
    kind: str  # EQ, TC, FL, VO, DR, WF or RECALL
    title: str
    level: str  # GDACS alert level (Green, Orange, Red) or recall class (Class I, II, III)
    latitude: float | None
    longitude: float | None
    countries: list[str] = field(default_factory=list)  # ISO 2-letter codes
    city: str = ""
    start: date | None = None
    end: date | None = None
    detail: str = ""  # severity text or recall reason
    url: str = ""


def parse_gdacs(geojson: dict) -> list[GeoEvent]:
    """GDACS event list (GeoJSON FeatureCollection) -> events."""
    events = []
    for f in geojson.get("features", []):
        p = f.get("properties", {})
        coords = (f.get("geometry") or {}).get("coordinates") or [None, None]
        url = p.get("url") or {}
        events.append(
            GeoEvent(
                source="gdacs",
                event_id=f"{p.get('eventtype')}-{p.get('eventid')}-{p.get('episodeid', '')}",
                kind=p.get("eventtype", ""),
                title=p.get("name", ""),
                level=p.get("alertlevel", ""),
                latitude=_float(coords[1]) if len(coords) > 1 else None,
                longitude=_float(coords[0]),
                countries=sorted(
                    {c.get("iso2", "") for c in p.get("affectedcountries") or [] if c.get("iso2")}
                ),
                start=_date(p.get("fromdate")),
                end=_date(p.get("todate")),
                detail=(p.get("severitydata") or {}).get("severitytext", ""),
                url=url.get("report", "") if isinstance(url, dict) else str(url),
            )
        )
    return events


def parse_openfda(payload: dict) -> list[GeoEvent]:
    """openFDA drug enforcement results -> recall events (no coordinates; city and country)."""
    events = []
    for r in payload.get("results", []):
        country = COUNTRY_CODES.get(r.get("country", ""), "")
        events.append(
            GeoEvent(
                source="openfda",
                event_id=r.get("recall_number", ""),
                kind="RECALL",
                title=f"{r.get('recalling_firm', '')}: {r.get('product_description', '')[:80]}",
                level=r.get("classification", ""),
                latitude=None,
                longitude=None,
                countries=[country] if country else [],
                city=r.get("city", ""),
                start=_date(r.get("recall_initiation_date") or r.get("report_date")),
                detail=r.get("reason_for_recall", ""),
            )
        )
    return events


def fetch_json(url: str, timeout: float = 30) -> dict:
    """GET a public feed. Raises on network or HTTP errors so the caller can report them."""
    import httpx  # only needed when fetching live feeds

    response = httpx.get(url, timeout=timeout, headers={"User-Agent": "spp-navigator (portfolio demo)"})
    response.raise_for_status()
    return response.json()


def _float(value: object) -> float | None:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _date(value: object) -> date | None:
    """'2026-11-17T03:10:00' or '20261105' -> date."""
    if not value:
        return None
    text = str(value)
    try:
        if len(text) == 8 and text.isdigit():
            return date(int(text[:4]), int(text[4:6]), int(text[6:]))
        return datetime.fromisoformat(text[:19]).date()
    except ValueError:
        return None
