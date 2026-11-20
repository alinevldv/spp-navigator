"""Assess a whole portfolio: load data, apply every rule, return one result per product group."""

import re
from dataclasses import asdict
from datetime import date
from pathlib import Path

from .crisis import crisis_groups
from .levels import Level, combine
from .loaders import Dataset, load_dataset
from .reference import UnionList, load_union_list_details, split_routes
from .rule_names import rule_name
from .rules import (
    MarketShare,
    classify_market_share,
    classify_therapeutic,
    compute_market_share,
    crisis_block_issues,
    critical_list_match,
    measures_issues,
    notification_decisions,
    scope_check,
    structural_flags,
    supply_chain_decision,
)

# Where each rule comes from, shown next to the result (SPP_REQUIREMENTS.md section 0).
SOURCES = {
    "R-G-1": "EMA/160238/2026 §1.2, §1.3",
    "R-PI-1": "EMA/160238/2026 §2.2.1(a)",
    "R-PI-2": "EMA/160238/2026 §2.2.1(b), footnotes 5-6",
    "R-PI-3": "EMA/160238/2026 §2.2.1",
    "R-SC-1": "EMA/160238/2026 §2.2.2",
    "R-SC-2": "EMA/160238/2026 §2.2.2, footnote 10",
    "R-SC-3": "EMA/160238/2026 §2.2.2",
    "R-FC-1": "EMA/160238/2026 §3",
    "R-MM-1": "EMA/160238/2026 §3.1",
    "R-G-8": "EMA/160238/2026 §1.3",
}

FIELD_ID = re.compile(r"\b(?:[A-Z]{1,2}-\d{2}|SC-MAP|SC-CLASS)\b")  # e.g. CL-05, SC-04, P-05


def assess_portfolio(
    data_dir: str | Path, union_list_path: str | Path, cfg: dict, as_of: date
) -> dict[str, dict]:
    """Return {product_group_id: result}. PLAN.md step 3.

    Each result has at least: in_scope (bool), and for in-scope groups pi1, pi2, pi3, sc_level,
    final_class (Level), eu_share_pct (float), sc_c1..sc_c4 (bool), limited_vulnerabilities (bool),
    notification_count (int), needs_review (bool), completeness_issues (list[str]),
    and 'why': the inputs behind each score, for display.
    """
    return assess_dataset(load_dataset(data_dir), load_union_list_details(union_list_path), cfg, as_of)


def assess_dataset(ds: Dataset, union_list: UnionList, cfg: dict, as_of: date) -> dict[str, dict]:
    """Assess every product group of an already loaded dataset. Same result as assess_portfolio.

    Kept separate from file loading so the interface and what-if scenarios can assess a dataset
    held in memory.
    """
    return {
        g["product_group_id"]: assess_group(g, ds, union_list, cfg, as_of)
        for g in sorted(ds.tables.get("product_groups", []), key=lambda g: g["product_group_id"])
    }


