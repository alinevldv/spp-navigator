"""Scoring rules. Pure functions: no file access, no UI, no database.

Each function implements rules from docs/SPP_REQUIREMENTS.md; the rule ID is in its docstring.
Inputs are plain Python values and lists of dicts whose keys match the CSV column names
(with types already converted by the loader: numbers as int/float, dates as datetime.date,
Y/N as bool).

Where a classification needs explaining, a companion function returns the details behind it
(for example notification_decisions next to count_notifications), so the interface can show
the rule, its inputs and its result side by side (SPP_REQUIREMENTS.md section 10).
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from .levels import Level

MEASURE_CODES = ("M-01", "M-02", "M-03", "M-04")  # R-MM-1
API_STEP = "ActSub"  # ESMP point-in-supply-chain code for the active substance
FP_STEP = "FinProdMan"  # ... and for finished product manufacturing


# ============================================================ R-PI-1 therapeutic indication


@dataclass
class CriticalListMatch:
    """What R-PI-1 found: the Union list routes that matched, and any national list entries."""

    union_routes: list[str]  # product routes that appear on the Union list entry; empty = no match
    national_lists: list[dict]  # national critical list rows with the same ATC code

    @property
    def on_union_list(self) -> bool:
        return bool(self.union_routes)


def critical_list_match(
    atc: str, routes: list[str], union_list: dict[str, list[str]], national_lists: list[dict]
) -> CriticalListMatch:
    """R-PI-1 / R-REF-1 inputs. Union list: the ATC code must match AND at least one route must be
    listed for it (TC-07, TC-08). National lists: match on the ATC code (Q10: never on the name)."""
    listed = {r.strip().lower() for r in union_list.get(atc, [])}
    matched = [r for r in routes if r.strip().lower() in listed]
    national = [entry for entry in national_lists if entry.get("atc") == atc]
    return CriticalListMatch(union_routes=matched, national_lists=national)


def classify_therapeutic(
    atc: str, routes: list[str], union_list: dict[str, list[str]], national_lists: list[dict]
) -> Level:
    """R-PI-1. HIGH if the ATC code is on the Union list AND one of the product's routes is listed
    for it; MEDIUM if on a national critical list (match on ATC); otherwise LOW."""
    match = critical_list_match(atc, routes, union_list, national_lists)
    if match.on_union_list:
        return Level.HIGH
    # The Union "long list" is not adopted yet (Q6), so only national lists can give MEDIUM.
    if match.national_lists:
        return Level.MEDIUM
    return Level.LOW


# ============================================================ R-PI-2 market share


@dataclass
class MarketShare:
    eu_share_pct: float  # EU-level share over the window, in %
    max_country: str  # EU country with the highest share
    max_country_share_pct: float
    by_country: dict[str, float] = field(default_factory=dict)  # EU country -> share in %
    window: tuple[str, str] = ("", "")  # first and last month counted, 'YYYY-MM'
    excluded_restricted: list[tuple[str, str]] = field(default_factory=list)  # (country, month) left out


def market_window(as_of: date, window_months: int) -> list[str]:
    """R-PI-2. The calendar months before as_of's month, oldest first, as 'YYYY-MM'.

    As of 19 Nov 2026 with 12 months: 2025-11 ... 2026-10. The as-of month itself is not complete,
    so it is not included.
    """
    months = []
    for back in range(window_months, 0, -1):
        year, month = _shift_month(as_of.year, as_of.month, -back)
        months.append(f"{year:04d}-{month:02d}")
    return months


def compute_market_share(rows: list[dict], as_of: date, cfg: dict) -> MarketShare:
    """R-PI-2 inputs. rows: market_volumes records for ONE product group, keys
    country, month ('YYYY-MM'), own_units, total_market_units, restricted_supply (bool).
    Window = the cfg window_months calendar months before as_of's month. Only cfg eu_countries.
    Restricted months excluded when cfg says so. Countries with own_units 0 still count in the total."""
    settings = cfg["market_share"]
    window = market_window(as_of, settings["window_months"])
    in_window = set(window)
    eu = set(settings["eu_countries"])  # Q11: EU-27 only; EEA countries are not counted
    exclude_restricted = settings["exclude_restricted_months"]  # S1 footnote 6

    own_by_country: dict[str, int] = defaultdict(int)
    total_by_country: dict[str, int] = defaultdict(int)
    excluded = []
    for r in rows:
        if r["month"] not in in_window or r["country"] not in eu:
            continue
        if exclude_restricted and r["restricted_supply"]:
            excluded.append((r["country"], r["month"]))
            continue
        # A country where the company sells nothing still adds its market to the denominator.
        own_by_country[r["country"]] += r["own_units"] or 0
        total_by_country[r["country"]] += r["total_market_units"] or 0

    by_country = {
        c: 100 * own_by_country[c] / total for c, total in sorted(total_by_country.items()) if total > 0
    }
    eu_total = sum(total_by_country.values())
    eu_share = 100 * sum(own_by_country.values()) / eu_total if eu_total else 0.0
    max_country = max(by_country, key=by_country.get, default="")
    return MarketShare(
        eu_share_pct=eu_share,
        max_country=max_country,
        max_country_share_pct=by_country.get(max_country, 0.0),
        by_country=by_country,
        window=(window[0], window[-1]) if window else ("", ""),
        excluded_restricted=sorted(excluded),
    )


def classify_market_share(eu_share_pct: float, max_country_share_pct: float, cfg: dict) -> Level:
    """R-PI-2. HIGH if EU > 50; MEDIUM if 25 <= EU <= 50 or any single country > 50; else LOW."""
    s = cfg["market_share"]
    if eu_share_pct > s["high_above_pct"]:
        return Level.HIGH
    if eu_share_pct >= s["medium_from_pct"]:
        return Level.MEDIUM
    if max_country_share_pct > s["single_country_above_pct"]:
        return Level.MEDIUM
    return Level.LOW


# ============================================================ R-SC-1 structural criteria


@dataclass
class StructuralFlags:
    c1: bool  # SC-C1 too few sites for any API or the finished product
    c2: bool  # SC-C2 all sites of an API or of the finished product in one country
    c3: bool  # SC-C3 a site with >= high_share_pct of a step's volume
    c4: bool  # SC-C4 an open vulnerability without mitigation
    limited: bool  # mitigated vulnerabilities only (Medium alternative b); False if structural
    reasons: list[str] = field(default_factory=list)  # one plain-language line per criterion that fired

    @property
    def structural(self) -> bool:
        return self.c1 or self.c2 or self.c3 or self.c4


def structural_flags(
    links: list[dict], site_country: dict[str, str], vulnerabilities: list[dict], cfg: dict
) -> StructuralFlags:
    """R-SC-1. links: supply_links records for ONE group (keys step_code, material, site_id,
    volume_share_pct, approval_status, active). vulnerabilities: records for that group
    (keys status 'open'|'mitigated', mitigation text). SC-C1 and SC-C2 apply per API material
    (step 'ActSub') and to the finished product (step 'FinProdMan'), counting only
    cfg counted_approval_statuses. SC-C3 applies to every step."""
    s = cfg["supply_chain"]
    counted = [lk for lk in links if lk["approval_status"] in s["counted_approval_statuses"]]
    reasons: list[str] = []

    # SC-C1 and SC-C2 look at each API separately (combination products, trap 10) and at the FP.
    # Inactive sites still count: S1 counts sites "approved or submitted", not sites in use.
    c1 = c2 = False
    for label, sites in _sites_per_api_and_fp(counted).items():
        if len(sites) < s["min_sites"]:
            c1 = True
            reasons.append(
                f"Few sites: {label} has {len(sites)} approved or submitted site(s) "
                f"({', '.join(sites)}); fewer than {s['min_sites']}"
            )
        countries = {site_country.get(site) for site in sites} - {None}
        if len(countries) == 1:  # s["concentration_level"] == "country" is the only level defined
            c2 = True
            reasons.append(f"All sites in one country: all {label} sites are in {countries.pop()}")

    # SC-C3: volume_share_pct is already "share of this step's volume" for the site.
    c3 = False
    for lk in links:
        if (lk["volume_share_pct"] or 0) >= s["high_share_pct"]:
            c3 = True
            reasons.append(
                f"High volume at one site: {lk['site_id']} has {lk['volume_share_pct']:g}% "
                f"of {lk['step_code']} ({lk['material']}); threshold {s['high_share_pct']}%"
            )

    # SC-C4 counts only open vulnerabilities with no mitigation recorded (S1 footnote 8, Q9).
    unmitigated = [v for v in vulnerabilities if v["status"] == "open" and not v.get("mitigation")]
    c4 = bool(unmitigated)
    for v in unmitigated:
        label = " ".join(x for x in (v.get("vulnerability_id"), v.get("type")) if x)
        detail = f": {v['description']}" if v.get("description") else ""
        reasons.append(f"Open vulnerability: no mitigation recorded ({label}){detail}")

    structural = c1 or c2 or c3 or c4
    # Q9: a vulnerability WITH a mitigation is a "limited identified vulnerability" (Medium
    # alternative b), but only when nothing structural applies.
    mitigated = [v for v in vulnerabilities if v.get("mitigation") or v["status"] == "mitigated"]
    limited = bool(mitigated) and not structural
    return StructuralFlags(c1=c1, c2=c2, c3=c3, c4=c4, limited=limited, reasons=reasons)


def _sites_per_api_and_fp(links: list[dict]) -> dict[str, list[str]]:
    """{'API <material>': [site ids], 'finished product': [site ids]} from the counted links."""
    groups: dict[str, list[str]] = {}
    for lk in links:
        if lk["step_code"] == API_STEP:
            label = f"API {lk['material']}"
        elif lk["step_code"] == FP_STEP:
            label = "finished product"
        else:
            continue
        sites = groups.setdefault(label, [])
        if lk["site_id"] not in sites:
            sites.append(lk["site_id"])
    # The finished product step must always be checked, even if no site is recorded at all.
    groups.setdefault("finished product", [])
    return groups


# ============================================================ R-SC-2 counting notifications


@dataclass
class NotificationDecision:
    """Whether one notification counts for R-SC-2, and why."""

    notification_id: str
    event_id: str
    country: str  # 'EU' = EMA
    counted: bool
    reason: str


def lookback_start(as_of: date, months: int) -> date:
    """The first day of the R-SC-2 window: as_of minus the given number of months (Q3)."""
    year, month = _shift_month(as_of.year, as_of.month, -months)
    return date(year, month, min(as_of.day, _days_in_month(year, month)))


def notification_decisions(
    events: list[dict], notifications: list[dict], as_of: date, cfg: dict
) -> list[NotificationDecision]:
    """R-SC-2 details: one decision per notification of these events, counted or not, with the reason."""
    s = cfg["notifications"]
    start_of_window = lookback_start(as_of, s["lookback_months"])
    authorities = set(s["counted_authorities"])  # EU/EEA NCAs plus 'EU' = EMA (Q12)
    by_id = {e["event_id"]: e for e in events}

    decisions = []
    for n in notifications:
        event = by_id.get(n["event_id"])
        if event is None:
            continue  # a notification of another product group's event
        reason = _not_counted_reason(
            event, n["country"], start_of_window, authorities, s["min_duration_days"]
        )
        decisions.append(
            NotificationDecision(
                notification_id=n.get("notification_id", ""),
                event_id=n["event_id"],
                country=n["country"],
                counted=reason is None,
                reason=reason or "counted",
            )
        )
    return decisions


def count_notifications(events: list[dict], notifications: list[dict], as_of: date, cfg: dict) -> int:
    """R-SC-2. events: shortage_events for ONE group (keys event_id, start_date, end_date (date or
    None), status). notifications: shortage_notifications rows (keys event_id, country; country 'EU'
    means EMA). Count one per authority notified, for events lasting more than min_duration_days
    that started within lookback_months before as_of, notified to cfg counted_authorities.
    Events with no end date are not counted."""
    return sum(d.counted for d in notification_decisions(events, notifications, as_of, cfg))


def _not_counted_reason(
    event: dict, country: str, start_of_window: date, authorities: set[str], min_days: int
) -> str | None:
    """Why a notification does not count under R-SC-2, or None if it counts."""
    start, end = event["start_date"], event["end_date"]
    if end is None:
        # A shortage that has not ended (or a potential one, trap 4) has no known duration yet.
        return "no end date: duration unknown"
    duration = (end - start).days
    if duration <= min_days:
        return f"lasted {duration} days; must be more than {min_days}"
    if start < start_of_window:
        return f"started {start.isoformat()}, before the window start {start_of_window.isoformat()}"
    if country not in authorities:
        return f"notified to a non-EU/EEA authority ({country})"
    return None


# ============================================================ R-SC-3 supply chain level


def classify_supply_chain(flags: StructuralFlags, notification_count: int, cfg: dict) -> tuple[Level, bool]:
    """R-SC-3. Returns (level, needs_review). See the pseudo-code in SPP_REQUIREMENTS.md."""
    level, needs_review, _ = supply_chain_decision(flags, notification_count, cfg)
    return level, needs_review


def supply_chain_decision(
    flags: StructuralFlags, notification_count: int, cfg: dict
) -> tuple[Level, bool, str]:
    """R-SC-3 with the reason: (level, needs_review, which branch of S1's definition applied)."""
    n = notification_count
    many = cfg["notifications"]["high_above"]  # S1: High needs MORE than 5; alternative (a) FEWER than 5
    if flags.structural and n > many:
        return Level.HIGH, False, f"structural criteria met and {n} notifications (more than {many})"
    if flags.structural:
        return (
            Level.MEDIUM,
            False,
            f"alternative (c): structural criteria met with {n} notifications (0-{many})",
        )
    if n == 0 and not flags.limited:
        return Level.LOW, False, "no supply chain risk identified and no counted notifications"
    if flags.limited:
        return Level.MEDIUM, False, "alternative (b): limited identified vulnerabilities, all mitigated"
    if n < many:
        return (
            Level.MEDIUM,
            False,
            f"alternative (a): diversified chain with {n} notifications (fewer than {many})",
        )
    # Q2: diversified, no open vulnerabilities, 5 or more notifications. S1 does not define this.
    undefined = cfg["undefined_supply_case"]
    return (
        Level(undefined["level"]),
        bool(undefined["needs_review"]),
        f"diversified chain with {n} notifications fits none of EMA's classes; default applied, needs review",
    )


# ============================================================ R-MM-1 management measures


def measures_issues(final: Level, measures: list[dict], procedure_ids: set[str]) -> list[str]:
    """R-MM-1. measures: management_measures rows for ONE group (keys measure_code, in_place (bool),
    description, procedure_id). Returns human-readable problems; empty list = complete.
    LOW: each of M-01..M-04 needs in_place answered. MEDIUM/HIGH: also a description, or for
    M-02..M-04 a valid procedure_id. M-01 always needs its own description."""
    by_code = {m["measure_code"]: m for m in measures}
    needs_text = final in (Level.MEDIUM, Level.HIGH)
    issues = []
    for code in MEASURE_CODES:
        m = by_code.get(code)
        if m is None:
            issues.append(f"{code}: no entry")
            continue
        if m["in_place"] is None:
            issues.append(f"{code}: 'in place' (yes/no) not answered")

        procedure = (m.get("procedure_id") or "").strip()
        if procedure and procedure not in procedure_ids:
            issues.append(f"{code}: linked procedure {procedure} does not exist")
            continue
        if not needs_text:
            continue  # LOW: yes/no is enough (TC-20)

        has_text = bool((m.get("description") or "").strip())
        # M-01 is product-specific; M-02..M-04 may point to a company-wide procedure instead.
        if code == "M-01" and not has_text:
            issues.append(f"{code}: no description (product-specific, required for {final.value})")
        elif code != "M-01" and not has_text and not procedure:
            state = {True: "in place", False: "not in place", None: "unanswered"}[m["in_place"]]
            issues.append(f"{code}: {state} but no description and no procedure (required for {final.value})")
    return issues


# ============================================================ R-G-1 scope


def scope_check(rx_status_by_country: dict[str, str], cfg: dict) -> tuple[bool, list[str]]:
    """R-G-1. In scope when prescription-only ('Rx') in at least one cfg scope country (EU/EEA).

    Returns (in_scope, the scope countries where it is prescription-only). A product that is
    prescription-only in DE but OTC in IT is in scope (trap 12).
    """
    countries = set(cfg["scope"]["countries"])
    rx = sorted(c for c, status in rx_status_by_country.items() if c in countries and status.upper() == "RX")
    return bool(rx), rx


# ============================================================ crisis-list block and R-G-8

CRISIS_FIELDS = {  # field ID -> crisis_list_info column (SPP_REQUIREMENTS.md section 3)
    "CL-01": ("production_capacity", "production capacity"),
    "CL-02": ("supply_capacity", "supply capacity"),
    "CL-03": ("alternative_fp_sites", "alternative finished-product sites"),
    "CL-04": ("alternative_api_sites", "alternative active-substance sites"),
    "CL-05": ("minimum_stock_level", "minimum stock level"),
}


def crisis_block_issues(crisis_row: dict | None, justified_fields: set[str]) -> list[str]:
    """Crisis-list block (S1 §2.2.2) with R-G-8. Only for products on a crisis list (crisis_row given).

    Each of CL-01..CL-05 must be filled, or named in a data gap with a justification (R-G-8).
    """
    if crisis_row is None:
        return []  # not on a crisis list: the block stays blank
    return [
        f"Crisis list {field_id}: {label} missing and not justified"
        for field_id, (column, label) in CRISIS_FIELDS.items()
        if not str(crisis_row.get(column) or "").strip() and field_id not in justified_fields
    ]


# ============================================================ helpers


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    """(year, month) moved by delta months; negative goes back."""
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def _days_in_month(year: int, month: int) -> int:
    next_year, next_month = _shift_month(year, month, 1)
    return (date(next_year, next_month, 1) - date(year, month, 1)).days
