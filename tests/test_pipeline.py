"""Portfolio assessment details beyond the answer key (PLAN.md step 3): scope, why, completeness."""

import csv

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.levels import Level
from spp_navigator.pipeline import assess_portfolio
from spp_navigator.rules import crisis_block_issues, scope_check

with open(ALPENROSE / "expected_results.csv", encoding="utf-8") as _f:
    EXPECTED = {r["product_group_id"]: r for r in csv.DictReader(_f)}


@pytest.fixture(scope="module")
def results(cfg):
    return assess_portfolio(ALPENROSE, UNION_LIST, cfg, AS_OF)


def test_config_country_codes_are_text(cfg):
    # YAML reads an unquoted NO (Norway) as False; every code must stay a 2-letter string.
    lists = [
        cfg["scope"]["countries"],
        cfg["market_share"]["eu_countries"],
        cfg["notifications"]["counted_authorities"],
    ]
    for codes in lists:
        assert all(isinstance(c, str) and len(c) == 2 for c in codes), codes
    assert "NO" in cfg["scope"]["countries"] and "NO" in cfg["notifications"]["counted_authorities"]


# ---------------------------------------------------------------- R-G-1
def test_R_G_1_mixed_status_is_in_scope(cfg):
    assert scope_check({"DE": "Rx", "AT": "Rx", "IT": "OTC", "ES": "OTC"}, cfg) == (True, ["AT", "DE"])


def test_R_G_1_swiss_prescription_alone_is_out_of_scope(cfg):
    assert scope_check({"CH": "Rx"}, cfg) == (False, [])


@pytest.mark.parametrize("group", sorted(EXPECTED))
def test_R_G_1_scope_reason_matches_answer_key(group, results):
    assert results[group]["scope_reason"] == EXPECTED[group]["scope_reason"]


# ---------------------------------------------------------------- crisis-list block and R-G-8
CRISIS = dict(
    production_capacity="x",
    supply_capacity="x",
    alternative_fp_sites="x",
    alternative_api_sites="x",
    minimum_stock_level="",
)


def test_crisis_block_missing_field_is_reported():
    issues = crisis_block_issues(CRISIS, set())
    assert len(issues) == 1 and "CL-05" in issues[0]


def test_R_G_8_justified_crisis_field_is_accepted():
    assert crisis_block_issues(CRISIS, {"CL-05"}) == []


def test_crisis_block_not_required_off_crisis_list():
    assert crisis_block_issues(None, set()) == []


# ---------------------------------------------------------------- completeness on Alpenrose
def test_TC21_G04_export_blockers(results):
    issues = results["G04"]["completeness_issues"]
    assert len(issues) == 1 and issues[0].startswith("M-02")


def test_G15_crisis_minimum_stock_missing(results):
    issues = results["G15"]["completeness_issues"]
    assert results["G15"]["on_crisis_list"] and len(issues) == 1 and "CL-05" in issues[0]


def test_TC20_G20_low_is_complete_with_yes_no_only(results):
    assert results["G20"]["final_class"] == Level.LOW and results["G20"]["completeness_issues"] == []


# ---------------------------------------------------------------- the "why"
WHY_KEYS = {"scope", "pi1", "pi2", "pi3", "structural", "notifications", "sc_level", "final", "completeness"}


@pytest.mark.parametrize("group", sorted(g for g, e in EXPECTED.items() if e["in_scope"] == "Y"))
def test_every_score_has_a_why(group, results):
    why = results[group]["why"]
    assert set(why) == WHY_KEYS
    for entry in why.values():
        assert entry["rule"] and entry["summary"]


def test_out_of_scope_group_only_explains_scope(results):
    assert set(results["G17"]["why"]) == {"scope"}
    assert "pi1" not in results["G17"]


def test_why_R_SC_2_G01_lists_excluded_notifications(results):
    decisions = results["G01"]["why"]["notifications"]["inputs"]["decisions"]
    excluded = {(d["event_id"], d["country"]) for d in decisions if not d["counted"]}
    assert ("SH02", "CH") in excluded  # trap 2: Swissmedic does not count
    assert sum(d["counted"] for d in decisions) == 7


def test_why_R_PI_1_G01_cites_union_list_version(results):
    union = results["G01"]["why"]["pi1"]["inputs"]["union_list"]
    assert union["reference"] == "EMA/229885/2026" and union["matched_routes"] == ["oral use"]
    assert union["included_on"] is not None


def test_why_R_PI_1_G07_names_the_national_list(results):
    assert "FR" in results["G07"]["why"]["pi1"]["summary"]


def test_why_R_PI_2_G09_lists_restricted_months(results):
    excluded = results["G09"]["why"]["pi2"]["inputs"]["excluded_restricted"]
    assert {m for _, m in excluded} == {"2026-03", "2026-04"}


def test_why_R_SC_3_G11_explains_needs_review(results):
    assert (
        results["G11"]["needs_review"]
        and "fits none of EMA's classes" in results["G11"]["why"]["sc_level"]["summary"]
    )  # Q2


def test_why_R_SC_1_G13_submitted_site_counts(results):
    assert not results["G13"]["sc_c1"]
    assert not any(
        r.startswith("Few sites") for r in results["G13"]["why"]["structural"]["inputs"]["reasons"]
    )  # SC-C1
