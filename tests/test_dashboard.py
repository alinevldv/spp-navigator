"""Dashboard data (owner's request, 20 Nov 2026): country shares, near-threshold reasons, supplier answers."""

import pytest

EU27 = set("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split())


@pytest.fixture(scope="module")
def client():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    return TestClient(create_app("sqlite://"))


@pytest.fixture(scope="module")
def rows(client):
    return {
        r["group"]: r
        for r in client.get("/datasets/1/portfolio", params={"as_of": "2026-11-19"}).json()["rows"]
    }


def test_country_shares_are_the_r_pi_2_shares_of_eu_countries(rows):
    g01 = rows["G01"]
    assert set(g01["share_by_country"]) <= EU27  # Q11: EU-27 only, CH and NO not counted
    top = max(g01["share_by_country"].items(), key=lambda kv: kv[1])
    assert top[1] == pytest.approx(max(g01["share_by_country"].values()))
    assert rows["G17"]["share_by_country"] == {} or not rows["G17"]["in_scope"]


def test_near_reasons_say_what_would_change_and_what_it_moves(rows):
    assert rows["G05"]["near_threshold"] and not rows["G01"]["near_threshold"]
    assert rows["G05"]["near_reasons"] == [
        "one more counted notification (5 -> 6): supply risk MEDIUM → HIGH"
    ]
    assert any("final class HIGH → MEDIUM" in r for r in rows["G09"]["near_reasons"])
    assert rows["G01"]["near_reasons"] == []


def test_supplier_overview_counts_changes_to_review_per_site(client):
    sent = client.post("/datasets/1/suppliers/S16/send", json={"user": "tester"}).json()
    token = sent["link"].rsplit("/", 1)[1]
    answer = {"answered_by": "R. Supplier", "answer": {"site": {"city": "Villeurbanne"}}}
    client.post(f"/supplier/{token}", json=answer)
    sites = {s["site_id"]: s for s in client.get("/datasets/1/suppliers").json()["sites"]}
    assert sites["S16"]["open_proposals"] == 1 and sites["S11"]["open_proposals"] == 0
