"""Building a dataset from empty in the app (PLAN.md step 28)."""

import csv

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator import database as db
from spp_navigator.company_data import parse_pasted_table, table_specs
from spp_navigator.loaders import TABLE_COLUMNS, load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.views import STEP_NAMES

USER = "tester"


@pytest.fixture(scope="module")
def union_list():
    return load_union_list_details(UNION_LIST)


@pytest.fixture()
def engine():
    return db.connect("sqlite://")


@pytest.fixture()
def blank(engine):
    return db.create_empty_dataset(engine, "Blank company", USER)


def build_small_company(engine, dataset_id, cfg):
    """One MAH, one product group with one Rx product, one plant and one month of market data."""
    add = lambda table, values: db.add_row(engine, dataset_id, table, values, USER, cfg)  # noqa: E731
    add(
        "legal_entities", {"entity_id": "E1", "name": "Testco Pharma B.V.", "role": "EU MAH", "country": "NL"}
    )
    add(
        "product_groups",
        {"product_group_id": "Q01", "inn": "Testolol", "pharmaceutical_form": "Tablet", "atc": "C07ZZ99"},
    )
    add(
        "products",
        {
            "product_id": "X1",
            "product_group_id": "Q01",
            "trade_name": "Testolol 10 mg tablets",
            "inn": "Testolol",
            "atc": "C07ZZ99",
            "pharmaceutical_form": "Tablet",
            "routes": "oral use",
            "markets": "DE; FR",
            "legal_status_by_country": "DE:Rx; FR:Rx",
            "mah_entity_id": "E1",
        },
    )
    add(
        "sites",
        {"site_id": "T1", "name": "Test plant", "city": "Utrecht", "country": "NL", "relationship": "own"},
    )
    add(
        "supply_links",
        {
            "product_group_id": "Q01",
            "step_code": "FinProdMan",
            "material": "Finished product",
            "site_id": "T1",
            "volume_share_pct": "100",
            "approval_status": "approved",
            "active": "Y",
        },
    )
    add(
        "market_volumes",
        {
            "product_group_id": "Q01",
            "country": "DE",
            "month": "2026-09",
            "own_units": "100",
            "total_market_units": "1000",
        },
    )


def test_table_columns_match_the_alpenrose_files():
    files = {p.stem for p in ALPENROSE.glob("*.csv")} - {"expected_results"}
    assert set(TABLE_COLUMNS) == files
    for table, columns in TABLE_COLUMNS.items():
        with open(ALPENROSE / f"{table}.csv", encoding="utf-8-sig") as f:
            assert tuple(next(csv.reader(f))) == columns, table


def test_empty_dataset_has_every_table_and_no_rows(engine, blank, cfg, union_list):
    ds = db.load_from_db(engine, blank)
    assert set(TABLE_COLUMNS) <= set(ds.tables)
    assert all(rows == [] for rows in ds.tables.values())
    assert ds.products == [] and ds.issues == []
    assert assess_dataset(ds, union_list, cfg, AS_OF) == {}
    assert db.change_history(engine, blank)[0]["action"] == "create"


def test_empty_dataset_needs_a_new_name_and_a_user(engine, blank):
    with pytest.raises(ValueError, match="already exists"):
        db.create_empty_dataset(engine, "Blank company", USER)
    with pytest.raises(ValueError, match="name"):
        db.create_empty_dataset(engine, "  ", USER)
    with pytest.raises(ValueError, match="who"):
        db.create_empty_dataset(engine, "Other", "")


def test_csv_dataset_with_a_file_missing_still_has_that_table(tmp_path):
    for name in ("product_groups.csv", "products.csv"):
        (tmp_path / name).write_text((ALPENROSE / name).read_text(encoding="utf-8"), encoding="utf-8")
    ds = load_dataset(tmp_path)
    assert ds.supply_links == [] and len(ds.products) > 0


def test_a_company_built_in_the_app_is_scored(engine, blank, cfg, union_list):
    build_small_company(engine, blank, cfg)
    ds = db.load_from_db(engine, blank)
    assert ds.issues == []
    result = assess_dataset(ds, union_list, cfg, AS_OF)["Q01"]
    assert result["in_scope"]  # R-G-1: prescription-only in DE and FR
    assert result["eu_share_pct"] == pytest.approx(10.0)  # 100 of 1000 units


