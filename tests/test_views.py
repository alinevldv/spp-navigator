"""Display-ready views (PLAN.md step 4). The interface shows these; it calculates nothing itself."""

from datetime import date

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.loaders import load_dataset
from spp_navigator.pipeline import assess_portfolio
from spp_navigator.views import (
    filter_rows,
    history_window_start,
    portfolio_countries,
    portfolio_rows,
    product_details,
    shortage_history,
    signoff_overview,
    signoff_status,
    summary_counts,
    supply_map,
)


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


@pytest.fixture(scope="module")
def results(cfg):
    return assess_portfolio(ALPENROSE, UNION_LIST, cfg, AS_OF)


@pytest.fixture(scope="module")
def rows(results, ds):
    return portfolio_rows(results, ds)


def test_summary_counts_match_dataset_readme(rows):
    # data/alpenrose/README.md: 8 HIGH, 8 MEDIUM, 3 LOW, 2 out of scope.
    c = summary_counts(rows)
    assert (c["HIGH"], c["MEDIUM"], c["LOW"], c["out_of_scope"], c["in_scope"]) == (8, 8, 3, 2, 19)
    assert c["needs_review"] == 1  # G11
    assert c["export_blocked"] == 2  # G04, G15


def test_filter_by_class_and_country(rows):
    high = filter_rows(rows, {"HIGH"})
    assert len(high) == 8
    malta = filter_rows(rows, None, "MT")
    assert "G10" in {r["group"] for r in malta}
    assert all("MT" in r["markets"] for r in malta)
    assert {r["group"] for r in filter_rows(rows, {"OUT OF SCOPE"})} == {"G17", "G18"}
    assert "CH" in portfolio_countries(rows)


def test_product_details_G13_has_two_strengths(ds):
    d = product_details(ds, "G13")
    assert [p["strength"] for p in d["products"]] == ["1 g", "2 g"]
    assert d["products"][0]["pack_sizes"] and d["products"][0]["mah"]["role"] == "EU MAH"


def test_supply_map_G04_marks_alias_site_as_vulnerable(ds):
    steps = {s["step_code"]: s for s in supply_map(ds, "G04")["steps"]}
    fp = {s["site_id"]: s for s in steps["FinProdMan"]["sites"]}
    assert fp["S05"]["vulnerable"]  # V08 refers to "LSB Bergamo", alias of S05


def test_supply_map_steps_in_process_order_with_key_inputs(ds):
    codes = [s["step_code"] for s in supply_map(ds, "G01")["steps"]]
    assert codes == ["ActSub", "SupplyRawExcPack", "FinProdMan", "BatchRelease"]
    raw = supply_map(ds, "G01")["steps"][1]["sites"][0]
    assert raw["site_id"] == "S28" and raw["single_source"] and raw["vulnerable"]


def test_supply_map_G14_inactive_backup_site(ds):
    fp = next(s for s in supply_map(ds, "G14")["steps"] if s["step_code"] == "FinProdMan")["sites"]
    backup = next(s for s in fp if s["site_id"] == "S05")
    assert not backup["active"] and backup["activation_time_days"] == 270


def test_Q3_history_window_is_3_calendar_years(cfg):
    assert history_window_start(AS_OF, cfg) == date(2023, 1, 1)


def test_shortage_history_G01_marks_counted_notifications(ds, cfg):
    history = {e["event_id"]: e for e in shortage_history(ds, "G01", AS_OF, cfg)}
    assert history["SH01"]["counted_notifications"] == 4
    assert history["SH03"]["counted_notifications"] == 0 and not history["SH03"]["in_history_window"]
    # SH04 started in 2022 but lasted until January 2023, so it overlaps the history window;
    # it still does not count for scoring (R-SC-2 looks at the start date).
    assert history["SH04"]["in_history_window"] and history["SH04"]["counted_notifications"] == 0
    sh02 = {n["country"]: n["counted"] for n in history["SH02"]["notifications"]}
    assert sh02 == {"PT": True, "ES": True, "CH": False}  # trap 2: Swissmedic does not count


def test_signoff_status_G01(ds, cfg):
    status = {s["section"]: s for s in signoff_status(ds, cfg, "G01")}
    assert status["Product details"]["signed"] and status["Product details"]["user"] == "M. Keller"
    assert not status["Management measures"]["signed"]


def test_signoff_overview_counts(ds, cfg, results):
    by_group = {r["group"]: r for r in signoff_overview(ds, cfg, results)}
    assert by_group["G01"]["signed"] == "3/4" and by_group["G02"]["signed"] == "0/4"
    assert "G17" not in by_group
