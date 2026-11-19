"""Procedure library (PLAN.md step 20; R-MM-1 procedures stored once, R-G-7 review triggers)."""

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.database import connect, import_csv_folder, load_from_db, sign_off, update_value
from spp_navigator.pipeline import assess_dataset
from spp_navigator.procedures import groups_citing, next_doc_ref, procedure_library, version_of
from spp_navigator.reference import load_union_list_details
from spp_navigator.review import review_triggers
from spp_navigator.views import signoff_status


@pytest.fixture(scope="module")
def union():
    return load_union_list_details(UNION_LIST)


@pytest.fixture
def db():
    engine = connect("sqlite://")
    return engine, import_csv_folder(engine, "Alpenrose", ALPENROSE, user="test")


def test_library_lists_versions_and_citations(db):
    engine, dataset_id = db
    lib = {p.procedure_id: p for p in procedure_library(load_from_db(engine, dataset_id))}
    assert lib["PR01"].version == "v5" and lib["PR03"].scope == "portfolio"
    assert {"group_id": "G01", "measure_code": "M-02"} in lib["PR01"].cited_by


def test_version_helpers():
    assert version_of("SOP-SC-014 v5") == "v5" and next_doc_ref("SOP-SC-014 v5") == "SOP-SC-014 v6"
    assert next_doc_ref("SOP-X") == "SOP-X v2"


def test_R_G_7_PR01_new_version_flags_every_group_citing_it(db, union, cfg):
    engine, dataset_id = db
    old_ds = load_from_db(engine, dataset_id)
    old = assess_dataset(old_ds, union, cfg, AS_OF)
    citing = groups_citing(old_ds, "PR01")
    update_value(engine, dataset_id, "procedures", "PR01", "doc_ref", "SOP-SC-014 v6", "QA lead", cfg)
    new_ds = load_from_db(engine, dataset_id)
    found = review_triggers(old_ds, old, new_ds, assess_dataset(new_ds, union, cfg, AS_OF), cfg)
    flagged = {g for g, ts in found.items() if any(t.code == "PROCEDURE_CHANGED" for t in ts)}
    in_scope_citing = {g for g in citing if old[g]["in_scope"]}
    assert flagged == in_scope_citing and "G01" in flagged and "G04" not in flagged  # G04's M-02 cites none


def test_new_version_clears_the_management_measures_signoff(db, cfg):
    engine, dataset_id = db
    sign_off(engine, dataset_id, "G01", "Management measures", "Q. Assurance", cfg)
    result = update_value(
        engine, dataset_id, "procedures", "PR01", "doc_ref", "SOP-SC-014 v6", "QA lead", cfg
    )
    assert ("G01", "Management measures") in {
        (c["product_group_id"], c["section"]) for c in result.cleared_signoffs
    }
    status = {s["section"]: s["signed"] for s in signoff_status(load_from_db(engine, dataset_id), cfg, "G01")}
    assert status["Management measures"] is False and status["Product details"] is True
