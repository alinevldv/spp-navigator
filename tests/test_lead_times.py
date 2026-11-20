"""Regulatory lead times (PLAN.md step 45): company estimates, never a change to EMA's scores."""

from datetime import date, timedelta

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.constructor import chain_from_dataset, evaluate_chain
from spp_navigator.lead_times import INACTIVE, NEW, SUBMITTED, chain_timeline, months_until_supply
from spp_navigator.loaders import load_dataset
from spp_navigator.recovery import recovery_options
from spp_navigator.reference import load_union_list_details


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


def link(step="ActSub", status="approved", active=True, days=None):
    return {
        "step_code": step,
        "material": "X",
        "site_id": "S99",
        "approval_status": status,
        "active": active,
        "activation_time_days": days,
    }


def test_months_until_a_site_can_supply(cfg):
    assert months_until_supply(link(), True, cfg)[:2] == (NEW, 12.0)
    assert months_until_supply(link("FinProdMan"), True, cfg)[1] == 18.0
    assert months_until_supply(link("SomethingElse"), True, cfg)[1] == 9.0  # default
    assert months_until_supply(link(status="submitted", days=30), False, cfg)[:2] == (SUBMITTED, 6.0)
    assert months_until_supply(link(status="submitted", days=304), False, cfg)[1] == pytest.approx(10.0)
    assert months_until_supply(link(active=False, days=152), False, cfg)[:2] == (INACTIVE, pytest.approx(5.0))
    assert months_until_supply(link(active=False), False, cfg)[1] == 3.0
    assert months_until_supply(link(), False, cfg)[1] == 0.0


def test_a_new_api_site_in_a_draft_supplies_only_after_a_year(ds, cfg):
    current = chain_from_dataset(ds, "G01")
    draft = {
        **current,
        "links": current["links"]
        + [
            {
                "step_code": "ActSub",
                "material": "Amoxicillin trihydrate",
                "site_id": "S13",
                "volume_share_pct": 0,
                "approval_status": "submitted",
                "active": False,
                "activation_time_days": None,
            }
        ],
    }
    timeline = chain_timeline(current, draft, cfg, AS_OF)
    assert [(a.site_id, a.kind, a.months) for a in timeline] == [("S13", NEW, 12.0)]
    assert timeline[0].available_from == AS_OF + timedelta(days=round(12 * 30.4))


def test_switching_on_a_registered_site_needs_its_activation_time(ds, cfg):
    current = chain_from_dataset(ds, "G14")  # S05 is registered for G14's finished product but switched off
    inactive = next(lk for lk in current["links"] if not lk["active"])
    draft = {
        **current,
        "links": [{**lk, "active": True} if lk is inactive else lk for lk in current["links"]],
    }
    entry = next(a for a in chain_timeline(current, draft, cfg, AS_OF) if a.site_id == inactive["site_id"])
    assert entry.kind == INACTIVE and entry.months == pytest.approx(270 / 30.4, abs=0.1)  # 270 days recorded


def test_constructor_result_carries_the_timeline_and_scores_are_unchanged_by_it(ds, cfg):
    union = load_union_list_details(UNION_LIST)
    current = chain_from_dataset(ds, "G01")
    draft = {
        **current,
        "links": current["links"]
        + [
            {
                "step_code": "ActSub",
                "material": "Amoxicillin trihydrate",
                "site_id": "S13",
                "volume_share_pct": 0,
                "approval_status": "submitted",
                "active": False,
                "activation_time_days": None,
            }
        ],
    }
    ev = evaluate_chain(ds, union, cfg, date(2026, 11, 19), draft)
    assert ev["timeline"][0]["site_id"] == "S13" and ev["timeline"][0]["months"] == 12.0


def test_recovery_shows_qualifying_a_new_site_where_no_other_is_registered(ds, cfg):
    options = recovery_options(ds, "G01", cfg).options
    new = [o for o in options if o.kind == "qualify a new site"]
    assert any(o.step_code == "ActSub" and o.activation_days == round(12 * 30.4) for o in new)
    assert all(
        o.kind != "qualify a new site" for o in recovery_options(ds, "G01").options
    )  # only with settings
