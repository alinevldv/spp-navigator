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
