"""Unit tests for the scoring rules. Test IDs (TC-xx) match docs/SPP_REQUIREMENTS.md section 5.

Do not change expected values to make a test pass. If a test looks wrong, stop and ask.
"""

from datetime import date

import pytest
from conftest import AS_OF

from spp_navigator.levels import Level, combine
from spp_navigator.rules import (
    StructuralFlags,
    classify_market_share,
    classify_supply_chain,
    classify_therapeutic,
    compute_market_share,
    count_notifications,
    measures_issues,
    structural_flags,
)

H, M, L = Level.HIGH, Level.MEDIUM, Level.LOW


# ---------------------------------------------------------------- matrix M
@pytest.mark.parametrize(
    "row,col,expected",
    [
        (H, H, H),
        (H, M, H),
        (M, H, H),
        (H, L, M),
        (L, H, M),
        (M, M, M),
        (M, L, M),
        (L, M, M),
        (L, L, L),
    ],
)
def test_matrix_M_TC19(row, col, expected):
    assert combine(row, col) == expected


# ---------------------------------------------------------------- R-REF-1 / R-PI-1
def test_union_list_loads_299_entries(union_list):
    assert len(union_list) == 299
    assert all(len(code) == 7 for code in union_list)


def test_TC07_amoxicillin_oral_is_on_union_list(union_list):
    assert classify_therapeutic("J01CA04", ["oral use"], union_list, []) == H


def test_TC08_esomeprazole_oral_route_not_listed(union_list):
    assert classify_therapeutic("A02BC05", ["oral use"], union_list, []) == L


def test_esomeprazole_iv_route_is_listed(union_list):
    assert classify_therapeutic("A02BC05", ["intravenous use"], union_list, []) == H


def test_TC06_national_list_only_is_medium(union_list):
    national = [{"atc": "L01FG01", "country": "FR", "list_name": "test list"}]
    assert classify_therapeutic("L01FG01", ["intravenous use"], union_list, national) == M


# ---------------------------------------------------------------- R-PI-2
@pytest.mark.parametrize(
    "eu,mx,expected,case",
    [
        (60, 60, H, "TC-01"),
        (30, 30, M, "TC-02"),
        (10, 70, M, "TC-03"),
        (10, 40, L, "TC-04"),
        (50, 50, M, "TC-05 exactly 50"),
        (25, 30, M, "TC-05 exactly 25"),
        (24.9, 50, L, "TC-05 just below 25, no country above 50"),
        (50.1, 50.1, H, "just above 50"),
    ],
)
def test_classify_market_share(eu, mx, expected, case, cfg):
    assert classify_market_share(eu, mx, cfg) == expected, case


def _rows(country, months, own, total, restricted=False):
    return [
        dict(country=country, month=m, own_units=own, total_market_units=total, restricted_supply=restricted)
        for m in months
    ]


WINDOW = ["2025-11", "2025-12"] + [f"2026-{m:02d}" for m in range(1, 11)]


def test_TC09_market_share_window_restricted_months_and_denominator(cfg):
    normal = [m for m in WINDOW if m not in ("2026-03", "2026-04")]
    rows = (
        _rows("DE", normal, 30, 100)
        + _rows("DE", ["2026-03", "2026-04"], 5, 100, restricted=True)
        + _rows("DE", ["2025-10"], 100, 100)  # outside the window: ignored
        + _rows("FR", WINDOW, 0, 100)  # not sold in FR: still in the denominator
        + _rows("CH", WINDOW, 100, 100)
    )  # not EU: ignored
    ms = compute_market_share(rows, AS_OF, cfg)
    assert ms.eu_share_pct == pytest.approx(100 * 300 / 2200)  # DE 300/1000 + FR 0/1200
    assert ms.max_country == "DE"
    assert ms.max_country_share_pct == pytest.approx(30.0)


def test_market_share_includes_restricted_months_when_configured(cfg):
    cfg2 = {**cfg, "market_share": {**cfg["market_share"], "exclude_restricted_months": False}}
    normal = [m for m in WINDOW if m not in ("2026-03", "2026-04")]
    rows = _rows("DE", normal, 30, 100) + _rows("DE", ["2026-03", "2026-04"], 5, 100, restricted=True)
    assert compute_market_share(rows, AS_OF, cfg2).eu_share_pct == pytest.approx(310 / 12)


