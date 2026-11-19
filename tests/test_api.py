"""HTTP API (PLAN.md step 9), tested with FastAPI's test client on an in-memory database."""

import pytest

pytest.importorskip("fastapi", reason="install with pip install -e '.[api]'")
from fastapi.testclient import TestClient  # noqa: E402

from api.main import create_app  # noqa: E402

AS_OF = {"as_of": "2026-11-19"}


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app("sqlite://"))


@pytest.fixture(scope="module")
def dataset_id(client):
    return client.get("/datasets").json()[0]["id"]


def test_health_and_openapi(client):
    assert client.get("/health").json() == {"status": "ok"}
    schema = client.get("/openapi.json").json()
    assert "/datasets/{dataset_id}/portfolio" in schema["paths"]
    assert "PortfolioRow" in schema["components"]["schemas"]


def test_explanations_endpoint(client):
    texts = client.get("/explanations").json()
    assert texts["final_class"]["source"].startswith("R-FC-1")
    assert "80%" in texts["sc_c3"]["text"]


def test_portfolio_summary_and_filters(client, dataset_id):
    p = client.get(f"/datasets/{dataset_id}/portfolio", params=AS_OF).json()
    assert (p["summary"]["HIGH"], p["summary"]["MEDIUM"], p["summary"]["LOW"]) == (8, 8, 3)
    assert len(p["rows"]) == 21 and "MT" in p["countries"]
    high = client.get(f"/datasets/{dataset_id}/portfolio", params={**AS_OF, "final_class": ["HIGH"]}).json()
    assert {r["final_class"] for r in high["rows"]} == {"HIGH"} and len(high["rows"]) == 8


def test_group_result_with_why(client, dataset_id):
    g = client.get(f"/datasets/{dataset_id}/groups/G01", params=AS_OF).json()
    assert (g["pi3"], g["sc_level"], g["final_class"], g["notification_count"]) == ("HIGH", "HIGH", "HIGH", 7)
    assert g["why"]["pi2"]["rule"] == "R-PI-2" and g["why"]["pi2"]["inputs"]["by_country"][
        "PT"
    ] == pytest.approx(55, abs=0.05)
    out = client.get(f"/datasets/{dataset_id}/groups/G17", params=AS_OF).json()
    assert out["in_scope"] is False and out["final_class"] is None


def test_unknown_group_and_dataset_are_404(client, dataset_id):
    assert client.get(f"/datasets/{dataset_id}/groups/G99").status_code == 404
    assert client.get("/datasets/999/portfolio").status_code == 404


def test_details_map_history(client, dataset_id):
    d = client.get(f"/datasets/{dataset_id}/groups/G13/details").json()
    assert len(d["products"]) == 2
    m = client.get(f"/datasets/{dataset_id}/groups/G01/supply-map").json()
    assert m["steps"][0]["sites"][0]["vulnerable"] is True
    h = client.get(f"/datasets/{dataset_id}/groups/G01/shortage-history", params=AS_OF).json()
    sh01 = next(e for e in h if e["event_id"] == "SH01")
    assert sh01["counted_notifications"] == 4 and sh01["start_date"] == "2024-03-04"


def test_data_quality(client, dataset_id):
    q = client.get(f"/datasets/{dataset_id}/data-quality", params=AS_OF).json()
    assert len(q["load_issues"]) == 2 and {b["group"] for b in q["export_blockers"]} == {"G04", "G15"}


def test_export_pdf_and_docx(client, dataset_id):
    r = client.post(
        f"/datasets/{dataset_id}/export", params=AS_OF, json={"group_ids": ["G01"], "format": "pdf"}
    )
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert "SPP_G01" in r.headers["content-disposition"] and float(r.headers["x-export-seconds"]) < 30
    r = client.post(
        f"/datasets/{dataset_id}/export", params=AS_OF, json={"group_ids": ["G20"], "format": "docx"}
    )
    assert r.status_code == 200 and r.content[:2] == b"PK"  # a .docx is a zip file


