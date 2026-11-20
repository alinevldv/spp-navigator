"""Roles and demo sign-in (PLAN.md step 52, company policy R-RO-1 to R-RO-9)."""

import pytest

from spp_navigator.config import load_config
from spp_navigator.roles import DEMO_PEOPLE, ROLES, TEST_ROLES, allowed, four_eyes_problem, who_edits

pytest.importorskip("fastapi", reason="install with pip install -e '.[api]'")
from fastapi.testclient import TestClient  # noqa: E402

from api.main import create_app  # noqa: E402

CFG = load_config()


def test_r_ro_2_area_roles_change_only_their_own_tables():
    assert allowed(["Regulatory Affairs"], "edit:products", CFG) == (True, "")
    ok, why = allowed(["Regulatory Affairs"], "edit:supply_links", CFG)
    assert not ok and why == "Only Supply Chain can change supply links."
    assert who_edits("data_gaps", CFG) == ["Quality Assurance", "SPP coordinator"]


def test_r_ro_3_sign_off_only_your_own_section():
    assert allowed(["Supply Chain"], "signoff:Supply chain map", CFG)[0]
    ok, why = allowed(["Supply Chain"], "signoff:Product details", CFG)
    assert not ok and "Regulatory Affairs" in why


def test_r_ro_5_to_r_ro_9_single_duties():
    assert allowed(["Reviewer"], "decide_review", CFG)[0]
    assert not allowed(["Quality Assurance"], "decide_review", CFG)[0]
    assert allowed(["SPP coordinator"], "requests", CFG)[0]
    assert allowed(["Administrator"], "admin", CFG)[0]
    assert not allowed(["Administrator"], "edit:products", CFG)[0]  # R-RO-7: changes no company data
    assert allowed(["Senior management"], "oversight", CFG)[0]


def test_viewer_changes_nothing_and_the_test_user_holds_every_other_role():
    assert not allowed(["Viewer"], "work", CFG)[0]
    assert set(TEST_ROLES) == set(ROLES) - {"Viewer"}
    assert all(
        allowed(TEST_ROLES, f"edit:{t}", CFG)[0] for tables in CFG["roles"]["areas"].values() for t in tables
    )


def test_r_ro_4_four_eyes():
    assert four_eyes_problem("A", {"A"})
    assert four_eyes_problem("A", {"A", "B"}) is None
    assert four_eyes_problem("A", {"B"}) is None
    assert four_eyes_problem("A", set()) is None  # nothing changed: a re-confirmation


def test_demo_people_are_fictional():
    assert all(email.endswith("@company.example") for _, email, _ in DEMO_PEOPLE)
    assert all(set(roles) <= set(ROLES) for _, _, roles in DEMO_PEOPLE)


# ---- through the API ------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app("sqlite://"))


@pytest.fixture(scope="module")
def ds(client):
    return client.get("/datasets").json()[0]["id"]


@pytest.fixture(scope="module")
def people(client, ds):
    return {p["name"]: p for p in client.get(f"/datasets/{ds}/people").json()}


def as_person(p: dict) -> dict:
    return {"X-Person": str(p["id"]), "X-User": p["name"]}


def edit(client, ds, headers, user, table="products", field="trade_name", value="Renamed"):
    rk = next(r["row_key"] for r in client.get(f"/datasets/{ds}/tables/{table}").json())
    return client.patch(
        f"/datasets/{ds}/records",
        json={"table": table, "row_key": rk, "field": field, "value": value, "user": user},
        headers=headers,
    )


def test_people_are_created_once_with_their_roles(client, ds, people):
    assert len(people) == len(DEMO_PEOPLE) and people["S. Novak"]["roles"] == ["Supply Chain"]
    assert len(client.get(f"/datasets/{ds}/people").json()) == len(DEMO_PEOPLE)
    me = client.get("/me", headers=as_person(people["Q. Lindqvist"])).json()
    assert me == {"name": "Q. Lindqvist", "roles": ["Quality Assurance", "Reviewer"], "signed_in": True}


def test_calls_without_sign_in_stay_trusted(client, ds):
    assert edit(client, ds, {}, "Script").status_code == 200


def test_a_person_may_change_only_their_area(client, ds, people):
    ra, sc = people["R. Weber"], people["S. Novak"]
    assert edit(client, ds, as_person(ra), "R. Weber").status_code == 200
    refused = edit(client, ds, as_person(sc), "S. Novak")
    assert (
        refused.status_code == 403
        and refused.json()["detail"] == "Only Regulatory Affairs can change products."
    )


