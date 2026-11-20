"""Evidence pack for an inspection (PLAN.md step 37)."""

import csv
import io
import zipfile

import pytest
from conftest import ALPENROSE

from spp_navigator.evidence import related_changes, related_keys
from spp_navigator.loaders import load_dataset


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


def test_related_keys_cover_the_group_its_products_sites_mah_and_procedures(ds):
    keys = related_keys(ds, "G01")
    assert {"G01", "P01", "S01", "S11", "E02"} <= keys
    assert "G02" not in keys and "S05" not in keys  # S05 makes other products


def test_related_changes_keep_only_what_the_plan_uses(ds):
    changes = [
        {"row": "S11", "detail": ""},  # a G01 site
        {"row": "G01 | DE | 2026-09", "detail": ""},  # a G01 market volume
        {"row": "S05", "detail": ""},  # not used by G01
        {"row": "", "detail": "G01 Market share (Commercial Excellence)"},  # a sign-off
        {"row": "", "detail": "G010 something"},  # another group whose ID starts the same
    ]
    assert [c["row"] or c["detail"] for c in related_changes(ds, "G01", changes)] == [
        "S11",
        "G01 | DE | 2026-09",
        "G01 Market share (Commercial Excellence)",
    ]


def unzip(content: bytes) -> dict[str, bytes]:
    z = zipfile.ZipFile(io.BytesIO(content))
    return {name.split("/", 1)[1]: z.read(name) for name in z.namelist()}


def test_api_evidence_pack_for_a_ready_plan_and_a_blocked_one():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    edit = {"table": "sites", "row_key": "S11", "field": "city", "value": "Zibo City", "user": "tester"}
    client.patch("/datasets/1/records", json=edit)
    r = client.get(
        "/datasets/1/groups/G01/evidence-pack", params={"user": "Inspector prep", "as_of": "2026-11-19"}
    )
    assert r.headers["content-disposition"] == 'attachment; filename="evidence_G01_2026-11-19.zip"'
    files = unzip(r.content)
    assert {
        "SPP_G01_2026-11-19.docx",
        "SPP_G01_2026-11-19.pdf",
        "README.txt",
        "scores_and_reasons.csv",
    } <= set(files)
    assert "Final class: HIGH" in files["README.txt"].decode()
    reasons = list(csv.DictReader(io.StringIO(files["scores_and_reasons.csv"].decode())))
    assert {"R-G-1", "R-PI-1", "R-PI-2", "R-FC-1"} <= {row["rule"] for row in reasons}
    changes = list(csv.DictReader(io.StringIO(files["change_history.csv"].decode())))
    assert any(c["row"] == "S11" and c["new"] == "Zibo City" for c in changes)

    blocked = unzip(client.get("/datasets/1/groups/G04/evidence-pack").content)
    assert "export_blocked.txt" in blocked and not any(n.endswith(".pdf") for n in blocked)
    assert "M-02" in blocked["export_blocked.txt"].decode()
