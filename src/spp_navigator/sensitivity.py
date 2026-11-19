"""Risk matrix and "near the threshold" (PLAN.md step 14). Application layer, pure functions.

No new rule: the existing rules (R-PI-2, R-SC-3, matrix M) are rerun on slightly changed inputs to
see which small change would move a score. "Near" is company policy (config sensitivity):
- a market share within N percentage points of an R-PI-2 boundary,
- one notification more or fewer moving the supply chain level (R-SC-3),
- exactly one structural criterion met, so removing it would change the level.
Adding a structural criterion is shown as "what would change" but does not make a group "near",
since almost every diversified chain would change if it lost its diversity.
"""

from dataclasses import dataclass

from .levels import Level, combine
from .rules import StructuralFlags, classify_market_share, classify_supply_chain

LEVELS = (Level.HIGH, Level.MEDIUM, Level.LOW)


@dataclass
class Change:
    driver: str  # market share, notifications, structural
    description: str  # what changes, in plain words
    score: str  # the score that moves: PI-2, SC
    score_before: str
    score_after: str
    final_before: str
    final_after: str
    near: bool  # counts towards "near the threshold"

    @property
    def changes_final(self) -> bool:
        return self.final_before != self.final_after


def risk_matrix(results: dict[str, dict]) -> dict[str, dict[str, list[str]]]:
    """{patient impact: {supply chain risk: [group ids]}} for in-scope groups, HIGH first."""
    grid = {pi.value: {sc.value: [] for sc in LEVELS} for pi in LEVELS}
    for gid, r in sorted(results.items()):
        if r.get("in_scope"):
            grid[_v(r["pi3"])][_v(r["sc_level"])].append(gid)
    return grid


def sensitivity(result: dict, cfg: dict) -> list[Change]:
    """The small changes that would move one of this group's scores (empty when none would)."""
    if not result.get("in_scope"):
        return []
    near_points = cfg.get("sensitivity", {}).get("market_share_points", 3)
    return [
        c
        for c in _market_share_changes(result, cfg, near_points)
        + _notification_changes(result, cfg)
        + _structural_changes(result, cfg)
        if c.score_before != c.score_after
    ]


def is_near(result: dict, cfg: dict) -> bool:
    """True when a small change (see module docstring) would move one of the group's scores."""
    return any(c.near for c in sensitivity(result, cfg))


# ---- the three kinds of change ------------------------------------------------------------------


def _market_share_changes(r: dict, cfg: dict, points: float) -> list[Change]:
    eu, top = r["eu_share_pct"], r["max_country_share_pct"]
    pi2 = Level(_v(r["pi2"]))
    out = []
    for label, new_eu, new_top in (
        (f"EU share {eu:.1f}% rises by {points} points", eu + points, top),
        (f"EU share {eu:.1f}% falls by {points} points", max(0.0, eu - points), top),
        (f"Highest country share ({r['max_country']} {top:.1f}%) rises by {points} points", eu, top + points),
        (
            f"Highest country share ({r['max_country']} {top:.1f}%) falls by {points} points",
            eu,
            max(0.0, top - points),
        ),
    ):
        new_pi2 = classify_market_share(new_eu, new_top, cfg)
        if new_pi2 == pi2:
            continue
        final_after = combine(combine(Level(_v(r["pi1"])), new_pi2), Level(_v(r["sc_level"])))
        out.append(_change("market share", label, "PI-2", pi2, new_pi2, r, final_after, near=True))
    return out


def _notification_changes(r: dict, cfg: dict) -> list[Change]:
    if r.get("review_status") == "decided":
        return []  # a reviewer decided the supply level; the count no longer sets it alone
    n, flags = r["notification_count"], _flags(r)
    sc = Level(_v(r["sc_level"]))
    out = []
    for label, new_n in (
        (f"one more counted notification ({n} -> {n + 1})", n + 1),
        (f"one fewer counted notification ({n} -> {n - 1})", n - 1),
    ):
        if new_n < 0:
            continue
        new_sc, _ = classify_supply_chain(flags, new_n, cfg)
        if new_sc != sc:
            out.append(
                _change(
                    "notifications", label, "SC", sc, new_sc, r, combine(Level(_v(r["pi3"])), new_sc), True
                )
            )
    return out


def _structural_changes(r: dict, cfg: dict) -> list[Change]:
    if r.get("review_status") == "decided":
        return []
    flags, n = _flags(r), r["notification_count"]
    sc = Level(_v(r["sc_level"]))
    met = [c for c in ("c1", "c2", "c3", "c4") if getattr(flags, c)]
    out = []
    if len(met) == 1:  # removing the only criterion met would end "structural"
        without = StructuralFlags(**{**_flag_dict(flags), met[0]: False})
        new_sc, _ = classify_supply_chain(without, n, cfg)
        label = f"the only structural criterion met (SC-{met[0].upper()}) is resolved"
        out.append(
            _change("structural", label, "SC", sc, new_sc, r, combine(Level(_v(r["pi3"])), new_sc), True)
        )
    if not met:
        with_one = StructuralFlags(**{**_flag_dict(flags), "c1": True, "limited": False})
        new_sc, _ = classify_supply_chain(with_one, n, cfg)
        label = "a structural weakness appears (for example a site lost, SC-C1)"
        out.append(
            _change("structural", label, "SC", sc, new_sc, r, combine(Level(_v(r["pi3"])), new_sc), False)
        )
    return out


# ---- helpers ------------------------------------------------------------------------------------


def _flags(r: dict) -> StructuralFlags:
    return StructuralFlags(
        c1=bool(r["sc_c1"]),
        c2=bool(r["sc_c2"]),
        c3=bool(r["sc_c3"]),
        c4=bool(r["sc_c4"]),
        limited=bool(r["limited_vulnerabilities"]),
    )


def _flag_dict(f: StructuralFlags) -> dict:
    return {"c1": f.c1, "c2": f.c2, "c3": f.c3, "c4": f.c4, "limited": f.limited}


def _change(driver, description, score, before, after, r, final_after, near) -> Change:
    return Change(
        driver, description, score, _v(before), _v(after), _v(r["final_class"]), _v(final_after), near
    )


def _v(level: object) -> str:
    return getattr(level, "value", str(level))
