"""Stock and tender early warning (PLAN.md step 17; supports measure M-02)."""

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.early_warning import AMBER, OK, RED, seasonal_factors, stock_warnings, tender_contracts
from spp_navigator.loaders import load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


@pytest.fixture(scope="module")
def warnings(ds, cfg):
    results = assess_dataset(ds, load_union_list_details(UNION_LIST), cfg, AS_OF)
    return {w.group_id: w for w in stock_warnings(ds, results, AS_OF, cfg)}


def test_G01_is_red(warnings):
    g01 = warnings["G01"]
    assert g01.level == RED and g01.cover_months == 0.6 and g01.target_months == 2


def test_above_target_is_not_flagged(warnings):
    assert warnings["G08"].level == OK and warnings["G08"].cover_months >= warnings["G08"].target_months


def test_below_target_but_over_one_month_is_amber(warnings):
    assert warnings["G12"].level == AMBER  # 1.1 months against a 3-month target


def test_red_threshold_comes_from_settings(ds, cfg):
    import copy

    strict = copy.deepcopy(cfg)
    strict["early_warning"]["red_below_months"] = 1.2
    results = assess_dataset(ds, load_union_list_details(UNION_LIST), strict, AS_OF)
    assert {w.group_id: w.level for w in stock_warnings(ds, results, AS_OF, strict)}["G12"] == RED


def test_seasonal_outlook_reflects_winter_demand(ds, warnings):
    # The dataset makes winter about 15% busier for antibiotics: December is above average for G01.
    assert seasonal_factors(ds)["G01"][12] > 1.05
    assert warnings["G01"].seasonal_cover_months < warnings["G01"].cover_months
    assert list(warnings["G01"].seasonal_factors)[0] == "2026-12"  # the months after the as-of month


def test_stock_obligation_check_on_G04_tenders(ds):
    g04 = [t for t in tender_contracts(ds, AS_OF) if t.group_id == "G04"]
    assert len(g04) == 7 and all(t.meets_stock_obligation for t in g04)  # 2.6 months covers 1-2 months
    fr = next(t for t in g04 if t.country == "FR")
    assert fr.stock_obligation_months == 2 and fr.penalty_clause


def test_tender_short_of_obligation_listed_first(ds):
    tenders = tender_contracts(ds, AS_OF)
    first = tenders[0]
    assert (first.group_id, first.country, first.meets_stock_obligation) == ("G12", "FR", False)
    assert all(t.renews_within_12_months for t in tenders)  # all end 2027-06-30


def test_restricted_months_left_out_of_the_seasonal_pattern(ds):
    # G09's March and April 2026 were restricted (trap 7): low sales there must not inflate other months.
    factors = seasonal_factors(ds)["G09"]
    assert 3 not in factors or factors[3] != pytest.approx(0, abs=0.5)
    assert max(factors.values()) < 1.25  # winter peak about 15%, not inflated
