"""Undo a change (PLAN.md step 35): the opposite change is made and logged."""

import pytest
from conftest import ALPENROSE

from spp_navigator import database as db

USER = "tester"


@pytest.fixture()
def engine():
    return db.connect("sqlite://")


@pytest.fixture()
def did(engine):
    return db.import_csv_folder(engine, "Alpenrose", ALPENROSE, USER)


def last(engine, did, action):
    return next(c for c in db.change_history(engine, did) if c["action"] == action)


def site(engine, did, sid):
    return next(r for r in db.rows_for_editing(engine, did, "sites") if r["site_id"] == sid)


def test_undo_an_edit_sets_the_old_value_back_and_logs_it(engine, did, cfg):
    db.update_value(engine, did, "sites", "S11", "city", "Jinan", USER, cfg)
    change = last(engine, did, "edit")
    assert change["can_undo"]
    assert db.undo_change(engine, did, change["id"], USER, cfg) == "sites S11 city set back to 'Zibo'"
    assert site(engine, did, "S11")["city"] == "Zibo"
    history = db.change_history(engine, did)
    assert history[0]["action"] == "undo" and history[1]["action"] == "edit"  # the reversal is an edit too
    again = next(c for c in history if c["id"] == change["id"])
    assert again["undone"] and not again["can_undo"]
    with pytest.raises(ValueError, match="already undone"):
        db.undo_change(engine, did, change["id"], USER, cfg)


def test_undo_is_refused_when_the_value_changed_again(engine, did, cfg):
    db.update_value(engine, did, "sites", "S11", "city", "Jinan", USER, cfg)
    first = last(engine, did, "edit")["id"]
    db.update_value(engine, did, "sites", "S11", "city", "Qingdao", USER, cfg)
    with pytest.raises(ValueError, match="changed again since"):
        db.undo_change(engine, did, first, USER, cfg)


def test_undo_add_and_delete_of_a_row(engine, did, cfg):
    db.add_row(engine, did, "sites", {"site_id": "S99", "name": "New plant"}, USER, cfg)
    db.undo_change(engine, did, last(engine, did, "add_row")["id"], USER, cfg)
    assert not any(r["site_id"] == "S99" for r in db.rows_for_editing(engine, did, "sites"))
    deleted = db.change_history(engine, did)[1]  # the undo deleted it: that delete can be undone too
    assert deleted["action"] == "delete_row" and deleted["can_undo"]
    db.undo_change(engine, did, deleted["id"], USER, cfg)
    assert site(engine, did, "S99")["name"] == "New plant"


def test_undo_a_pasted_block_removes_all_its_rows(engine, did, cfg):
    rows = [(2, {"site_id": "S97", "name": "A"}), (3, {"site_id": "S98", "name": "B"})]
    db.add_rows(engine, did, "sites", rows, USER, cfg, apply=True)
    assert (
        db.undo_change(engine, did, last(engine, did, "add_rows")["id"], USER, cfg)
        == "2 rows removed again from sites"
    )
    assert not any(r["site_id"] in ("S97", "S98") for r in db.rows_for_editing(engine, did, "sites"))


def test_undo_a_pasted_block_is_refused_while_a_row_is_used(engine, did, cfg):
    db.add_rows(engine, did, "sites", [(2, {"site_id": "S97", "name": "A"})], USER, cfg, apply=True)
    block = last(engine, did, "add_rows")["id"]
    db.add_row(engine, did, "site_aliases", {"site_id": "S97", "alias": "Plant A"}, USER, cfg)
    with pytest.raises(ValueError, match="still used"):
        db.undo_change(engine, did, block, USER, cfg)
    assert site(engine, did, "S97")  # nothing removed


def test_undo_a_rename(engine, did, cfg):
    db.rename_dataset(engine, did, "Alpenrose 2027", USER)
    db.undo_change(engine, did, last(engine, did, "rename")["id"], USER, cfg)
    assert db.list_datasets(engine)[0]["name"] == "Alpenrose"


def test_some_changes_cannot_be_undone(engine, did, cfg):
    imported = last(engine, did, "import")
    assert not imported["can_undo"]
    with pytest.raises(ValueError, match="cannot be undone"):
        db.undo_change(engine, did, imported["id"], USER, cfg)
    with pytest.raises(KeyError):
        db.undo_change(engine, did, 99999, USER, cfg)


def test_api_undo():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    client.patch(
        "/datasets/1/records",
        json={"table": "sites", "row_key": "S11", "field": "city", "value": "Jinan", "user": USER},
    )
    change = next(c for c in client.get("/datasets/1/changes").json() if c["action"] == "edit")
    assert change["can_undo"] and change["field"] == "city"
    r = client.post(f"/datasets/1/changes/{change['id']}/undo", json={"user": USER})
    assert r.json() == {"done": "sites S11 city set back to 'Zibo'"}
    assert client.post(f"/datasets/1/changes/{change['id']}/undo", json={"user": USER}).status_code == 422
