"""First-plan checklist (PLAN.md step 36)."""

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.checklist import DONE, NOT_NEEDED, TODO, plan_checklist
from spp_navigator.loaders import dataset_from_raw, load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.spp_document import export_blockers
from spp_navigator.views import signoff_status


@pytest.fixture(scope="module")
def union_list():
    return load_union_list_details(UNION_LIST)


def checklist(ds, union_list, cfg, gid):
    results = assess_dataset(ds, union_list, cfg, AS_OF)
    items = plan_checklist(
        ds, results[gid], cfg, export_blockers([gid], ds, results), signoff_status(ds, cfg, gid)
    )
    return {i.step: i for i in items}, [i.step for i in items]


def test_g04_checklist_points_at_m02_and_the_export_block(union_list, cfg):
    items, order = checklist(load_dataset(ALPENROSE), union_list, cfg, "G04")
    assert order[0] == "Add the products of the group" and order[-1] == "Clear what blocks the export"
    assert items["Add the active substance sites"].detail == "S13, S15"
    assert items["Complete Product details"].status == DONE
    measures = items["Complete Management measures"]
    assert (measures.status, measures.detail, measures.link) == (TODO, "missing: M-02", "/plan?group=G04")
    assert items["Clear what blocks the export"].status == TODO


def test_a_new_group_starts_with_most_steps_to_do(union_list, cfg):
    ds = dataset_from_raw(
        {
            "product_groups": [{"product_group_id": "Q01", "inn": "Testolol", "pharmaceutical_form": "Tablet",
                                "atc": "C07ZZ99", "routes": "oral use", "scenario": ""}],
            "products": [{"product_id": "X1", "product_group_id": "Q01", "legal_status_by_country": "DE:Rx",
                          "mah_entity_id": "E9", "markets": "DE"}],
        }
    )  # fmt: skip
    items, _ = checklist(ds, union_list, cfg, "Q01")
    assert items["Add the products of the group"].status == DONE
    assert items["Link each product to its MAH"].detail == "no known MAH for X1"
    assert items["Add the finished-product sites"].status == TODO
    assert items["Enter market volumes (R-PI-2)"].link == "/company-data?table=market_volumes"
    assert items["Get every section signed off"].status == TODO


def test_out_of_scope_group_needs_no_plan(union_list, cfg):
    ds = load_dataset(ALPENROSE)
    results = assess_dataset(ds, union_list, cfg, AS_OF)
    gid = next(g for g, r in results.items() if not r["in_scope"])
    items, order = checklist(ds, union_list, cfg, gid)
    assert order == ["Add the products of the group", "Check the scope (R-G-1)"]
    assert items["Check the scope (R-G-1)"].status == NOT_NEEDED


def test_api_checklist():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    items = client.get("/datasets/1/groups/G01/checklist").json()
    assert items[-1] == {
        "step": "Clear what blocks the export",
        "status": "done",
        "detail": "ready to export",
        "link": "/export?group=G01",
    }
    assert client.get("/datasets/1/groups/G99/checklist").status_code == 404
