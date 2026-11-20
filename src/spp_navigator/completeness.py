"""Section-by-section completeness of an SPP, for guided forms and the export gate (PLAN.md step 13).

Application layer. For each section of the plan this lists the required fields, where each one is
stored (table, row, column) so a form can edit it, and its status:
  filled · justified (named in data_gaps with a justification, R-G-8) · missing · not required.
The export gate (spp_document.export_blockers) uses the same section 1 check, so the meter and the
gate always agree.
"""

from dataclasses import dataclass, field

from .levels import Level
from .loaders import Dataset
from .rules import CRISIS_FIELDS, MEASURE_CODES, measures_issues

FILLED, JUSTIFIED, MISSING, NOT_REQUIRED = "filled", "justified", "missing", "not required"

# Section 1 fields that are stored in a column of products.csv (one value per product) or of the
# MAH's row in legal_entities.csv. Fields not listed come from other tables (sites, pack sizes).
PRODUCT_COLUMNS = {
    "P-01": ["trade_name"],
    "P-02": ["inn"],
    "P-06": ["atc"],
    "P-07": ["therapeutic_indication"],
    "P-08": ["pharmaceutical_form"],
    "P-09": ["strength"],
    "P-10": ["routes"],
    "P-12": ["ma_procedure", "member_states_involved", "ma_numbers"],
    "P-13": ["markets"],
}
MAH_COLUMNS = {
    "P-14": ["name"],
    "P-15": ["address"],
    "P-16": ["ispoc_name"],
    "P-17": ["ispoc_email", "ispoc_phone"],
}
EDITED_ELSEWHERE = {
    "P-03": "supply chain map (supply_links)",
    "P-04": "supply chain map (supply_links)",
    "P-05": "key inputs (key_inputs)",
    "P-11": "pack sizes (pack_sizes)",
}


@dataclass
class Edit:
    """One stored value a form can change (through database.update_value)."""

    table: str
    row_key: str
    column: str
    label: str
    value: str


@dataclass
class FieldStatus:
    field_id: str
    label: str
    status: str
    edits: list[Edit] = field(default_factory=list)
    note: str = ""  # e.g. where to edit a field that has no inline form


@dataclass
class SectionStatus:
    section: str
    owner_role: str
    fields: list[FieldStatus]

    @property
    def required(self) -> int:
        return sum(f.status != NOT_REQUIRED for f in self.fields)

    @property
    def done(self) -> int:
        return sum(f.status in (FILLED, JUSTIFIED) for f in self.fields)


def plan_sections(ds: Dataset, result: dict, cfg: dict) -> list[SectionStatus]:
    """Every section of one in-scope group's plan with its fields and their status."""
    gid = result["product_group_id"]
    justified = justified_fields(result)
    owners = {s["section"]: s["owner_role"] for s in cfg.get("signoffs", [])}
    sections = [
        SectionStatus("Product details", owners.get("Product details", ""), _section_1(ds, gid, justified)),
        SectionStatus("Management measures", owners.get("Management measures", ""), _measures(ds, result)),
    ]
    crisis = next((c for c in ds.tables.get("crisis_list_info", []) if c["product_group_id"] == gid), None)
    if crisis is None and result.get("crisis_actions"):  # R-CR-4: in a crisis action, the block is required
        crisis = {"product_group_id": gid}
    if crisis is not None:  # the crisis-list block exists only for products on a crisis list
        sections.append(
            SectionStatus(
                "Crisis-list block", owners.get("Management measures", ""), _crisis(crisis, justified)
            )
        )
    return sections


def completeness_percent(sections: list[SectionStatus]) -> int:
    """Share of required fields that are filled or justified, 0-100."""
    required = sum(s.required for s in sections)
    return 100 if required == 0 else round(100 * sum(s.done for s in sections) / required)


def section_1_missing(ds: Dataset, gid: str, justified: set[str]) -> list[tuple[str, str]]:
    """(field ID, label) of required section 1 fields that are empty and not justified (R-G-8)."""
    return [(f.field_id, f.label) for f in _section_1(ds, gid, justified) if f.status == MISSING]


def justified_fields(result: dict) -> set[str]:
    """Field IDs named in a data gap that has a justification (R-G-8)."""
    import re

    found: set[str] = set()
    for g in result.get("data_gaps", []):
        if (g.get("justification") or "").strip():
            found.update(re.findall(r"\b(?:[A-Z]{1,2}-\d{2}|SC-MAP)\b", g["field_id"]))
    return found


# ---- sections ----------------------------------------------------------------------------------


