"""Search everywhere (PLAN.md step 33)."""

import pytest
from conftest import ALPENROSE

from spp_navigator.loaders import load_dataset
from spp_navigator.search import search


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


def test_search_finds_a_group_by_substance_and_its_products(ds):
    hits = search(ds, "amoxicillin")
    kinds = {(h.kind, h.id) for h in hits}
    assert ("product group", "G01") in kinds and ("product group", "G02") in kinds
    assert ("product", "P01") in kinds
    assert next(h for h in hits if h.id == "G01").link == "/groups/G01"


def test_exact_id_comes_first(ds):
    assert search(ds, "S11")[0].id == "S11"
    assert search(ds, "g04")[0].id == "G04"
    assert search(ds, "de")[0].kind == "country"


def test_sites_are_found_by_alias_and_show_who_uses_them(ds):
    hit = next(h for h in search(ds, "LSB Bergamo") if h.kind == "site")  # an alias of S05 (dataset trap 1)
    assert hit.id == "S05" and hit.link == "/what-if?site=S05"
    assert "used by" in hit.detail


def test_every_word_must_match_in_any_order(ds):
    both = search(ds, "capsule amoxicillin")
    assert [h.id for h in both if h.kind == "product group"] == ["G01"]  # G02 is a tablet
    assert search(ds, "amoxicillin unicorn") == []
    assert search(ds, "   ") == []


def test_search_is_limited(ds):
    assert len(search(ds, "a", limit=5)) == 5


def test_api_search():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import create_app

    client = TestClient(create_app("sqlite://"))
    hits = client.get("/datasets/1/search", params={"q": "zibo"}).json()
    assert hits and hits[0]["kind"] == "site"
    assert client.get("/datasets/999/search", params={"q": "x"}).status_code == 404
