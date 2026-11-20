"""Crisis actions and deadlines (PLAN.md step 53, R-CR-1 to R-CR-8)."""

import copy
from datetime import UTC, date, datetime

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.crisis import (
    DUE_SOON,
    LATE,
    OPEN,
    OVERDUE,
    SUBMITTED,
    action_views,
    crisis_groups,
    deadline_state,
    forecast_months,
    groups_in_scope,
    local_text,
    local_to_utc,
    now_for,
    pms_due,
)
from spp_navigator.loaders import convert_value, load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.spp_document import export_blockers
from spp_navigator.tasks import task_list

NOON = datetime(2026, 11, 19, 11, 0, tzinfo=UTC)  # 12:00 in Brussels on the answer key's date


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


@pytest.fixture(scope="module")
def union():
    return load_union_list_details(UNION_LIST)


def action(**changes) -> dict:
    base = dict(
        action_id="CA09",
        name="Test action",
        action_type="major event",
        legal_basis="Regulation (EU) 2022/123",
        reference="TEST",
        launched_on=date(2026, 11, 1),
        reporting_start_month="2026-12",
        product_group_ids="",
        atc_codes="",
        routes="",
        rehearsal=False,
        closed_on=None,
    )
    return {**base, **changes}


def with_action(ds, a: dict, deadlines=(), submissions=()):
    new = copy.deepcopy(ds)
    new.tables["crisis_actions"] = [*new.tables.get("crisis_actions", []), a]
    new.tables["crisis_deadlines"] = [*new.tables.get("crisis_deadlines", []), *deadlines]
    new.tables["crisis_submissions"] = [*new.tables.get("crisis_submissions", []), *submissions]
    return new


def test_r_cr_1_products_listed_or_matched_by_atc_and_route(ds):
    assert groups_in_scope(ds, action(product_group_ids="G05; G01")) == ["G01", "G05"]
    by_atc = groups_in_scope(ds, action(atc_codes="J01"))
    assert "G01" in by_atc and all(g != "G15" for g in by_atc)
    g01 = next(p for p in ds.tables["products"] if p["product_group_id"] == "G01")
    assert groups_in_scope(ds, action(atc_codes=g01["atc"], routes="no such route")) == []


def test_r_cr_2_pms_master_data_due_two_weeks_after_launch_end_of_day_brussels(cfg):
    due = pms_due(date(2026, 11, 9), cfg)
    assert due == datetime(2026, 11, 23, 22, 59, tzinfo=UTC)  # 23:59 in Brussels (winter time, UTC+1)
    assert local_text(due, cfg) == "23 Nov 2026, 23:59 Brussels time"


def test_r_cr_3_an_action_without_a_deadline_from_the_request_is_flagged_not_defaulted(ds, cfg):
    views = action_views(with_action(ds, action(product_group_ids="G05")), NOON, cfg)
    v = next(v for v in views if v.action_id == "CA09")
    assert v.needs_review and v.review_reason.startswith("Deadline not recorded")
    assert [d.deadline_id for d in v.deadlines] == ["PMS"]  # only the clock the guidance fixes
    flagged = with_action(ds, action(), [dict(action_id="CA09", deadline_id="D1", what="x", due_utc=None)])
    assert next(v for v in action_views(flagged, NOON, cfg) if v.action_id == "CA09").review_reason.endswith(
        "D1"
    )


def test_r_cr_4_products_in_scope_need_the_crisis_list_block(ds, union, cfg):
    new = with_action(ds, action(product_group_ids="G05"))
    results = assess_dataset(new, union, cfg, AS_OF)
    missing = [b for b in export_blockers(["G05"], new, results) if "Crisis list" in b]
    assert len(missing) == 5  # CL-01 to CL-05, none entered yet
    assert results["G05"]["crisis_actions"] == ["Test action"]
    before = assess_dataset(ds, union, cfg, AS_OF)
    assert not [b for b in export_blockers(["G05"], ds, before) if "Crisis list" in b]
    closed = with_action(ds, action(product_group_ids="G05", closed_on=date(2026, 11, 10)))
    assert crisis_groups(closed, AS_OF).get("G05") is None  # a closed action no longer counts


def test_r_cr_5_forecasts_cover_six_months_from_the_start_month(cfg):
    assert forecast_months("2026-10", cfg) == [
        "2026-10",
        "2026-11",
        "2026-12",
        "2027-01",
        "2027-02",
        "2027-03",
    ]
    assert forecast_months("", cfg) == []