# ---------------------------------------------------------------- R-SC-1
COUNTRY = {"A1": "CN", "A2": "IN", "A3": "ES", "F1": "CZ", "F2": "PT", "F3": "SK", "F4": "CZ"}


def _link(step, site, share, material="API", status="approved"):
    return dict(
        step_code=step,
        material=material,
        site_id=site,
        volume_share_pct=share,
        approval_status=status,
        active=True,
    )


DIVERSIFIED = [
    _link("ActSub", "A1", 40),
    _link("ActSub", "A2", 30),
    _link("ActSub", "A3", 30),
    _link("FinProdMan", "F1", 34, "FP"),
    _link("FinProdMan", "F2", 33, "FP"),
    _link("FinProdMan", "F3", 33, "FP"),
]


def test_TC13_diversified_chain_has_no_flags(cfg):
    f = structural_flags(DIVERSIFIED, COUNTRY, [], cfg)
    assert (f.c1, f.c2, f.c3, f.c4, f.limited) == (False, False, False, False, False)


def test_TC10_single_finished_product_site(cfg):
    links = DIVERSIFIED[:3] + [_link("FinProdMan", "F1", 100, "FP")]
    f = structural_flags(links, COUNTRY, [], cfg)
    assert f.c1 and f.c2 and f.c3


def test_TC12_two_api_sites_triggers_c1(cfg):
    links = [lk for lk in DIVERSIFIED if lk["site_id"] != "A3"]
    links = [dict(lk, volume_share_pct=50) if lk["step_code"] == "ActSub" else lk for lk in links]
    assert structural_flags(links, COUNTRY, [], cfg).c1


def test_submitted_site_counts(cfg):
    links = DIVERSIFIED[:5] + [_link("FinProdMan", "F3", 0, "FP", status="submitted")]
    links = [dict(lk, volume_share_pct=50) if lk["site_id"] in ("F1", "F2") else lk for lk in links]
    assert not structural_flags(links, COUNTRY, [], cfg).c1


def test_combination_product_checks_each_api(cfg):
    second_api = [_link("ActSub", "A1", 50, "API-2"), _link("ActSub", "A2", 50, "API-2")]
    assert structural_flags(DIVERSIFIED + second_api, COUNTRY, [], cfg).c1


def test_all_fp_sites_in_one_country_triggers_c2(cfg):
    country = dict(COUNTRY, F2="CZ", F3="CZ")
    assert structural_flags(DIVERSIFIED, country, [], cfg).c2


@pytest.mark.parametrize("share,expected", [(80, True), (79, False)])
def test_high_share_threshold_c3(share, expected, cfg):
    rest = (100 - share) / 2
    links = DIVERSIFIED[:3] + [
        _link("FinProdMan", "F1", share, "FP"),
        _link("FinProdMan", "F2", rest, "FP"),
        _link("FinProdMan", "F3", rest, "FP"),
    ]
    assert structural_flags(links, COUNTRY, [], cfg).c3 is expected


def test_TC17_open_unmitigated_vulnerability_triggers_c4(cfg):
    vul = [dict(status="open", mitigation="")]
    f = structural_flags(DIVERSIFIED, COUNTRY, vul, cfg)
    assert f.c4 and not f.limited


def test_TC15_mitigated_vulnerability_is_limited_not_structural(cfg):
    vul = [dict(status="mitigated", mitigation="Second supplier qualified")]
    f = structural_flags(DIVERSIFIED, COUNTRY, vul, cfg)
    assert not f.c4 and f.limited


# ---------------------------------------------------------------- R-SC-2
def _ev(eid, start, end, status="Resolved"):
    return dict(event_id=eid, start_date=start, end_date=end, status=status)


def _n(eid, *countries):
    return [dict(event_id=eid, country=c) for c in countries]


