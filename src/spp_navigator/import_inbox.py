"""Import inbox (PLAN.md step 47): regular exports from other systems (ERP, regulatory system) mapped
onto the tool's tables, previewed, and applied only when someone approves. Application layer, pure.

A profile says which table a file fills and where each column comes from: a column of the file,
optionally translated by a lookup (an ERP material code to its product group, a site's other name to
its site ID), or a fixed value. Several file rows for the same table row (two ERP materials of one
product) are added up for quantities (units); other numbers keep the larger value. Only mapped columns are compared and changed; the rest of a row is left alone.
Nothing here writes data: database.apply_import does, through the normal logged paths.
"""

import csv
import io
from dataclasses import dataclass, field

from .loaders import FLOAT_COLUMNS, INT_COLUMNS, TABLE_COLUMNS, convert_value, type_name

ADD, CHANGE, SAME, REMOVE, PROBLEM = "add", "change", "same", "remove", "problem"
LOOKUPS = {
    "erp_to_group": "ERP material code → product group (through ERP material codes and products)",
    "site_alias": "site ID or another name of the site → site ID (through site aliases)",
}

# Starting points for common exports; a profile is created from one and can then be changed.
TEMPLATES = {
    "erp_stock": {
        "title": "ERP stock report",
        "table": "stock_positions",
        "file_prefix": "erp_stock",
        "mode": "update",
        "mapping": {
            "product_group_id": {"from": "Material", "lookup": "erp_to_group"},
            "location_site_id": {"from": "Plant", "lookup": "site_alias"},
            "as_of": {"from": "Report date"},
            "on_hand_units": {"from": "Unrestricted stock"},
            "avg_monthly_demand_units": {"from": "Avg monthly consumption"},
            "safety_stock_target_months": {"from": "Safety stock (months)"},
        },
    },
    "rim_products": {
        "title": "Regulatory system product export",
        "table": "products",
        "file_prefix": "rim_product",
        "mode": "update",
        "mapping": {
            "product_id": {"from": "Product ID"},
            "rim_product_code": {"from": "RIM code"},
            "trade_name": {"from": "Trade name"},
            "ma_numbers": {"from": "MA numbers"},
            "markets": {"from": "Markets"},
            "legal_status_by_country": {"from": "Legal status"},
        },
    },
}


@dataclass
class Entry:
    line: str  # file line(s) the row comes from, e.g. "2" or "2, 3"
    key: str  # the table row it fills
    action: str  # add, change, same, remove, problem
    values: dict[str, str] = field(default_factory=dict)
    changes: list[dict] = field(default_factory=list)  # [{field, old, new}]
    problem: str = ""


def read_file(text: str) -> tuple[list[str], list[tuple[int, dict[str, str]]]]:
    """Header and rows of a CSV export (comma, semicolon or tab, decided by the header line)."""
    lines = text.lstrip("﻿").splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    if not lines:
        return [], []
    delimiter = max(("\t", ";", ","), key=lines[0].count)
    reader = csv.reader(io.StringIO("\n".join(lines), newline=""), delimiter=delimiter)
    header = [h.strip() for h in next(reader)]
    rows = [
        (n, {h: (v or "").strip() for h, v in zip(header, values, strict=False)})
        for n, values in enumerate(reader, start=2)
        if any(v.strip() for v in values)
    ]
    return header, rows


def mapping_problems(profile: dict, header: list[str], key_columns: tuple[str, ...]) -> list[str]:
    """Why a profile cannot read this file (missing columns, unknown target columns, no key)."""
    table = profile["table"]
    problems = []
    known = TABLE_COLUMNS.get(table, ())
    for target, rule in profile["mapping"].items():
        if target not in known:
            problems.append(f"{table} has no column {target}")
        if "from" in rule and rule["from"] not in header:
            problems.append(f"the file has no column '{rule['from']}' (for {target})")
        if rule.get("lookup") and rule["lookup"] not in LOOKUPS:
            problems.append(f"unknown lookup '{rule['lookup']}'")
    for k in key_columns:
        if k not in profile["mapping"]:
            problems.append(f"{k} must be mapped: it identifies the rows of {table}")
    return problems


