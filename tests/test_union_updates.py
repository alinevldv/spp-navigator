"""Union list updates and batch export (PLAN.md step 23; R-REF-1, R-PI-1, R-G-7, R-G-8)."""

import io
import warnings
import zipfile
from datetime import datetime

import openpyxl
import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.loaders import load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.union_updates import batch_export, compare_union_lists, union_list_impact


def modified_union_list() -> bytes:
    """EMA's file with amlodipine (oral) added and 'oral use' removed from amoxicillin."""
    with warnings.catch_warnings():  # EMA's logo is a WMF image that openpyxl cannot copy; irrelevant here
        warnings.filterwarnings("ignore", message="wmf image format")
        wb = openpyxl.load_workbook(UNION_LIST)
    ws = wb.worksheets[0]
    for row in ws.iter_rows(min_row=15):
        if row[0].value == "J01CA04":
            routes = [r.strip() for r in str(row[2].value).split(",") if r.strip() != "oral use"]
            row[2].value = ", ".join(routes)
    ws.append(["C08CA01", "AMLODIPINE", "oral use", datetime(2026, 12, 1)])
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


@pytest.fixture(scope="module")
def setting(cfg):
    ds = load_dataset(ALPENROSE)
    current = load_union_list_details(UNION_LIST)
    return ds, current, assess_dataset(ds, current, cfg, AS_OF)


def test_R_REF_1_uploaded_bytes_are_read_like_the_file():
    new = load_union_list_details(modified_union_list())
    assert len(new.entries) == 300 and new.reference == "EMA/229885/2026"


def test_compare_lists_one_added_one_route_removed(setting):
    _, current, _ = setting
    changes = compare_union_lists(current, load_union_list_details(modified_union_list()))
    assert changes.added == ["C08CA01"] and changes.removed == []
    assert changes.routes_changed == [
        {"atc": "J01CA04", "substance": "AMOXICILLIN", "added_routes": [], "removed_routes": ["oral use"]}
    ]


def test_R_PI_1_impact_of_the_new_list(setting, cfg):
    ds, current, results = setting
    impact = union_list_impact(
        ds, results, current, load_union_list_details(modified_union_list()), cfg, AS_OF
    )
    by = {g.group_id: g for g in impact.groups}
    assert (by["G21"].pi1_before, by["G21"].pi1_after) == ("LOW", "HIGH")  # amlodipine now listed
    assert (by["G01"].pi1_before, by["G01"].pi1_after) == ("HIGH", "LOW")  # oral amoxicillin no longer listed
    assert "G02" not in by  # amoxicillin/clavulanic acid has its own entry, unchanged
    assert any(t.code == "CRITICAL_LIST" for t in impact.triggers["G21"])  # R-G-7


def test_R_G_8_batch_export_of_all_high_groups_skips_G15(setting, cfg):
    ds, _, results = setting
    high = [g for g, r in results.items() if r["in_scope"] and r["final_class"].value == "HIGH"]
    result = batch_export(high, ds, results, cfg, AS_OF)
    assert "G15" in result.skipped and "CL-05" in result.skipped["G15"][0]
    assert sorted(result.exported) == sorted(g for g in high if g != "G15")
    names = zipfile.ZipFile(io.BytesIO(result.zip_bytes)).namelist()
    assert "index.txt" in names and len(names) == 2 * len(result.exported) + 1
    index = zipfile.ZipFile(io.BytesIO(result.zip_bytes)).read("index.txt").decode()
    assert "G15" in index and "CL-05" in index
