"""Suppliers' own sources (PLAN.md step 44). Application layer, pure.

Where the external sites get the intermediates and starting materials for what they supply us. EMA's
structural criteria look at our direct sites only, so this is company analysis, not an EMA rule: it
never changes a score. It finds what the direct sites hide:

- a hidden single source: every site of a material depends on the same company for an input,
  so a first tier that looks diversified still has one point of failure;
- a shared source: two or more (but not all) sites of a material depend on the same company;
- sub-suppliers serving many products, HIGH ones first;
- how much of the supply chain is mapped at all (sites that told us their sources).
"""

from dataclasses import dataclass, field

from .loaders import Dataset

HIDDEN, SHARED = "hidden single source", "shared source"
_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


@dataclass
class Finding:
    group_id: str
    final_class: str
    step_code: str
    material: str
    input: str
    source: str  # company name
    country: str
    kind: str  # hidden single source, shared source
    sites_using: list[str]
    sites_total: int


@dataclass
class SubSupplier:
    source: str
    country: str
    inputs: list[str]
    via_sites: list[str]
    groups: list[str]
    high_groups: list[str]


@dataclass
class Coverage:
    group_id: str
    sites_external: int  # external site-and-material pairs supplying its active substances
    sites_mapped: int  # of those, the ones whose sources we know
    unmapped: list[str] = field(default_factory=list)


def _key(name: str, country: str) -> tuple[str, str]:
    """The same company, however the suppliers spell it: case and spacing are ignored."""
    return (" ".join(name.lower().split()), (country or "").upper())


def sub_tier_analysis(ds: Dataset, results: dict[str, dict], cfg: dict) -> dict:
    """{'findings': [Finding], 'sub_suppliers': [SubSupplier], 'coverage': [Coverage]}."""
    counted = set(cfg["supply_chain"]["counted_approval_statuses"])
    external = {
        s["site_id"] for s in ds.tables.get("sites", []) if (s.get("relationship") or "").lower() != "own"
    }
    by_site: dict[str, list[dict]] = {}
    for r in ds.tables.get("sub_tier_sources", []):
        by_site.setdefault(r["site_id"], []).append(r)

    findings: list[Finding] = []
    served: dict[tuple, dict] = {}
    coverage: list[Coverage] = []
    for gid in sorted(results):
        res = results[gid]
        final = getattr(res.get("final_class"), "value", "") if res.get("in_scope") else ""
        links = [lk for lk in ds.rows_for_group("supply_links", gid) if lk["approval_status"] in counted]
        # The sites per step and material, as EMA counts them (approved or submitted).
        chains: dict[tuple[str, str], list[str]] = {}
        for lk in links:
            chains.setdefault((lk["step_code"], lk["material"]), []).append(lk["site_id"])
        # Mapped = the site named its sources for that very material (per site and material).
        api_pairs = sorted(
            {
                (lk["site_id"], lk["material"])
                for lk in links
                if lk["step_code"] == "ActSub" and lk["site_id"] in external
            }
        )
        if api_pairs:
            unmapped = [
                f"{site} ({mat})"
                for site, mat in api_pairs
                if not any(r["material"] == mat for r in by_site.get(site, []))
            ]
            coverage.append(Coverage(gid, len(api_pairs), len(api_pairs) - len(unmapped), unmapped))
        for (step, material), sites in sorted(chains.items()):
            uses: dict[tuple, dict] = {}
            for site in sites:
                for r in by_site.get(site, []):
                    if r["material"] != material:
                        continue
                    k = (r["input"].strip().lower(), *_key(r["source_name"], r["source_country"]))
                    u = uses.setdefault(k, {"row": r, "sites": set()})
                    u["sites"].add(site)
                    s = served.setdefault(
                        _key(r["source_name"], r["source_country"]),
                        {"row": r, "inputs": set(), "sites": set(), "groups": set(), "high": set()},
                    )
                    s["inputs"].add(r["input"])
                    s["sites"].add(site)
                    s["groups"].add(gid)
                    if final == "HIGH":
                        s["high"].add(gid)
            n = len(set(sites))
            for u in uses.values():
                using = sorted(u["sites"])
                if n >= 2 and len(using) == n:
                    kind = HIDDEN
                elif len(using) >= 2:
                    kind = SHARED
                else:
                    continue
                r = u["row"]
                findings.append(
                    Finding(
                        gid,
                        final,
                        step,
                        material,
                        r["input"],
                        r["source_name"],
                        r["source_country"],
                        kind,
                        using,
                        n,
                    )
                )
    subs = [
        SubSupplier(
            v["row"]["source_name"],
            v["row"]["source_country"],
            sorted(v["inputs"]),
            sorted(v["sites"]),
            sorted(v["groups"]),
            sorted(v["high"]),
        )
        for v in served.values()
    ]
    subs.sort(key=lambda s: (-len(s.high_groups), -len(s.groups), s.source))
    findings.sort(key=lambda f: (f.kind != HIDDEN, _ORDER.get(f.final_class, 3), f.group_id, f.material))
    return {"findings": findings, "sub_suppliers": subs, "coverage": coverage}
