"""The explanations behind the "i" icons: complete, sourced, and in step with the settings."""

import copy

import pytest

from spp_navigator.explanations import explain, explanations


def test_every_explanation_has_title_text_and_source(cfg):
    for key, e in explanations(cfg).items():
        assert e.title and len(e.text) > 30 and e.source, key


def test_thresholds_come_from_the_settings(cfg):
    assert "80%" in explain(cfg, "sc_c3").text
    changed = copy.deepcopy(cfg)
    changed["supply_chain"]["high_share_pct"] = 70
    changed["market_share"]["high_above_pct"] = 60
    assert "70%" in explain(changed, "sc_c3").text
    assert "above 60%" in explain(changed, "pi2").text


def test_rule_ids_are_cited(cfg):
    for key, rule in [
        ("pi1", "R-PI-1"),
        ("pi2", "R-PI-2"),
        ("supply_risk", "R-SC-3"),
        ("final_class", "R-FC-1"),
        ("notifications", "R-SC-2"),
        ("needs_review", "Q2"),
        ("out_of_scope", "R-G-1"),
    ]:
        assert rule in explain(cfg, key).source, key


def test_unknown_key_fails_loudly(cfg):
    with pytest.raises(KeyError):
        explain(cfg, "no_such_term")
