"""Single points of failure across the portfolio (PLAN.md step 15)."""

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.dependencies import site_dependencies
from spp_navigator.loaders import load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details


@pytest.fixture(scope="module")
def sites(cfg):
    ds = load_dataset(ALPENROSE)
    results = assess_dataset(ds, load_union_list_details(UNION_LIST), cfg, AS_OF)
    return {s.site_id: s for s in site_dependencies(ds, results, cfg)}, site_dependencies(ds, results, cfg)


def test_S11_serves_G01_and_G02_but_is_single_point_for_G01_only(sites):
    s11 = sites[0]["S11"]
    assert s11.groups == ["G01", "G02"] and s11.single_point_groups == ["G01"]
    g02 = next(d for d in s11.dependencies if d.group_id == "G02")
    assert set(g02.alternatives) == {"S13", "S15"}  # G02's other amoxicillin API sources


def test_S28_single_source_capsule_shells_for_G01(sites):
    s28 = sites[0]["S28"]
    capsules = next(d for d in s28.dependencies if d.group_id == "G01")
    assert capsules.single_point and "capsule" in capsules.material.lower()
    assert "G02" not in s28.single_point_groups  # blister foil is not single-source


def test_R_SC_1_submitted_and_inactive_sites_count_as_alternatives(sites):
    # G13's S05 has S06 and the submitted S07 beside it; G14's inactive S05 backup has 0% volume.
    s05 = sites[0]["S05"]
    assert "G13" not in s05.single_point_groups and "G14" not in s05.single_point_groups


def test_ranking_puts_high_single_points_first(sites):
    ranked = sites[1]
    counts = [len(s.high_single_point_groups) for s in ranked]
    assert counts == sorted(counts, reverse=True)
    assert ranked[0].high_single_point_groups  # the top site is a single point for a HIGH product
