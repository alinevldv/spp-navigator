"""Property-based boundary tests (PLAN.md step 24).

Hypothesis generates many inputs around every threshold and checks that the rules always behave as
SPP_REQUIREMENTS.md section 4 says. Each property is written from the requirements text, not from
the code, so a disagreement between the two shows up as a failing example.
"""

from datetime import date, timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

from spp_navigator.levels import Level, combine
from spp_navigator.rules import (
    StructuralFlags,
    classify_market_share,
    classify_supply_chain,
    compute_market_share,
    count_notifications,
)

LEVELS = st.sampled_from(list(Level))
SHARE = st.floats(min_value=0, max_value=100, allow_nan=False)
AS_OF = date(2026, 11, 19)
ORDER = {Level.LOW: 0, Level.MEDIUM: 1, Level.HIGH: 2}


# ---------------------------------------------------------------- matrix M
@given(LEVELS, LEVELS)
def test_matrix_M_is_symmetric_and_follows_the_table(a, b):
    result = combine(a, b)
    assert result == combine(b, a)
    if a == b:
        assert result == a
    # HIGH needs one HIGH and the other at least MEDIUM; LOW needs both LOW; everything else MEDIUM.
    expected = (
        Level.HIGH
        if Level.HIGH in (a, b) and Level.LOW not in (a, b)
        else Level.LOW
        if a == b == Level.LOW
        else Level.MEDIUM
    )
    assert result == expected


# ---------------------------------------------------------------- R-PI-2
@given(SHARE, SHARE)
def test_R_PI_2_classification_matches_the_requirements(cfg, eu, top):
    level = classify_market_share(eu, top, cfg)
    if eu > 50:
        assert level == Level.HIGH
    elif eu >= 25:
        assert level == Level.MEDIUM
    elif top > 50:
        assert level == Level.MEDIUM
    else:
        assert level == Level.LOW


@given(SHARE, SHARE, st.floats(min_value=0, max_value=50, allow_nan=False))
def test_R_PI_2_a_higher_eu_share_never_lowers_the_level(cfg, eu, top, rise):
    assert (
        ORDER[classify_market_share(min(100, eu + rise), top, cfg)]
        >= ORDER[classify_market_share(eu, top, cfg)]
    )


WINDOW = ["2025-11", "2025-12"] + [f"2026-{m:02d}" for m in range(1, 11)]


@st.composite
def market_rows(draw):
    rows = []
    for country in draw(
        st.lists(st.sampled_from(["DE", "FR", "IT", "MT", "PL"]), min_size=1, max_size=5, unique=True)
    ):
        for month in WINDOW:
            total = draw(st.integers(min_value=1, max_value=10_000))
            rows.append(
                dict(
                    country=country,
                    month=month,
                    own_units=draw(st.integers(0, total)),
                    total_market_units=total,
                    restricted_supply=False,
                )
            )
    return rows


@settings(max_examples=60)
@given(market_rows(), st.integers(min_value=2, max_value=7))
def test_R_PI_2_shares_are_proper_and_scale_free(cfg, rows, k):
    ms = compute_market_share(rows, AS_OF, cfg)
    assert 0 <= ms.eu_share_pct <= 100 and 0 <= ms.max_country_share_pct <= 100
    # The EU share is a weighted average of the country shares, so it lies between them.
    assert min(ms.by_country.values()) - 1e-9 <= ms.eu_share_pct <= max(ms.by_country.values()) + 1e-9
    scaled = [
        dict(r, own_units=r["own_units"] * k, total_market_units=r["total_market_units"] * k) for r in rows
    ]
    assert abs(compute_market_share(scaled, AS_OF, cfg).eu_share_pct - ms.eu_share_pct) < 1e-9


@settings(max_examples=60)
@given(market_rows(), st.integers(0, 10_000), st.integers(1, 10_000))
def test_R_PI_2_non_eu_and_restricted_rows_do_not_count(cfg, rows, own, total):
    before = compute_market_share(rows, AS_OF, cfg).eu_share_pct
    extra = [
        dict(
            country="CH",
            month="2026-05",
            own_units=min(own, total),
            total_market_units=total,
            restricted_supply=False,
        ),
        dict(
            country="DE",
            month="2026-06",
            own_units=min(own, total),
            total_market_units=total,
            restricted_supply=True,
        ),
    ]
    assert abs(compute_market_share(rows + extra, AS_OF, cfg).eu_share_pct - before) < 1e-9


# ---------------------------------------------------------------- R-SC-3
FLAGS = st.builds(
    StructuralFlags,
    c1=st.booleans(),
    c2=st.booleans(),
    c3=st.booleans(),
    c4=st.booleans(),
    limited=st.booleans(),
)


@given(FLAGS, st.integers(min_value=0, max_value=40))
def test_R_SC_3_level_matches_the_requirements(cfg, flags, n):
    if flags.structural:
        flags.limited = False  # 'limited' only applies when nothing structural is met (Q9)
    level, review = classify_supply_chain(flags, n, cfg)
    if flags.structural:
        assert (level, review) == ((Level.HIGH, False) if n > 5 else (Level.MEDIUM, False))
    elif n == 0 and not flags.limited:
        assert (level, review) == (Level.LOW, False)
    elif flags.limited:
        assert (level, review) == (Level.MEDIUM, False)  # alternative (b)
    elif n < 5:
        assert (level, review) == (Level.MEDIUM, False)  # alternative (a)
    else:
        assert (level, review) == (Level.MEDIUM, True)  # Q2: undefined, default + review
    assert level != Level.HIGH or flags.structural  # HIGH always needs a structural weakness


# ---------------------------------------------------------------- R-SC-2
@st.composite
def event(draw):
    start = AS_OF - timedelta(days=draw(st.integers(min_value=0, max_value=1500)))
    length = draw(st.integers(min_value=1, max_value=200))
    return dict(event_id="E1", start_date=start, end_date=start + timedelta(days=length), status="Resolved")


@given(
    event(), st.lists(st.sampled_from(["DE", "FR", "IT", "EU", "NL"]), min_size=1, max_size=5, unique=True)
)
def test_R_SC_2_each_authority_counts_once_and_only_for_qualifying_shortages(cfg, ev, countries):
    notes = [dict(event_id="E1", country=c) for c in countries]
    n = count_notifications([ev], notes, AS_OF, cfg)
    duration = (ev["end_date"] - ev["start_date"]).days
    in_window = ev["start_date"] >= date(2023, 11, 19)
    assert n == (len(countries) if duration > 30 and in_window else 0)
    # A notification to an authority outside the EU/EEA never changes the count.
    assert count_notifications([ev], notes + [dict(event_id="E1", country="CH")], AS_OF, cfg) == n
