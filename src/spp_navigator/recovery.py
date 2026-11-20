"""Recovery options per product (PLAN.md step 18). Application layer, pure functions.

The fastest ways back after a disruption, from data the company already holds:
1. Supply links: sites registered but not active, and sites submitted for approval, with the
   activation time recorded for them.
2. Sites the company names as alternatives in its own text: the M-01 risk control strategy,
   vulnerability mitigations and the crisis-list block (site IDs such as "S13" in the text).
3. Past shortages: which ESMP mitigation codes were used and how long those shortages lasted.
Options with a known activation time come first, fastest first.
"""

import re
from dataclasses import dataclass, field

from .lead_times import DAYS_PER_MONTH, new_site_months
from .loaders import Dataset

SITE_ID = re.compile(r"\bS\d{2}\b")


@dataclass
class RecoveryOption:
    kind: str  # inactive registered site, submitted site, named alternative
    site_id: str
    name: str
    country: str
    step_code: str  # '' when the source text does not say
    material: str
    activation_days: int | None
    source: str  # where the option comes from


@dataclass
class PastMitigation:
    code: str  # ESMP mitigation code
    events: list[str]
    average_duration_days: float | None


@dataclass
class Recovery:
    group_id: str
    options: list[RecoveryOption] = field(default_factory=list)
    past_mitigations: list[PastMitigation] = field(default_factory=list)


def recovery_options(ds: Dataset, gid: str, cfg: dict | None = None) -> Recovery:
    """Recovery options for one product group, fastest known first.

    With cfg, each step and material that has no other registered site also gets the company's
    estimate for qualifying a new one (step 45), so the slowest way back is visible too.
    """
    t = ds.tables
    sites = {s["site_id"]: s for s in t.get("sites", [])}
    links = ds.rows_for_group("supply_links", gid)
    in_use = {lk["site_id"] for lk in links if lk["active"] and lk["approval_status"] == "approved"}
    out = Recovery(gid)

    for lk in links:
        if lk["approval_status"] == "submitted":
            kind = "submitted site"
        elif not lk["active"]:
            kind = "inactive registered site"
        else:
            continue
        site = sites.get(lk["site_id"], {})
        out.options.append(
            RecoveryOption(
                kind,
                lk["site_id"],
                site.get("name", ""),
                site.get("country", ""),
                lk["step_code"],
                lk["material"],
                lk["activation_time_days"],
                "supply chain map",
            )
        )

    listed = {o.site_id for o in out.options}
    for text, source in _company_texts(ds, gid):
        for site_id in SITE_ID.findall(text):
            if site_id in listed or site_id in in_use or site_id not in sites:
                continue
            listed.add(site_id)
            site = sites[site_id]
            out.options.append(
                RecoveryOption(
                    "named alternative", site_id, site["name"], site["country"], "", "", None, source
                )
            )

    if cfg is not None:  # step 45: where no other registered site exists, a new one must be qualified
        for (step, material), registered in _registered_sites(links).items():
            if len(registered) == 1:
                days = round(new_site_months(step, cfg) * DAYS_PER_MONTH)
                out.options.append(
                    RecoveryOption(
                        "qualify a new site", "", "", "", step, material, days, "company estimate (settings)"
                    )
                )

    out.options.sort(key=lambda o: (o.activation_days is None, o.activation_days or 0, o.site_id))
    out.past_mitigations = _past_mitigations(ds, gid)
    return out


def _registered_sites(links: list[dict]) -> dict[tuple[str, str], set[str]]:
    """Approved or submitted sites per step and material."""
    out: dict[tuple[str, str], set[str]] = {}
    for lk in links:
        if lk["approval_status"] in ("approved", "submitted"):
            out.setdefault((lk["step_code"], lk["material"]), set()).add(lk["site_id"])
    return out


def _company_texts(ds: Dataset, gid: str) -> list[tuple[str, str]]:
    """Free text where the company names alternative sites, with where it comes from."""
    t = ds.tables
    texts = []
    for m in t.get("management_measures", []):
        if m["product_group_id"] == gid and m["measure_code"] == "M-01" and m.get("description"):
            texts.append((m["description"], "M-01 risk control strategy"))
    for v in t.get("vulnerabilities", []):
        if v["product_group_id"] == gid and v.get("mitigation"):
            texts.append((v["mitigation"], f"vulnerability {v['vulnerability_id']} mitigation"))
    for c in t.get("crisis_list_info", []):
        if c["product_group_id"] == gid:
            texts.append(
                (c.get("alternative_fp_sites") or "", "crisis list: alternative finished-product sites")
            )
            texts.append(
                (c.get("alternative_api_sites") or "", "crisis list: alternative active-substance sites")
            )
    return texts


def _past_mitigations(ds: Dataset, gid: str) -> list[PastMitigation]:
    """ESMP mitigation codes used in this group's past shortages, most used first."""
    used: dict[str, list[tuple[str, int | None]]] = {}
    for e in ds.tables.get("shortage_events", []):
        if e["product_group_id"] != gid:
            continue
        duration = (e["end_date"] - e["start_date"]).days if e["end_date"] and e["start_date"] else None
        for code in (c.strip() for c in (e.get("mitigation_codes") or "").split(";")):
            if code:
                used.setdefault(code, []).append((e["event_id"], duration))
    out = []
    for code, uses in used.items():
        durations = [d for _, d in uses if d is not None]
        out.append(
            PastMitigation(
                code, [ev for ev, _ in uses], sum(durations) / len(durations) if durations else None
            )
        )
    return sorted(out, key=lambda p: (-len(p.events), p.code))
