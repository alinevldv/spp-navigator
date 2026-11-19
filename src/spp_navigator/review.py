"""Review triggers (R-G-7): compare two dataset versions and flag groups whose SPP needs updating.

S1 §1.2-1.3: update the SPP when relevant changes occur, for example after a critical shortage or
supply chain changes. The triggers below are the ones PLAN.md step 6 lists; the volume-shift size
is company policy (config review_triggers).
"""

from dataclasses import dataclass

from .loaders import Dataset


@dataclass
class Trigger:
    code: str  # SITE_ADDED, SITE_REMOVED, VOLUME_SHIFT, NEW_SHORTAGE, CRITICAL_LIST, MARKET_SHARE, NEW_GROUP,
    # PROCEDURE_CHANGED
    message: str


def review_triggers(
    old_ds: Dataset, old_results: dict[str, dict], new_ds: Dataset, new_results: dict[str, dict], cfg: dict
) -> dict[str, list[Trigger]]:
    """R-G-7. {group id: triggers} for every group whose plan needs updating; groups without
    triggers are left out. A group counts when it is in scope in either version."""
    out: dict[str, list[Trigger]] = {}
    for gid in sorted(set(old_results) | set(new_results)):
        old, new = old_results.get(gid), new_results.get(gid)
        if not ((old and old["in_scope"]) or (new and new["in_scope"])):
            continue
        if old is None:
            found = [Trigger("NEW_GROUP", "new product group: a first SPP is needed")]
        elif new is None:
            found = [Trigger("SITE_REMOVED", "product group removed from the portfolio")]
        else:
            found = (
                _site_triggers(old_ds, new_ds, gid, cfg)
                + _shortage_triggers(old_ds, new_ds, gid)
                + _critical_list_triggers(old, new)
                + _market_share_triggers(old, new, cfg)
                + _procedure_triggers(old_ds, new_ds, gid)
            )
        if found:
            out[gid] = found
    return out


def _links(ds: Dataset, gid: str) -> dict[tuple[str, str, str], float]:
    """{(step, material, site): volume share} for one group."""
    return {
        (lk["step_code"], lk["material"], lk["site_id"]): lk["volume_share_pct"] or 0.0
        for lk in ds.tables.get("supply_links", [])
        if lk["product_group_id"] == gid
    }


def _site_triggers(old_ds: Dataset, new_ds: Dataset, gid: str, cfg: dict) -> list[Trigger]:
    old, new = _links(old_ds, gid), _links(new_ds, gid)
    threshold = cfg["review_triggers"]["volume_shift_pct"]
    found = []
    for step, material, site in sorted(new.keys() - old.keys()):
        found.append(Trigger("SITE_ADDED", f"new site {site} at {step} ({material})"))
    for step, material, site in sorted(old.keys() - new.keys()):
        found.append(Trigger("SITE_REMOVED", f"site {site} removed from {step} ({material})"))
    for key in sorted(old.keys() & new.keys()):
        if abs(new[key] - old[key]) >= threshold:
            step, material, site = key
            found.append(
                Trigger(
                    "VOLUME_SHIFT",
                    f"{site} at {step} ({material}) moved from {old[key]:g}% to {new[key]:g}% "
                    f"(threshold {threshold} points)",
                )
            )
    return found


def _shortage_triggers(old_ds: Dataset, new_ds: Dataset, gid: str) -> list[Trigger]:
    def events(ds: Dataset) -> dict[str, dict]:
        return {
            e["event_id"]: e for e in ds.tables.get("shortage_events", []) if e["product_group_id"] == gid
        }

    old, new = events(old_ds), events(new_ds)
    return [
        Trigger(
            "NEW_SHORTAGE", f"new shortage {eid} starting {new[eid]['start_date']} ({new[eid]['status']})"
        )
        for eid in sorted(new.keys() - old.keys())
    ]


def _critical_list_triggers(old: dict, new: dict) -> list[Trigger]:
    found = []
    if old.get("union_list_match") != new.get("union_list_match"):
        state = "now on" if new.get("union_list_match") else "no longer on"
        found.append(Trigger("CRITICAL_LIST", f"{state} the Union list of critical medicines"))
    old_nat, new_nat = _national(old), _national(new)
    for name in sorted(new_nat - old_nat):
        found.append(Trigger("CRITICAL_LIST", f"added to national list: {name}"))
    for name in sorted(old_nat - new_nat):
        found.append(Trigger("CRITICAL_LIST", f"removed from national list: {name}"))
    if old.get("on_crisis_list") != new.get("on_crisis_list"):
        state = "added to" if new.get("on_crisis_list") else "removed from"
        found.append(
            Trigger("CRITICAL_LIST", f"{state} a crisis (public health emergency / major event) list")
        )
    return found