def test_TC18_notification_counting(cfg):
    events = [
        _ev("E1", date(2025, 3, 1), date(2025, 5, 1)),  # counts x4
        _ev("E2", date(2026, 5, 4), date(2026, 5, 22)),  # 18 days: no
        _ev("E3", date(2022, 9, 5), date(2023, 1, 10)),  # older than 36 months: no
        _ev("E4", date(2025, 10, 1), date(2025, 11, 20)),  # counts for PT only, not CH
        _ev("E5", date(2026, 9, 29), None, "Potential"),  # no end date: no
        _ev("E6", date(2024, 1, 8), date(2024, 5, 31)),  # EMA counts
    ]
    notes = (
        _n("E1", "DE", "FR", "NL", "BE")
        + _n("E2", "DE")
        + _n("E3", "FR")
        + _n("E4", "PT", "CH")
        + _n("E5", "EU")
        + _n("E6", "EU")
    )
    assert count_notifications(events, notes, AS_OF, cfg) == 6


def test_exactly_30_days_does_not_count(cfg):
    events = [_ev("E1", date(2026, 1, 1), date(2026, 1, 31))]
    assert count_notifications(events, _n("E1", "DE"), AS_OF, cfg) == 0


# ---------------------------------------------------------------- R-SC-3
def _flags(structural=False, limited=False):
    return StructuralFlags(c1=structural, c2=False, c3=False, c4=False, limited=limited)


@pytest.mark.parametrize(
    "structural,limited,n,expected,review,case",
    [
        (True, False, 7, H, False, "TC-10"),
        (True, False, 5, M, False, "TC-11 exactly 5"),
        (True, False, 0, M, False, "TC-12 structural, no shortages"),
        (False, False, 0, L, False, "TC-13"),
        (False, False, 3, M, False, "TC-14 alternative a"),
        (False, True, 0, M, False, "TC-15 alternative b"),
        (False, True, 9, M, False, "alternative b ignores the count"),
        (False, False, 5, M, True, "Q2 undefined: diversified with 5"),
        (False, False, 6, M, True, "TC-16 undefined: diversified with 6"),
        (True, False, 8, H, False, "TC-17"),
    ],
)
def test_classify_supply_chain(structural, limited, n, expected, review, case, cfg):
    assert classify_supply_chain(_flags(structural, limited), n, cfg) == (expected, review), case


# ---------------------------------------------------------------- R-MM-1
def _m(code, in_place=True, description="", procedure_id=""):
    return dict(measure_code=code, in_place=in_place, description=description, procedure_id=procedure_id)


def test_TC20_low_needs_yes_no_only():
    measures = [_m(c) for c in ("M-01", "M-02", "M-03", "M-04")]
    assert measures_issues(L, measures, {"PR01"}) == []


def test_TC21_medium_missing_description_is_reported():
    measures = [
        _m("M-01", description="Buffer stock 2 months"),
        _m("M-02"),
        _m("M-03", procedure_id="PR02"),
        _m("M-04", procedure_id="PR03"),
    ]
    issues = measures_issues(M, measures, {"PR01", "PR02", "PR03"})
    assert len(issues) == 1 and "M-02" in issues[0]


def test_unknown_procedure_is_reported():
    measures = [
        _m("M-01", description="x"),
        _m("M-02", procedure_id="PR99"),
        _m("M-03", procedure_id="PR02"),
        _m("M-04", procedure_id="PR03"),
    ]
    assert any("M-02" in i for i in measures_issues(H, measures, {"PR01", "PR02", "PR03"}))


def test_missing_measure_row_is_reported():
    measures = [_m("M-01"), _m("M-02"), _m("M-03")]
    assert any("M-04" in i for i in measures_issues(L, measures, set()))


# ---------------------------------------------------------------- added in step 2: the "why" details
from spp_navigator.reference import load_union_list_details  # noqa: E402
from spp_navigator.rules import (  # noqa: E402
    critical_list_match,
    lookback_start,
    market_window,
    notification_decisions,
)


def test_R_REF_1_union_list_keeps_version_and_inclusion_date(union_list):
    from conftest import UNION_LIST

    details = load_union_list_details(UNION_LIST)
    assert details.reference == "EMA/229885/2026"
    assert "version 2.1" in details.title
    assert details.published_on == date(2026, 11, 4)
    assert details.entries["J01CA04"].included_on is not None
    dates = [e.included_on for e in details.entries.values()]
    assert (
        dates.count(date(2023, 12, 1)),
        dates.count(date(2024, 12, 16)),
        dates.count(date(2025, 12, 1)),
    ) == (
        262,
        28,
        9,
    )


