"""The "request received" workflow (PLAN.md step 22; R-G-2, R-G-3)."""

from datetime import datetime

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.database import connect, import_csv_folder, load_from_db, update_value
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.requests_workflow import can_submit, checklist, deadline, hours_left


@pytest.fixture(scope="module")
def union():
    return load_union_list_details(UNION_LIST)


def test_R_G_3_deadline_is_two_calendar_days(cfg):
    received = datetime(2026, 11, 20, 16, 0)  # a Friday afternoon
    assert deadline(received, cfg) == datetime(2026, 11, 22, 16, 0)  # weekends are not excluded
    assert hours_left(deadline(received, cfg), datetime(2026, 11, 21, 16, 0)) == 24


def test_checklist_for_G04_blocks_until_M02_is_fixed(union, cfg):
    engine = connect("sqlite://")
    dataset_id = import_csv_folder(engine, "Alpenrose", ALPENROSE, user="test")
    ds = load_from_db(engine, dataset_id)
    items = checklist(ds, assess_dataset(ds, union, cfg, AS_OF), ["G04"], cfg)
    blockers = [i for i in items if i.blocking]
    assert len(blockers) == 1 and "M-02" in blockers[0].text and blockers[0].owner_role == "Quality Assurance"
    assert not can_submit(items)
    assert {i.kind for i in items if not i.blocking} == {"sign-off"}  # G04 has no sign-offs yet: to-dos only
    update_value(engine, dataset_id, "management_measures", "G04 | M-02", "procedure_id", "PR01", "QA", cfg)
    ds = load_from_db(engine, dataset_id)
    assert can_submit(checklist(ds, assess_dataset(ds, union, cfg, AS_OF), ["G04"], cfg))


def test_open_review_is_a_todo_for_supply_chain(union, cfg):
    from spp_navigator.loaders import load_dataset

    ds = load_dataset(ALPENROSE)
    items = checklist(ds, assess_dataset(ds, union, cfg, AS_OF), ["G11"], cfg)
    review = next(i for i in items if i.kind == "review")
    assert not review.blocking and review.owner_role == "Supply Chain"


def test_P_field_blocker_goes_to_regulatory_affairs(union, cfg):
    engine = connect("sqlite://")
    dataset_id = import_csv_folder(engine, "Alpenrose", ALPENROSE, user="test")
    update_value(engine, dataset_id, "products", "P20", "strength", "", "RA", cfg)
    ds = load_from_db(engine, dataset_id)
    blocker = next(
        i for i in checklist(ds, assess_dataset(ds, union, cfg, AS_OF), ["G20"], cfg) if i.blocking
    )
    assert "Strength(s)" in blocker.text and blocker.owner_role == "Regulatory Affairs"  # P-09


def test_missing_supply_chain_map_goes_to_supply_chain(cfg, union_list):
    """The blocker names no field code any more; its owner is found from its words (R-G-8)."""
    from spp_navigator.requests_workflow import _owner_for

    owners = {s["section"]: s["owner_role"] for s in cfg["signoffs"]}
    assert _owner_for("Q01: the supply chain map has no sites", owners) == "Supply Chain"
    assert _owner_for("Q01: Strength(s) is empty and not justified", owners) == "Regulatory Affairs"
    assert _owner_for("Q01: M-02: in place but no description", owners) == "Quality Assurance"