def test_r_cr_6_a_stock_warning_or_ongoing_shortage_must_be_reported_immediately(ds, cfg):
    new = with_action(ds, action(product_group_ids="G01; G05"))
    ongoing = dict(event_id="SHX", product_group_id="G05", start_date=date(2026, 11, 1), end_date=None)
    new.tables["shortage_events"] = [*new.tables["shortage_events"], ongoing]
    v = next(v for v in action_views(new, NOON, cfg, warned_groups={"G01"}) if v.action_id == "CA09")
    assert v.immediate == [("G01", "stock warning"), ("G05", "shortage SHX ongoing")]
    tasks = [t for t in task_list([], [], [], [], {}, {}, crisis=[v]) if t.title.startswith("Report")]
    assert [(t.priority, t.group_id) for t in tasks] == [("urgent", "G01"), ("urgent", "G05")]


def test_r_cr_7_submissions_are_kept_on_time_or_late_and_repeats_move_on(cfg):
    first = datetime(2026, 11, 13, 9, 0, tzinfo=UTC)
    sub = dict(
        submitted_utc=datetime(2026, 11, 12, 14, 30, tzinfo=UTC), submitted_by="P. Costa", what_sent="data"
    )
    due, status, kept = deadline_state(first, 7, [sub], NOON, cfg)
    assert due == datetime(2026, 11, 20, 9, 0, tzinfo=UTC) and status == DUE_SOON and kept[0].on_time
    late = {**sub, "submitted_utc": datetime(2026, 11, 14, 8, 0, tzinfo=UTC)}
    assert deadline_state(first, None, [late], NOON, cfg)[1] == LATE
    assert deadline_state(first, None, [sub], NOON, cfg)[1] == SUBMITTED
    assert deadline_state(first, None, [], NOON, cfg)[1] == OVERDUE
    assert deadline_state(datetime(2026, 11, 25, tzinfo=UTC), None, [], NOON, cfg)[1] == OPEN


def test_r_cr_8_stored_in_utc_shown_in_brussels_time_summer_and_winter(cfg):
    assert local_to_utc("2027-07-01T16:00", cfg) == datetime(2027, 7, 1, 14, 0, tzinfo=UTC)  # UTC+2
    assert local_to_utc("2026-11-20T10:00", cfg) == datetime(2026, 11, 20, 9, 0, tzinfo=UTC)  # UTC+1
    assert convert_value("due_utc", "2026-11-20T09:00Z") == datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
    with pytest.raises(ValueError):
        convert_value("due_utc", "next Friday")


def test_the_board_counts_from_noon_on_a_demo_date_and_from_now_today(cfg):
    assert now_for(AS_OF, cfg, real_now=datetime(2026, 11, 20, 8, 0, tzinfo=UTC)) == NOON
    today = datetime(2026, 11, 19, 15, 30, tzinfo=UTC)
    assert now_for(AS_OF, cfg, real_now=today) == today


def test_alpenrose_ca01_g15_deadlines(ds, cfg):
    (v,) = action_views(ds, NOON, cfg)
    assert v.active and v.groups == ["G15"] and not v.needs_review
    assert v.forecast_months[0] == "2026-12" and v.forecast_months[-1] == "2027-05"
    by_id = {d.deadline_id: d for d in v.deadlines}
    assert by_id["D1"].status == DUE_SOON and round(by_id["D1"].hours_left) == 22
    assert by_id["D1"].due_local == "20 Nov 2026, 10:00 Brussels time" and len(by_id["D1"].submissions) == 1
    assert by_id["PMS"].fixed and by_id["PMS"].status == OPEN
    tasks = [t for t in task_list([], [], [], [], {}, {}, crisis=[v]) if t.kind == "crisis"]
    assert len(tasks) == 3 and all(t.priority == "urgent" and t.link == "/crisis" for t in tasks)


# ---- through the API ------------------------------------------------------------------------------

pytest.importorskip("fastapi", reason="install with pip install -e '.[api]'")
from fastapi.testclient import TestClient  # noqa: E402

from api.main import create_app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app("sqlite://"))


@pytest.fixture(scope="module")
def dsid(client):
    return client.get("/datasets").json()[0]["id"]


def test_api_board_badge_and_tasks(client, dsid):
    b = client.get(f"/datasets/{dsid}/crisis").json()
    assert b["now_local"] == "19 Nov 2026, 12:00 Brussels time"
    assert [p["group_id"] for p in b["products"]] == ["G15"]
    assert b["products"][0]["missing"] == [
        "G15: Crisis list CL-05: minimum stock level missing and not justified"
    ]
    rows = {r["group"]: r for r in client.get(f"/datasets/{dsid}/portfolio").json()["rows"]}
    assert rows["G15"]["crisis"] and not rows["G01"]["crisis"]
    assert client.get(f"/datasets/{dsid}/groups/G15").json()["crisis_actions"] == [
        "Respiratory season 2026 (fictional)"
    ]
    kinds = [t["kind"] for t in client.get(f"/datasets/{dsid}/tasks").json()["tasks"]]
    assert kinds.count("crisis") == 3


