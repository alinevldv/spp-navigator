"""Speed at real-company size (PLAN.md step 39): about 500 product groups.

The limits are generous (a slow CI machine must pass); scripts/benchmark.py prints the real times.
"""

import sys
import time
from datetime import date

import pytest
from conftest import ROOT, UNION_LIST

from spp_navigator.loaders import load_dataset_from_texts
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details

sys.path.insert(0, str(ROOT / "scripts"))
from benchmark import scaled_files  # noqa: E402

COPIES = 25


@pytest.fixture(scope="module")
def scaled():
    return load_dataset_from_texts(scaled_files(COPIES))


@pytest.fixture(scope="module")
def union_list():
    return load_union_list_details(UNION_LIST)


def test_500_groups_are_scored_quickly_and_each_copy_scores_like_its_original(scaled, union_list, cfg):
    started = time.perf_counter()
    results = assess_dataset(scaled, union_list, cfg, date(2026, 11, 19))
    seconds = time.perf_counter() - started
    assert len(results) == 21 * COPIES
    assert seconds < 10, f"scoring {len(results)} groups took {seconds:.1f} s"
    # The copies share sites and repeat every number, so each must get its original's classes.
    for gid, r in results.items():
        if "-" in gid:
            original = results[gid.split("-")[0]]
            assert (
                r.get("final_class") == original.get("final_class") and r["in_scope"] == original["in_scope"]
            ), gid
            assert r.get("sc_level") == original.get("sc_level"), gid


def test_rows_for_group_follows_a_changed_table():
    ds = load_dataset_from_texts(scaled_files(1))
    before = ds.rows_for_group("supply_links", "G01")
    ds.tables["supply_links"] = [lk for lk in ds.supply_links if lk["site_id"] != "S11"]
    after = ds.rows_for_group("supply_links", "G01")
    assert len(after) < len(before) and all(lk["site_id"] != "S11" for lk in after)
