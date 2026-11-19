"""Scoring rules. Pure functions: no file access, no UI, no database.

Each function implements rules from docs/SPP_REQUIREMENTS.md; the rule ID is in its docstring.
Inputs are plain Python values and lists of dicts whose keys match the CSV column names
(with types already converted by the loader: numbers as int/float, dates as datetime.date,
Y/N as bool).
"""

from dataclasses import dataclass
from datetime import date

from .levels import Level


@dataclass
class MarketShare:
    eu_share_pct: float  # EU-level share over the window, in %
    max_country: str  # EU country with the highest share
    max_country_share_pct: float


@dataclass
class StructuralFlags:
    c1: bool  # SC-C1 too few sites for any API or the finished product
    c2: bool  # SC-C2 all sites of an API or of the finished product in one country
    c3: bool  # SC-C3 a site with >= high_share_pct of a step's volume
    c4: bool  # SC-C4 an open vulnerability without mitigation
    limited: bool  # mitigated vulnerabilities only (Medium alternative b); False if structural

    @property
    def structural(self) -> bool:
        return self.c1 or self.c2 or self.c3 or self.c4


def classify_therapeutic(
    atc: str, routes: list[str], union_list: dict[str, list[str]], national_lists: list[dict]
) -> Level:
    """R-PI-1. HIGH if the ATC code is on the Union list AND one of the product's routes is listed
    for it; MEDIUM if on a national critical list (match on ATC); otherwise LOW."""
    raise NotImplementedError("PLAN.md step 2")


def compute_market_share(rows: list[dict], as_of: date, cfg: dict) -> MarketShare:
    """R-PI-2 inputs. rows: market_volumes records for ONE product group, keys
    country, month ('YYYY-MM'), own_units, total_market_units, restricted_supply (bool).
    Window = the cfg window_months calendar months before as_of's month. Only cfg eu_countries.
    Restricted months excluded when cfg says so. Countries with own_units 0 still count in the total."""
    raise NotImplementedError("PLAN.md step 2")


def classify_market_share(eu_share_pct: float, max_country_share_pct: float, cfg: dict) -> Level:
    """R-PI-2. HIGH if EU > 50; MEDIUM if 25 <= EU <= 50 or any single country > 50; else LOW."""
    raise NotImplementedError("PLAN.md step 2")


def structural_flags(
    links: list[dict], site_country: dict[str, str], vulnerabilities: list[dict], cfg: dict
) -> StructuralFlags:
    """R-SC-1. links: supply_links records for ONE group (keys step_code, material, site_id,
    volume_share_pct, approval_status, active). vulnerabilities: records for that group
    (keys status 'open'|'mitigated', mitigation text). SC-C1 and SC-C2 apply per API material
    (step 'ActSub') and to the finished product (step 'FinProdMan'), counting only
    cfg counted_approval_statuses. SC-C3 applies to every step."""
    raise NotImplementedError("PLAN.md step 2")


def count_notifications(events: list[dict], notifications: list[dict], as_of: date, cfg: dict) -> int:
    """R-SC-2. events: shortage_events for ONE group (keys event_id, start_date, end_date (date or
    None), status). notifications: shortage_notifications rows (keys event_id, country; country 'EU'
    means EMA). Count one per authority notified, for events lasting more than min_duration_days
    that started within lookback_months before as_of, notified to cfg counted_authorities.
    Events with no end date are not counted."""
    raise NotImplementedError("PLAN.md step 2")


def classify_supply_chain(flags: StructuralFlags, notification_count: int, cfg: dict) -> tuple[Level, bool]:
    """R-SC-3. Returns (level, needs_review). See the pseudo-code in SPP_REQUIREMENTS.md."""
    raise NotImplementedError("PLAN.md step 2")


def measures_issues(final: Level, measures: list[dict], procedure_ids: set[str]) -> list[str]:
    """R-MM-1. measures: management_measures rows for ONE group (keys measure_code, in_place (bool),
    description, procedure_id). Returns human-readable problems; empty list = complete.
    LOW: each of M-01..M-04 needs in_place answered. MEDIUM/HIGH: also a description, or for
    M-02..M-04 a valid procedure_id. M-01 always needs its own description."""
    raise NotImplementedError("PLAN.md step 2")
