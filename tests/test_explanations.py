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


# ---- plain words in the interface (owner's request, 20 Nov 2026) --------------------------------

CODE = __import__("re").compile(r"R-[A-Z]+-\d|SC-C\d|\bQ\d+\b|§|EMA/\d")


def test_hover_texts_are_short_and_every_term_has_one(cfg):
    for key, e in explanations(cfg).items():
        assert e.short and len(e.short) <= 160, (key, len(e.short))


def test_people_see_no_rule_codes_or_document_references(cfg):
    for key, e in explanations(cfg).items():
        for field in ("title", "short", "text"):
            assert not CODE.search(getattr(e, field)), (key, field)


def test_the_compendium_names_the_rule_and_the_ema_document(cfg):
    e = explain(cfg, "pi1")
    assert e.source.startswith("R-PI-1")  # traceability stays
    assert e.based_on.startswith(
        "Therapeutic indication (rule R-PI-1), EMA's guidance on Shortage Prevention Plans"
    )
    assert "section 2.2.1(a)" in e.based_on


def test_compendium_sources_are_in_words(cfg):
    import re

    for key, e in explanations(cfg).items():
        assert not re.search(r"\bS\d\b|PLAN\.md|SPP_REQUIREMENTS", e.based_on), (key, e.based_on)
