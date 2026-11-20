"""Supply chain constructor (PLAN.md step 27). Application layer, pure functions.

A "chain" is a draft of one product group's supply chain in plain JSON-ready form:
    {"group_id": "G02",
     "links": [{step_code, material, site_id, volume_share_pct, approval_status, active,
                activation_time_days}],
     "key_inputs": [{material, input_type, supplier_site_id, single_source}],
     "vulnerabilities": [{vulnerability_id, site_id, step_code, type, description, identified_on,
                          mitigation, status}],
     "new_sites": [{site_id, name, city, country, role, relationship, gmp_status}]}
The draft is scored with the same rules as the real data (R-SC-1, R-SC-3, R-FC-1), so what the
constructor shows is exactly what applying it would give. Nothing here writes data: applying a
draft is database.apply_chain.
"""

import copy
from dataclasses import asdict
from datetime import date

from .dependencies import site_dependencies
from .lead_times import chain_timeline
from .levels import Level
from .loaders import Dataset
from .pipeline import assess_dataset, assess_group
from .reference import UnionList
from .views import STEP_NAMES, supply_map
from .whatif import run_scenario

LINK_FIELDS = (
    "step_code",
    "material",
    "site_id",
    "volume_share_pct",
    "approval_status",
    "active",
    "activation_time_days",
)
APPROVAL = ("approved", "submitted")
# Vocabularies the editor offers (SPP_REQUIREMENTS.md section 6 and the key-input definition).
VULNERABILITY_TYPES = (
    "V-SINGLE-SUPPLIER",
    "V-SINGLE-SITE",
    "V-LEAD-TIME-PROD",
    "V-LEAD-TIME-RESTART",
    "V-BOTTLENECK",
    "V-SUPPLIER-DELAY",
    "V-BATCH-REJECT",
    "V-QUALITY-DEFECT",
    "V-RECALL",
    "V-VULN-EVAL",
    "V-OTHER",
)
INPUT_TYPES = ("excipient", "primary packaging", "solvent", "reagent", "other")


# ---- reading and writing a chain ----------------------------------------------------------------


def chain_from_dataset(ds: Dataset, gid: str) -> dict:
    """The current supply chain of one group as a draft."""
    t = ds.tables
    return {
        "group_id": gid,
        "links": [
            {f: lk.get(f) for f in LINK_FIELDS}
            for lk in t.get("supply_links", [])
            if lk["product_group_id"] == gid
        ],
        "key_inputs": [
            {f: k.get(f) for f in ("material", "input_type", "supplier_site_id", "single_source")}
            for k in t.get("key_inputs", [])
            if k["product_group_id"] == gid
        ],
        "vulnerabilities": [
            {
                "vulnerability_id": v["vulnerability_id"],
                "site_id": v.get("site_id") or v.get("site_ref"),
                "step_code": v["step_code"],
                "type": v["type"],
                "description": v.get("description") or "",
                "identified_on": v["identified_on"].isoformat() if v.get("identified_on") else None,
                "mitigation": v.get("mitigation") or "",
                "status": v["status"],
            }
            for v in t.get("vulnerabilities", [])
            if v["product_group_id"] == gid
        ],
        "new_sites": [],
    }


def dataset_with_chain(ds: Dataset, chain: dict) -> Dataset:
    """A copy of the dataset where the group's supply chain is the draft (the original is unchanged)."""
    gid = chain["group_id"]
    out = copy.deepcopy(ds)
    t = out.tables
    t["supply_links"] = [lk for lk in t.get("supply_links", []) if lk["product_group_id"] != gid] + [
        {"product_group_id": gid, **_link(lk)} for lk in chain["links"]
    ]
    t["key_inputs"] = [k for k in t.get("key_inputs", []) if k["product_group_id"] != gid] + [
        {"product_group_id": gid, **k, "single_source": bool(k.get("single_source"))}
        for k in chain["key_inputs"]
    ]
    t["vulnerabilities"] = [v for v in t.get("vulnerabilities", []) if v["product_group_id"] != gid] + [
        {
            "product_group_id": gid,
            **v,
            "site_ref": v["site_id"],
            "identified_on": date.fromisoformat(v["identified_on"]) if v.get("identified_on") else None,
            "mitigation": v.get("mitigation") or "",
        }
        for v in chain["vulnerabilities"]
    ]
    known = {s["site_id"] for s in t.get("sites", [])}
    t["sites"] = t.get("sites", []) + [s for s in chain.get("new_sites", []) if s["site_id"] not in known]
    return out


# ---- checking and scoring a draft ---------------------------------------------------------------