def _national(result: dict) -> set[str]:
    if not result.get("in_scope"):
        return set()
    return {
        f"{n.get('list_name', '')} ({n.get('country', '')})"
        for n in result["why"]["pi1"]["inputs"]["national_lists"]
    }


def _procedure_triggers(old_ds: Dataset, new_ds: Dataset, gid: str) -> list[Trigger]:
    """A company procedure cited by this group's measures got a new version (step 20)."""

    def refs(ds: Dataset) -> dict[str, str]:
        return {p["procedure_id"]: p["doc_ref"] for p in ds.tables.get("procedures", [])}

    cited = {
        m["procedure_id"]
        for m in new_ds.tables.get("management_measures", [])
        if m["product_group_id"] == gid
    }
    old, new = refs(old_ds), refs(new_ds)
    return [
        Trigger("PROCEDURE_CHANGED", f"{pid} changed from {old[pid]} to {new[pid]}")
        for pid in sorted(cited)
        if pid in old and pid in new and old[pid] != new[pid]
    ]


def _market_share_triggers(old: dict, new: dict, cfg: dict) -> list[Trigger]:
    """A share crossing an R-PI-2 boundary: EU 25% (inclusive) or 50% (exclusive), or any country 50%."""
    if not (old.get("in_scope") and new.get("in_scope")):
        return []
    s = cfg["market_share"]
    checks = (
        ("EU share", "eu_share_pct", s["medium_from_pct"], lambda v, t: v >= t),
        ("EU share", "eu_share_pct", s["high_above_pct"], lambda v, t: v > t),
        ("highest country share", "max_country_share_pct", s["single_country_above_pct"], lambda v, t: v > t),
    )
    found = []
    for label, key, threshold, above in checks:
        before, after = old[key], new[key]
        if above(before, threshold) != above(after, threshold):
            found.append(
                Trigger("MARKET_SHARE", f"{label} crossed {threshold}%: {before:.1f}% -> {after:.1f}%")
            )
    return found


def demo_new_version(ds: Dataset) -> Dataset:
    """A changed copy of a dataset that fires every trigger type, to demonstrate R-G-7 in the interface.

    Fictional changes only: a second API site submitted for G01, a volume shift for G13, a new
    shortage for G05, a national list entry for G10 and a lower market share for G09.
    """
    import copy
    from datetime import date

    new = copy.deepcopy(ds)
    t = new.tables
    t.setdefault("supply_links", []).append(
        {
            "product_group_id": "G01",
            "step_code": "ActSub",
            "material": "Amoxicillin trihydrate",
            "site_id": "S13",
            "volume_share_pct": 0.0,
            "approval_status": "submitted",
            "active": False,
            "activation_time_days": 180,
        }
    )
    for lk in t["supply_links"]:
        if lk["product_group_id"] == "G13" and lk["step_code"] in ("FinProdMan", "BatchRelease"):
            if lk["site_id"] == "S05":
                lk["volume_share_pct"] = 70.0
            elif lk["site_id"] == "S06":
                lk["volume_share_pct"] = 30.0
    t.setdefault("shortage_events", []).append(
        {
            "event_id": "SH90",
            "product_group_id": "G05",
            "start_date": date(2026, 11, 2),
            "end_date": None,
            "status": "Actual",
            "root_cause_code": "ManufCapacity",
            "point_in_supply_chain_code": "FinProdMan",
            "mitigation_codes": "",
            "notes": "Demo change",
        }
    )
    t.setdefault("national_critical_lists", []).append(
        {
            "list_name": "Demo national list (fictional)",
            "country": "MT",
            "version": "2026-11",
            "atc": "H03AA01",
            "substance": "LEVOTHYROXINE SODIUM",
            "routes": "oral use",
        }
    )
    for r in t.get("market_volumes", []):
        if r["product_group_id"] == "G09":
            r["own_units"] = int(r["own_units"] * 0.8)
    return new