def test_r_ro_1_changes_are_recorded_under_the_signed_in_name(client, ds, people):
    r = edit(client, ds, as_person(people["R. Weber"]), "Someone else")
    assert r.status_code == 403 and "signed in as R. Weber" in r.json()["detail"]


def test_viewer_may_look_and_calculate_but_not_change(client, ds, people):
    v = as_person(people["V. Silva"])
    assert client.get(f"/datasets/{ds}/portfolio", headers=v).status_code == 200
    r = client.post(f"/datasets/{ds}/requests", json={"user": "V. Silva"}, headers=v)
    assert r.status_code == 403


def test_unknown_or_inactive_sign_in_is_refused(client, ds):
    r = edit(client, ds, {"X-Person": "9999", "X-User": "Nobody"}, "Nobody")
    assert r.status_code == 401


def test_r_ro_4_four_eyes_on_sign_off(client, ds, people):
    qa = as_person(people["Q. Lindqvist"])
    rk = next(
        r["row_key"]
        for r in client.get(f"/datasets/{ds}/tables/management_measures").json()
        if r["product_group_id"] == "G05"
    )
    changed = client.patch(
        f"/datasets/{ds}/records",
        json={
            "table": "management_measures",
            "row_key": rk,
            "field": "description",
            "value": "Checked by QA",
            "user": "Q. Lindqvist",
        },
        headers=qa,
    )
    assert changed.status_code == 200
    body = {"group_id": "G05", "section": "Management measures", "user": "Q. Lindqvist"}
    refused = client.post(f"/datasets/{ds}/signoffs", json=body, headers=qa)
    assert refused.status_code == 403 and refused.json()["detail"].startswith("Four eyes")
    # the test user (every role, own name) is someone else, so may sign it off
    signed = client.post(
        f"/datasets/{ds}/signoffs",
        json={**body, "user": "Tester"},
        headers={"X-Person": "test", "X-User": "Tester"},
    )
    assert signed.status_code == 201


def test_r_ro_7_r_ro_8_only_the_administrator_manages_people_and_it_is_logged(client, ds, people):
    body = {
        "name": "N. Example",
        "email": "n.example@company.example",
        "roles": ["Viewer"],
        "user": "A. Hoffmann",
    }
    refused = client.post(
        f"/datasets/{ds}/people", json={**body, "user": "S. Novak"}, headers=as_person(people["S. Novak"])
    )
    assert refused.status_code == 403
    added = client.post(f"/datasets/{ds}/people", json=body, headers=as_person(people["A. Hoffmann"]))
    assert added.status_code == 201
    changed = client.patch(
        f"/datasets/{ds}/people/{added.json()['id']}",
        json={**body, "roles": ["Supply Chain"]},
        headers=as_person(people["A. Hoffmann"]),
    )
    assert changed.json()["roles"] == ["Supply Chain"]
    log = [c for c in client.get(f"/datasets/{ds}/changes").json() if c["action"] == "roles"]
    assert log[0]["new"] == "Supply Chain" and log[0]["old"] == "Viewer"
    bad = client.post(
        f"/datasets/{ds}/people", json={**body, "roles": ["Boss"]}, headers=as_person(people["A. Hoffmann"])
    )
    assert bad.status_code == 422


def test_r_ro_9_oversight_summary_and_acknowledgment(client, ds, people):
    o = client.get(f"/datasets/{ds}/oversight").json()
    assert o["due"] and o["products_in_scope"] == 19 and o["classes"]["HIGH"] == 8
    tasks = client.get(f"/datasets/{ds}/tasks", params={"as_of": "2026-11-19"}).json()
    assert any(t["kind"] == "oversight" for t in tasks["tasks"])
    mb = as_person(people["M. Berg"])
    assert (
        client.post(
            f"/datasets/{ds}/oversight", json={"user": "S. Novak"}, headers=as_person(people["S. Novak"])
        ).status_code
        == 403
    )
    assert client.post(f"/datasets/{ds}/oversight", json={"user": "M. Berg"}, headers=mb).status_code == 201
    o = client.get(f"/datasets/{ds}/oversight").json()
    assert not o["due"] and o["last_by"] == "M. Berg"