def preview(
    profile: dict, text: str, current: list[dict], lookups_data: dict, key_columns: tuple[str, ...]
) -> tuple[list[Entry], list[str]]:
    """What applying this file would do, row by row. current: the table's rows as text (row_key
    and values); lookups_data: {'erp_to_group': {code: group or problem}, 'site_alias': {name: id}}.
    Returns (entries, file-level problems); with file-level problems there are no entries."""
    header, rows = read_file(text)
    if not header:
        return [], ["The file is empty"]
    problems = mapping_problems(profile, header, key_columns)
    if problems:
        return [], problems
    table, mapping = profile["table"], profile["mapping"]
    merged: dict[str, dict] = {}
    entries: list[Entry] = []
    for line, row in rows:
        values, problem = {}, ""
        for target, rule in mapping.items():
            raw = rule["value"] if "value" in rule else row.get(rule["from"], "")
            if rule.get("lookup"):
                found = lookups_data[rule["lookup"]].get(raw.strip()) or lookups_data[rule["lookup"]].get(
                    raw.strip().lower()
                )
                if found is None or found.startswith("!"):
                    problem = f"{rule['from']} '{raw}': " + (found[1:] if found else "not found")
                    break
                raw = found
            values[target] = raw.strip()
        if not problem:
            for target, value in values.items():
                try:
                    convert_value(target, value)
                except ValueError:
                    problem = f"'{value}' is not a valid {type_name(target)} for {target}"
                    break
        if not problem and any(not values.get(k) for k in key_columns):
            problem = "an identifying value is empty"
        if problem:
            entries.append(Entry(str(line), "", PROBLEM, problem=problem))
            continue
        key = " | ".join(values[k] for k in key_columns)
        if key in merged:  # several file rows for one table row: quantities (…_units) are added up,
            m = merged[key]  # other numbers (targets, shares) keep the larger value
            m["lines"].append(line)
            for c, v in values.items():
                if c in INT_COLUMNS or c in FLOAT_COLUMNS:
                    a, b = convert_value(c, m["values"][c]) or 0, convert_value(c, v) or 0
                    total = a + b if c.endswith("_units") else max(a, b)
                    m["values"][c] = str(int(total)) if c in INT_COLUMNS else f"{total:g}"
        else:
            merged[key] = {"lines": [line], "values": values}
    if table == "stock_positions":  # derived when the export has no months of cover
        for m in merged.values():
            v = m["values"]
            if (
                "months_of_cover" not in mapping
                and v.get("on_hand_units")
                and v.get("avg_monthly_demand_units")
            ):
                demand = float(v["avg_monthly_demand_units"]) or 0
                v["months_of_cover"] = f"{round(float(v['on_hand_units']) / demand, 1):g}" if demand else ""
    existing = {r["row_key"]: r for r in current}
    for key, m in merged.items():
        line = ", ".join(str(n) for n in m["lines"])
        old = existing.get(key)
        if old is None:
            entries.append(Entry(line, key, ADD, values=m["values"]))
            continue
        changes = [
            {"field": c, "old": str(old.get(c, "")), "new": v}
            for c, v in m["values"].items()
            if c not in key_columns and not _same(c, str(old.get(c, "")), v)
        ]
        entries.append(Entry(line, key, CHANGE if changes else SAME, values=m["values"], changes=changes))
    if profile.get("mode") == "mirror":  # rows the export no longer has
        for key in sorted(set(existing) - set(merged)):
            entries.append(Entry("", key, REMOVE))
    order = {PROBLEM: 0, CHANGE: 1, ADD: 2, REMOVE: 3, SAME: 4}
    entries.sort(key=lambda e: (order[e.action], e.key))
    return entries, []


def lookup_tables(raw: dict[str, list[dict]]) -> dict[str, dict[str, str]]:
    """The translation tables, from the dataset's text rows. A value starting with '!' is a problem."""
    group_of_rim = {
        p["rim_product_code"]: p["product_group_id"]
        for p in raw.get("products", [])
        if p.get("rim_product_code")
    }
    erp = {}
    for m in raw.get("erp_material_map", []):
        rim = m.get("rim_product_code") or ""
        if not rim:
            erp[m["erp_material"]] = "!has no product code in the ERP material map"
        elif rim not in group_of_rim:
            erp[m["erp_material"]] = f"!points to product code {rim}, which no product has (retired?)"
        else:
            erp[m["erp_material"]] = group_of_rim[rim]
    sites: dict[str, str] = {s["site_id"]: s["site_id"] for s in raw.get("sites", [])}
    for a in raw.get("site_aliases", []):
        sites[a["alias"]] = a["site_id"]
        sites[a["alias"].lower()] = a["site_id"]
    return {"erp_to_group": erp, "site_alias": sites}


def _same(column: str, old: str, new: str) -> bool:
    try:
        return convert_value(column, old) == convert_value(column, new)
    except ValueError:
        return old == new
