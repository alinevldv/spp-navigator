"""Display-ready views of a dataset and its assessment (application layer).

The interface only shows what these functions return, so no calculation lives in app/ (CLAUDE.md
architecture rule 4). Every function here is pure: data in, plain lists and dicts out.
"""

from datetime import date

from .completeness import completeness_percent, plan_sections
from .decisions import review_open
from .levels import Level
from .loaders import Dataset
from .rules import notification_decisions
from .sensitivity import sensitivity

# ESMP point-in-supply-chain codes in process order (SPP_REQUIREMENTS.md section 6).
STEP_NAMES = {
    "ActSubInt": "Active substance intermediate",
    "ActSub": "Active substance",
    "SupplyRawExcPack": "Raw materials, excipients, packaging",
    "FinProdMan": "Finished product manufacturing",
    "PriPack": "Primary packaging",
    "SecPack": "Secondary packaging",
    "BatchCtrlTest": "Batch control testing",
    "BatchRelease": "Batch release",
    "Importation": "Importation",
    "DistrRelProd": "Distribution of released products",
    "NotSupplyRel": "Not related to supply chain",
    "Other": "Other",
}
CLASS_ORDER = (Level.HIGH, Level.MEDIUM, Level.LOW)


# ---- portfolio --------------------------------------------------------------------------------


def portfolio_rows(results: dict[str, dict], ds: Dataset, cfg: dict | None = None) -> list[dict]:
    """One row per product group for the portfolio table, out-of-scope groups included.

    With cfg, each in-scope row also gets completeness_pct: the share of required plan fields that
    are filled or justified (step 13).
    """
    rows = []
    for gid, r in results.items():
        products = ds.rows_for_group("products", gid)
        markets = sorted(
            {c.strip() for p in products for c in (p.get("markets") or "").split(";") if c.strip()}
        )
        in_scope = r["in_scope"]
        # What would move a score (step 14), in words, for the "near the threshold" flag's hover text.
        near = [_near_text(c) for c in sensitivity(r, cfg) if c.near] if in_scope and cfg is not None else []
        rows.append(
            {
                "group": gid,
                "inn": r["inn"],
                "form": r["pharmaceutical_form"],
                "products": ", ".join(p["trade_name"] for p in products),
                "markets": markets,
                "in_scope": in_scope,
                "patient_impact": r["pi3"].value if in_scope else "",
                "supply_risk": r["sc_level"].value if in_scope else "",
                "final_class": r["final_class"].value if in_scope else "OUT OF SCOPE",
                # Counts as needing review only while no valid reviewer decision exists (Q2, step 12).
                "needs_review": review_open(r) if in_scope else False,
                "review_status": r.get("review_status") if in_scope else None,
                "eu_share_pct": round(r["eu_share_pct"], 1) if in_scope else None,
                # R-PI-2 share per EU country, for the dashboard's country filter (EU-27 only, Q11).
                "share_by_country": {c: round(v, 1) for c, v in r.get("market_share_by_country", {}).items()}
                if in_scope
                else {},
                "notifications": r["notification_count"] if in_scope else None,
                "completeness_issues": len(r.get("completeness_issues", [])),
                "near_threshold": bool(near),
                "near_reasons": near,
                "completeness_pct": (
                    completeness_percent(plan_sections(ds, r, cfg)) if in_scope and cfg is not None else None
                ),
                "data_gaps": len(r.get("data_gaps", [])),
                "scope_reason": r["scope_reason"],
                "crisis": bool(r.get("crisis_actions")),  # in an active crisis action (step 53)
            }
        )
    return rows


_SCORE_NAMES = {"PI-2": "market share level", "SC": "supply risk"}


def _near_text(change) -> str:
    """'one more counted notification (5 -> 6): supply risk MEDIUM → HIGH (final class HIGH)'."""
    score = _SCORE_NAMES.get(change.score, change.score)
    text = f"{change.description}: {score} {change.score_before} → {change.score_after}"
    if change.final_before != change.final_after:
        text += f", final class {change.final_before} → {change.final_after}"
    return text


