"""Compare two datasets (PLAN.md step 38), for example a company and a copy changed as a scenario.
Application layer, pure.

Per product group: the classes in each dataset side by side, and every difference in what the plan
says and rests on (scores, market share, sites, measures, procedures, shortages). The differences use
the same snapshot comparison as stored plan versions (step 21), so both screens agree.
"""

from .plan_versions import compare_snapshots, plan_snapshot

SUMMARY = ("inn", "in_scope", "patient_impact", "supply_risk", "final_class")


def compare_datasets(a_rows: list[dict], a_snapshot: dict, b_rows: list[dict], b_snapshot: dict) -> dict:
    """{'groups': one row per group in either dataset, 'differences': every difference}.

    a_rows / b_rows: views.portfolio_rows of each dataset; a_snapshot / b_snapshot: plan_snapshot of
    each dataset's groups.
    """
    a = {r["group"]: r for r in a_rows}
    b = {r["group"]: r for r in b_rows}
    differences = compare_snapshots(a_snapshot, b_snapshot)
    count: dict[str, int] = {}
    for d in differences:
        count[d.group_id] = count.get(d.group_id, 0) + 1
    groups = []
    for gid in sorted(set(a) | set(b)):
        ra, rb = a.get(gid), b.get(gid)
        groups.append(
            {
                "group": gid,
                "inn": (ra or rb)["inn"],
                "in_a": ra is not None,
                "in_b": rb is not None,
                **{f"a_{k}": _value(ra, k) for k in SUMMARY[1:]},
                **{f"b_{k}": _value(rb, k) for k in SUMMARY[1:]},
                "class_changed": _value(ra, "final_class") != _value(rb, "final_class"),
                "differences": count.get(gid, 0),
            }
        )
    return {"groups": groups, "differences": differences}


def snapshot_all(ds, results: dict[str, dict]) -> dict:
    """plan_snapshot of every group of a dataset."""
    return plan_snapshot(ds, results, sorted(results))


def _value(row: dict | None, key: str):
    if row is None:
        return None
    value = row.get(key)
    return getattr(value, "value", value)
