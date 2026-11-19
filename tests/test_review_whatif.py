"""Review triggers (R-G-7) and the site-stop what-if (PLAN.md step 6)."""

import copy
from datetime import date

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.loaders import load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.review import demo_new_version, review_triggers
from spp_navigator.whatif import site_stops


@pytest.fixture(scope="module")
def union():
    return load_union_list_details(UNION_LIST)


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


@pytest.fixture(scope="module")
def results(ds, union, cfg):
    return assess_dataset(ds, union, cfg, AS_OF)


def _triggers(ds, results, new_ds, union, cfg):
    return review_triggers(ds, results, new_ds, assess_dataset(new_ds, union, cfg, AS_OF), cfg)


def _codes(found, gid):
    return {t.code for t in found.get(gid, [])}


# ---------------------------------------------------------------- R-G-7 review triggers
def test_R_G_7_no_change_no_trigger(ds, results, union, cfg):
    assert _triggers(ds, results, copy.deepcopy(ds), union, cfg) == {}


def test_R_G_7_new_and_removed_site(ds, results, union, cfg):
    new = copy.deepcopy(ds)
    new.supply_links.append(
        dict(
            product_group_id="G01",
            step_code="ActSub",
            material="Amoxicillin trihydrate",
            site_id="S13",
            volume_share_pct=0.0,
            approval_status="submitted",
            active=False,
            activation_time_days=180,
        )
    )
    new.tables["supply_links"] = [
        lk for lk in new.supply_links if not (lk["product_group_id"] == "G13" and lk["site_id"] == "S07")
    ]
    found = _triggers(ds, results, new, union, cfg)
    assert "SITE_ADDED" in _codes(found, "G01") and "SITE_REMOVED" in _codes(found, "G13")


def test_R_G_7_volume_shift_threshold(ds, results, union, cfg):
    new = copy.deepcopy(ds)
    for lk in new.supply_links:
        if (
            lk["product_group_id"] == "G13"
            and lk["step_code"] == "FinProdMan"
            and lk["site_id"] in ("S05", "S06")
        ):
            lk["volume_share_pct"] += 10 if lk["site_id"] == "S05" else -10
        if (
            lk["product_group_id"] == "G02"
            and lk["step_code"] == "FinProdMan"
            and lk["site_id"] in ("S01", "S06")
        ):
            lk["volume_share_pct"] += 9 if lk["site_id"] == "S01" else -9  # below the 10-point threshold
    found = _triggers(ds, results, new, union, cfg)
    assert "VOLUME_SHIFT" in _codes(found, "G13") and "G02" not in found


def test_R_G_7_new_shortage(ds, results, union, cfg):
    new = copy.deepcopy(ds)
    new.shortage_events.append(
        dict(
            event_id="SH99",
            product_group_id="G20",
            start_date=date(2026, 10, 1),
            end_date=None,
            status="Actual",
            root_cause_code="ManufCapacity",
            point_in_supply_chain_code="FinProdMan",
            mitigation_codes="",
            notes="",
        )
    )
    assert _codes(_triggers(ds, results, new, union, cfg), "G20") == {"NEW_SHORTAGE"}


def test_R_G_7_critical_list_change(ds, results, union, cfg):
    new = copy.deepcopy(ds)
    new.national_critical_lists.append(
        dict(
            list_name="Test list",
            country="AT",
            version="2026-11",
            atc="C09AA03",
            substance="LISINOPRIL",
            routes="oral use",
        )
    )
    new.tables["crisis_list_info"] = []
    found = _triggers(ds, results, new, union, cfg)
    assert "CRITICAL_LIST" in _codes(found, "G20")  # added to a national list
    assert "CRITICAL_LIST" in _codes(found, "G15")  # removed from the crisis list


def test_R_G_7_market_share_crossing_25(ds, results, union, cfg):
    new = copy.deepcopy(ds)
    for r in new.market_volumes:
        if r["product_group_id"] == "G09":
            r["own_units"] = int(r["own_units"] * 0.8)  # EU share 27% -> about 21.6%
    found = _triggers(ds, results, new, union, cfg)
    assert any(t.code == "MARKET_SHARE" and "25" in t.message for t in found["G09"])