def test_TC21_export_blocked_returns_422_with_reasons(client, dataset_id):
    r = client.post(f"/datasets/{dataset_id}/export", params=AS_OF, json={"group_ids": ["G04"]})
    assert r.status_code == 422 and any("M-02" in b for b in r.json()["detail"]["blockers"])
    check = client.get(f"/datasets/{dataset_id}/export-check", params={"group_ids": ["G05"]}).json()
    assert check["blockers"] == [] and "G16" in check["shareable_groups"]


def test_what_if_S05(client, dataset_id):
    w = client.post(
        f"/datasets/{dataset_id}/what-if", params=AS_OF, json={"site_id": "S05", "months": 6}
    ).json()
    assert [a["group_id"] for a in w["affected"]] == ["G04", "G12", "G13", "G15"]
    assert next(a for a in w["affected"] if a["group_id"] == "G04")["shortage_expected"] is True
    assert (
        client.post(f"/datasets/{dataset_id}/what-if", json={"site_id": "S99", "months": 6}).status_code
        == 404
    )


def test_review_demo(client, dataset_id):
    r = client.get(f"/datasets/{dataset_id}/review", params=AS_OF).json()
    assert {"SITE_ADDED", "NEW_SHORTAGE", "MARKET_SHARE"} <= {t["code"] for t in r["triggers"]}


def test_edit_signoff_and_history(client, dataset_id):
    rows = client.get(f"/datasets/{dataset_id}/tables/management_measures", params={"group_id": "G04"}).json()
    m02 = next(r for r in rows if r["measure_code"] == "M-02")
    bad = client.patch(
        f"/datasets/{dataset_id}/records",
        json={
            "table": "management_measures",
            "row_key": m02["row_key"],
            "field": "in_place",
            "value": "maybe",
            "user": "API test",
        },
    )
    assert bad.status_code == 422
    ok = client.patch(
        f"/datasets/{dataset_id}/records",
        json={
            "table": "management_measures",
            "row_key": m02["row_key"],
            "field": "procedure_id",
            "value": "PR01",
            "user": "API test",
        },
    )
    assert ok.status_code == 200 and ok.json()["new_value"] == "PR01"
    assert client.get(f"/datasets/{dataset_id}/groups/G04", params=AS_OF).json()["completeness_issues"] == []

    signed = client.post(
        f"/datasets/{dataset_id}/signoffs",
        json={"group_id": "G04", "section": "Management measures", "user": "API test"},
    )
    assert signed.status_code == 201
    status = client.get(f"/datasets/{dataset_id}/groups/G04/signoffs").json()
    assert next(s for s in status if s["section"] == "Management measures")["signed"]
    actions = [c["action"] for c in client.get(f"/datasets/{dataset_id}/changes").json()]
    assert actions[:2] == ["sign_off", "edit"]


def test_streamlit_api_client_reads_the_same_portfolio(client):
    import sys
    from datetime import date
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
    from api_client import fetch_portfolio

    # FastAPI's TestClient is an httpx client, so it stands in for the real server here.
    p = fetch_portfolio(client, "Alpenrose Pharma (fictional)", date(2026, 11, 19))
    assert p["summary"]["in_scope"] == 19 and len(p["rows"]) == 21


def test_openapi_file_is_up_to_date():
    """The web front end generates its types from api/openapi.json; it must match the API."""
    import json
    from pathlib import Path

    saved = json.loads(
        (Path(__file__).resolve().parents[1] / "api" / "openapi.json").read_text(encoding="utf-8")
    )
    assert saved == create_app("sqlite://").openapi(), "run: python -m api.export_openapi"


def test_Q2_review_decision_endpoint():
    c = TestClient(create_app("sqlite://"))
    ds_id = c.get("/datasets").json()[0]["id"]
    url = f"/datasets/{ds_id}/groups/G11/review-decision"
    body = {"decided_level": "HIGH", "reason": "Notifications from one resolved event", "user": "API test"}
    assert c.post(f"/datasets/{ds_id}/groups/G01/review-decision", json=body).status_code == 422
    assert c.post(url, json={**body, "reason": "short"}).status_code == 422
    assert c.post(url, json=body).status_code == 201
    g11 = c.get(f"/datasets/{ds_id}/groups/G11", params=AS_OF).json()
    assert (g11["review_status"], g11["sc_level"], g11["sc_level_computed"]) == ("decided", "HIGH", "MEDIUM")
    row = next(
        r for r in c.get(f"/datasets/{ds_id}/portfolio", params=AS_OF).json()["rows"] if r["group"] == "G11"
    )
    assert row["review_status"] == "decided" and row["needs_review"] is False


