"""Suppliers' own sources (PLAN.md step 44): company analysis, never a change to EMA's scores."""

import copy
from datetime import date

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.loaders import load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.sub_tier import HIDDEN, SHARED, sub_tier_analysis
from spp_navigator.suppliers import confirmation_form, proposals_from_answer


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


@pytest.fixture(scope="module")
def results(ds, cfg):
    return assess_dataset(ds, load_union_list_details(UNION_LIST), cfg, AS_OF)


def test_g02_has_a_hidden_single_source_behind_three_api_sites(ds, results, cfg):
    found = sub_tier_analysis(ds, results, cfg)["findings"]
    g02 = next(f for f in found if f.group_id == "G02")
    assert (g02.kind, g02.input, g02.sites_using, g02.sites_total) == (
        HIDDEN,
        "6-APA",
        ["S11", "S13", "S15"],
        3,
    )
    assert g02.source.startswith("Yellow River") and g02.country == "CN"
    assert results["G02"]["sc_c1"] is False  # EMA's site count still sees three sites: the score is unchanged
    assert any(
        f.group_id == "G16" and f.kind == HIDDEN for f in found
    )  # both heparin sites, one crude source
    g15 = next(f for f in found if f.group_id == "G15")
    assert (g15.kind, g15.sites_using, g15.sites_total) == (SHARED, ["S16", "S21"], 3)
    assert found[0].kind == HIDDEN  # hidden single sources first


def test_sub_suppliers_are_ranked_by_high_products(ds, results, cfg):
    subs = sub_tier_analysis(ds, results, cfg)["sub_suppliers"]
    assert subs[0].source.startswith("Yellow River") and subs[0].high_groups == ["G01", "G02"]


def test_coverage_is_per_site_and_material(ds, results, cfg):
    cov = {c.group_id: c for c in sub_tier_analysis(ds, results, cfg)["coverage"]}
    assert (cov["G01"].sites_mapped, cov["G01"].sites_external) == (1, 1)
    assert cov["G03"].sites_mapped == 0  # S13 named its amoxicillin sources, not its esomeprazole ones
    assert "S13 (Esomeprazole magnesium dihydrate)" in cov["G03"].unmapped


def test_the_same_company_is_recognised_whatever_the_spelling(ds, results, cfg):
    changed = copy.deepcopy(ds)
    for r in changed.sub_tier_sources:
        if r["site_id"] == "S13":
            r["source_name"] = "  YELLOW RIVER penicillin intermediates co., ltd. "
    g02 = next(f for f in sub_tier_analysis(changed, results, cfg)["findings"] if f.group_id == "G02")
    assert g02.kind == HIDDEN


def test_supplier_answer_can_remove_add_and_correct_sources(ds):
    form = confirmation_form(ds, "S15")
    keys = {r["input"] + " " + r["source_name"][:6]: r["row_key"] for r in form["sub_tier"]}
    answer = {
        "sub_tier": {
            keys["6-APA Yellow"]: {"remove": True},
            keys["6-APA Iberia"]: {"single_source": "Y"},
        },
        "new_sub_tier": [
            {
                "material": "Amoxicillin trihydrate",
                "input": "6-APA",
                "input_type": "intermediate",
                "source_name": "Lusitania Enzymes Lda",
                "source_city": "Porto",
                "source_country": "pt",
            }
        ],
    }
    found = proposals_from_answer(form, answer, date(2026, 11, 20), 9)
    kinds = sorted((p.kind, p.table) for p in found)
    assert kinds == [
        ("add_row", "sub_tier_sources"),
        ("delete_row", "sub_tier_sources"),
        ("edit", "sub_tier_sources"),
    ]
    new = next(p for p in found if p.kind == "add_row")
    assert new.row["source_country"] == "PT" and new.row["confirmed_on"] == "2026-11-20"


def test_api_sub_tier_and_accepting_a_removal():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    view = client.get("/datasets/1/sub-tier").json()
    assert view["findings"][0]["group_id"] == "G02"
    token = client.post("/datasets/1/suppliers/S13/send", json={"user": "t"}).json()["link"].rsplit("/", 1)[1]
    form = client.get(f"/supplier/{token}").json()
    key = form["sub_tier"][0]["row_key"]
    client.post(
        f"/supplier/{token}", json={"answered_by": "R. S.", "answer": {"sub_tier": {key: {"remove": True}}}}
    )
    proposal = next(
        p for p in client.get("/datasets/1/supplier-proposals").json() if p["kind"] == "delete_row"
    )
    assert (
        client.post(
            f"/datasets/1/supplier-proposals/{proposal['id']}", json={"accept": True, "user": "t"}
        ).status_code
        == 200
    )
    g02 = [f for f in client.get("/datasets/1/sub-tier").json()["findings"] if f["group_id"] == "G02"]
    assert g02 and g02[0]["kind"] == "shared source"  # S13 no longer depends on it: two of three
