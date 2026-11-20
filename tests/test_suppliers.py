"""Supplier confirmations (PLAN.md step 40)."""

from datetime import date, datetime, timedelta

import pytest
from conftest import ALPENROSE

from spp_navigator import database as db
from spp_navigator.loaders import load_dataset
from spp_navigator.supplier_service import run_round, send_now
from spp_navigator.suppliers import (
    confirmation_form,
    due_actions,
    email_text,
    external_sites,
    proposals_from_answer,
)

USER = "tester"
NOW = datetime(2026, 11, 20, 9, 0)


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


@pytest.fixture()
def engine():
    return db.connect("sqlite://")


@pytest.fixture()
def did(engine):
    return db.import_csv_folder(engine, "Alpenrose", ALPENROSE, USER)


def request(site_id, status="open", created=NOW, reminders=0, answered=None, rid=1):
    return {
        "id": rid,
        "site_id": site_id,
        "status": status,
        "created_at": created,
        "last_reminder_at": None,
        "reminders_sent": reminders,
        "answered_at": answered,
        "due_on": (created + timedelta(days=14)).date(),
    }


def test_every_external_site_has_a_fictional_contact(ds):
    sites = external_sites(ds)
    assert "S01" not in {s["site_id"] for s in sites}  # own plant: nobody to ask
    assert all(s["contact"] and s["contact"]["email"].endswith(".example") for s in sites)


def test_due_actions_new_reminder_and_expiry(ds, cfg):
    today = NOW.date()
    assert {a.kind for a in due_actions(ds, [], today, cfg)} == {"new"}
    assert len(due_actions(ds, [], today, cfg)) == 28
    recent = [request("S11", "answered", NOW - timedelta(days=100), answered=NOW - timedelta(days=10))]
    assert "S11" not in {a.site_id for a in due_actions(ds, recent, today, cfg)}  # confirmed 10 days ago
    old = [request("S11", "answered", NOW - timedelta(days=200), answered=NOW - timedelta(days=95))]
    assert "S11" in {
        a.site_id for a in due_actions(ds, old, today, cfg) if a.kind == "new"
    }  # interval 90 days

    def action_for(req):
        return next(a for a in due_actions(ds, [req], today, cfg) if a.site_id == "S11")

    assert action_for(request("S11", created=NOW - timedelta(days=8))).kind == "reminder"
    assert action_for(request("S11", created=NOW - timedelta(days=31))).kind == "expire"
    after_two = [request("S11", created=NOW - timedelta(days=20), reminders=2)]
    assert "S11" not in {a.site_id for a in due_actions(ds, after_two, today, cfg)}  # max reminders sent


def test_a_contact_may_set_its_own_interval(ds, cfg):
    import copy

    custom = copy.deepcopy(ds)
    next(c for c in custom.supplier_contacts if c["site_id"] == "S11")["confirm_every_days"] = 30
    answered = [request("S11", "answered", NOW - timedelta(days=60), answered=NOW - timedelta(days=31))]
    assert "S11" in {a.site_id for a in due_actions(custom, answered, NOW.date(), cfg)}


def test_form_lists_what_the_supplier_supplies_and_its_open_issues(ds):
    form = confirmation_form(ds, "S11")
    assert [m["group_id"] for m in form["materials"]] == ["G01", "G02"]
    assert form["materials"][0]["material"] == "Amoxicillin trihydrate"
    assert [i["vulnerability_id"] for i in form["issues"]] == ["V01"]  # V01 names S11 by an alias
    assert form["contact"]["email"].endswith(".example")


def test_unchanged_answer_proposes_nothing(ds):
    form = confirmation_form(ds, "S11")
    answer = {
        "site": dict(form["site"]),
        "materials": {m["row_key"]: m for m in form["materials"]},
        "contact": form["contact"],
    }
    assert proposals_from_answer(form, answer, NOW.date(), 1) == []


def test_answer_differences_become_proposals(ds):
    form = confirmation_form(ds, "S11")
    key = form["materials"][1]["row_key"]
    answer = {
        "site": {"gmp_status": "EU GMP inspected 2026"},
        "materials": {key: {"active": "N", "activation_time_days": "120"}},
        "issues": {"V01": {"status": "mitigated", "mitigation": "Second line qualified"}},
        "new_issue": {"description": "Only one solvent supplier", "type": "V-SINGLE-SUPPLIER"},
        "interruption": {"from": "2027-02-01", "to": "2027-03-15", "root_cause_code": "ManufCapacity"},
        "contact": {"phone": "+00 555 9999"},
    }
    found = proposals_from_answer(form, answer, NOW.date(), 7)
    edits = {(p.table, p.field) for p in found if p.kind == "edit"}
    assert edits == {
        ("sites", "gmp_status"),
        ("supply_links", "active"),
        ("supply_links", "activation_time_days"),
        ("vulnerabilities", "status"),
        ("vulnerabilities", "mitigation"),
        ("supplier_contacts", "phone"),
    }
    new_issues = [p for p in found if p.kind == "add_row"]
    assert [p.row["product_group_id"] for p in new_issues] == ["G01", "G02"]
    events = [p.row for p in found if p.kind == "signal"]
    assert [(e["product_group_id"], e["status"], e["point_in_supply_chain_code"]) for e in events] == [
        ("G01", "Potential", "ActSub"),
        ("G02", "Potential", "ActSub"),
    ]


def test_email_has_the_link_due_date_and_no_real_address(ds):
    site = next(s for s in external_sites(ds) if s["site_id"] == "S11")
    subject, body = email_text(
        "reminder", "Alpenrose", site["contact"], site, "http://x/supplier/abc", date(2026, 12, 4)
    )
    assert subject.startswith("Reminder: Alpenrose") and "2026-12-04" in subject
    assert "http://x/supplier/abc" in body and "Fictional data" in body