def _section_1(ds: Dataset, gid: str, justified: set[str]) -> list[FieldStatus]:
    from .spp_document import OPTIONAL_FIELDS, SECTION_1_FIELDS, section_1_value

    products = ds.rows_for_group("products", gid)
    mah = _mah_row(ds, products)
    out = []
    for field_id, label, _ in SECTION_1_FIELDS:
        short = label.split(":")[0]
        edits: list[Edit] = []
        if field_id in PRODUCT_COLUMNS:
            for p in products:
                for col in PRODUCT_COLUMNS[field_id]:
                    edits.append(
                        Edit("products", p["product_id"], col, f"{p['product_id']} {col}", _s(p.get(col)))
                    )
        elif field_id in MAH_COLUMNS and mah:
            for col in MAH_COLUMNS[field_id]:
                edits.append(Edit("legal_entities", mah["entity_id"], col, col, _s(mah.get(col))))
        # Every product must have the value (two strengths in one group: both need it).
        filled = all(e.value for e in edits) if edits else bool(section_1_value(ds, gid, field_id).strip())
        if field_id in OPTIONAL_FIELDS:
            status = NOT_REQUIRED
        elif filled:
            status = FILLED
        elif field_id in justified:
            status = JUSTIFIED
        else:
            status = MISSING
        out.append(FieldStatus(field_id, short, status, edits, EDITED_ELSEWHERE.get(field_id, "")))
    return out


def _measures(ds: Dataset, result: dict) -> list[FieldStatus]:
    gid = result["product_group_id"]
    rows = {
        m["measure_code"]: m for m in ds.tables.get("management_measures", []) if m["product_group_id"] == gid
    }
    procedure_ids = {p["procedure_id"] for p in ds.tables.get("procedures", [])}
    final = Level(getattr(result["final_class"], "value", result["final_class"]))
    out = []
    for code in MEASURE_CODES:
        m = rows.get(code)
        # R-MM-1: reuse the rule itself, one measure at a time.
        issues = [i for i in measures_issues(final, list(rows.values()), procedure_ids) if i.startswith(code)]
        edits = []
        if m is not None:
            key = f"{gid} | {code}"
            edits = [
                Edit("management_measures", key, "in_place", "In place (Y/N)", _yn(m.get("in_place"))),
                Edit("management_measures", key, "description", "Description", _s(m.get("description"))),
                Edit(
                    "management_measures", key, "procedure_id", "Company procedure", _s(m.get("procedure_id"))
                ),
            ]
        note = "; ".join(i.split(": ", 1)[-1] for i in issues)
        out.append(FieldStatus(code, _MEASURE_LABELS[code], MISSING if issues else FILLED, edits, note))
    return out


def _crisis(crisis: dict, justified: set[str]) -> list[FieldStatus]:
    out = []
    for field_id, (column, label) in CRISIS_FIELDS.items():
        value = _s(crisis.get(column))
        status = FILLED if value else JUSTIFIED if field_id in justified else MISSING
        edit = Edit("crisis_list_info", crisis["product_group_id"], column, label, value)
        out.append(FieldStatus(field_id, label[:1].upper() + label[1:], status, [edit]))
    return out


_MEASURE_LABELS = {
    "M-01": "Risk control strategy",
    "M-02": "Detecting and notifying supply disruptions",
    "M-03": "Checking effectiveness, review and update",
    "M-04": "Demand forecast methodology",
}


def _mah_row(ds: Dataset, products: list[dict]) -> dict:
    entity = products[0].get("mah_entity_id") if products else None
    return next((e for e in ds.tables.get("legal_entities", []) if e["entity_id"] == entity), {})


def _s(value: object) -> str:
    return "" if value is None else str(value).strip()


def _yn(value: object) -> str:
    return {True: "Y", False: "N"}.get(value, "")  # type: ignore[arg-type]


# ---- data-gap justifications (R-G-8) ------------------------------------------------------------


def known_field_ids() -> set[str]:
    """Field IDs a data gap may name: section 1, the crisis-list block and the supply chain fields."""
    from .spp_document import SECTION_1_FIELDS

    return (
        {f for f, _, _ in SECTION_1_FIELDS}
        | set(CRISIS_FIELDS)
        | {"SC-MAP", "SC-01", "SC-02", "SC-03", "SC-04", "SC-05"}
    )


def data_gap_problems(
    field_id: str, justification: str, qualitative_risk: str, user: str, cfg: dict
) -> list[str]:
    """R-G-8: unavailable data needs a clear justification AND a qualitative risk assessment."""
    limits = cfg.get("data_gap_form", {})
    problems = []
    if field_id not in known_field_ids():
        problems.append(f"Unknown field ID '{field_id}'")
    if len(justification.strip()) < limits.get("min_justification_chars", 20):
        problems.append(
            f"Justification needs at least {limits.get('min_justification_chars', 20)} characters"
        )
    if len(qualitative_risk.strip()) < limits.get("min_risk_chars", 10):
        problems.append(
            f"Qualitative risk assessment needs at least {limits.get('min_risk_chars', 10)} characters"
        )
    if not user.strip():
        problems.append("Say who is writing the justification")
    return problems