def assess_group(group: dict, ds: Dataset, union_list: UnionList, cfg: dict, as_of: date) -> dict:
    """Apply every rule to one product group and keep the inputs behind each result."""
    gid = group["product_group_id"]
    t = ds.tables
    products = ds.rows_for_group("products", gid)
    routes = split_routes(group.get("routes", ""))
    result: dict = {
        "product_group_id": gid,
        "inn": group.get("inn", ""),
        "pharmaceutical_form": group.get("pharmaceutical_form", ""),
        "atc": group.get("atc", ""),
        "routes": routes,
        "product_ids": [p["product_id"] for p in products],
        "why": {},
    }
    why = result["why"]

    # ---- R-G-1 scope
    rx_status = _legal_status(products)
    in_scope, rx_countries = scope_check(rx_status, cfg)
    result["in_scope"] = in_scope
    result["rx_countries"] = rx_countries
    result["scope_reason"] = _scope_reason(in_scope, rx_countries, rx_status, cfg)
    why["scope"] = _why("R-G-1", result["scope_reason"], legal_status=rx_status, rx_countries=rx_countries)
    if not in_scope:
        return result

    # ---- R-PI-1 therapeutic indication
    routes_by_atc = union_list.routes_by_atc()
    national = t.get("national_critical_lists", [])
    match = critical_list_match(result["atc"], routes, routes_by_atc, national)
    pi1 = classify_therapeutic(result["atc"], routes, routes_by_atc, national)
    entry = union_list.entries.get(result["atc"])
    why["pi1"] = _why(
        "R-PI-1",
        _pi1_reason(pi1, match.union_routes, match.national_lists, result["atc"]),
        atc=result["atc"],
        routes=routes,
        union_list={
            "reference": union_list.reference,
            "title": union_list.title,
            "entry_routes": entry.routes if entry else [],
            "matched_routes": match.union_routes,
            "substance": entry.substance if entry else "",
            "included_on": entry.included_on if entry else None,
        },
        national_lists=match.national_lists,
    )

    # ---- R-PI-2 market share
    market = ds.rows_for_group("market_volumes", gid)
    ms = compute_market_share(market, as_of, cfg)
    pi2 = classify_market_share(ms.eu_share_pct, ms.max_country_share_pct, cfg)
    why["pi2"] = _why("R-PI-2", _pi2_reason(pi2, ms, cfg), **asdict(ms), thresholds=cfg["market_share"])

    # ---- R-PI-3 overall patient impact
    pi3 = combine(pi1, pi2)
    why["pi3"] = _why(
        "R-PI-3", f"combination matrix: {pi1.value} (indication) x {pi2.value} (market share) = {pi3.value}"
    )

    # ---- R-SC-1 structural criteria
    links = ds.rows_for_group("supply_links", gid)
    site_country = {s["site_id"]: s["country"] for s in t.get("sites", [])}
    vulns = ds.rows_for_group("vulnerabilities", gid)
    flags = structural_flags(links, site_country, vulns, cfg)
    why["structural"] = _why(
        "R-SC-1",
        _structural_summary(flags.c1, flags.c2, flags.c3, flags.c4, flags.limited),
        c1=flags.c1,
        c2=flags.c2,
        c3=flags.c3,
        c4=flags.c4,
        limited=flags.limited,
        reasons=flags.reasons,
        vulnerabilities=vulns,
        thresholds=cfg["supply_chain"],
    )

    # ---- R-SC-2 notifications
    events = ds.rows_for_group("shortage_events", gid)
    decisions = notification_decisions(events, t.get("shortage_notifications", []), as_of, cfg)
    n = sum(d.counted for d in decisions)
    why["notifications"] = _why(
        "R-SC-2",
        f"{n} of {len(decisions)} notifications counted",
        decisions=[asdict(d) for d in decisions],
        thresholds=cfg["notifications"],
    )

    # ---- R-SC-3 supply chain level
    sc_level, needs_review, sc_reason = supply_chain_decision(flags, n, cfg)
    why["sc_level"] = _why("R-SC-3", sc_reason, structural=flags.structural, limited=flags.limited, n=n)

    # ---- R-FC-1 final class
    final = combine(pi3, sc_level)
    why["final"] = _why(
        "R-FC-1",
        f"combination matrix: {pi3.value} (patient impact) x {sc_level.value} (supply) = {final.value}",
    )

    # ---- R-MM-1 and the crisis-list block (R-G-8): completeness
    gaps = ds.rows_for_group("data_gaps", gid)
    justified = {
        fid for g in gaps if (g.get("justification") or "").strip() for fid in FIELD_ID.findall(g["field_id"])
    }
    measures = ds.rows_for_group("management_measures", gid)
    procedure_ids = {p["procedure_id"] for p in t.get("procedures", [])}
    crisis_row = next((c for c in t.get("crisis_list_info", []) if c["product_group_id"] == gid), None)
    # R-CR-4 (step 53): a product in an active crisis action needs the crisis-list block, even
    # before anyone has entered a row for it (then all of CL-01 to CL-05 are missing).
    in_crisis = crisis_groups(ds, as_of).get(gid, [])
    on_crisis_list = crisis_row is not None  # its crisis-list information is recorded (R-G-7 compares this)
    if crisis_row is None and in_crisis:
        crisis_row = {"product_group_id": gid}
    completeness = measures_issues(final, measures, procedure_ids) + crisis_block_issues(
        crisis_row, justified
    )
    why["completeness"] = _why(
        "R-MM-1",
        "complete" if not completeness else f"{len(completeness)} problem(s)",
        issues=completeness,
        measures=measures,
        crisis_list=crisis_row,
        data_gaps=gaps,
    )

    result.update(
        crisis_actions=in_crisis,
        union_list_match=match.on_union_list,
        pi1=pi1,
        eu_share_pct=ms.eu_share_pct,
        max_country=ms.max_country,
        max_country_share_pct=ms.max_country_share_pct,
        market_share_by_country=ms.by_country,
        pi2=pi2,
        pi3=pi3,
        sc_c1=flags.c1,
        sc_c2=flags.c2,
        sc_c3=flags.c3,
        sc_c4=flags.c4,
        structural=flags.structural,
        limited_vulnerabilities=flags.limited,
        notification_count=n,
        sc_level=sc_level,
        needs_review=needs_review,
        final_class=final,
        on_crisis_list=on_crisis_list,
        completeness_issues=completeness,
        data_gaps=gaps,
    )
    return result


