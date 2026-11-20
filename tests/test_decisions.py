"""Reviewer decisions on "needs review" cases (open question Q2, PLAN.md step 12)."""

import copy
from datetime import datetime

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.database import (
    change_history,
    connect,
    import_csv_folder,
    latest_review_decisions,
    load_from_db,
    record_review_decision,
    update_value,
)
from spp_navigator.decisions import apply_decisions, decision_problems, review_fingerprint
from spp_navigator.export import export_spp
from spp_navigator.levels import Level
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.views import portfolio_rows, summary_counts

REASON = "Notifications all from one 2025 distribution event, now resolved"


@pytest.fixture(scope="module")
def union():
    return load_union_list_details(UNION_LIST)


@pytest.fixture
def db():
    engine = connect("sqlite://")
    return engine, import_csv_folder(engine, "Alpenrose", ALPENROSE, user="test")


def _assess(db, union, cfg):
    engine, dataset_id = db
    ds = load_from_db(engine, dataset_id)
    return ds, apply_decisions(
        assess_dataset(ds, union, cfg, AS_OF), latest_review_decisions(engine, dataset_id)
    )


def _decide(db, results, level, user="R. Viewer"):
    engine, dataset_id = db
    r = results["G11"]
    record_review_decision(
        engine, dataset_id, "G11", r["sc_level_computed"].value, review_fingerprint(r), level, REASON, user
    )


def test_Q2_open_before_any_decision(db, union, cfg):
    ds, results = _assess(db, union, cfg)
    assert results["G11"]["review_status"] == "open"
    assert summary_counts(portfolio_rows(results, ds))["needs_review"] == 1
    assert results["G01"]["review_status"] is None  # not flagged


def test_Q2_decision_sets_supply_level_and_recomputes_final_class(db, union, cfg):
    _, before = _assess(db, union, cfg)
    _decide(db, before, "HIGH")
    ds, after = _assess(db, union, cfg)
    g11 = after["G11"]
    assert g11["review_status"] == "decided"
    assert (g11["sc_level"], g11["sc_level_computed"]) == (Level.HIGH, Level.MEDIUM)
    # Matrix M: patient impact LOW x supply HIGH = MEDIUM; the computed final class stays visible.
    assert g11["final_class"] == Level.MEDIUM and g11["final_class_computed"] == Level.MEDIUM
    assert "R. Viewer" in g11["why"]["review"]["summary"]
    assert summary_counts(portfolio_rows(after, ds))["needs_review"] == 0
    engine, dataset_id = db
    assert change_history(engine, dataset_id)[0]["action"] == "review_decision"


def test_Q2_data_change_reopens_the_decision(db, union, cfg):
    _, before = _assess(db, union, cfg)
    _decide(db, before, "LOW")
    engine, dataset_id = db
    # One of G11's counted notifications moves to a non-EU authority: the count drops from 6 to 5.
    from spp_navigator.database import rows_for_editing

    notes = rows_for_editing(engine, dataset_id, "shortage_notifications")
    g11_events = {e["event_id"] for e in rows_for_editing(engine, dataset_id, "shortage_events", "G11")}
    first = next(n for n in notes if n["event_id"] in g11_events)
    update_value(
        engine, dataset_id, "shortage_notifications", first["row_key"], "country", "CH", "Data steward", cfg
    )
    _, after = _assess(db, union, cfg)
    assert after["G11"]["notification_count"] == 5
    assert after["G11"]["review_status"] == "reopened"
    assert after["G11"]["sc_level"] == Level.MEDIUM  # the default applies again
    assert "reopened" in after["G11"]["why"]["review"]["summary"]


def test_Q2_only_flagged_groups_can_be_decided(db, union, cfg):
    _, results = _assess(db, union, cfg)
    assert decision_problems(results["G01"], "LOW", REASON, "R", cfg)  # G01 is not flagged
    assert decision_problems(results["G11"], "LOW", "too short", "R", cfg)
    assert decision_problems(results["G11"], "VERY HIGH", REASON, "R", cfg)
    assert decision_problems(results["G11"], "LOW", REASON, " ", cfg)
    assert decision_problems(results["G11"], "LOW", REASON, "R", cfg) == []


def test_Q2_export_prints_the_decision(db, union, cfg):
    _, before = _assess(db, union, cfg)
    open_doc = export_spp(["G11"], *_assess(db, union, cfg), cfg, AS_OF).document
    text = str(open_doc.sections[1].blocks)
    assert "open: default MEDIUM applied (a case EMA's rules leave open)" in text  # Q2
    _decide(db, before, "HIGH")
    ds, after = _assess(db, union, cfg)
    doc = export_spp(["G11"], ds, after, cfg, AS_OF).document
    assert REASON in str(doc.sections[1].blocks)
    assert "supply chain risk HIGH" in str(doc.sections[2].blocks)


def test_apply_decisions_does_not_change_its_input(union, cfg):
    from spp_navigator.loaders import load_dataset

    results = assess_dataset(load_dataset(ALPENROSE), union, cfg, AS_OF)
    snapshot = copy.deepcopy(results["G11"]["sc_level"])
    decision = {
        "product_group_id": "G11",
        "decided_level": "HIGH",
        "reason": REASON,
        "user": "R",
        "decided_at": datetime(2026, 11, 19),
        "fingerprint": review_fingerprint(results["G11"]),
        "computed_level": "MEDIUM",
    }
    applied = apply_decisions(results, [decision])
    assert applied["G11"]["sc_level"] == Level.HIGH and results["G11"]["sc_level"] == snapshot
