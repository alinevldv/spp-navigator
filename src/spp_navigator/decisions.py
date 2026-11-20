"""Reviewer decisions for "needs review" cases (PLAN.md step 12). Application layer, pure functions.

EMA's text does not define one supply chain case (open question Q2): a diversified chain with no open
vulnerabilities but 5 or more counted notifications. The rules apply the documented default and set
needs_review. Here a person records the supply chain level they decide on, with a reason.

What a decision does and does not do:
- It only exists for groups the rules flag with needs_review; other classes cannot be overridden.
- It sets the supply chain risk level; the final class is then recomputed with EMA's matrix (R-FC-1).
- The computed level stays visible next to it, and the "why" records both.
- If the data behind the computed result changes (level, notification count, structural or limited
  flags), the decision is "reopened": it no longer applies until someone decides again.
"""

import copy

from .levels import Level, combine

OPEN, DECIDED, REOPENED = "open", "decided", "reopened"


def review_fingerprint(result: dict) -> str:
    """The computed inputs a decision was made on. A different fingerprint reopens the decision."""
    return (
        f"sc={_value(result.get('sc_level_computed', result['sc_level']))}"
        f"|n={result['notification_count']}"
        f"|structural={bool(result['structural'])}"
        f"|limited={bool(result['limited_vulnerabilities'])}"
    )


def decision_problems(
    result: dict | None, decided_level: str, reason: str, user: str, cfg: dict
) -> list[str]:
    """Why a decision cannot be recorded; empty list = it can. Q2: only flagged cases are decidable."""
    problems = []
    if result is None:
        return ["Unknown product group"]
    if not result.get("in_scope") or not result.get("needs_review"):
        problems.append("Only groups flagged 'needs review' can be decided; other classes follow the rules")
    if decided_level not in {lv.value for lv in Level}:
        problems.append(f"Level must be HIGH, MEDIUM or LOW, not '{decided_level}'")
    minimum = cfg.get("review_decisions", {}).get("min_reason_chars", 20)
    if len(reason.strip()) < minimum:
        problems.append(f"Give a reason of at least {minimum} characters")
    if not user.strip():
        problems.append("Say who is deciding")
    return problems


def apply_decisions(results: dict[str, dict], decisions: list[dict]) -> dict[str, dict]:
    """Results with reviewer decisions applied. The input is not changed.

    decisions: latest decision per group, keys product_group_id, decided_level, reason, user,
    decided_at, fingerprint, computed_level. Adds to every in-scope result: review_status (None,
    'open', 'decided' or 'reopened'), review_decision, sc_level_computed and final_class_computed.
    """
    latest = {d["product_group_id"]: d for d in decisions}
    out = {}
    for gid, r in results.items():
        if not r.get("in_scope"):
            out[gid] = r
            continue
        r = copy.copy(r)
        r["why"] = dict(r["why"])
        r["sc_level_computed"], r["final_class_computed"] = r["sc_level"], r["final_class"]
        decision = latest.get(gid)
        if not r["needs_review"]:
            r["review_status"], r["review_decision"] = None, None
        elif decision is None:
            r["review_status"], r["review_decision"] = OPEN, None
        elif decision["fingerprint"] != review_fingerprint(r):
            r["review_status"], r["review_decision"] = REOPENED, decision
        else:
            decided = Level(decision["decided_level"])
            r["review_status"], r["review_decision"] = DECIDED, decision
            r["sc_level"] = decided
            r["final_class"] = combine(r["pi3"], decided)
        r["why"]["review"] = _why_review(r)
        out[gid] = r
    return out


def review_open(result: dict) -> bool:
    """True while a flagged case still waits for (or needs a new) reviewer decision."""
    return result.get("review_status", OPEN if result.get("needs_review") else None) in (OPEN, REOPENED)


def _why_review(r: dict) -> dict:
    d = r["review_decision"]
    status = r["review_status"]
    if status is None:
        summary = "no review needed"
    elif status == OPEN:
        summary = (
            f"open: default {_value(r['sc_level_computed'])} applied (a case EMA's rules leave open), "
            "waiting for a reviewer decision"
        )
    elif status == REOPENED:
        summary = (
            f"reopened: the data changed after {d['user']} decided {d['decided_level']}; "
            f"default {_value(r['sc_level_computed'])} applies until someone decides again"
        )
    else:
        summary = (
            f"decided {d['decided_level']} by {d['user']} on {_date(d['decided_at'])}: {d['reason']} "
            f"(computed {_value(r['sc_level_computed'])})"
        )
    return {
        "rule": "Q2",
        "name": "Reviewer decision",
        "source": "SPP_REQUIREMENTS.md §11, open question Q2",
        "summary": summary,
        "inputs": {
            "status": status,
            "computed_level": _value(r["sc_level_computed"]),
            "computed_final_class": _value(r["final_class_computed"]),
            "decision": d,
        },
    }


def _value(level: object) -> str:
    return getattr(level, "value", str(level))


def _date(value: object) -> str:
    return value.date().isoformat() if hasattr(value, "date") else str(value)