def test_api_only_the_spp_coordinator_records_actions_and_deadlines_come_from_the_request(client, dsid):
    people = {p["name"]: p for p in client.get(f"/datasets/{dsid}/people").json()}
    body = dict(
        name="MSSG survey (fictional)",
        action_type="MSSG-led preparedness",
        legal_basis="Regulation (EU) 2022/123",
        reference="MSSG/TEST/1",
        launched_on="2026-11-18",
        reporting_start_month="2027-01",
        product_group_ids=["G09"],
    )
    novak = {"X-Person": str(people["S. Novak"]["id"]), "X-User": "S. Novak"}
    assert (
        client.post(
            f"/datasets/{dsid}/crisis-actions", json={**body, "user": "S. Novak"}, headers=novak
        ).status_code
        == 403
    )
    costa = {"X-Person": str(people["P. Costa"]["id"]), "X-User": "P. Costa"}
    made = client.post(f"/datasets/{dsid}/crisis-actions", json={**body, "user": "P. Costa"}, headers=costa)
    assert made.status_code == 201 and made.json()["action_id"] == "CA02"
    assert (
        client.post(
            f"/datasets/{dsid}/crisis-actions", json={**body, "reference": " ", "user": "P. Costa"}
        ).status_code
        == 422
    )
    v = next(a for a in client.get(f"/datasets/{dsid}/crisis").json()["actions"] if a["action_id"] == "CA02")
    assert v["needs_review"] and [d["deadline_id"] for d in v["deadlines"]] == ["PMS"]
    g09 = next(
        r
        for r in client.get(f"/datasets/{dsid}/tables/crisis_list_info").json()
        if r["product_group_id"] == "G09"
    )
    assert g09["crisis_list"] == "MSSG survey (fictional)"  # a row to fill CL-01 to CL-05 in

    dl = dict(
        what="Availability data",
        due_local="2026-11-21T16:00",
        source_reference="MSSG/TEST/1 §2",
        user="P. Costa",
    )
    assert (
        client.post(f"/datasets/{dsid}/crisis-actions/CA02/deadlines", json=dl, headers=costa).status_code
        == 201
    )
    v = next(a for a in client.get(f"/datasets/{dsid}/crisis").json()["actions"] if a["action_id"] == "CA02")
    d1 = next(d for d in v["deadlines"] if d["deadline_id"] == "D1")
    assert not v["needs_review"] and d1["due_utc"].startswith("2026-11-21T15:00") and d1["status"] == "open"
    sent = client.post(
        f"/datasets/{dsid}/crisis-actions/CA02/deadlines/D1/submit",
        json={"what_sent": "ESMP upload", "user": "P. Costa"},
        headers=costa,
    )
    assert sent.status_code == 201
    v = next(a for a in client.get(f"/datasets/{dsid}/crisis").json()["actions"] if a["action_id"] == "CA02")
    d1 = next(d for d in v["deadlines"] if d["deadline_id"] == "D1")
    assert d1["status"] == "submitted" and d1["submissions"][0]["submitted_by"] == "P. Costa"


def test_d8_a_rehearsal_runs_on_a_copy_end_to_end(client, dsid):
    before = len(client.get(f"/datasets/{dsid}/crisis").json()["actions"])
    r = client.post(f"/datasets/{dsid}/crisis-rehearsal", json={"user": "Tester"})
    assert r.status_code == 201
    copy_id = r.json()["dataset_id"]
    assert r.json()["name"].startswith("Crisis rehearsal")
    b = client.get(f"/datasets/{copy_id}/crisis").json()
    rehearsal = next(a for a in b["actions"] if a["rehearsal"])
    assert rehearsal["groups"] == ["G01", "G02", "G05"]  # the first three HIGH products
    d1 = next(d for d in rehearsal["deadlines"] if d["deadline_id"] == "D1")
    assert d1["due_local"] == "21 Nov 2026, 16:00 Brussels time" and d1["status"] == "open"
    blocked = {p["group_id"]: p["missing"] for p in b["products"]}
    assert all(any("Crisis list" in m for m in blocked[g]) for g in ("G01", "G02", "G05"))
    # fill G01's crisis-list block: its crisis items are gone from what it lacks
    for column, value in [
        ("production_capacity", "1 M/month"),
        ("supply_capacity", "0.8 M/month"),
        ("alternative_fp_sites", "S03"),
        ("alternative_api_sites", "S20"),
        ("minimum_stock_level", "3 months"),
    ]:
        ok = client.patch(
            f"/datasets/{copy_id}/records",
            json={
                "table": "crisis_list_info",
                "row_key": "G01",
                "field": column,
                "value": value,
                "user": "Tester",
            },
        )
        assert ok.status_code == 200
    b = client.get(f"/datasets/{copy_id}/crisis").json()
    g01 = next(p for p in b["products"] if p["group_id"] == "G01")
    assert not any("Crisis list" in m for m in g01["missing"])
    assert (
        len(client.get(f"/datasets/{dsid}/crisis").json()["actions"]) == before
    )  # the real data is untouched
