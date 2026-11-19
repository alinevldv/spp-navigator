"""Plan versions and the review calendar (PLAN.md step 21; R-G-6, R-G-7)."""

from datetime import datetime

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.database import (
    connect,
    import_csv_folder,
    list_plan_versions,
    load_from_db,
    plan_version_file,
    save_plan_version,
    update_value,
)
from spp_navigator.pipeline import assess_dataset
from spp_navigator.plan_versions import (
    CHANGED,
    NO_PLAN,
    OK,
    OVERDUE,
    compare_snapshots,
    plan_snapshot,
    review_calendar,
)
from spp_navigator.reference import load_union_list_details


@pytest.fixture(scope="module")
def union():
    return load_union_list_details(UNION_LIST)


@pytest.fixture
def db():
    engine = connect("sqlite://")
    return engine, import_csv_folder(engine, "Alpenrose", ALPENROSE, user="test")


def _state(db, union, cfg):
    engine, dataset_id = db
    ds = load_from_db(engine, dataset_id)
    return ds, assess_dataset(ds, union, cfg, AS_OF)


def _save(db, union, cfg, gids, when):
    engine, dataset_id = db
    ds, results = _state(db, union, cfg)
    return save_plan_version(
        engine,
        dataset_id,
        gids,
        "RA",
        "review",
        AS_OF,
        plan_snapshot(ds, results, gids),
        b"%PDF-1",
        b"PK",
        now=when,
    )


def _calendar(db, union, cfg):
    engine, dataset_id = db
    ds, results = _state(db, union, cfg)
    current = plan_snapshot(ds, results, [g for g, r in results.items() if r["in_scope"]])
    return {
        c.group_id: c
        for c in review_calendar(results, list_plan_versions(engine, dataset_id), current, AS_OF, cfg)
    }


def test_storing_a_plan_keeps_files_and_snapshot(db, union, cfg):
    engine, dataset_id = db
    vid = _save(db, union, cfg, ["G01"], datetime(2026, 11, 1))
    v = list_plan_versions(engine, dataset_id, "G01")[0]
    assert v["id"] == vid and v["snapshot"]["G01"]["scores"]["final_class"] == "HIGH"
    content, stem = plan_version_file(engine, vid, "pdf")
    assert content == b"%PDF-1" and stem.startswith("SPP_G01_v")


def test_comparing_two_G01_versions_after_an_edit(db, union, cfg):
    engine, dataset_id = db
    first = _save(db, union, cfg, ["G01"], datetime(2026, 10, 1))
    update_value(
        engine,
        dataset_id,
        "supply_links",
        "G01 | FinProdMan | finished product | S01",
        "volume_share_pct",
        "90",
        "SC",
        cfg,
    )
    second = _save(db, union, cfg, ["G01"], datetime(2026, 11, 1))
    versions = {v["id"]: v["snapshot"] for v in list_plan_versions(engine, dataset_id)}
    diffs = compare_snapshots(versions[first], versions[second])
    assert [(d.area, d.item, d.before, d.after) for d in diffs] == [
        ("sites", "FinProdMan | finished product | S01", "100% approved", "90% approved")
    ]
    assert compare_snapshots(versions[second], versions[second]) == []


def test_R_G_6_overdue_review(db, union, cfg):
    _save(db, union, cfg, ["G20"], datetime(2025, 10, 1))  # more than 12 months before 2026-11-19
    cal = _calendar(db, union, cfg)
    assert cal["G20"].status == OVERDUE and cal["G20"].next_review.isoformat() == "2026-10-01"
    assert cal["G01"].status == NO_PLAN


def test_recent_plan_is_ok_and_a_change_brings_the_review_forward(db, union, cfg):
    engine, dataset_id = db
    _save(db, union, cfg, ["G05", "G16"], datetime(2026, 11, 10))
    assert _calendar(db, union, cfg)["G05"].status == OK
    update_value(
        engine,
        dataset_id,
        "management_measures",
        "G05 | M-01",
        "description",
        "Buffer stock 5 months",
        "QA",
        cfg,
    )
    cal = _calendar(db, union, cfg)
    assert cal["G05"].status == CHANGED and cal["G05"].next_review == AS_OF  # R-G-7
    assert cal["G16"].status == OK  # same plan, G16 itself unchanged