def summary_counts(rows: list[dict]) -> dict[str, int]:
    """Counts for the summary tiles above the portfolio table."""
    in_scope = [r for r in rows if r["in_scope"]]
    counts = {"groups": len(rows), "in_scope": len(in_scope), "out_of_scope": len(rows) - len(in_scope)}
    for level in CLASS_ORDER:
        counts[level.value] = sum(r["final_class"] == level.value for r in in_scope)
    counts["needs_review"] = sum(r["needs_review"] for r in in_scope)
    counts["export_blocked"] = sum(r["completeness_issues"] > 0 for r in in_scope)
    return counts


def filter_rows(rows: list[dict], classes: set[str] | None = None, country: str | None = None) -> list[dict]:
    """Keep rows whose final class is in classes (None = all) and that are marketed in country."""
    return [
        r
        for r in rows
        if (not classes or r["final_class"] in classes) and (not country or country in r["markets"])
    ]


def portfolio_countries(rows: list[dict]) -> list[str]:
    """Every country any product group is marketed in, for the country filter."""
    return sorted({c for r in rows for c in r["markets"]})


# ---- one product group ------------------------------------------------------------------------


def product_details(ds: Dataset, gid: str) -> dict:
    """Section 1 of the SPP for one group: the group, its products with pack sizes, and the MAH."""
    t = ds.tables
    group = next((g for g in t.get("product_groups", []) if g["product_group_id"] == gid), {})
    entities = {e["entity_id"]: e for e in t.get("legal_entities", [])}
    products = []
    for p in (p for p in t.get("products", []) if p["product_group_id"] == gid):
        packs: dict[str, list[str]] = {}
        for pack in t.get("pack_sizes", []):
            if pack["product_id"] == p["product_id"]:
                packs.setdefault(pack["country"], []).append(f"{pack['pack_size']} {pack['unit']}")
        products.append(
            {**p, "pack_sizes": dict(sorted(packs.items())), "mah": entities.get(p["mah_entity_id"], {})}
        )
    return {"group": group, "products": products}


def supply_map(ds: Dataset, gid: str) -> dict:
    """Supply chain map data (SC-MAP, SC-01..SC-04): steps in process order, each with its sites.

    Each site carries its location, volume share, approval and activity status, and the
    vulnerabilities recorded against it for this group. 'vulnerable' is True when an open,
    unmitigated vulnerability exists (the SC-C4 meaning).
    """
    t = ds.tables
    sites = {s["site_id"]: s for s in t.get("sites", [])}
    vulns = ds.rows_for_group("vulnerabilities", gid)
    links = ds.rows_for_group("supply_links", gid)

    steps: dict[str, list[dict]] = {}
    for lk in links:
        site = sites.get(lk["site_id"], {})
        site_vulns = [
            v for v in vulns if v.get("site_id") == lk["site_id"] and v["step_code"] == lk["step_code"]
        ]
        steps.setdefault(lk["step_code"], []).append(
            {
                "site_id": lk["site_id"],
                "name": site.get("name", "unknown site"),
                "city": site.get("city", ""),
                "country": site.get("country", ""),
                "material": lk["material"],
                "volume_share_pct": lk["volume_share_pct"],
                "approval_status": lk["approval_status"],
                "active": lk["active"],
                "activation_time_days": lk["activation_time_days"],
                "vulnerabilities": site_vulns,
                "vulnerable": any(v["status"] == "open" and not v.get("mitigation") for v in site_vulns),
            }
        )

    # Key inputs sit at the raw-material step; their vulnerabilities are recorded there too.
    for ki in (k for k in t.get("key_inputs", []) if k["product_group_id"] == gid):
        site = sites.get(ki["supplier_site_id"], {})
        site_vulns = [v for v in vulns if v.get("site_id") == ki["supplier_site_id"]]
        steps.setdefault("SupplyRawExcPack", []).append(
            {
                "site_id": ki["supplier_site_id"],
                "name": site.get("name", "unknown site"),
                "city": site.get("city", ""),
                "country": site.get("country", ""),
                "material": f"{ki['material']} ({ki['input_type']})",
                "volume_share_pct": None,
                "approval_status": "",
                "active": True,
                "activation_time_days": None,
                "single_source": ki["single_source"],
                "vulnerabilities": site_vulns,
                "vulnerable": any(v["status"] == "open" and not v.get("mitigation") for v in site_vulns),
            }
        )

    ordered = [code for code in STEP_NAMES if code in steps] + sorted(set(steps) - set(STEP_NAMES))
    return {
        "steps": [{"step_code": c, "step_name": STEP_NAMES.get(c, c), "sites": steps[c]} for c in ordered],
        "unplaced_vulnerabilities": [v for v in vulns if not v.get("site_id")],
    }


