"""End-to-end check: the whole Alpenrose portfolio must match data/alpenrose/expected_results.csv.

Never edit expected_results.csv to make this pass. It is produced by generate_dataset.py.
"""

import csv

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.pipeline import assess_portfolio

with open(ALPENROSE / "expected_results.csv", encoding="utf-8") as _f:
    EXPECTED = {r["product_group_id"]: r for r in csv.DictReader(_f)}


@pytest.fixture(scope="module")
def results(cfg):
    return assess_portfolio(ALPENROSE, UNION_LIST, cfg, AS_OF)


def _yn(v):
    return "Y" if v else "N"


def _level(v):
    return getattr(v, "value", v)


@pytest.mark.parametrize("group", sorted(EXPECTED))
def test_group_matches_answer_key(group, results):
    exp, got = EXPECTED[group], results[group]
    assert _yn(got["in_scope"]) == exp["in_scope"], "scope"
    if exp["in_scope"] == "N":
        return
    assert _level(got["pi1"]) == exp["pi1"], "R-PI-1"
    assert round(got["eu_share_pct"], 1) == pytest.approx(float(exp["eu_share_pct"]), abs=0.05), "EU share"
    assert _level(got["pi2"]) == exp["pi2"], "R-PI-2"
    assert _level(got["pi3"]) == exp["pi3"], "R-PI-3"
    for c in ("sc_c1", "sc_c2", "sc_c3", "sc_c4"):
        assert str(int(got[c])) == exp[c], c
    assert str(int(got["limited_vulnerabilities"])) == exp["limited_vulnerabilities"], "limited"
    assert got["notification_count"] == int(exp["notification_count"]), "R-SC-2"
    assert _level(got["sc_level"]) == exp["sc_level"], "R-SC-3"
    assert _yn(got["needs_review"]) == exp["needs_review"], "needs_review"
    assert _level(got["final_class"]) == exp["final_class"], "R-FC-1"
    assert bool(got["completeness_issues"]) == bool(exp["completeness_issues"]), "completeness"
