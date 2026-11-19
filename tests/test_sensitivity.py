"""Risk matrix and "near the threshold" (PLAN.md step 14): EMA's rules rerun on changed inputs."""

import copy

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.levels import Level, combine
from spp_navigator.loaders import load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.sensitivity import is_near, risk_matrix, sensitivity


@pytest.fixture(scope="module")
def results(cfg):
    return assess_dataset(load_dataset(ALPENROSE), load_union_list_details(UNION_LIST), cfg, AS_OF)


def test_matrix_M_risk_matrix_places_every_in_scope_group(results):
    grid = risk_matrix(results)
    placed = [g for row in grid.values() for cell in row.values() for g in cell]
    assert sorted(placed) == sorted(g for g, r in results.items() if r["in_scope"])
    assert grid["HIGH"]["HIGH"] == ["G01"] and "G11" in grid["LOW"]["MEDIUM"]
    for pi, row in grid.items():  # every group sits where its own scores put it
        for sc, groups in row.items():
            for g in groups:
                assert combine(Level(pi), Level(sc)) == results[g]["final_class"]


def test_R_PI_2_TC05_G08_at_exactly_50_percent_is_near(results, cfg):
    changes = sensitivity(results["G08"], cfg)
    assert is_near(results["G08"], cfg)
    up = next(c for c in changes if c.driver == "market share")
    assert (up.score_before, up.score_after) == ("MEDIUM", "HIGH")
    assert not up.changes_final  # LOW indication x HIGH share is still MEDIUM


def test_R_SC_3_TC11_G05_at_exactly_5_notifications_is_near(results, cfg):
    change = next(c for c in sensitivity(results["G05"], cfg) if c.driver == "notifications")
    assert change.description.startswith("one more") and (change.score_before, change.score_after) == (
        "MEDIUM",
        "HIGH",
    )


def test_far_from_every_boundary_is_not_near(results, cfg):
    # G01: 7 notifications (6 and 8 give the same level), several structural criteria, EU 7.7%, PT 55%.
    assert sensitivity(results["G01"], cfg) == [] and not is_near(results["G01"], cfg)


def test_near_follows_the_configured_distance(results, cfg):
    tight = copy.deepcopy(cfg)
    tight["sensitivity"]["market_share_points"] = 0.5
    assert not any(
        c.driver == "market share" for c in sensitivity(results["G09"], tight)
    )  # 27% is 2 points away
    assert any(c.driver == "market share" for c in sensitivity(results["G09"], cfg))


def test_adding_a_structural_weakness_is_shown_but_not_near(results, cfg):
    g11 = sensitivity(results["G11"], cfg)
    assert any(c.driver == "structural" and not c.near for c in g11)
    assert not is_near(results["G11"], cfg)


def test_out_of_scope_has_no_sensitivity(results, cfg):
    assert sensitivity(results["G17"], cfg) == []
