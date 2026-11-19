"""Geo signals from public alert feeds (PLAN.md step 26). Uses the fictional sample feeds."""

import json
from datetime import date

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.feeds import GeoEvent, parse_gdacs, parse_openfda
from spp_navigator.geo_signals import distance_km, geo_signals, hazard_hits
from spp_navigator.loaders import load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details

SAMPLES = ALPENROSE.parent.parent / "data" / "sample_feeds"


@pytest.fixture(scope="module")
def setting(cfg):
    ds = load_dataset(ALPENROSE)
    union = load_union_list_details(UNION_LIST)
    return ds, union, assess_dataset(ds, union, cfg, AS_OF)


@pytest.fixture(scope="module")
def events():
    gdacs = parse_gdacs(json.loads((SAMPLES / "gdacs_sample.json").read_text()))
    fda = parse_openfda(json.loads((SAMPLES / "openfda_sample.json").read_text()))
    return gdacs + fda


@pytest.fixture(scope="module")
def signals(setting, events, cfg):
    ds, union, results = setting
    return {s.event.event_id: s for s in geo_signals(events, ds, results, union, cfg, AS_OF)}


def test_parsers_read_both_formats(events):
    eq = next(e for e in events if e.event_id.startswith("EQ-900001"))
    assert (eq.kind, eq.level, eq.countries, eq.latitude, eq.longitude) == ("EQ", "Red", ["CN"], 36.9, 118.2)
    recall = next(e for e in events if e.kind == "RECALL")
    assert recall.countries == ["IN"] and recall.city == "Hyderabad" and recall.start == date(2026, 10, 20)


def test_distance():
    assert distance_km(48.208, 16.373, 49.195, 16.608) == pytest.approx(111, abs=3)  # Vienna to Brno


def test_red_earthquake_near_zibo_flags_S11_and_G01_runs_short(signals):
    s = signals["EQ-900001-1"]
    assert s.kind == "hazard" and [h.site_id for h in s.sites] == ["S11"] and s.sites[0].distance_km < 50
    assert s.months == 3  # Red alert (config)
    assert {p["group_id"] for p in s.products} == {"G01", "G02"}
    assert s.shortage_expected == ["G01"]  # G01's only API source; G02 has others


def test_recall_in_india_puts_indian_api_sites_on_watch(signals):
    s = next(x for x in signals.values() if x.kind == "quality watch")
    assert (
        {h.site_id for h in s.sites} == {"S13", "S14", "S21"} and s.months == 0 and s.shortage_expected == []
    )


def test_far_low_old_and_unrelated_events_are_ignored(signals):
    assert "EQ-900003-1" not in signals  # Chile: far from every site
    assert "FL-900004-1" not in signals  # Green alert: below the minimum level
    assert "D-0002-2027" not in signals  # US labelling recall, Class III
    assert "D-0003-2027" not in signals  # older than the 90-day window


def test_cyclone_near_visakhapatnam_is_an_orange_one_month_stop(signals):
    s = signals["TC-900002-3"]
    assert [h.site_id for h in s.sites] == ["S14"] and s.months == 1


def test_country_wide_drought_is_a_watch_not_a_stop(setting, cfg):
    ds, union, results = setting
    drought = GeoEvent("gdacs", "DR-1", "DR", "Drought (fictional)", "Orange", None, None, ["AT", "CZ"])
    hits = hazard_hits(drought, ds.sites, cfg)
    assert {h.site_id for h in hits} >= {"S01", "S30"}
    s = geo_signals([drought], ds, results, union, cfg, AS_OF)[0]
    assert s.kind == "regional watch" and s.months == 0 and s.shortage_expected == []


def test_most_serious_signal_first(setting, events, cfg):
    ds, union, results = setting
    ordered = geo_signals(events, ds, results, union, cfg, AS_OF)
    assert ordered[0].event.event_id == "EQ-900001-1"
