"""Managing datasets (PLAN.md step 32): rename, copy, delete, download as CSV, import CSV files."""

import io
import zipfile

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator import database as db
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details

USER = "tester"


@pytest.fixture(scope="module")
def union_list():
    return load_union_list_details(UNION_LIST)


@pytest.fixture()
def engine():
    return db.connect("sqlite://")


@pytest.fixture()
def alpenrose(engine):
    return db.import_csv_folder(engine, "Alpenrose", ALPENROSE, USER)


def test_rename_is_unique_and_logged(engine, alpenrose):
    other = db.create_empty_dataset(engine, "Other", USER)
    with pytest.raises(ValueError, match="already exists"):
        db.rename_dataset(engine, other, "Alpenrose", USER)
    with pytest.raises(ValueError, match="name"):
        db.rename_dataset(engine, other, " ", USER)
    db.rename_dataset(engine, other, "Testco", USER)
    assert [d["name"] for d in db.list_datasets(engine)] == ["Alpenrose", "Testco"]
    last = db.change_history(engine, other)[0]
    assert (last["action"], last["old"], last["new"]) == ("rename", "Other", "Testco")


def test_copy_gives_the_same_scores_and_is_independent(engine, alpenrose, cfg, union_list):
    db.sign_off(engine, alpenrose, "G01", "Market share", USER, cfg)
    copy = db.copy_dataset(engine, alpenrose, "Alpenrose scenario", USER)
    original, copied = db.load_from_db(engine, alpenrose), db.load_from_db(engine, copy)
    assert copied.tables == original.tables  # same rows, sign-offs included
    a = assess_dataset(original, union_list, cfg, AS_OF)
    b = assess_dataset(copied, union_list, cfg, AS_OF)
    assert {g: r.get("final_class") for g, r in a.items()} == {g: r.get("final_class") for g, r in b.items()}
    assert db.change_history(engine, copy)[0]["detail"] == "copied from 'Alpenrose'"

    db.update_value(engine, copy, "sites", "S11", "country", "IN", USER, cfg)  # change the copy only
    assert (
        next(s for s in db.load_from_db(engine, alpenrose).sites if s["site_id"] == "S11")["country"] == "CN"
    )
    with pytest.raises(KeyError):
        db.copy_dataset(engine, 999, "Ghost copy", USER)
    assert "Ghost copy" not in [d["name"] for d in db.list_datasets(engine)]


def test_delete_removes_the_dataset_and_everything_stored_with_it(engine, alpenrose, cfg):
    keep = db.copy_dataset(engine, alpenrose, "Keep", USER)
    db.sign_off(engine, alpenrose, "G01", "Market share", USER, cfg)
    db.delete_dataset(engine, alpenrose)
    assert [d["name"] for d in db.list_datasets(engine)] == ["Keep"]
    assert db.rows_for_editing(engine, alpenrose, "sites") == []
    assert db.change_history(engine, alpenrose) == []
    assert len(db.rows_for_editing(engine, keep, "sites")) > 0
    with pytest.raises(KeyError):
        db.delete_dataset(engine, alpenrose)


def test_csv_download_imports_back_to_the_same_data(engine, alpenrose):
    files = db.dataset_csv_files(engine, alpenrose)
    assert (
        files["products.csv"].splitlines()[0]
        == (ALPENROSE / "products.csv").read_text(encoding="utf-8").splitlines()[0]
    )
    again = db.import_csv_texts(engine, "Round trip", files, USER)
    assert db.load_from_db(engine, again).tables == db.load_from_db(engine, alpenrose).tables


def test_empty_dataset_downloads_every_table_with_headers(engine):
    blank = db.create_empty_dataset(engine, "Blank", USER)
    files = db.dataset_csv_files(engine, blank)
    assert files["sites.csv"] == "site_id,name,city,country,role,relationship,gmp_status\n"
    assert "expected_results.csv" not in files


def test_api_manage_datasets():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    copy = client.post("/datasets/1/copy", json={"name": "Scenario", "user": USER})
    assert copy.status_code == 201
    cid = copy.json()["id"]
    assert (
        client.patch(f"/datasets/{cid}", json={"name": "Scenario 2027", "user": USER}).json()["name"]
        == "Scenario 2027"
    )

    zipped = client.get(f"/datasets/{cid}/csv")
    assert zipped.headers["content-disposition"] == 'attachment; filename="Scenario_2027.zip"'
    files = {
        n: zipfile.ZipFile(io.BytesIO(zipped.content)).read(n).decode()
        for n in zipfile.ZipFile(io.BytesIO(zipped.content)).namelist()
    }
    imported = client.post("/datasets/import", json={"name": "From files", "user": USER, "files": files})
    assert imported.status_code == 201
    iid = imported.json()["id"]
    rows = client.get(f"/datasets/{iid}/portfolio").json()["rows"]
    assert len(rows) == 21
    assert (
        client.post(
            "/datasets/import", json={"name": "x", "user": USER, "files": {"a.txt": "hi"}}
        ).status_code
        == 422
    )

    assert client.delete(f"/datasets/{cid}", params={"confirm_name": "wrong"}).status_code == 422
    assert client.delete(f"/datasets/{cid}", params={"confirm_name": "Scenario 2027"}).status_code == 204
    assert client.get(f"/datasets/{cid}/portfolio").status_code == 404


def test_imported_files_may_leave_columns_out(engine, cfg, union_list):
    files = {
        "product_groups.csv": "product_group_id,inn\nQ01,Testolol\n",
        "products.csv": "product_id,product_group_id,legal_status_by_country\nX1,Q01,DE:Rx\n",
    }
    did = db.import_csv_texts(engine, "Partial", files, USER)
    ds = db.load_from_db(engine, did)
    assert ds.products[0]["rim_product_code"] == ""
    assert assess_dataset(ds, union_list, cfg, AS_OF)["Q01"]["in_scope"]