def test_plan_sections_and_data_gap_endpoints():
    c = TestClient(create_app("sqlite://"))
    ds_id = c.get("/datasets").json()[0]["id"]
    plan = c.get(f"/datasets/{ds_id}/groups/G15/plan-sections", params=AS_OF).json()
    assert plan["percent"] < 100 and "Crisis-list block" in [s["section"] for s in plan["sections"]]
    gap = {
        "field_id": "CL-05",
        "justification": "Figures not yet released by the CMO",
        "qualitative_risk": "Low: 3 months of stock",
        "user": "API test",
    }
    assert (
        c.post(f"/datasets/{ds_id}/groups/G15/data-gaps", json={**gap, "qualitative_risk": ""}).status_code
        == 422
    )
    assert c.post(f"/datasets/{ds_id}/groups/G15/data-gaps", json=gap).status_code == 201
    assert c.get(f"/datasets/{ds_id}/groups/G15/plan-sections", params=AS_OF).json()["percent"] == 100
    row = next(
        r for r in c.get(f"/datasets/{ds_id}/portfolio", params=AS_OF).json()["rows"] if r["group"] == "G15"
    )
    assert row["completeness_pct"] == 100 and row["completeness_issues"] == 0
    assert c.get(f"/datasets/{ds_id}/groups/G17/plan-sections").status_code == 422


def test_risk_matrix_and_sensitivity_endpoints(client, dataset_id):
    grid = client.get(f"/datasets/{dataset_id}/risk-matrix", params=AS_OF).json()
    assert grid["HIGH"]["HIGH"] == ["G01"]
    changes = client.get(f"/datasets/{dataset_id}/groups/G05/sensitivity", params=AS_OF).json()
    assert changes[0]["driver"] == "notifications" and changes[0]["near"] is True
    rows = {
        r["group"]: r for r in client.get(f"/datasets/{dataset_id}/portfolio", params=AS_OF).json()["rows"]
    }
    assert rows["G05"]["near_threshold"] and not rows["G01"]["near_threshold"]


def test_dependencies_endpoint(client, dataset_id):
    ranked = client.get(f"/datasets/{dataset_id}/dependencies", params=AS_OF).json()
    s11 = next(s for s in ranked if s["site_id"] == "S11")
    assert s11["single_point_groups"] == ["G01"] and s11["groups"] == ["G01", "G02"]


def test_what_if_country_and_demand(client, dataset_id):
    url = f"/datasets/{dataset_id}/what-if"
    cn = client.post(url, params=AS_OF, json={"country": "CN", "months": 3}).json()
    assert [a["group_id"] for a in cn["affected"]] == ["G01", "G02", "G12", "G13", "G16"]
    surge = client.post(url, params=AS_OF, json={"demand_increase_pct": 40, "months": 3}).json()
    assert surge["demand_increase_pct"] == 40 and surge["affected"]
    assert client.post(url, json={"months": 3}).status_code == 422
    assert client.post(url, json={"country": "XX", "months": 3}).status_code == 404


def test_early_warning_endpoint(client, dataset_id):
    w = client.get(f"/datasets/{dataset_id}/early-warning", params=AS_OF).json()
    assert w["stock"][0]["group_id"] == "G01" and w["stock"][0]["level"] == "red"
    assert w["tenders"][0]["meets_stock_obligation"] is False


def test_recovery_endpoint(client, dataset_id):
    r = client.get(f"/datasets/{dataset_id}/groups/G14/recovery").json()
    assert r["options"][0]["activation_days"] == 270


def test_country_endpoint(client, dataset_id):
    mt = client.get(f"/datasets/{dataset_id}/countries/mt", params=AS_OF).json()
    assert next(p for p in mt["products"] if p["group_id"] == "G10")["local_share_above_threshold"]
    assert client.get(f"/datasets/{dataset_id}/countries/XX").status_code == 404


