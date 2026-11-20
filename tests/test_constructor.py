"""Supply chain constructor (PLAN.md step 27): drafts scored with the real rules, then applied."""

import copy

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.constructor import (
    chain_from_dataset,
    dataset_with_chain,
    diff_chains,
    evaluate_chain,
    rebalance,
    validate_chain,
    whatif_on_chain,
)
from spp_navigator.database import (
    apply_chain,
    change_history,
    connect,
    delete_chain_draft,
    import_csv_folder,
    list_chain_drafts,
    load_from_db,
    save_chain_draft,
    sign_off,
)
from spp_navigator.loaders import load_dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details
from spp_navigator.views import signoff_status


@pytest.fixture(scope="module")
def union():
    return load_union_list_details(UNION_LIST)


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


def _eval(ds, union, cfg, chain):
    return evaluate_chain(ds, union, cfg, AS_OF, chain)


def test_unchanged_draft_scores_like_the_data(ds, union, cfg):
    for gid in ("G01", "G02", "G13", "G14"):
        e = _eval(ds, union, cfg, chain_from_dataset(ds, gid))
        assert e["before"] == e["after"] and e["changes"] == [] and e["errors"] == []


def test_R_SC_1_removing_S11_from_G02_makes_SC_C1_apply(ds, union, cfg):
    chain = chain_from_dataset(ds, "G02")
    removed = {**chain, "links": [lk for lk in chain["links"] if lk["site_id"] != "S11"]}
    e = _eval(ds, union, cfg, removed)
    assert not e["before"]["sc_c1"] and e["after"]["sc_c1"]
    assert any("S13, S15" in r for r in e["after"]["reasons"])
    assert e["after"]["sc_level"] == "MEDIUM"  # structural with 2 notifications: alternative (c)
    assert any("add up to 60%" in w for w in e["warnings"])


def test_R_SC_1_switching_S11_off_does_not_change_the_site_count(ds, union, cfg):
    chain = chain_from_dataset(ds, "G02")
    off = {
        **chain,
        "links": [dict(lk, active=False) if lk["site_id"] == "S11" else lk for lk in chain["links"]],
    }
    e = _eval(ds, union, cfg, off)
    assert not e["after"]["sc_c1"]  # inactive registered sites still count
    assert any("not active" in w for w in e["warnings"])
    assert e["changes"] == ["S11 at Active substance (Amoxicillin trihydrate): active True -> False"]


def test_R_SC_1_two_more_G01_api_sources_in_other_countries(ds, union, cfg):
    chain = chain_from_dataset(ds, "G01")
    extra = [
        {
            "step_code": "ActSub",
            "material": "Amoxicillin trihydrate",
            "site_id": sid,
            "volume_share_pct": 0.0,
            "approval_status": "submitted",
            "active": False,
            "activation_time_days": 180,
        }
        for sid in ("S13", "S15")  # India and Spain
    ]
    e = _eval(ds, union, cfg, {**chain, "links": chain["links"] + extra})

    def api_site_criteria(reasons):  # SC-C1 (count) and SC-C2 (one country) for the API
        return [r for r in reasons if r.startswith(("Few sites", "All sites in one country")) and "API" in r]

    assert (
        len(api_site_criteria(e["before"]["reasons"])) == 2 and api_site_criteria(e["after"]["reasons"]) == []
    )
    assert any(
        r.startswith("Open vulnerability") for r in e["after"]["reasons"]
    )  # SC-C4  # V01 stays open until mitigated
    assert e["after"]["sc_c1"]  # the finished product is still made at one site


def test_rebalance_proportional_and_even(ds):
    chain = chain_from_dataset(ds, "G02")
    off = {
        **chain,
        "links": [dict(lk, active=False) if lk["site_id"] == "S11" else lk for lk in chain["links"]],
    }
    prop = rebalance(off, "ActSub", "Amoxicillin trihydrate", "proportional")
    shares = {
        lk["site_id"]: lk["volume_share_pct"]
        for lk in prop["links"]
        if lk["material"] == "Amoxicillin trihydrate"
    }
    assert shares == {"S11": 0.0, "S13": 58.3, "S15": 41.7}
    even = rebalance(off, "ActSub", "Amoxicillin trihydrate", "even")
    assert {
        lk["volume_share_pct"]
        for lk in even["links"]
        if lk["material"] == "Amoxicillin trihydrate" and lk["active"]
    } == {50.0}
    assert off["links"][0]["volume_share_pct"] == 40  # the input draft is not changed


def test_validation_errors_and_warnings(ds, cfg):
    chain = chain_from_dataset(ds, "G01")
    no_fp = {**chain, "links": [lk for lk in chain["links"] if lk["step_code"] != "FinProdMan"]}
    assert any("finished-product" in e for e in validate_chain(ds, no_fp, cfg)[0])
    unknown = {**chain, "links": chain["links"] + [dict(chain["links"][0], site_id="S99")]}
    assert any("unknown site" in e for e in validate_chain(ds, unknown, cfg)[0])
    twice = {**chain, "links": chain["links"] + [dict(chain["links"][0])]}
    assert any("listed twice" in e for e in validate_chain(ds, twice, cfg)[0])
    clash = {**chain, "new_sites": [{"site_id": "S01", "name": "Copy"}]}
    assert any("already exists" in e for e in validate_chain(ds, clash, cfg)[0])


