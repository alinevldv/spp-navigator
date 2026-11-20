"""Import inbox (PLAN.md step 47): exports from other systems, previewed, applied only on approval."""

import pytest
from conftest import ALPENROSE

from spp_navigator import database as db
from spp_navigator.import_inbox import (
    ADD,
    CHANGE,
    PROBLEM,
    REMOVE,
    SAME,
    TEMPLATES,
    lookup_tables,
    preview,
    read_file,
)

ERP = (ALPENROSE / "samples" / "erp_stock_report_2026-12-01.csv").read_text(encoding="utf-8")
RIM = (ALPENROSE / "samples" / "rim_product_export.csv").read_text(encoding="utf-8")
USER = "tester"


@pytest.fixture()
def engine():
    return db.connect("sqlite://")


@pytest.fixture()
def did(engine):
    return db.import_csv_folder(engine, "Alpenrose", ALPENROSE, USER)


def run(engine, did, template, text, mode=None):
    profile = dict(TEMPLATES[template])
    if mode:
        profile["mode"] = mode
    raw = {
        t: db.rows_for_editing(engine, did, t)
        for t in ("products", "erp_material_map", "sites", "site_aliases")
    }
    current = db.rows_for_editing(engine, did, profile["table"])
    return preview(profile, text, current, lookup_tables(raw), db.KEY_COLUMNS[profile["table"]])


def test_semicolon_export_is_read_by_its_header():
    header, rows = read_file(ERP)
    assert header[0] == "Material" and rows[0][1]["Plant"] == "AT01" and len(rows) == 10


def test_erp_codes_are_translated_and_problems_explained(engine, did):
    entries, problems = run(engine, did, "erp_stock", ERP)
    assert problems == []
    bad = {e.line: e.problem for e in entries if e.action == PROBLEM}
    assert "retired" in bad["9"] and "no product code" in bad["10"] and "not found" in bad["11"]
    g01 = next(e for e in entries if e.key == "G01 | S30")  # AT01 is S30's ERP plant code
    assert g01.line == "2, 3"  # two ERP materials of one product
    changed = {c["field"]: c["new"] for c in g01.changes}
    assert changed["on_hand_units"] == "10300"  # quantities added up
    assert "avg_monthly_demand_units" not in changed  # 16400 + 12477 = 28877, as before
    assert "safety_stock_target_months" not in changed  # targets are not added up
    assert changed["months_of_cover"] == "0.4"  # derived from stock and demand


def test_regulatory_export_changes_only_what_differs(engine, did):
    entries, _ = run(engine, did, "rim_products", RIM)
    actions = {e.key: e.action for e in entries}
    assert actions == {"P01": SAME, "P02": SAME, "P03": CHANGE}
    p03 = next(e for e in entries if e.key == "P03")
    assert {c["field"] for c in p03.changes} == {"markets", "legal_status_by_country"}


def test_a_profile_that_cannot_read_the_file_says_why(engine, did):
    profile = {
        **TEMPLATES["erp_stock"],
        "mapping": {**TEMPLATES["erp_stock"]["mapping"], "on_hand_units": {"from": "Stock"}},
    }
    _, problems = preview(
        profile, ERP, [], {"erp_to_group": {}, "site_alias": {}}, db.KEY_COLUMNS["stock_positions"]
    )
    assert problems == ["the file has no column 'Stock' (for on_hand_units)"]
    unkeyed = {**TEMPLATES["rim_products"], "mapping": {"trade_name": {"from": "Trade name"}}}
    assert "product_id must be mapped" in preview(unkeyed, RIM, [], {}, ("product_id",))[1][0]


def test_mirror_mode_removes_rows_the_export_no_longer_has(engine, did):
    entries, _ = run(engine, did, "rim_products", RIM, mode="mirror")
    removed = {e.key for e in entries if e.action == REMOVE}
    assert "P04" in removed and "P01" not in removed


def test_apply_logs_each_change_and_can_be_undone(engine, did, cfg):
    entries, _ = run(engine, did, "erp_stock", ERP)
    counts = db.apply_import(engine, did, "stock_positions", entries, f"{USER} (import erp)", cfg)
    assert counts == {"added": 0, "changed": 5, "removed": 0}
    g01 = next(
        r for r in db.rows_for_editing(engine, did, "stock_positions") if r["product_group_id"] == "G01"
    )
    assert g01["on_hand_units"] == "10300"
    edit = next(
        c
        for c in db.change_history(engine, did)
        if c["action"] == "edit" and c["field"] == "on_hand_units" and c["row"] == "G01 | S30"
    )
    assert edit["user"] == "tester (import erp)" and edit["can_undo"]
    assert (
        run(engine, did, "erp_stock", ERP)[0][0].action == PROBLEM
    )  # problems first; the rest is now the same
    assert all(e.action in (SAME, PROBLEM) for e in run(engine, did, "erp_stock", ERP)[0])


def test_new_rows_are_added(engine, did):
    text = RIM + "P99,RIM-P99,Newproduct 5 mg tablets,NL/H/9999/001/DC,DE,DE:Rx\n"
    entries, _ = run(engine, did, "rim_products", text)
    assert next(e for e in entries if e.key == "P99").action == ADD


def test_watched_folder_takes_files_in(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.imports import scan_inbox
    from api.main import create_app

    app = create_app("sqlite://")
    client = TestClient(app)
    profile = client.post("/datasets/1/import-profiles", json={"template": "erp_stock", "user": USER}).json()
    folder = tmp_path / "1"
    folder.mkdir()
    (folder / "erp_stock_2026-12.csv").write_text(ERP, encoding="utf-8")
    (folder / "something_else.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    monkeypatch.setenv("SPP_INBOX_DIR", str(tmp_path))
    assert scan_inbox(app.state.engine) == 1
    assert (folder / "processed" / "erp_stock_2026-12.csv").exists() and (
        folder / "something_else.csv"
    ).exists()
    batches = client.get("/datasets/1/imports").json()
    assert batches[0]["received_via"] == "folder" and batches[0]["profile_id"] == profile["id"]
    assert batches[0]["counts"]["change"] == 5 and batches[0]["counts"]["problem"] == 3

    applied = client.post(f"/datasets/1/imports/{batches[0]['id']}/apply", json={"user": USER}).json()
    assert (
        applied["status"] == "applied" and applied["summary"] == "0 added, 5 changed, 0 removed, 3 left out"
    )
    assert (
        client.post(f"/datasets/1/imports/{batches[0]['id']}/apply", json={"user": USER}).status_code == 409
    )