# ---- helpers ---------------------------------------------------------------------------------


def _why(rule: str, summary: str, **inputs: object) -> dict:
    """One 'why' entry: the rule, where it comes from, a one-line result and the inputs used."""
    return {
        "rule": rule,
        "name": rule_name(rule),
        "source": SOURCES.get(rule, ""),
        "summary": summary,
        "inputs": inputs,
    }


def _legal_status(products: list[dict]) -> dict[str, str]:
    """Merge 'DE:Rx; IT:OTC' strings of all products in a group into {country: status}.

    If two products of one group differ in a country, 'Rx' wins: one prescription-only product
    is enough for R-G-1.
    """
    merged: dict[str, str] = {}
    for p in products:
        for part in (p.get("legal_status_by_country") or "").split(";"):
            country, _, status = part.partition(":")
            country, status = country.strip(), status.strip()
            if country and (merged.get(country, "").upper() != "RX"):
                merged[country] = status
    return merged


def _scope_reason(in_scope: bool, rx_countries: list[str], rx_status: dict[str, str], cfg: dict) -> str:
    """Plain-language reason for the R-G-1 result."""
    if in_scope:
        return f"Rx in {', '.join(rx_countries)}"
    if not set(rx_status) & set(cfg["scope"]["countries"]):
        return "no EU/EEA market"
    return "not prescription-only anywhere in EU/EEA"


def _structural_summary(c1: bool, c2: bool, c3: bool, c4: bool, limited: bool) -> str:
    names = (
        ("few sites", c1),
        ("all sites in one country", c2),
        ("high volume at one site", c3),
        ("open vulnerability", c4),
    )
    met = [name for name, flag in names if flag]  # SC-C1 to SC-C4
    if met:
        return f"structural supply chain risk: {', '.join(met)}"
    if limited:
        return "no structural criterion met; mitigated vulnerabilities only (limited)"
    return "no structural criterion met"


def _pi1_reason(pi1: Level, matched_routes: list[str], national: list[dict], atc: str) -> str:
    if pi1 == Level.HIGH:
        return f"{atc} is on the Union list for {', '.join(matched_routes)}"
    if pi1 == Level.MEDIUM:
        names = "; ".join(f"{n.get('list_name', '')} ({n.get('country', '')})" for n in national)
        return f"{atc} is on a national critical list: {names}"
    return f"{atc} is not on the Union list for these routes, nor on a national critical list"


def _pi2_reason(pi2: Level, ms: MarketShare, cfg: dict) -> str:
    s = cfg["market_share"]
    eu = f"EU share {ms.eu_share_pct:.1f}%"
    top = (
        f"highest country {ms.max_country} {ms.max_country_share_pct:.1f}%"
        if ms.max_country
        else "no EU sales"
    )
    if pi2 == Level.HIGH:
        return f"{eu} > {s['high_above_pct']}%"
    if ms.eu_share_pct >= s["medium_from_pct"]:
        return f"{eu} between {s['medium_from_pct']}% and {s['high_above_pct']}%"
    if pi2 == Level.MEDIUM:
        return f"{eu} < {s['medium_from_pct']}%, but {top} > {s['single_country_above_pct']}%"
    return f"{eu} < {s['medium_from_pct']}% and {top}, not above {s['single_country_above_pct']}%"