def history_window_start(as_of: date, cfg: dict) -> date:
    """Q3: the shortage history list covers the past N calendar years, so it starts on 1 January
    N years before as_of's year (2023-01-01 as of 2026-11-19 with N = 3) and runs to as_of."""
    return date(as_of.year - cfg["notifications"]["history_calendar_years"], 1, 1)


def shortage_history(ds: Dataset, gid: str, as_of: date, cfg: dict) -> list[dict]:
    """Shortage events of one group, newest first, each with its notifications and whether each one
    counted for R-SC-2 (and why). 'in_history_window' marks events that belong in the SPP's
    history list (S1 §2.2.2: shortages over one month, past 3 calendar years)."""
    t = ds.tables
    events = sorted(
        (e for e in t.get("shortage_events", []) if e["product_group_id"] == gid),
        key=lambda e: e["start_date"] or date.min,
        reverse=True,
    )
    decisions = notification_decisions(events, t.get("shortage_notifications", []), as_of, cfg)
    start = history_window_start(as_of, cfg)
    min_days = cfg["notifications"]["min_duration_days"]
    out = []
    for e in events:
        end = e["end_date"]
        duration = (end - e["start_date"]).days if end and e["start_date"] else None
        ev_decisions = [d for d in decisions if d.event_id == e["event_id"]]
        out.append(
            {
                **e,
                "duration_days": duration,
                "notifications": [
                    {"country": d.country, "counted": d.counted, "reason": d.reason} for d in ev_decisions
                ],
                "counted_notifications": sum(d.counted for d in ev_decisions),
                "in_history_window": bool(
                    duration is not None and duration > min_days and end >= start and e["start_date"] <= as_of
                ),
            }
        )
    return out


# ---- data quality -----------------------------------------------------------------------------


def signoff_status(ds: Dataset, cfg: dict, gid: str) -> list[dict]:
    """For each section that needs a sign-off (cfg signoffs), who signed it and when, or None."""
    signed = {
        (s["section"], s["owner_role"]): s
        for s in ds.tables.get("signoffs", [])
        if s["product_group_id"] == gid
    }
    rows = []
    for req in cfg.get("signoffs", []):
        s = signed.get((req["section"], req["owner_role"]))
        rows.append(
            {
                "section": req["section"],
                "owner_role": req["owner_role"],
                "signed": s is not None,
                "user": s["user"] if s else "",
                "signed_at": s["signed_at"] if s else None,
            }
        )
    return rows


def signoff_overview(ds: Dataset, cfg: dict, results: dict[str, dict]) -> list[dict]:
    """Sign-off status for every in-scope group: one row per group, one column per section."""
    rows = []
    for gid, r in results.items():
        if not r["in_scope"]:
            continue
        status = signoff_status(ds, cfg, gid)
        row = {"group": gid, "inn": r["inn"]}
        for s in status:
            row[f"{s['section']} ({s['owner_role']})"] = (
                f"{s['user']}, {s['signed_at']}" if s["signed"] else ""
            )
        row["signed"] = f"{sum(s['signed'] for s in status)}/{len(status)}"
        rows.append(row)
    return rows