def test_add_row_checks_identifiers_types_and_duplicates(engine, blank, cfg):
    with pytest.raises(ValueError, match="identifies the row"):
        db.add_row(engine, blank, "sites", {"name": "No ID"}, USER, cfg)
    with pytest.raises(ValueError, match="not a valid number"):
        db.add_row(
            engine, blank, "supply_links",
            {"product_group_id": "Q01", "step_code": "FinProdMan", "material": "FP", "site_id": "T1",
             "volume_share_pct": "half"},
            USER, cfg,
        )  # fmt: skip
    with pytest.raises(KeyError, match="no column"):
        db.add_row(engine, blank, "sites", {"site_id": "T1", "colour": "red"}, USER, cfg)
    with pytest.raises(KeyError, match="Unknown table"):
        db.add_row(engine, blank, "spaceships", {"id": "1"}, USER, cfg)
    with pytest.raises(ValueError, match="who"):
        db.add_row(engine, blank, "sites", {"site_id": "T1"}, "", cfg)
    key, _ = db.add_row(engine, blank, "sites", {"site_id": "T1", "name": "Plant"}, USER, cfg)
    assert key == "T1"
    with pytest.raises(ValueError, match="already has"):
        db.add_row(engine, blank, "sites", {"site_id": "T1"}, USER, cfg)


def test_added_row_has_every_column_is_editable_and_logged(engine, blank, cfg):
    before = db.dataset_version(engine, blank)
    db.add_row(engine, blank, "sites", {"site_id": "T1", "name": "Plant"}, USER, cfg)
    assert db.dataset_version(engine, blank) > before  # cached scores are recalculated
    row = db.rows_for_editing(engine, blank, "sites")[0]
    assert set(row) - {"row_key"} == set(TABLE_COLUMNS["sites"]) and row["city"] == ""
    db.update_value(engine, blank, "sites", "T1", "city", "Utrecht", USER, cfg)
    last = db.change_history(engine, blank)[1]
    assert (last["action"], last["table"], last["row"]) == ("add_row", "sites", "T1")
    assert "name=Plant" in last["detail"]


def test_adding_a_supply_link_clears_the_supply_chain_map_signoff(engine, blank, cfg):
    build_small_company(engine, blank, cfg)
    db.sign_off(engine, blank, "Q01", "Supply chain map", USER, cfg)
    db.sign_off(engine, blank, "Q01", "Market share", USER, cfg)
    _, cleared = db.add_row(
        engine, blank, "supply_links",
        {"product_group_id": "Q01", "step_code": "ActSub", "material": "Testolol", "site_id": "T1",
         "volume_share_pct": "100", "approval_status": "approved", "active": "Y"},
        USER, cfg,
    )  # fmt: skip
    assert [c["section"] for c in cleared] == ["Supply chain map"]


def test_delete_row_is_refused_while_other_rows_use_it(engine, blank, cfg):
    build_small_company(engine, blank, cfg)
    with pytest.raises(ValueError, match="supply_links"):
        db.delete_row(engine, blank, "sites", "T1", USER, cfg)
    with pytest.raises(ValueError, match="products"):
        db.delete_row(engine, blank, "product_groups", "Q01", USER, cfg)
    db.delete_row(engine, blank, "supply_links", "Q01 | FinProdMan | Finished product | T1", USER, cfg)
    db.delete_row(engine, blank, "sites", "T1", USER, cfg)
    assert db.rows_for_editing(engine, blank, "sites") == []
    last = db.change_history(engine, blank)[0]
    assert (last["action"], last["row"]) == ("delete_row", "T1")
    with pytest.raises(KeyError):
        db.delete_row(engine, blank, "sites", "T1", USER, cfg)


