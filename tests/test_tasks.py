"""My tasks (PLAN.md step 31): one ordered list of what needs someone's action."""

from datetime import date

import pytest

from spp_navigator.early_warning import StockWarning
from spp_navigator.plan_versions import CalendarEntry
from spp_navigator.tasks import SOON, TODO, URGENT, for_role, task_list


def stock(gid, level, cover):
    return StockWarning(gid, f"inn {gid}", "HIGH", 10, 10, cover, 2.0, level, None, {})


def calendar(gid, status, changes=0):
    return CalendarEntry(gid, f"inn {gid}", "HIGH", None, None, date(2026, 12, 1), status, changes)


PORTFOLIO = [
    {"group": "G1", "inn": "Alpha", "needs_review": True, "review_status": "open"},
    {"group": "G2", "inn": "Beta", "needs_review": True, "review_status": "decided"},
    {"group": "G3", "inn": "Gamma", "needs_review": False, "review_status": None},
]


def tasks():
    return task_list(
        portfolio=PORTFOLIO,
        requests=[
            {"status": "open", "authority": "BfArM", "group_ids": ["G1"], "hours_left": 30.4},
            {"status": "submitted", "authority": "ANSM", "group_ids": ["G2"], "hours_left": 0},
        ],
        stock=[stock("G1", "red", 0.5), stock("G2", "amber", 1.5), stock("G3", "ok", 4)],
        calendar=[
            calendar("G1", "overdue"),
            calendar("G2", "changed since last plan", 3),
            calendar("G3", "ok"),
        ],
        blockers={"G1": ["M-02: no description", "Section 1: P-05 missing"], "G3": []},
        signoffs={
            "G1": [
                {"section": "Market share", "owner_role": "Commercial Excellence", "signed": False},
                {"section": "Supply chain map", "owner_role": "Supply Chain", "signed": True},
            ]
        },
    )


def test_tasks_gather_every_kind_most_urgent_first():
    found = tasks()
    assert [(t.priority, t.kind) for t in found] == [
        (URGENT, "authority request"),
        (URGENT, "stock"),
        (SOON, "stock"),
        (SOON, "review decision"),
        (SOON, "plan review"),
        (SOON, "plan review"),
        (TODO, "export"),
        (TODO, "sign-off"),
    ]
    assert found[0].detail == "G1: 30 hours left" and found[0].link == "/requests"


def test_tasks_leave_out_what_is_done():
    found = tasks()
    assert not any(t.group_id == "G2" and t.kind == "review decision" for t in found)  # decided
    assert not any("ANSM" in t.title for t in found)  # already submitted
    assert not any(t.group_id == "G3" for t in found)  # stock ok, plan ok, nothing blocked
    assert not any("Supply chain map" in t.title for t in found)  # signed


def test_tasks_explain_themselves_and_link_to_where_they_are_done():
    by_kind = {t.kind: t for t in tasks()}
    assert by_kind["export"].detail == "M-02: no description (+1 more)"
    assert by_kind["export"].link == "/plan?group=G1"
    assert by_kind["review decision"].link == "/groups/G1"
    assert by_kind["sign-off"].owner_role == "Commercial Excellence"


def test_role_filter_keeps_that_roles_tasks_and_shared_ones():
    found = tasks()
    assert len(for_role(found, "")) == len(found)
    assert not any(t.kind == "sign-off" for t in for_role(found, "Supply Chain"))
    assert any(t.kind == "sign-off" for t in for_role(found, "Commercial Excellence"))
    assert any(t.kind == "authority request" for t in for_role(found, "Supply Chain"))


def test_api_tasks_on_alpenrose():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    body = client.get("/datasets/1/tasks", params={"as_of": "2026-11-19"}).json()
    assert body["roles"] == [
        "Commercial Excellence",
        "Quality Assurance",
        "Regulatory Affairs",
        "Supply Chain",
    ]
    first = body["tasks"][0]
    assert (first["priority"], first["group_id"]) == ("urgent", "G01")  # G01 has 0.6 months of stock
    assert any(t["kind"] == "review decision" and t["group_id"] == "G11" for t in body["tasks"])  # Q2 case
    qa = client.get("/datasets/1/tasks", params={"role": "Quality Assurance"}).json()["tasks"]
    assert {t["owner_role"] for t in qa} <= {"", "Quality Assurance"}
