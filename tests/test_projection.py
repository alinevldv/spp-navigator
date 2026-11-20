"""Stock projection and stress test (PLAN.md step 46): company planning, not an EMA rule."""

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.loaders import load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.projection import months_until_stockout, project
from spp_navigator.reference import load_union_list_details
from spp_navigator.stress_test import stress_test


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


@pytest.fixture(scope="module")
def results(ds, cfg):
    return assess_dataset(ds, load_union_list_details(UNION_LIST), cfg, AS_OF)


def test_g01_runs_out_until_the_delayed_batch_arrives(ds, cfg):
    p = project(ds, "G01", AS_OF, cfg)
    assert p.first_stockout == "2026-12" and p.short_units > 0
    march = next(m for m in p.months if m.month == "2027-03")
    assert march.receipts > 2 * p.monthly_demand and march.end_units > 0  # the delayed batch
    assert months_until_stockout(p) == pytest.approx(0.5, abs=0.1)
    assert all(m.end_units >= 0 for m in p.months)  # stock never below zero; the rest is units short


def test_g12_falls_below_target_without_running_out(ds, cfg):
    p = project(ds, "G12", AS_OF, cfg)
    assert p.first_below_target == "2026-12" and p.first_stockout is None


def test_a_well_supplied_product_and_one_without_stock_data(ds, cfg):
    assert project(ds, "G02", AS_OF, cfg).first_stockout is None
    assert project(ds, "G17", AS_OF, cfg) is None  # no stock position recorded


def test_a_site_stop_cuts_the_planned_receipts_while_it_lasts(ds, cfg):
    base = project(ds, "G02", AS_OF, cfg)
    stopped = project(ds, "G02", AS_OF, cfg, lost_share=0.4, stop_months=3)
    assert stopped.months[0].receipts == round(base.months[0].receipts * 0.6)
    assert stopped.months[3].receipts == base.months[3].receipts  # back after three months


def test_stress_test_ranks_s16_first_and_explains_recovery(ds, results, cfg):
    found = stress_test(ds, results, AS_OF, cfg)
    top = found["sites"][0]
    assert top.site_id == "S16" and set(top.high_short) == {"G05", "G09", "G15", "G19"}
    g01 = next(e for e in found["exposures"] if (e.site_id, e.group_id) == ("S11", "G01"))
    assert (g01.lost_share_pct, g01.recover_months) == (100.0, 12.0)  # no other API site: a new one (step 45)
    assert g01.recovery_route.startswith("a new site for ActSub")
    assert g01.gap_months == pytest.approx(12.0 - g01.survive_months)


def test_a_registered_backup_is_the_way_back_when_there_is_one(ds, results, cfg):
    found = stress_test(ds, results, AS_OF, cfg)
    g14 = [e for e in found["exposures"] if e.group_id == "G14" and "S05" in e.recovery_route]
    assert g14 and g14[0].recover_months == pytest.approx(270 / 30.4, abs=0.1)  # S05's recorded 270 days


def test_api_projection_stress_and_stockout_task():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    p = client.get("/datasets/1/groups/G01/projection").json()
    assert p["first_stockout"] == "2026-12" and len(p["months"]) == 12
    assert client.get("/datasets/1/groups/G17/projection").json() is None
    assert client.get("/datasets/1/stress-test").json()["sites"][0]["site_id"] == "S16"
    tasks = client.get("/datasets/1/tasks").json()["tasks"]
    stockout = next(t for t in tasks if t["title"].startswith("Projected stock-out: Amoxicillin"))
    assert stockout["priority"] == "urgent" and stockout["link"] == "/groups/G01"