def test_table_specs_cover_every_table_once_with_its_columns():
    specs = table_specs(db.KEY_COLUMNS)
    tables = [s["table"] for s in specs]
    assert sorted(tables) == sorted(set(TABLE_COLUMNS) - {"signoffs"})  # sign-offs have their own screen
    by_table = {s["table"]: s for s in specs}
    for table, spec in by_table.items():
        assert tuple(c["name"] for c in spec["columns"]) == TABLE_COLUMNS[table]
    assert tables.index("product_groups") < tables.index("products") < tables.index("pack_sizes")
    cols = {c["name"]: c for c in by_table["supply_links"]["columns"]}
    assert cols["step_code"]["choices"] == list(STEP_NAMES) and cols["step_code"]["key"]
    assert cols["site_id"]["refers_to"] == "sites"
    assert cols["active"]["choices"] == ["Y", "N"] and cols["active"]["kind"] == "Y/N"
    assert cols["volume_share_pct"]["kind"] == "number" and cols["volume_share_pct"]["help"]
    sites = {c["name"]: c for c in by_table["sites"]["columns"]}
    assert sites["site_id"]["refers_to"] is None  # a table's own ID is new, not picked
    events = {c["name"]: c for c in by_table["shortage_events"]["columns"]}
    assert events["status"]["choices"] == ["Potential", "Actual", "Resolved", "No shortage"]  # section 7


def test_api_create_dataset_add_rows_and_score():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    r = client.post("/datasets", json={"name": "Testco", "user": USER})
    assert r.status_code == 201
    did = r.json()["id"]
    assert client.post("/datasets", json={"name": "Testco", "user": USER}).status_code == 422
    assert client.get(f"/datasets/{did}/portfolio").json()["rows"] == []
    assert client.get(f"/datasets/{did}/table-counts").json() == {}
    assert client.get("/datasets/999/table-counts").status_code == 404

    specs = client.get("/table-specs").json()
    assert specs[0]["stage"].startswith("1.")

    def add(table, values):
        return client.post(f"/datasets/{did}/tables/{table}/rows", json={"values": values, "user": USER})

    assert add("product_groups", {"product_group_id": "Q01", "inn": "Testolol"}).status_code == 201
    assert (
        add(
            "products", {"product_id": "X1", "product_group_id": "Q01", "legal_status_by_country": "DE:Rx"}
        ).status_code
        == 201
    )
    assert add("pack_sizes", {"product_id": "X1", "country": "DE", "pack_size": "lots"}).status_code == 422
    assert add("nonsense", {"a": "1"}).status_code == 404
    assert client.get(f"/datasets/{did}/table-counts").json() == {"product_groups": 1, "products": 1}
    rows = client.get(f"/datasets/{did}/portfolio").json()["rows"]
    assert [(r["group"], r["in_scope"]) for r in rows] == [("Q01", True)]

    url = f"/datasets/{did}/tables/product_groups/rows"
    assert (
        client.delete(url, params={"row_key": "Q01", "user": USER}).status_code == 422
    )  # still has a product
    ok = client.delete(f"/datasets/{did}/tables/products/rows", params={"row_key": "X1", "user": USER})
    assert ok.status_code == 200
    assert client.delete(url, params={"row_key": "Q01", "user": USER}).status_code == 200
    assert client.get(f"/datasets/{did}/portfolio").json()["rows"] == []


# ---- step 30: many rows at once ----------------------------------------------------------------

PASTED = (
    "product_group_id\tcountry\tmonth\town_units\ttotal_market_units\n"
    "Q01\tDE\t2026-07\t90\t1000\n"
    "Q01\tDE\t2026-08\tninety\t1000\n"  # not a whole number
    "\n"
    "Q01\tFR\t2026-08\t50\t500\n"
    "Q01\tDE\t2026-07\t1\t2\n"  # repeats line 2
    "Q01\tFR\t2026-09\t1\t2\textra\n"  # one value too many
)


def test_pasted_excel_text_is_read_by_its_header():
    rows, problem = parse_pasted_table(PASTED, "market_volumes")
    assert problem == ""
    assert [line for line, _ in rows] == [2, 3, 5, 6, 7]  # the blank line 4 is skipped
    assert rows[0][1] == {
        "product_group_id": "Q01",
        "country": "DE",
        "month": "2026-07",
        "own_units": "90",
        "total_market_units": "1000",
    }


def test_csv_with_commas_or_semicolons_and_list_values_is_read():
    rows, _ = parse_pasted_table('product_id,product_group_id,markets\nX1,Q01,"DE; FR"\n', "products")
    assert rows[0][1]["markets"] == "DE; FR"
    rows, _ = parse_pasted_table("product_id;markets\nX1;DE, FR\n", "products")
    assert rows[0][1] == {"product_id": "X1", "markets": "DE, FR"}