def test_procedure_endpoints():
    c = TestClient(create_app("sqlite://"))
    ds_id = c.get("/datasets").json()[0]["id"]
    lib = {p["procedure_id"]: p for p in c.get(f"/datasets/{ds_id}/procedures").json()}
    assert lib["PR01"]["version"] == "v5" and lib["PR01"]["last_changed"] is None
    r = c.post(f"/datasets/{ds_id}/procedures/PR01/new-version", json={"user": "QA lead"}).json()
    assert (r["old_doc_ref"], r["new_doc_ref"]) == ("SOP-SC-014 v5", "SOP-SC-014 v6") and "G01" in r[
        "groups_to_review"
    ]
    lib = {p["procedure_id"]: p for p in c.get(f"/datasets/{ds_id}/procedures").json()}
    assert lib["PR01"]["version"] == "v6" and lib["PR01"]["last_changed_by"] == "QA lead"
    assert c.post(f"/datasets/{ds_id}/procedures/PR99/new-version", json={"user": "x"}).status_code == 404


def test_plan_version_endpoints():
    c = TestClient(create_app("sqlite://"))
    ds_id = c.get("/datasets").json()[0]["id"]
    assert (
        c.post(
            f"/datasets/{ds_id}/plan-versions", params=AS_OF, json={"group_ids": ["G04"], "user": "RA"}
        ).status_code
        == 422
    )  # export blocked
    saved = c.post(
        f"/datasets/{ds_id}/plan-versions", params=AS_OF, json={"group_ids": ["G01"], "user": "RA"}
    )
    assert saved.status_code == 201
    vid = saved.json()["id"]
    assert c.get(f"/plan-versions/{vid}/file", params={"format": "pdf"}).content.startswith(b"%PDF")
    assert c.get(f"/datasets/{ds_id}/plan-versions/compare", params={**AS_OF, "a": vid}).json() == []
    cal = {e["group_id"]: e for e in c.get(f"/datasets/{ds_id}/review-calendar", params=AS_OF).json()}
    assert cal["G01"]["last_plan_id"] == vid and cal["G02"]["status"] == "no plan stored"


def test_R_G_2_request_blocked_until_fixed_then_submitted_and_stored():
    c = TestClient(create_app("sqlite://"))
    ds_id = c.get("/datasets").json()[0]["id"]
    rid = c.post(
        f"/datasets/{ds_id}/requests",
        json={"authority": "BfArM", "country": "de", "group_ids": ["G04"], "user": "RA"},
    ).json()["id"]
    req = next(r for r in c.get(f"/datasets/{ds_id}/requests", params=AS_OF).json() if r["id"] == rid)
    assert req["status"] == "open" and req["blockers"] == 1 and 47 < req["hours_left"] <= 48
    blocked = c.post(f"/datasets/{ds_id}/requests/{rid}/submit", params=AS_OF, json={"user": "RA"})
    assert blocked.status_code == 422 and "M-02" in blocked.json()["detail"]["blockers"][0]
    row = next(
        r
        for r in c.get(f"/datasets/{ds_id}/tables/management_measures", params={"group_id": "G04"}).json()
        if r["measure_code"] == "M-02"
    )
    c.patch(
        f"/datasets/{ds_id}/records",
        json={
            "table": "management_measures",
            "row_key": row["row_key"],
            "field": "procedure_id",
            "value": "PR01",
            "user": "QA",
        },
    )
    done = c.post(f"/datasets/{ds_id}/requests/{rid}/submit", params=AS_OF, json={"user": "RA"})
    assert done.status_code == 200
    vid = done.json()["plan_version_id"]
    req = next(r for r in c.get(f"/datasets/{ds_id}/requests", params=AS_OF).json() if r["id"] == rid)
    assert req["status"] == "submitted" and req["plan_version_id"] == vid and req["country"] == "DE"
    assert c.get(f"/plan-versions/{vid}/file").content.startswith(b"%PDF")
    assert (
        c.post(f"/datasets/{ds_id}/requests/{rid}/submit", params=AS_OF, json={"user": "RA"}).status_code
        == 409
    )


