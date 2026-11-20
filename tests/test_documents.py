"""Supplier documents (PLAN.md step 49): required certificates and agreements, with expiry."""

import base64
import copy
from datetime import date

import pytest
from conftest import ALPENROSE, AS_OF

from spp_navigator.documents import EXPIRED, EXPIRING, MISSING, VALID, document_status
from spp_navigator.loaders import load_dataset


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


def status(ds, cfg, as_of=AS_OF):
    return {s.site_id: {r.doc_type: r for r in s.requirements} for s in document_status(ds, as_of, cfg)}


def test_planted_document_problems(ds, cfg):
    st = status(ds, cfg)
    assert st["S13"]["quality agreement"].status == MISSING
    assert st["S31"]["GMP certificate"].status == EXPIRED
    assert st["S11"]["GMP certificate"].status == EXPIRING  # 31 Dec 2026, within 60 days
    assert (
        st["S30"]["GDP certificate"].status == VALID and "GMP certificate" not in st["S30"]
    )  # logistics: GDP
    assert "S01" not in st  # own plants are not asked for supplier documents
    first = document_status(ds, AS_OF, cfg)[0]
    assert first.worst == MISSING  # problems first


def test_a_renewal_replaces_the_expired_certificate(ds, cfg):
    renewed = copy.deepcopy(ds)
    renewed.tables["supplier_documents"] = renewed.supplier_documents + [
        {
            "site_id": "S31",
            "doc_type": "GMP certificate",
            "reference": "GMP-S31-2026b",
            "issued_on": date(2026, 10, 1),
            "valid_until": date(2029, 10, 1),
            "issued_by": "",
            "note": "",
        }
    ]
    assert status(renewed, cfg)["S31"]["GMP certificate"].reference == "GMP-S31-2026b"


def test_api_documents_tasks_and_a_supplier_upload():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    sites = {s["site_id"]: s for s in client.get("/datasets/1/supplier-documents").json()["sites"]}
    assert sites["S31"]["worst"] in (EXPIRED, MISSING)
    tasks = client.get("/datasets/1/tasks").json()["tasks"]
    assert any(
        t["kind"] == "supplier document" and "S13" in t["title"] and t["owner_role"] == "Quality Assurance"
        for t in tasks
    )

    token = client.post("/datasets/1/suppliers/S13/send", json={"user": "t"}).json()["link"].rsplit("/", 1)[1]
    pdf = b"%PDF-1.4 fictional quality agreement"
    doc = {
        "doc_type": "quality agreement",
        "reference": "QA-S13",
        "issued_on": "2026-11-01",
        "file_name": "qa.pdf",
        "file_base64": base64.b64encode(pdf).decode(),
    }
    r = client.post(f"/supplier/{token}", json={"answered_by": "R. S.", "answer": {"new_documents": [doc]}})
    assert r.json()["proposals"] == 1
    proposal = next(
        p
        for p in client.get("/datasets/1/supplier-proposals").json()
        if p["table_name"] == "supplier_documents"
    )
    client.post(f"/datasets/1/supplier-proposals/{proposal['id']}", json={"accept": True, "user": "QA"})
    docs = {d["row_key"]: d for d in client.get("/datasets/1/supplier-documents").json()["documents"]}
    assert docs["S13 | quality agreement | QA-S13"]["has_file"]
    file = client.get(
        "/datasets/1/supplier-documents/file", params={"row_key": "S13 | quality agreement | QA-S13"}
    )
    assert file.content == pdf and file.headers["content-type"] == "application/pdf"
    sites = {s["site_id"]: s for s in client.get("/datasets/1/supplier-documents").json()["sites"]}
    assert sites["S13"]["worst"] != MISSING


def test_api_company_upload_and_size_limit():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    body = {
        "site_id": "S31",
        "doc_type": "GMP certificate",
        "reference": "GMP-S31-NEW",
        "valid_until": "2029-01-01",
        "user": "QA",
    }
    assert client.post("/datasets/1/supplier-documents", json=body).status_code == 201
    sites = {s["site_id"]: s for s in client.get("/datasets/1/supplier-documents").json()["sites"]}
    gmp = next(r for r in sites["S31"]["requirements"] if r["doc_type"] == "GMP certificate")
    assert gmp["status"] == VALID and gmp["reference"] == "GMP-S31-NEW"
    big = base64.b64encode(b"x" * (6 * 1024 * 1024)).decode()
    too_big = {**body, "reference": "BIG", "file_name": "big.pdf", "file_base64": big}
    assert client.post("/datasets/1/supplier-documents", json=too_big).status_code == 413
    assert EXPIRING  # imported for readers: the four statuses are valid, expiring, expired, missing