def test_pasted_header_must_name_known_columns():
    assert "Unknown column(s)" in parse_pasted_table("product_id\tcolour\nX1\tred\n", "products")[1]
    assert "Nothing to read" in parse_pasted_table("  \n", "products")[1]
    assert "twice" in parse_pasted_table("site_id,site_id\nS1,S1\n", "sites")[1]


def test_bulk_preview_reports_each_line_and_adds_nothing(engine, blank, cfg):
    build_small_company(engine, blank, cfg)
    before = len(db.rows_for_editing(engine, blank, "market_volumes"))
    rows, _ = parse_pasted_table(PASTED, "market_volumes")
    result = db.add_rows(engine, blank, "market_volumes", rows, USER, cfg, apply=False)
    problems = {r["line"]: r["problem"] for r in result.rows}
    assert problems[2] == "" and problems[5] == ""
    assert "not a valid whole number" in problems[3]
    assert "already has a row Q01 | DE | 2026-07" in problems[6]
    assert "6 values for 5 columns" in problems[7]
    assert result.added == 0
    assert len(db.rows_for_editing(engine, blank, "market_volumes")) == before


def test_bulk_apply_adds_good_rows_as_one_logged_change_and_clears_signoff(engine, blank, cfg):
    build_small_company(engine, blank, cfg)
    db.sign_off(engine, blank, "Q01", "Market share", USER, cfg)
    rows, _ = parse_pasted_table(PASTED, "market_volumes")
    result = db.add_rows(engine, blank, "market_volumes", rows, USER, cfg, apply=True)
    assert result.added == 2
    assert [c["section"] for c in result.cleared_signoffs] == ["Market share"]
    keys = {r["row_key"] for r in db.rows_for_editing(engine, blank, "market_volumes")}
    assert {"Q01 | DE | 2026-07", "Q01 | FR | 2026-08"} <= keys
    change = next(c for c in db.change_history(engine, blank) if c["action"] == "add_rows")
    assert change["detail"] == "2 rows added to market_volumes"


def test_api_bulk_preview_then_apply():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    did = client.post("/datasets", json={"name": "Bulkco", "user": USER}).json()["id"]
    url = f"/datasets/{did}/tables/sites/bulk"
    text = "site_id,name,country\nS1,Plant one,NL\nS2,Plant two,DE\n,No ID,FR\n"
    preview = client.post(url, json={"text": text}).json()
    assert preview["added"] == 0 and [r["problem"] == "" for r in preview["rows"]] == [True, True, False]
    applied = client.post(url, json={"text": text, "user": USER, "apply": True}).json()
    assert applied["added"] == 2
    assert client.post(url, json={"text": "colour\nred\n"}).status_code == 422
    assert client.post(url, json={"text": text, "apply": True}).status_code == 422  # who is adding?


# ---- step 34: edit a row in place --------------------------------------------------------------


def test_edit_row_checks_every_value_before_saving_any(engine, blank, cfg):
    build_small_company(engine, blank, cfg)
    with pytest.raises(ValueError, match="not a valid number"):
        db.update_values(engine, blank, "supply_links", "Q01 | FinProdMan | Finished product | T1",
                         {"activation_time_days": "30", "volume_share_pct": "lots"}, USER, cfg)  # fmt: skip
    row = db.rows_for_editing(engine, blank, "supply_links")[0]
    assert row["activation_time_days"] == ""  # nothing saved
    with pytest.raises(ValueError, match="identifies the row"):
        db.update_values(engine, blank, "sites", "T1", {"site_id": "T2"}, USER, cfg)


def test_edit_row_saves_changed_values_each_logged(engine, blank, cfg):
    build_small_company(engine, blank, cfg)
    db.sign_off(engine, blank, "Q01", "Supply chain map", USER, cfg)
    changed, cleared = db.update_values(
        engine,
        blank,
        "sites",
        "T1",
        {"site_id": "T1", "name": "Test plant", "city": "Leiden", "gmp_status": "GMP valid"},
        USER,
        cfg,
    )
    assert changed == [
        {"field": "city", "old": "Utrecht", "new": "Leiden"},
        {"field": "gmp_status", "old": "", "new": "GMP valid"},
    ]
    assert [c["section"] for c in cleared] == ["Supply chain map"]
    edits = [c for c in db.change_history(engine, blank) if c["action"] == "edit"]
    assert {c["field"] for c in edits} == {"city", "gmp_status"}
