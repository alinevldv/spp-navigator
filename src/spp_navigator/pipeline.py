"""Assess a whole portfolio: load data, apply every rule, return one result per product group."""

from datetime import date
from pathlib import Path


def assess_portfolio(
    data_dir: str | Path, union_list_path: str | Path, cfg: dict, as_of: date
) -> dict[str, dict]:
    """Return {product_group_id: result}. PLAN.md step 3.

    Each result has at least: in_scope (bool), and for in-scope groups pi1, pi2, pi3, sc_level,
    final_class (Level), eu_share_pct (float), sc_c1..sc_c4 (bool), limited_vulnerabilities (bool),
    notification_count (int), needs_review (bool), completeness_issues (list[str]),
    and 'why': the inputs behind each score, for display.
    """
    raise NotImplementedError("PLAN.md step 3")
