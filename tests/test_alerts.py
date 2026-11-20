"""Alerts and watchlists (PLAN.md step 50): digests of what is new for each person."""

from datetime import datetime, timedelta

import pytest

from spp_navigator.alerts import digest, email_text, is_due, matches, task_key
from spp_navigator.tasks import SOON, TODO, URGENT, Task


def task(priority, kind, gid="", title="x", role=""):
    return Task(priority, kind, gid, title, "detail", role, f"/groups/{gid}" if gid else "/tasks")


TASKS = [
    task(URGENT, "stock", "G01", "Stock below one month: Amoxicillin"),
    task(SOON, "review decision", "G11", "Decide the open review case: Ibuprofen"),
    task(TODO, "sign-off", "G01", "Sign off Market share: Amoxicillin", "Commercial Excellence"),
    task(TODO, "sign-off", "G01", "Sign off Supply chain map: Amoxicillin", "Supply Chain"),
    task(URGENT, "risk event", "", "Risk event RE02"),
]


def test_role_priority_product_and_kind_filters():
    supply = {"role": "Supply Chain", "min_priority": TODO}
    assert [t.title for t in digest(supply, TASKS).matching if t.kind == "sign-off"] == [
        "Sign off Supply chain map: Amoxicillin"
    ]
    assert not matches({"min_priority": SOON}, TASKS[2])  # to-dos left out
    g01 = {"products": ["G01"], "min_priority": TODO}
    assert {t.group_id for t in digest(g01, TASKS).matching} == {"G01"}  # the event (no product) is left out
    g01_events = {"products": ["G01"], "kinds": ["stock", "risk event"], "min_priority": TODO}
    assert {t.kind for t in digest(g01_events, TASKS).matching} == {"stock", "risk event"}


def test_only_new_tasks_go_into_a_digest():
    w = {"min_priority": URGENT, "seen": [task_key(TASKS[0])]}
    assert [t.title for t in digest(w, TASKS).new] == ["Risk event RE02"]


def test_due_daily_or_weekly():
    now = datetime(2026, 11, 20, 8, 0)
    assert is_due({"frequency": "daily", "last_sent_at": None}, now)
    assert not is_due({"frequency": "daily", "last_sent_at": now - timedelta(hours=5)}, now)
    assert is_due({"frequency": "daily", "last_sent_at": now - timedelta(hours=24)}, now)
    assert not is_due({"frequency": "weekly", "last_sent_at": now - timedelta(days=3)}, now)


def test_digest_email_lists_new_items_with_links():
    d = digest({"min_priority": URGENT}, TASKS)
    subject, body = email_text({"name": "M. Keller"}, d, "Alpenrose", "http://app")
    assert subject == "SPP Navigator: 2 new item(s) for you, 2 urgent"
    assert "http://app/groups/G01" in body and "Fictional data" in body


def test_api_watcher_preview_send_and_nothing_new_the_second_time():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    w = client.post(
        "/datasets/1/watchers",
        json={
            "name": "Supply lead",
            "email": "lead@alpenrose.example",
            "user": "t",
            "role": "Supply Chain",
            "min_priority": "soon",
        },
    ).json()
    preview = client.get(f"/datasets/1/watchers/{w['id']}/preview").json()
    assert preview["due"] and any(
        t["title"].startswith("Stock below one month: Amoxicillin") for t in preview["new"]
    )
    assert client.post("/datasets/1/alerts/run", json={"watcher_id": w["id"]}).json() == {"sent": 1}
    mail = client.get("/datasets/1/outbox").json()[0]
    assert mail["kind"] == "alert" and mail["to_address"] == "lead@alpenrose.example"
    assert client.get(f"/datasets/1/watchers/{w['id']}/preview").json()["new"] == []
    assert client.post("/datasets/1/alerts/run", json={"watcher_id": w["id"]}).json() == {
        "sent": 0
    }  # nothing new
    assert (
        client.post(
            "/datasets/1/watchers", json={"name": "x", "email": "no-at-sign", "user": "t"}
        ).status_code
        == 422
    )