def test_union_list_upload_impact_activate_and_batch():
    from test_union_updates import modified_union_list

    c = TestClient(create_app("sqlite://"))
    ds_id = c.get("/datasets").json()[0]["id"]
    up = c.post("/union-lists", params={"user": "RA"}, content=modified_union_list())
    assert up.status_code == 201 and up.json()["entries"] == 300 and not up.json()["active"]
    uid = up.json()["id"]
    assert c.post("/union-lists", params={"user": "RA"}, content=b"not an xlsx").status_code == 422
    impact = c.get(f"/datasets/{ds_id}/union-lists/{uid}/impact", params=AS_OF).json()
    assert impact["changes"]["added"] == ["C08CA01"] and {g["group_id"] for g in impact["groups"]} >= {
        "G01",
        "G21",
    }
    assert c.get(f"/datasets/{ds_id}/groups/G21", params=AS_OF).json()["pi1"] == "LOW"
    assert c.post(f"/union-lists/{uid}/activate", json={"user": "RA"}).status_code == 200
    assert c.get(f"/datasets/{ds_id}/groups/G21", params=AS_OF).json()["pi1"] == "HIGH"  # now scored with it
    c.post("/union-lists/0/activate", json={"user": "RA"})  # back to the built-in file
    assert c.get(f"/datasets/{ds_id}/groups/G21", params=AS_OF).json()["pi1"] == "LOW"
    z = c.post(f"/datasets/{ds_id}/batch-export", params=AS_OF, json={"final_class": "HIGH"})
    assert z.status_code == 200 and "G15" in z.headers["x-skipped"] and "G01" in z.headers["x-exported"]


def test_constructor_endpoints():
    c = TestClient(create_app("sqlite://"))
    ds_id = c.get("/datasets").json()[0]["id"]
    start = c.get(f"/datasets/{ds_id}/constructor/G02", params=AS_OF).json()
    assert (
        start["evaluation"]["changes"] == []
        and "V-SINGLE-SUPPLIER" in start["catalog"]["vulnerability_types"]
    )
    chain = start["chain"]
    chain["links"] = [lk for lk in chain["links"] if lk["site_id"] != "S11"]
    ev = c.post(f"/datasets/{ds_id}/constructor/evaluate", params=AS_OF, json={"chain": chain}).json()
    assert ev["after"]["sc_c1"] and not ev["before"]["sc_c1"]
    balanced = c.post(
        "/constructor/rebalance",
        json={"chain": chain, "step_code": "ActSub", "material": "Amoxicillin trihydrate"},
    ).json()
    assert (
        sum(lk["volume_share_pct"] for lk in balanced["links"] if lk["material"] == "Amoxicillin trihydrate")
        > 99.9
    )
    broken = {**balanced, "links": [lk for lk in balanced["links"] if lk["step_code"] != "FinProdMan"]}
    assert (
        c.post(
            f"/datasets/{ds_id}/constructor/apply", params=AS_OF, json={"chain": broken, "user": "SC"}
        ).status_code
        == 422
    )
    wi = c.post(
        f"/datasets/{ds_id}/constructor/whatif",
        params=AS_OF,
        json={"chain": balanced, "site_ids": ["S13"], "months": 3},
    ).json()
    assert wi["affected"][0]["group_id"] == "G02"
    saved = c.post(
        f"/datasets/{ds_id}/constructor/drafts", json={"name": "Drop S11", "chain": balanced, "user": "SC"}
    )
    assert saved.status_code == 201
    assert c.get(f"/datasets/{ds_id}/constructor/G02/drafts").json()[0]["name"] == "Drop S11"
    done = c.post(
        f"/datasets/{ds_id}/constructor/apply",
        params=AS_OF,
        json={"chain": balanced, "user": "SC", "draft_id": saved.json()["id"]},
    )
    assert done.status_code == 200 and any("remove S11" in x for x in done.json()["changes"])
    assert c.get(f"/datasets/{ds_id}/groups/G02", params=AS_OF).json()["sc_c1"] is True
