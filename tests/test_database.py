"""Database: import, sign-off reset on edits, change history (PLAN.md step 7)."""

from datetime import date

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.database import (
    change_history,
    connect,
    dataset_version,
    import_csv_folder,
    list_datasets,
    load_from_db,
    rows_for_editing,
    sign_off,
    update_value,
)
from spp_navigator.loaders import load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.views import signoff_status


@pytest.fixture
def db():
    engine = connect("sqlite://")  # in memory: every test starts empty
    dataset_id = import_csv_folder(engine, "Alpenrose", ALPENROSE, user="test import")
    return engine, dataset_id


# ---------------------------------------------------------------- import
def test_import_round_trip_matches_csv(db):
    engine, dataset_id = db
    from_db, from_csv = load_from_db(engine, dataset_id), load_dataset(ALPENROSE)
    assert from_db.tables.keys() == from_csv.tables.keys()
    for table in from_csv.tables:
        key = lambda r: sorted((k, str(v)) for k, v in r.items())  # noqa: E731
        assert sorted(map(key, from_db.tables[table])) == sorted(map(key, from_csv.tables[table])), table
    assert from_db.issues == from_csv.issues


def test_answer_key_matches_when_assessed_from_database(db, cfg):
    import csv

    engine, dataset_id = db
    results = assess_dataset(
        load_from_db(engine, dataset_id), load_union_list_details(UNION_LIST), cfg, AS_OF
    )
    with open(ALPENROSE / "expected_results.csv", encoding="utf-8") as f:
        for exp in csv.DictReader(f):
            got = results[exp["product_group_id"]]
            if exp["in_scope"] == "Y":
                assert got["final_class"].value == exp["final_class"], exp["product_group_id"]


def test_import_logs_and_refuses_duplicate_names(db):
    engine, dataset_id = db
    assert [d["name"] for d in list_datasets(engine)] == ["Alpenrose"]
    assert change_history(engine, dataset_id)[0]["action"] == "import"
    with pytest.raises(ValueError):
        import_csv_folder(engine, "Alpenrose", ALPENROSE, user="again")


# ---------------------------------------------------------------- editing and sign-off reset
def test_edit_market_volume_clears_market_share_signoff_only(db, cfg):
    engine, dataset_id = db
    row = rows_for_editing(engine, dataset_id, "market_volumes", "G01")[0]
    result = update_value(
        engine, dataset_id, "market_volumes", row["row_key"], "own_units", "999", "A. Analyst", cfg
    )
    assert result.old_value == row["own_units"] and result.new_value == "999"
    assert result.cleared_signoffs == [
        {"product_group_id": "G01", "section": "Market share", "user": "S. Ferreira"}
    ]
    status = {s["section"]: s["signed"] for s in signoff_status(load_from_db(engine, dataset_id), cfg, "G01")}
    assert status == {
        "Product details": True,
        "Market share": False,
        "Supply chain map": True,
        "Management measures": False,
    }


def test_edit_shared_site_clears_supply_map_signoffs_of_every_group_using_it(db, cfg):
    engine, dataset_id = db
    # S11 supplies G01 (signed) and G02; G05's sign-off is unrelated and must stay.
    result = update_value(engine, dataset_id, "sites", "S11", "city", "Zibo City", "Q. User", cfg)
    assert {(c["product_group_id"], c["section"]) for c in result.cleared_signoffs} == {
        ("G01", "Supply chain map")
    }
    remaining = {(s["product_group_id"], s["section"]) for s in load_from_db(engine, dataset_id).signoffs}
    assert ("G05", "Supply chain map") in remaining


def test_edit_is_validated(db, cfg):
    engine, dataset_id = db
    key = rows_for_editing(engine, dataset_id, "supply_links", "G01")[0]["row_key"]
    with pytest.raises(ValueError):
        update_value(engine, dataset_id, "supply_links", key, "active", "maybe", "A", cfg)
    with pytest.raises(ValueError):
        update_value(engine, dataset_id, "supply_links", key, "site_id", "S99", "A", cfg)  # identifier
    with pytest.raises(ValueError):
        update_value(engine, dataset_id, "supply_links", key, "volume_share_pct", "50", "  ", cfg)  # no user


def test_edit_changes_the_assessment(db, cfg):
    engine, dataset_id = db
    # TC-21 fix: give G04's M-02 a procedure and the export blocker disappears.
    update_value(engine, dataset_id, "management_measures", "G04 | M-02", "procedure_id", "PR01", "QA", cfg)
    results = assess_dataset(
        load_from_db(engine, dataset_id), load_union_list_details(UNION_LIST), cfg, AS_OF
    )
    assert results["G04"]["completeness_issues"] == []


# ---------------------------------------------------------------- sign-off and history
def test_sign_off_records_owner_role_and_history(db, cfg):
    engine, dataset_id = db
    before = dataset_version(engine, dataset_id)
    sign_off(engine, dataset_id, "G02", "Management measures", "B. Quality", cfg, on=date(2026, 11, 19))
    status = {s["section"]: s for s in signoff_status(load_from_db(engine, dataset_id), cfg, "G02")}
    assert (
        status["Management measures"]["signed"]
        and status["Management measures"]["owner_role"] == "Quality Assurance"
    )
    assert dataset_version(engine, dataset_id) > before
    assert change_history(engine, dataset_id)[0]["action"] == "sign_off"
    with pytest.raises(ValueError):
        sign_off(engine, dataset_id, "G02", "Not a section", "B", cfg)


def test_change_history_records_who_what_when(db, cfg):
    engine, dataset_id = db
    update_value(
        engine, dataset_id, "market_volumes", "G01 | DE | 2026-01", "own_units", "1", "A. Analyst", cfg
    )
    history = change_history(engine, dataset_id)
    edit = next(h for h in history if h["action"] == "edit")
    assert (edit["user"], edit["table"], edit["field"], edit["new"]) == (
        "A. Analyst",
        "market_volumes",
        "own_units",
        "1",
    )
    assert edit["when"] is not None
    assert any(h["action"] == "signoff_cleared" for h in history)