def validate_chain(ds: Dataset, chain: dict, cfg: dict) -> tuple[list[str], list[str]]:
    """(errors, warnings). Errors stop Apply; warnings never block saving a draft.

    Errors: no finished-product site, an unknown site, a duplicate site at the same step and
    material, a new site whose ID already exists, a share outside 0-100, an unknown approval status.
    Warnings: a step's shares not adding up to 100% (tolerance in config), volume on a site that is
    inactive or only submitted for approval.
    """
    tolerance = cfg.get("constructor", {}).get("share_tolerance_pct", 0.5)
    existing = {s["site_id"] for s in ds.tables.get("sites", [])}
    new_ids = [s["site_id"] for s in chain.get("new_sites", [])]
    known = existing | set(new_ids)
    errors, warnings = [], []
    for sid in new_ids:
        if sid in existing:
            errors.append(f"New site {sid}: this ID already exists")
        if not sid.strip():
            errors.append("A new site has no ID")
    if not any(lk["step_code"] == "FinProdMan" for lk in chain["links"]):
        errors.append("No finished-product manufacturing site (step FinProdMan)")
    seen = set()
    totals: dict[tuple[str, str], float] = {}
    for lk in chain["links"]:
        where = f"{STEP_NAMES.get(lk['step_code'], lk['step_code'])} / {lk['material']} / {lk['site_id']}"
        key = (lk["step_code"], lk["material"], lk["site_id"])
        if key in seen:
            errors.append(f"{where}: listed twice")
        seen.add(key)
        if lk["site_id"] not in known:
            errors.append(f"{where}: unknown site")
        if lk["approval_status"] not in APPROVAL:
            errors.append(f"{where}: approval status must be approved or submitted")
        share = float(lk.get("volume_share_pct") or 0)
        if not 0 <= share <= 100:
            errors.append(f"{where}: volume share must be between 0 and 100")
        totals[(lk["step_code"], lk["material"])] = totals.get((lk["step_code"], lk["material"]), 0.0) + share
        if share > 0 and not lk.get("active"):
            warnings.append(f"{where}: carries {share:g}% of the volume but is not active")
        if share > 0 and lk["approval_status"] == "submitted":
            warnings.append(f"{where}: carries {share:g}% of the volume but is only submitted for approval")
    for (step, material), total in sorted(totals.items()):
        if abs(total - 100) > tolerance:
            warnings.append(
                f"{STEP_NAMES.get(step, step)} / {material}: shares add up to {total:g}%, not 100%"
            )
    for k in chain["key_inputs"]:
        if k["supplier_site_id"] not in known:
            errors.append(f"Key input {k['material']}: unknown supplier site {k['supplier_site_id']}")
    for v in chain["vulnerabilities"]:
        if v["site_id"] not in known:
            errors.append(f"Vulnerability {v['vulnerability_id']}: unknown site {v['site_id']}")
    return errors, warnings


def evaluate_chain(ds: Dataset, union_list: UnionList, cfg: dict, as_of: date, chain: dict) -> dict:
    """Scores before and after the draft, warnings, single points of failure, the draft's map and changes."""
    gid = chain["group_id"]
    group = next(g for g in ds.tables["product_groups"] if g["product_group_id"] == gid)
    after_ds = dataset_with_chain(ds, chain)
    before = assess_group(group, ds, union_list, cfg, as_of)
    after = assess_group(group, after_ds, union_list, cfg, as_of)
    errors, warnings = validate_chain(ds, chain, cfg)
    after_results = {gid: after}
    singles = [
        {"site_id": s.site_id, "name": s.name, "country": s.country}
        for s in site_dependencies(after_ds, after_results, cfg)
        if gid in s.single_point_groups
    ]
    return {
        "group_id": gid,
        "before": _scores(before),
        "after": _scores(after),
        "errors": errors,
        "warnings": warnings,
        "single_points": singles,
        "map": supply_map(after_ds, gid),
        "changes": diff_chains(chain_from_dataset(ds, gid), chain),
        "step_totals": step_totals(chain),
        # Step 45: when the new, submitted or switched-off sites could actually supply.
        "timeline": [asdict(a) for a in chain_timeline(chain_from_dataset(ds, gid), chain, cfg, as_of)],
    }


def step_totals(chain: dict) -> list[dict]:
    """Volume share per step and material (should be 100%), for the editor's headers."""
    totals: dict[tuple[str, str], float] = {}
    for lk in chain["links"]:
        key = (lk["step_code"], lk["material"])
        totals[key] = totals.get(key, 0.0) + float(lk.get("volume_share_pct") or 0)
    return [{"step_code": s, "material": m, "total_pct": round(t, 1)} for (s, m), t in totals.items()]


def whatif_on_chain(
    ds: Dataset,
    union_list: UnionList,
    cfg: dict,
    as_of: date,
    chain: dict,
    site_ids: list[str],
    months: float,
):
    """The what-if model run on the draft (stopped sites for N months)."""
    after_ds = dataset_with_chain(ds, chain)
    results = assess_dataset(after_ds, union_list, cfg, as_of)
    w = run_scenario(after_ds, results, union_list, cfg, as_of, site_ids, months, label="draft")
    w.affected = [a for a in w.affected if a.group_id == chain["group_id"]]
    return w


