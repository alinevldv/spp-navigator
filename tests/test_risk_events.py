"""Risk-event register (PLAN.md step 48): your own events, matched to sites, with their effect."""

import copy
from datetime import date

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.loaders import load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.risk_events import affected_sites, event_views


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


@pytest.fixture(scope="module")
def results(ds, cfg):
    return assess_dataset(ds, load_union_list_details(UNION_LIST), cfg, AS_OF)


def test_events_are_matched_by_named_site_then_city_then_country(ds):
    sites = ds.sites
    assert affected_sites({"site_ids": "S13; S15"}, sites) == (["S13", "S15"], "named sites")
    assert affected_sites({"country": "CN", "city": "hangzhou"}, sites) == (["S12"], "city")
    assert affected_sites({"country": "NL"}, sites)[0] == ["S04"]
    assert affected_sites({}, sites) == ([], "nothing to match")


def test_the_import_alert_on_s13_leaves_g04_short(ds, results, cfg):
    views = {v.event_id: v for v in event_views(ds, results, AS_OF, cfg)}
    re02 = views["RE02"]
    assert re02.expected_shortage and re02.months == pytest.approx(5.7, abs=0.1)  # until 10 May 2027
    g04 = next(i for i in re02.impacts if i.group_id == "G04")
    assert g04.lost_share_pct == 50.0 and g04.how_back == "event ends" and g04.short_units > 0
    assert next(iter(views)) == "RE02"  # active events with an expected shortage first


def test_closed_events_have_no_effect_and_short_events_may_have_none(ds, results, cfg):
    views = {v.event_id: v for v in event_views(ds, results, AS_OF, cfg)}
    assert views["RE04"].impacts == [] and not views["RE04"].expected_shortage
    assert not views["RE03"].expected_shortage  # two weeks of congestion: stock covers it


def test_a_long_event_waits_for_the_backup_instead(ds, results, cfg):
    longer = copy.deepcopy(ds)
    ev = next(e for e in longer.risk_events if e["event_id"] == "RE02")
    ev["expected_end"] = date(2028, 6, 1)  # longer than a new API site takes (12 months)
    re02 = next(v for v in event_views(longer, results, AS_OF, cfg) if v.event_id == "RE02")
    g04 = next(i for i in re02.impacts if i.group_id == "G04")
    assert g04.back_after_months == 12.0 and g04.how_back.startswith("a new site")


def test_api_events_and_task():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    events = client.get("/datasets/1/risk-events").json()
    assert events[0]["event_id"] == "RE02" and events[0]["expected_shortage"]
    tasks = client.get("/datasets/1/tasks").json()["tasks"]
    task = next(t for t in tasks if t["kind"] == "risk event")
    assert task["priority"] == "urgent" and "G04" in task["detail"]
