"""Guided forms and the completeness meter (PLAN.md step 13; R-G-8, R-MM-1)."""

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.completeness import (
    JUSTIFIED,
    MISSING,
    NOT_REQUIRED,
    completeness_percent,
    data_gap_problems,
    plan_sections,
)
from spp_navigator.database import connect, import_csv_folder, load_from_db, save_data_gap, update_value
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.spp_document import export_blockers

GAP = "Supplier contract under renegotiation; figures not yet released"
RISK = "Low: stock covers 3.6 months at current demand"


@pytest.fixture(scope="module")
def union():
    return load_union_list_details(UNION_LIST)


@pytest.fixture
def db():
    engine = connect("sqlite://")
    return engine, import_csv_folder(engine, "Alpenrose", ALPENROSE, user="test")


def _state(db, union, cfg, gid):
    engine, dataset_id = db
    ds = load_from_db(engine, dataset_id)
    results = assess_dataset(ds, union, cfg, AS_OF)
    sections = {s.section: s for s in plan_sections(ds, results[gid], cfg)}
    return ds, results, sections


def _status(sections, section, field_id):
    return next(f for f in sections[section].fields if f.field_id == field_id).status


def test_R_MM_1_G04_meter_before_and_after_filling_M02(db, union, cfg):
    ds, results, sections = _state(db, union, cfg, "G04")
    assert _status(sections, "Management measures", "M-02") == MISSING
    assert completeness_percent(list(sections.values())) < 100
    assert export_blockers(["G04"], ds, results)
    engine, dataset_id = db
    update_value(engine, dataset_id, "management_measures", "G04 | M-02", "procedure_id", "PR01", "QA", cfg)
    ds, results, sections = _state(db, union, cfg, "G04")
    assert completeness_percent(list(sections.values())) == 100
    assert export_blockers(["G04"], ds, results) == []


def test_R_G_8_G15_crisis_field_justified_by_a_data_gap(db, union, cfg):
    _, _, sections = _state(db, union, cfg, "G15")
    assert _status(sections, "Crisis-list block", "CL-05") == MISSING
    engine, dataset_id = db
    assert save_data_gap(engine, dataset_id, "G15", "CL-05", GAP, RISK, "Supply planner") == "added"
    ds, results, sections = _state(db, union, cfg, "G15")
    assert _status(sections, "Crisis-list block", "CL-05") == JUSTIFIED
    assert completeness_percent(list(sections.values())) == 100
    assert export_blockers(["G15"], ds, results) == []
    # Saving again for the same field updates it instead of adding a second gap.
    assert (
        save_data_gap(engine, dataset_id, "G15", "CL-05", GAP + " (v2)", RISK, "Supply planner") == "updated"
    )


def test_G15_crisis_field_filled_directly(db, union, cfg):
    engine, dataset_id = db
    update_value(engine, dataset_id, "crisis_list_info", "G15", "minimum_stock_level", "2 months", "QA", cfg)
    _, _, sections = _state(db, union, cfg, "G15")
    assert completeness_percent(list(sections.values())) == 100


def test_R_G_8_every_product_of_a_group_needs_the_field(db, union, cfg):
    # G13 has two strengths; an empty strength on one product blocks the plan.
    engine, dataset_id = db
    update_value(engine, dataset_id, "products", "P13b", "strength", "", "RA", cfg)
    ds, results, sections = _state(db, union, cfg, "G13")
    assert _status(sections, "Product details", "P-09") == MISSING
    assert any("Strength(s) is empty" in b for b in export_blockers(["G13"], ds, results))  # P-09


def test_sections_and_owners(db, union, cfg):
    _, _, sections = _state(db, union, cfg, "G01")
    assert set(sections) == {"Product details", "Management measures"}  # no crisis list for G01
    assert sections["Product details"].owner_role == "Regulatory Affairs"
    assert _status(sections, "Product details", "P-05") == NOT_REQUIRED
    p01 = next(f for f in sections["Product details"].fields if f.field_id == "P-01")
    assert p01.edits[0].table == "products" and p01.edits[0].row_key == "P01"


def test_TC20_low_group_complete_with_yes_no_only(db, union, cfg):
    _, _, sections = _state(db, union, cfg, "G20")
    assert completeness_percent(list(sections.values())) == 100


def test_R_G_8_data_gap_needs_justification_and_risk(cfg):
    assert data_gap_problems("CL-05", GAP, RISK, "A", cfg) == []
    assert data_gap_problems("XX-99", GAP, RISK, "A", cfg)
    assert data_gap_problems("CL-05", "too short", RISK, "A", cfg)
    assert data_gap_problems("CL-05", GAP, "", "A", cfg)
    assert data_gap_problems("CL-05", GAP, RISK, " ", cfg)
