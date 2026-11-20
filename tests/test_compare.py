"""Compare two datasets (PLAN.md step 38)."""

import pytest

USER = "tester"


@pytest.fixture()
def client():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    return TestClient(create_app("sqlite://"))


def copy(client, name):
    return client.post("/datasets/1/copy", json={"name": name, "user": USER}).json()["id"]


def test_a_copy_has_no_differences(client):
    body = client.get("/compare", params={"a": 1, "b": copy(client, "Same")}).json()
    assert len(body["groups"]) == 21 and body["differences"] == []
    assert not any(g["class_changed"] for g in body["groups"])


def test_removing_a_site_in_the_scenario_shows_the_class_change_and_why(client):
    # Removing S11 from G02's supply chain leaves two amoxicillin API sites: SC-C1 applies (R-SC-1).
    sid = copy(client, "Without S11 for G02")
    client.delete(
        f"/datasets/{sid}/tables/supply_links/rows",
        params={"row_key": "G02 | ActSub | Amoxicillin trihydrate | S11", "user": USER},
    )
    body = client.get("/compare", params={"a": 1, "b": sid}).json()
    g02 = next(g for g in body["groups"] if g["group"] == "G02")
    assert g02["differences"] > 0
    items = {(d["area"], d["item"]) for d in body["differences"] if d["group_id"] == "G02"}
    assert ("sites", "ActSub | Amoxicillin trihydrate | S11") in items
    assert ("scores", "sc_c1") in items
    assert all(d["group_id"] == "G02" for d in body["differences"])  # nothing else moved


def test_groups_in_only_one_dataset_are_shown(client):
    sid = client.post("/datasets", json={"name": "Blank", "user": USER}).json()["id"]
    client.post(
        f"/datasets/{sid}/tables/product_groups/rows",
        json={"values": {"product_group_id": "Q01", "inn": "Testolol"}, "user": USER},
    )
    body = client.get("/compare", params={"a": 1, "b": sid}).json()
    q01 = next(g for g in body["groups"] if g["group"] == "Q01")
    assert (q01["in_a"], q01["in_b"], q01["a_final_class"]) == (False, True, None)
    g01 = next(g for g in body["groups"] if g["group"] == "G01")
    assert (g01["in_a"], g01["in_b"], g01["class_changed"]) == (True, False, True)
    assert client.get("/compare", params={"a": 1, "b": 999}).status_code == 404
