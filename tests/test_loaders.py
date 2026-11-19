"""Loading the Alpenrose dataset and catching its planted data problems (PLAN.md step 1)."""

from datetime import date

import pytest
from conftest import ALPENROSE

from spp_navigator.loaders import load_dataset


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


def test_row_counts(ds):
    assert len(ds.products) == 22
    assert len(ds.sites) == 32
    assert len(ds.supply_links) == 130
    assert len(ds.market_volumes) == 4074
    assert len(ds.shortage_notifications) == 45


def test_answer_key_is_not_loaded_as_data(ds):
    assert "expected_results" not in ds.tables


def test_types_are_converted(ds):
    link = ds.supply_links[0]
    assert isinstance(link["volume_share_pct"], (int, float))
    assert isinstance(link["active"], bool)
    ev = next(e for e in ds.shortage_events if e["event_id"] == "SH01")
    assert ev["start_date"] == date(2024, 3, 4)
    potential = next(e for e in ds.shortage_events if e["event_id"] == "SH19")
    assert potential["end_date"] is None
    mv = ds.market_volumes[0]
    assert isinstance(mv["own_units"], int) and isinstance(mv["restricted_supply"], bool)


@pytest.mark.parametrize("vid,site", [("V01", "S11"), ("V08", "S05"), ("V09", "S02"), ("V03", "S17")])
def test_site_aliases_are_resolved(ds, vid, site):
    v = next(v for v in ds.vulnerabilities if v["vulnerability_id"] == vid)
    assert v["site_id"] == site


def test_erp_problems_are_reported(ds):
    text = " ".join(ds.issues)
    assert "RIM-P21-OLD" in text  # ERP code pointing to a retired / unknown RIM code
    assert "109999" in text  # ERP code with no RIM code


# --- Added in step 1: problems the Alpenrose data does not plant -----------------------------


def test_alpenrose_reports_only_the_planted_erp_problems(ds):
    assert len(ds.issues) == 2


def _write(folder, name, text):
    (folder / f"{name}.csv").write_text(text.strip() + "\n", encoding="utf-8")


@pytest.fixture
def broken(tmp_path):
    """A tiny dataset with one of each data problem the loader must report."""
    _write(tmp_path, "sites", "site_id,name,country\nS01,Plant A,CZ")
    _write(tmp_path, "site_aliases", "site_id,alias,used_in\nS01,Plant A old name,ERP")
    _write(tmp_path, "product_groups", "product_group_id,inn\nG01,Testamol")
    _write(tmp_path, "products", "product_id,product_group_id,rim_product_code\nP01,G01,RIM-1\nP02,G99,RIM-2")
    _write(
        tmp_path,
        "supply_links",
        "product_group_id,step_code,material,site_id,volume_share_pct,active\n"
        "G01,FinProdMan,finished product,S01,100,Y\n"
        "G01,ActSub,Testamol,S77,100,maybe",
    )
    _write(
        tmp_path,
        "vulnerabilities",
        "vulnerability_id,product_group_id,site_ref,identified_on,status\n"
        "V01,G01,Plant A old name,2025-01-31,open\n"
        "V02,G01,Mystery Works,2025-02-30,open",
    )
    _write(tmp_path, "management_measures", "product_group_id,measure_code,in_place\nG01,M-01,")
    return load_dataset(tmp_path)


def test_unknown_vulnerability_site_is_reported(broken):
    v02 = next(v for v in broken.vulnerabilities if v["vulnerability_id"] == "V02")
    assert v02["site_id"] is None
    assert any("V02" in i and "Mystery Works" in i for i in broken.issues)


def test_alias_resolves_in_other_datasets(broken):
    v01 = next(v for v in broken.vulnerabilities if v["vulnerability_id"] == "V01")
    assert v01["site_id"] == "S01"


def test_supply_link_to_unknown_site_is_reported(broken):
    assert any("supply_links.csv" in i and "S77" in i for i in broken.issues)


def test_product_in_unknown_group_is_reported(broken):
    assert any("P02" in i and "G99" in i for i in broken.issues)


def test_unconvertible_values_are_reported_and_left_empty(broken):
    assert broken.supply_links[1]["active"] is None
    assert any("line 3" in i and "active" in i and "maybe" in i for i in broken.issues)
    v02 = next(v for v in broken.vulnerabilities if v["vulnerability_id"] == "V02")
    assert v02["identified_on"] is None  # 30 February does not exist
    assert any("identified_on" in i and "2025-02-30" in i for i in broken.issues)


def test_empty_yes_no_means_not_answered(broken):
    # R-MM-1 needs to tell "not answered" apart from "No", so empty must not become False.
    assert broken.management_measures[0]["in_place"] is None


def test_missing_folder_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_dataset(tmp_path / "does-not-exist")


def test_dataset_can_be_copied_and_pickled(ds):
    import copy
    import pickle

    again = pickle.loads(pickle.dumps(ds))
    assert len(again.products) == 22 and again.issues == ds.issues
    assert copy.deepcopy(ds).sites == ds.sites


def test_load_from_texts_matches_folder(ds):
    from spp_navigator.loaders import load_dataset_from_texts

    files = {p.name: p.read_text(encoding="utf-8") for p in ALPENROSE.glob("*.csv")}
    files["notes.txt"] = "ignored"
    again = load_dataset_from_texts(files)
    assert again.tables.keys() == ds.tables.keys() and again.issues == ds.issues
