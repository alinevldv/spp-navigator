"""Trends (PLAN.md step 51): delivery performance and class history."""

from datetime import date

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.loaders import load_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.trends import class_history, delivery_kpis, month_ends


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


def test_monthly_fill_rate_and_otif_add_up(ds):
    months = delivery_kpis(ds)["months"]
    assert len(months) == 14 and months[0].month == "2025-09"
    m = months[-1]
    assert m.fill_rate_pct == pytest.approx(100 * m.delivered / m.ordered, abs=0.05)
    assert m.backorders == m.ordered - m.delivered
    assert all(m.otif_pct <= m.fill_rate_pct for m in months)


def test_g01_and_g12_deliver_short_lately(ds):
    groups = delivery_kpis(ds)["groups"]
    assert [g.group_id for g in groups[:2]] == ["G01", "G12"]  # worst fill rate first
    g01 = groups[0]
    assert g01.fill_rate_last3 < 90 < g01.fill_rate_prev3 and g01.backorders_last3 > 0


def test_month_ends_and_class_history(ds, cfg):
    ends = month_ends(date(2026, 11, 19), 3)
    assert ends == [date(2026, 8, 31), date(2026, 9, 30), date(2026, 10, 31), date(2026, 11, 19)]
    h = class_history(ds, load_union_list_details(UNION_LIST), cfg, AS_OF)
    assert len(h["months"]) == 13 and h["months"][-1].month == "2026-11 (now)"
    assert h["months"][-1].counts == {
        "HIGH": 8,
        "MEDIUM": 8,
        "LOW": 3,
        "OUT OF SCOPE": 2,
    }  # the answer key's totals


def test_a_class_change_is_found_when_a_notification_starts_counting(ds, cfg):
    import copy

    later = copy.deepcopy(ds)
    later.tables["shortage_events"] = later.shortage_events + [
        {
            "event_id": "SHX",
            "product_group_id": "G03",
            "start_date": date(2026, 4, 1),
            "end_date": date(2026, 6, 10),
            "status": "Resolved",
            "root_cause_code": "ManufCapacity",
            "point_in_supply_chain_code": "FinProdMan",
            "mitigation_codes": "",
            "notes": "",
        }
    ]
    later.tables["shortage_notifications"] = later.shortage_notifications + [
        {
            "notification_id": "SHX-1",
            "event_id": "SHX",
            "authority": "BfArM",
            "country": "DE",
            "notified_on": date(2026, 3, 20),
        }
    ]
    h = class_history(later, load_union_list_details(UNION_LIST), cfg, AS_OF)
    g03 = [c for c in h["changes"] if c["group_id"] == "G03"]
    assert len(g03) == 1 and (g03[0]["from"], g03[0]["to"]) == (
        "LOW",
        "MEDIUM",
    )  # one notification: LOW -> MEDIUM


def test_api_trends():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    body = TestClient(create_app("sqlite://")).get("/datasets/1/trends").json()
    assert body["delivery_groups"][0]["group_id"] == "G01" and len(body["class_months"]) == 13