def test_R_PI_1_TC06_national_list_reference_is_stored(union_list):
    national = [{"atc": "L01FG01", "country": "FR", "list_name": "test list"}]
    match = critical_list_match("L01FG01", ["intravenous use"], union_list, national)
    assert not match.on_union_list and match.national_lists[0]["list_name"] == "test list"


def test_R_PI_1_route_matching_ignores_case(union_list):
    assert classify_therapeutic("J01CA04", ["Oral use"], union_list, []) == H


def test_R_PI_2_window_is_12_months_before_as_of_month():
    window = market_window(AS_OF, 12)
    assert window[0] == "2025-11" and window[-1] == "2026-10" and len(window) == 12


def test_R_PI_2_details_list_countries_and_excluded_months(cfg):
    rows = _rows("DE", WINDOW, 30, 100) + _rows("FR", ["2026-03"], 5, 100, restricted=True)
    ms = compute_market_share(rows, AS_OF, cfg)
    assert ms.by_country == {"DE": pytest.approx(30.0)}
    assert ms.excluded_restricted == [("FR", "2026-03")]
    assert ms.window == ("2025-11", "2026-10")


def test_R_PI_2_no_market_data_gives_zero_share(cfg):
    ms = compute_market_share([], AS_OF, cfg)
    assert ms.eu_share_pct == 0 and ms.max_country == ""
    assert classify_market_share(ms.eu_share_pct, ms.max_country_share_pct, cfg) == L


def test_R_SC_1_reasons_name_the_criterion(cfg):
    links = DIVERSIFIED[:3] + [_link("FinProdMan", "F1", 100, "FP")]
    reasons = structural_flags(links, COUNTRY, [], cfg).reasons
    assert any(r.startswith("Few sites") and "finished product" in r for r in reasons)  # SC-C1
    assert any(r.startswith("High volume at one site") and "F1" in r for r in reasons)  # SC-C3


def test_R_SC_1_inactive_approved_site_still_counts_for_c1(cfg):
    links = DIVERSIFIED[:5] + [dict(_link("FinProdMan", "F3", 0, "FP"), active=False)]
    assert not structural_flags(links, COUNTRY, [], cfg).c1


def test_R_SC_2_lookback_start_is_36_months_before():
    assert lookback_start(AS_OF, 36) == date(2023, 11, 19)
    assert lookback_start(date(2026, 3, 31), 1) == date(2026, 2, 28)


def test_R_SC_2_TC18_decisions_explain_each_notification(cfg):
    events = [
        _ev("E2", date(2026, 5, 4), date(2026, 5, 22)),
        _ev("E4", date(2025, 10, 1), date(2025, 11, 20)),
        _ev("E5", date(2026, 9, 29), None, "Potential"),
    ]
    notes = _n("E2", "DE") + _n("E4", "PT", "CH") + _n("E5", "EU")
    got = {
        (d.event_id, d.country): (d.counted, d.reason)
        for d in notification_decisions(events, notes, AS_OF, cfg)
    }
    assert got[("E4", "PT")] == (True, "counted")
    assert not got[("E4", "CH")][0] and "CH" in got[("E4", "CH")][1]
    assert not got[("E2", "DE")][0] and "18 days" in got[("E2", "DE")][1]
    assert not got[("E5", "EU")][0] and "no end date" in got[("E5", "EU")][1]


def test_R_MM_1_unanswered_in_place_is_reported():
    measures = [_m("M-01", in_place=None), _m("M-02"), _m("M-03"), _m("M-04")]
    assert any("M-01" in i and "not answered" in i for i in measures_issues(L, measures, set()))


def test_R_MM_1_m01_cannot_use_a_procedure_instead_of_a_description():
    measures = [
        _m("M-01", procedure_id="PR01"),
        _m("M-02", procedure_id="PR01"),
        _m("M-03", procedure_id="PR02"),
        _m("M-04", procedure_id="PR03"),
    ]
    issues = measures_issues(H, measures, {"PR01", "PR02", "PR03"})
    assert len(issues) == 1 and issues[0].startswith("M-01")