def test_demo_new_version_fires_every_trigger_type(ds, results, union, cfg):
    found = _triggers(ds, results, demo_new_version(ds), union, cfg)
    codes = {t.code for ts in found.values() for t in ts}
    assert {"SITE_ADDED", "VOLUME_SHIFT", "NEW_SHORTAGE", "CRITICAL_LIST", "MARKET_SHARE"} <= codes


# ---------------------------------------------------------------- what-if
@pytest.fixture(scope="module")
def s05(ds, results, union, cfg):
    return site_stops(ds, results, union, cfg, AS_OF, "S05", 6)


def test_whatif_S05_affects_G04_G12_G13_G15(s05):
    assert [a.group_id for a in s05.affected] == ["G04", "G12", "G13", "G15"]
    assert s05.registered_only == ["G14"]  # inactive backup site at 0% volume: no supply lost


def test_whatif_S05_months_of_cover(s05):
    a = {x.group_id: x for x in s05.affected}
    assert a["G04"].lost_share_pct == 100 and a["G04"].cover_months == pytest.approx(23525 / 9048)
    assert a["G04"].shortage_expected and a["G12"].shortage_expected
    assert not a["G13"].shortage_expected  # 50% lost, 4.4 months of stock -> 8.8 months cover


def test_whatif_S05_recomputes_classes(s05):
    g13 = next(a for a in s05.affected if a.group_id == "G13")
    # S06 would carry 100% of the finished product: SC-C3 now applies.
    assert (g13.supply_before, g13.supply_after) == ("LOW", "MEDIUM")


def test_whatif_tenders_at_risk_only_for_expected_shortages(s05):
    groups = {t["product_group_id"] for t in s05.tenders_at_risk}
    assert groups and groups <= {"G04", "G12"}
    assert all(t["contract_type"] == "tender" for t in s05.tenders_at_risk)
    assert s05.tenders_at_risk[0]["penalty_clause"]  # penalty clauses listed first


def test_whatif_does_not_change_the_original_dataset(ds, s05):
    assert next(lk for lk in ds.supply_links if lk["site_id"] == "S05")["volume_share_pct"] == 100


# ---------------------------------------------------------------- step 16: more scenarios
from spp_navigator.whatif import country_stops, demand_surge, run_scenario  # noqa: E402


def test_whatif_country_stop_CN(ds, results, union, cfg):
    w = country_stops(ds, results, union, cfg, AS_OF, "CN", 3)
    assert [a.group_id for a in w.affected] == ["G01", "G02", "G12", "G13", "G16"]
    by = {a.group_id: a for a in w.affected}
    assert by["G01"].lost_share_pct == 100 and by["G01"].shortage_expected  # its only API source
    assert by["G02"].lost_share_pct == 40  # two CN API sites, but for different substances: not added
    assert not by["G13"].shortage_expected


def test_whatif_shares_of_stopped_sites_at_the_same_step_add_up(ds, results, union, cfg):
    # G02's amoxicillin API: S11 40% + S13 35% stopped together = 75% lost.
    w = run_scenario(ds, results, union, cfg, AS_OF, ["S11", "S13"], 3)
    assert next(a for a in w.affected if a.group_id == "G02").lost_share_pct == 75


def test_whatif_demand_surge_40_percent(ds, results, union, cfg):
    w = demand_surge(ds, results, union, cfg, AS_OF, 40, 3)
    g01 = next(a for a in w.affected if a.group_id == "G01")
    # Shortfall = demand x 40%, so cover = on hand / (0.4 x demand) = 0.6 months / 0.4 = 1.5 months.
    assert g01.cover_months == pytest.approx(17326 / (28877 * 0.4))
    assert g01.class_before == g01.class_after  # a surge does not change classes
    only = demand_surge(ds, results, union, cfg, AS_OF, 40, 3, groups=["G05"])
    assert [a.group_id for a in only.affected] == ["G05"]


def test_whatif_single_site_S05_unchanged_by_the_generalisation(s05):
    by = {a.group_id: a for a in s05.affected}
    assert by["G04"].cover_months == pytest.approx(23525 / 9048) and by["G13"].lost_share_pct == 50