def test_new_site_can_be_used_in_the_draft(ds, union, cfg):
    chain = chain_from_dataset(ds, "G01")
    new = {
        "site_id": "S90",
        "name": "New API Supplier (fictional)",
        "city": "Porto",
        "country": "PT",
        "role": "API supplier",
        "relationship": "supplier",
        "gmp_status": "in qualification",
    }
    link = {
        "step_code": "ActSub",
        "material": "Amoxicillin trihydrate",
        "site_id": "S90",
        "volume_share_pct": 0.0,
        "approval_status": "submitted",
        "active": False,
        "activation_time_days": 240,
    }
    draft = {**chain, "links": chain["links"] + [link], "new_sites": [new]}
    e = _eval(ds, union, cfg, draft)
    assert e["errors"] == [] and any("new site S90" in c for c in e["changes"])
    assert any(s["site_id"] == "S90" for step in e["map"]["steps"] for s in step["sites"])
    assert "S90" not in {s["site_id"] for s in ds.sites}  # the original data is untouched
    assert "S90" in {s["site_id"] for s in dataset_with_chain(ds, draft).sites}


def test_whatif_on_the_draft(ds, union, cfg):
    chain = chain_from_dataset(ds, "G01")
    assert whatif_on_chain(ds, union, cfg, AS_OF, chain, ["S11"], 3).affected[0].shortage_expected
    # With a second, active API source taking half the volume, losing S11 costs only 50%.
    second = [dict(chain["links"][0], site_id="S13", volume_share_pct=50.0)]
    halved = {
        **chain,
        "links": [dict(lk, volume_share_pct=50.0) if lk["site_id"] == "S11" else lk for lk in chain["links"]]
        + second,
    }
    assert whatif_on_chain(ds, union, cfg, AS_OF, halved, ["S11"], 3).affected[0].lost_share_pct == 50


# ---------------------------------------------------------------- drafts and apply (database)
@pytest.fixture
def db():
    engine = connect("sqlite://")
    return engine, import_csv_folder(engine, "Alpenrose", ALPENROSE, user="test")


def test_drafts_are_saved_replaced_listed_and_deleted(db, ds):
    engine, dataset_id = db
    chain = chain_from_dataset(ds, "G02")
    first = save_chain_draft(engine, dataset_id, "Second source plan", chain, "SC")
    again = save_chain_draft(engine, dataset_id, "Second source plan", chain, "SC")
    assert first == again and len(list_chain_drafts(engine, dataset_id, "G02")) == 1
    delete_chain_draft(engine, dataset_id, first)
    assert list_chain_drafts(engine, dataset_id, "G02") == []
    with pytest.raises(ValueError):
        save_chain_draft(engine, dataset_id, " ", chain, "SC")


def test_apply_writes_the_draft_logs_it_and_clears_the_signoff(db, union, cfg):
    engine, dataset_id = db
    sign_off(engine, dataset_id, "G02", "Supply chain map", "S. Chain", cfg)
    ds = load_from_db(engine, dataset_id)
    chain = chain_from_dataset(ds, "G02")
    draft = rebalance(
        {**chain, "links": [lk for lk in chain["links"] if lk["site_id"] != "S11"]},
        "ActSub",
        "Amoxicillin trihydrate",
    )
    vid = save_chain_draft(engine, dataset_id, "Drop S11", draft, "SC")
    changes = diff_chains(chain, draft)
    cleared = apply_chain(engine, dataset_id, draft, changes, "SC lead", cfg, draft_id=vid)
    assert ("G02", "Supply chain map") in {(c["product_group_id"], c["section"]) for c in cleared}
    after = load_from_db(engine, dataset_id)
    result = assess_dataset(after, union, cfg, AS_OF)["G02"]
    assert result["sc_c1"] and "S11" not in {
        lk["site_id"] for lk in after.supply_links if lk["product_group_id"] == "G02"
    }
    assert after.issues == load_dataset(ALPENROSE).issues  # applied rows load cleanly
    assert any(
        h["action"] == "chain_applied" and "remove S11" in h["detail"]
        for h in change_history(engine, dataset_id)
    )
    assert list_chain_drafts(engine, dataset_id, "G02")[0]["applied_at"] is not None
    status = {s["section"]: s["signed"] for s in signoff_status(after, cfg, "G02")}
    assert status["Supply chain map"] is False
    # Other products are untouched.
    assert len([lk for lk in after.supply_links if lk["product_group_id"] == "G01"]) == 3


def test_apply_keeps_a_new_site(db, cfg):
    engine, dataset_id = db
    ds = load_from_db(engine, dataset_id)
    chain = copy.deepcopy(chain_from_dataset(ds, "G01"))
    chain["new_sites"] = [
        {
            "site_id": "S90",
            "name": "New API Supplier (fictional)",
            "city": "Porto",
            "country": "PT",
            "role": "API supplier",
            "relationship": "supplier",
            "gmp_status": "in qualification",
        }
    ]
    chain["links"].append(
        {
            "step_code": "ActSub",
            "material": "Amoxicillin trihydrate",
            "site_id": "S90",
            "volume_share_pct": 0.0,
            "approval_status": "submitted",
            "active": False,
            "activation_time_days": 240,
        }
    )
    apply_chain(engine, dataset_id, chain, diff_chains(chain_from_dataset(ds, "G01"), chain), "SC", cfg)
    after = load_from_db(engine, dataset_id)
    assert next(s for s in after.sites if s["site_id"] == "S90")["country"] == "PT"
    assert any(lk["site_id"] == "S90" and lk["activation_time_days"] == 240 for lk in after.supply_links)


def test_step_totals_for_the_editor(ds, union, cfg):
    chain = chain_from_dataset(ds, "G02")
    removed = {**chain, "links": [lk for lk in chain["links"] if lk["site_id"] != "S11"]}
    totals = {
        (t["step_code"], t["material"]): t["total_pct"] for t in _eval(ds, union, cfg, removed)["step_totals"]
    }
    assert (
        totals[("ActSub", "Amoxicillin trihydrate")] == 60
        and totals[("FinProdMan", "finished product")] == 100
    )