def test_round_sends_requests_then_reminders_and_keeps_mail_in_the_outbox(engine, did, cfg):
    ds = db.load_from_db(engine, did)
    assert run_round(engine, did, ds, cfg, NOW, "http://app", USER, "Alpenrose") == {
        "new": 28,
        "reminder": 0,
        "expire": 0,
    }
    assert run_round(engine, did, ds, cfg, NOW, "http://app", USER, "Alpenrose") == {
        "new": 0,
        "reminder": 0,
        "expire": 0,
    }
    later = NOW + timedelta(days=7)
    assert run_round(engine, did, ds, cfg, later, "http://app", USER, "Alpenrose")["reminder"] == 28
    outbox = db.list_outbox(engine, did)
    assert len(outbox) == 56 and {m["delivery"] for m in outbox} == {"kept in outbox (sending is off)"}
    assert outbox[0]["subject"].startswith("Reminder:")


def test_answer_then_accept_and_reject_with_history(engine, did, cfg):
    ds = db.load_from_db(engine, did)
    req = send_now(engine, did, ds, "S11", cfg, NOW, "http://app", USER, "Alpenrose")
    form = confirmation_form(ds, "S11")
    answer = {
        "site": {"gmp_status": "EU GMP inspected 2026"},
        "issues": {"V01": {"status": "mitigated", "mitigation": "x"}},
    }
    rows = [
        {
            "kind": p.kind,
            "table_name": p.table,
            "row_key": p.row_key,
            "field": p.field,
            "old_value": p.old,
            "new_value": p.new,
            "row": p.row,
            "label": p.label,
        }
        for p in proposals_from_answer(form, answer, NOW.date(), req["id"])
    ]
    assert db.save_supplier_answer(engine, req["token"], "Li Wei", answer, rows, NOW) == 3
    with pytest.raises(ValueError, match="answered"):
        db.save_supplier_answer(engine, req["token"], "Li Wei", answer, rows, NOW)

    db.sign_off(engine, did, "G01", "Supply chain map", USER, cfg)
    proposals = db.list_supplier_proposals(engine, did)
    gmp = next(p for p in proposals if p["field"] == "gmp_status")
    db.decide_supplier_proposal(engine, did, gmp["id"], True, "M. Keller", cfg)
    site = next(r for r in db.rows_for_editing(engine, did, "sites") if r["site_id"] == "S11")
    assert site["gmp_status"] == "EU GMP inspected 2026"
    edit = next(c for c in db.change_history(engine, did) if c["action"] == "edit")
    assert edit["user"] == "M. Keller (from supplier S11, Li Wei)"
    assert not any(
        s["product_group_id"] == "G01" and s["section"] == "Supply chain map"
        for s in db.load_from_db(engine, did).signoffs
    )
    status = next(p for p in proposals if p["field"] == "status")
    db.decide_supplier_proposal(engine, did, status["id"], False, "M. Keller", cfg)
    assert (
        next(
            r for r in db.rows_for_editing(engine, did, "vulnerabilities") if r["vulnerability_id"] == "V01"
        )["status"]
        == "open"
    )
    with pytest.raises(ValueError, match="already rejected"):
        db.decide_supplier_proposal(engine, did, status["id"], True, "M. Keller", cfg)


def test_send_now_replaces_an_open_request_and_needs_a_contact(engine, did, cfg):
    ds = db.load_from_db(engine, did)
    first = send_now(engine, did, ds, "S11", cfg, NOW, "http://app", USER, "Alpenrose")
    second = send_now(engine, did, ds, "S11", cfg, NOW, "http://app", USER, "Alpenrose")
    statuses = {r["id"]: r["status"] for r in db.list_supplier_requests(engine, did)}
    assert (statuses[first["id"]], statuses[second["id"]]) == ("expired", "open")
    with pytest.raises(KeyError):
        send_now(engine, did, ds, "S01", cfg, NOW, "http://app", USER, "Alpenrose")  # own plant


def test_api_supplier_flow():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    sent = client.post("/datasets/1/suppliers/S11/send", json={"user": USER}).json()
    token = sent["link"].rsplit("/", 1)[1]
    form = client.get(f"/supplier/{token}").json()
    assert form["status"] == "open" and form["company"] == "Alpenrose Pharma Europe B.V."
    body = {
        "answered_by": "Li Wei",
        "answer": {
            "interruption": {"from": "2027-02-01", "to": "2027-03-15", "root_cause_code": "ManufCapacity"}
        },
    }
    assert client.post(f"/supplier/{token}", json=body).json() == {"proposals": 2, "status": "answered"}
    assert client.post(f"/supplier/{token}", json=body).status_code == 409
    assert client.get("/supplier/not-a-token").status_code == 404

    tasks = client.get("/datasets/1/tasks").json()["tasks"]
    assert any(t["kind"] == "supplier answer" and "S11" in t["title"] for t in tasks)
    proposal = client.get("/datasets/1/supplier-proposals").json()[0]
    accepted = client.post(
        f"/datasets/1/supplier-proposals/{proposal['id']}", json={"accept": True, "user": USER}
    ).json()
    assert accepted["status"] == "accepted"
    events = client.get("/datasets/1/tables/shortage_events", params={"group_id": "G01"}).json()
    assert any(e["status"] == "Potential" and e["event_id"].startswith("SUP-") for e in events)

    assert (
        client.post("/datasets/1/suppliers/programme", json={"enabled": True, "user": USER}).status_code
        == 204
    )
    overview = client.get("/datasets/1/suppliers").json()
    assert overview["enabled"] and not overview["sending_enabled"]
    assert next(s for s in overview["sites"] if s["site_id"] == "S11")["status"] == "confirmed"