# ---- helpers the editor offers ------------------------------------------------------------------


def rebalance(chain: dict, step_code: str, material: str, mode: str = "proportional") -> dict:
    """Share a step's volume among its active, approved sites (others get 0%).

    proportional: keep the ratios between those sites; even: equal shares. Returns a new chain."""
    out = copy.deepcopy(chain)
    rows = [lk for lk in out["links"] if lk["step_code"] == step_code and lk["material"] == material]
    producing = [lk for lk in rows if lk.get("active") and lk["approval_status"] == "approved"]
    for lk in rows:
        if lk not in producing:
            lk["volume_share_pct"] = 0.0
    if not producing:
        return out
    total = sum(float(lk.get("volume_share_pct") or 0) for lk in producing)
    for lk in producing:
        if mode == "even" or total == 0:
            lk["volume_share_pct"] = round(100 / len(producing), 1)
        else:
            lk["volume_share_pct"] = round(100 * float(lk.get("volume_share_pct") or 0) / total, 1)
    return out


def diff_chains(old: dict, new: dict) -> list[str]:
    """Plain-language list of what the draft changes."""

    def links(c: dict) -> dict:
        return {(lk["step_code"], lk["material"], lk["site_id"]): lk for lk in c["links"]}

    out = []
    a, b = links(old), links(new)
    for key in sorted(b.keys() - a.keys()):
        out.append(f"add {key[2]} at {STEP_NAMES.get(key[0], key[0])} ({key[1]})")
    for key in sorted(a.keys() - b.keys()):
        out.append(f"remove {key[2]} from {STEP_NAMES.get(key[0], key[0])} ({key[1]})")
    for key in sorted(a.keys() & b.keys()):
        for f in ("volume_share_pct", "approval_status", "active", "activation_time_days"):
            before, after = _norm(a[key].get(f)), _norm(b[key].get(f))
            if before != after:
                out.append(
                    f"{key[2]} at {STEP_NAMES.get(key[0], key[0])} ({key[1]}): {f} {before} -> {after}"
                )
    ki_a = {(k["material"], k["supplier_site_id"]): k for k in old["key_inputs"]}
    ki_b = {(k["material"], k["supplier_site_id"]): k for k in new["key_inputs"]}
    for key in sorted(ki_b.keys() - ki_a.keys()):
        out.append(f"add key input {key[0]} from {key[1]}")
    for key in sorted(ki_a.keys() - ki_b.keys()):
        out.append(f"remove key input {key[0]} from {key[1]}")
    for key in sorted(ki_a.keys() & ki_b.keys()):
        if bool(ki_a[key].get("single_source")) != bool(ki_b[key].get("single_source")):
            out.append(
                f"key input {key[0]} from {key[1]}: single source -> {bool(ki_b[key].get('single_source'))}"
            )
    va = {v["vulnerability_id"]: v for v in old["vulnerabilities"]}
    vb = {v["vulnerability_id"]: v for v in new["vulnerabilities"]}
    for vid in sorted(vb.keys() - va.keys()):
        out.append(f"add vulnerability {vid} at {vb[vid]['site_id']} ({vb[vid]['type']})")
    for vid in sorted(va.keys() - vb.keys()):
        out.append(f"remove vulnerability {vid}")
    for vid in sorted(va.keys() & vb.keys()):
        for f in ("status", "mitigation", "description", "type", "site_id"):
            if _norm(va[vid].get(f)) != _norm(vb[vid].get(f)):
                out.append(f"vulnerability {vid}: {f} changed")
    for s in new.get("new_sites", []):
        out.append(
            f"new site {s['site_id']} {s.get('name', '')} ({s.get('city', '')}, {s.get('country', '')})"
        )
    return out


def _scores(r: dict) -> dict:
    return {
        "sc_c1": r["sc_c1"],
        "sc_c2": r["sc_c2"],
        "sc_c3": r["sc_c3"],
        "sc_c4": r["sc_c4"],
        "limited": r["limited_vulnerabilities"],
        "structural": r["structural"],
        "notification_count": r["notification_count"],
        "needs_review": r["needs_review"],
        "sc_level": _v(r["sc_level"]),
        "pi3": _v(r["pi3"]),
        "final_class": _v(r["final_class"]),
        "reasons": r["why"]["structural"]["inputs"]["reasons"],
        "sc_reason": r["why"]["sc_level"]["summary"],
    }


def _link(lk: dict) -> dict:
    return {
        "step_code": lk["step_code"],
        "material": lk["material"],
        "site_id": lk["site_id"],
        "volume_share_pct": float(lk.get("volume_share_pct") or 0),
        "approval_status": lk["approval_status"],
        "active": bool(lk.get("active")),
        "activation_time_days": int(lk["activation_time_days"])
        if lk.get("activation_time_days") not in (None, "")
        else None,
    }


def _norm(value: object) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return "" if value is None else str(value)


def _v(level: object) -> str:
    return level.value if isinstance(level, Level) else str(level)
