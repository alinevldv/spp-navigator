"""The content of a Shortage Prevention Plan, laid out like EMA's template (PLAN.md step 5).

Builds a format-free document model (sections of headings, field tables, data tables, notes and
the supply chain map). render_docx.py and render_pdf.py turn the same model into Word and PDF,
so both files always hold the same content in the same order.

Template: EMA/122659/2026 (S2), sections 1 to 4 in order, with the Annex IV Part V references
printed as in the template. Reproduction of the template wording is authorised by EMA provided the
source is acknowledged; the document says so.
"""

from dataclasses import dataclass, field
from datetime import date

from .levels import Level
from .loaders import Dataset
from .views import STEP_NAMES, history_window_start, shortage_history, supply_map

TEMPLATE_REF = "EMA/122659/2026"
S1_REF = "EMA/160238/2026"
TEMPLATE_SOURCE = (
    "Structure and field wording: EMA Shortage Prevention Plans (SPP) template, EMA/122659/2026."
)
SECTION_TITLES = (
    "1. Product details",
    "2. Shortage prevention measures and supply chain risk assessment",
    "3. Final risk classification, covering 2(a) and (b) above",
    "4. Shortage management measures",
)
PROPORTIONALITY_NOTE = (
    "The accompanying guidance will indicate the relevant type and detail of information for shortage "
    "prevention plans, according to the different level of risk, including descriptions of the relevant "
    "shortage management measures. (Not in legal text but propose to retain: The degree of effort, "
    "formalisation and documentation for each SPP and consequent proposal of shortage mitigating measures "
    "should be proportionate to the identified level of risk for each medicine.)"
)
CRISIS_NOTE = (
    "This information is only required for medicines on a major event critical medicines list or a public "
    "health emergency critical medicines list, in accordance with Regulation (EU) 2022/123, "
    "otherwise leave blank."
)
KEY_INPUTS_NOTE = (
    "While this is not a requirement of the new pharmaceutical Regulation, Annex IV Part V, it is a key "
    "element of the new Critical Medicines Act and this data may be requested by competent authorities, "
    "alongside the SPP minimum data set."
)

# Section 1 rows: (field ID, label as printed in the template, legal reference as printed).
SECTION_1_FIELDS = (
    ("P-01", "Product name", "1(a)"),
    ("P-02", "Active substance(s) name", "1(b)"),
    ("P-03", "Active substance(s) manufacturer(s)", "1(b)"),
    ("P-04", "Finished product manufacturer(s)", "1(c)"),
    ("P-05", "Key inputs and suppliers", ""),
    ("P-06", "ATC code", "1(d)"),
    ("P-07", "Therapeutic indication(s)", "1(e)"),
    ("P-08", "Pharmaceutical form", "1(f)"),
    ("P-09", "Strength(s)", "1(g)"),
    ("P-10", "Route(s) of administration", "1(h)"),
    ("P-11", "Pack size(s)", "1(i)"),
    (
        "P-12",
        "Details of authorisation: procedure type (national (including Member State(s) involved)/centralised "
        "marketing authorisation) and marketing authorisation number",
        "1(j)",
    ),
    ("P-13", "Member State(s) in which the product is placed on the market", "1(k)"),
    ("P-14", "Marketing Authorisation Holder name", "3(a)"),
    ("P-15", "Marketing Authorisation Holder address", "3(a)"),
    ("P-16", "Contact person name", "3(b)"),
    ("P-17", "Contact person details", "3(b)"),
)
OPTIONAL_FIELDS = {"P-05"}  # key inputs: not required by the Regulation (S2)

# Section 4 rows: (measure code, label as printed, reference as printed in section 4).
SECTION_4_FIELDS = (
    (
        "M-01",
        "Risk control strategy in place, to include information on strategies to minimise risks of shortages "
        "and how these are implemented",
        "2a(a)",
    ),
    ("M-02", "A process for the detection and notification of supply disruptions", "2a(b)"),
    ("M-03", "Process for check of effectiveness, review and update of the shortage prevention plan", "2b"),
    ("M-04", "Methodology for establishing the demand forecast", "2c"),
)


# ---- the document model -----------------------------------------------------------------------


@dataclass
class Heading:
    text: str
    level: int = 2  # 1 = section, 2 = sub-section


@dataclass
class Note:
    text: str
    italic: bool = True


@dataclass
class FieldTable:
    """Template-style table: field label | reference | value. The first row is the blue header."""

    header: tuple[str, str, str]
    rows: list[tuple[str, str, str]]


@dataclass
class DataTable:
    """A plain table of data (sites, shares by country, shortage history)."""

    columns: list[str]
    rows: list[list[str]]
    caption: str = ""


@dataclass
class MapImage:
    """The supply chain map. Drawn as an image by supply_map_image.py when rendering."""

    group_id: str
    title: str
    supply_map: dict


Block = Heading | Note | FieldTable | DataTable | MapImage


@dataclass
class Section:
    title: str
    blocks: list[Block] = field(default_factory=list)


@dataclass
class SppDocument:
    title: str
    group_ids: list[str]
    header_lines: list[str]
    sections: list[Section]
    footer: str


# ---- export gate and grouping -----------------------------------------------------------------


def grouping_problems(group_ids: list[str], ds: Dataset) -> list[str]:
    """R-G-4. Several groups may share one SPP when they share a common supply chain.

    Company rule (R-G-4 leaves it to the MAH): the groups must have exactly the same approved or
    submitted finished-product manufacturing sites. Each group keeps its own risk classification.
    """
    if len(group_ids) < 2:
        return []
    fp_sites = {gid: _fp_sites(ds, gid) for gid in group_ids}
    first = group_ids[0]
    return [
        f"R-G-4: {gid} does not share the supply chain of {first} "
        f"(finished-product sites {', '.join(sorted(fp_sites[gid])) or 'none'} vs "
        f"{', '.join(sorted(fp_sites[first])) or 'none'})"
        for gid in group_ids[1:]
        if fp_sites[gid] != fp_sites[first]
    ]


def shareable_groups(gid: str, ds: Dataset, results: dict[str, dict]) -> list[str]:
    """Other in-scope groups that could share an SPP with gid under the R-G-4 company rule."""
    return [
        other
        for other, r in results.items()
        if other != gid and r["in_scope"] and not grouping_problems([gid, other], ds)
    ]


def export_blockers(group_ids: list[str], ds: Dataset, results: dict[str, dict]) -> list[str]:
    """Completeness gate (R-G-8, R-MM-1): everything that must be fixed before the SPP can be exported.

    An empty list means export may go ahead. Blocks on: unknown or out-of-scope groups, the
    pipeline's completeness issues (management measures, crisis-list block), section 1 fields that
    are empty and not justified in data_gaps, a missing supply chain map, and groups that do not
    share a supply chain (R-G-4).
    """
    from .completeness import section_1_missing  # completeness imports this module

    if not group_ids:
        return ["Choose at least one product group."]
    problems = []
    for gid in group_ids:
        r = results.get(gid)
        if r is None:
            problems.append(f"{gid}: unknown product group")
            continue
        if not r["in_scope"]:
            problems.append(f"{gid}: out of scope, no SPP needed ({r['scope_reason']}, R-G-1)")
            continue
        problems += [f"{gid}: {issue}" for issue in r["completeness_issues"]]
        justified = _justified_fields(r)
        # Same check as the completeness meter (step 13), so the two always agree.
        for field_id, label in section_1_missing(ds, gid, justified):
            problems.append(f"{gid}: {field_id} {label} is empty and not justified (R-G-8)")
        if not supply_map(ds, gid)["steps"] and "SC-MAP" not in justified:
            problems.append(f"{gid}: SC-MAP supply chain map has no sites (R-G-8)")
    return problems + grouping_problems(group_ids, ds)


# ---- building the document --------------------------------------------------------------------


def build_spp(
    group_ids: list[str], ds: Dataset, results: dict[str, dict], cfg: dict, as_of: date, generated_on: date
) -> SppDocument:
    """Build the SPP content for one group, or several groups sharing a supply chain (R-G-4).

    Call export_blockers first: this function assumes the groups are in scope and complete.
    """
    groups = [results[g] for g in group_ids]
    names = "; ".join(f"{r['inn']} ({r['pharmaceutical_form']})" for r in groups)
    mah = _mah(ds, group_ids[0])
    header = [
        f"Product group(s): {', '.join(group_ids)} - {names}",
        f"Marketing authorisation holder: {mah.get('name', '')}",
        f"Assessment as of {as_of.isoformat()} · generated on {generated_on.isoformat()} · "
        f"following {TEMPLATE_REF}",
    ]
    sections = [
        _section_1(ds, group_ids),
        _section_2(ds, group_ids, results, cfg, as_of),
        _section_3(groups),
        _section_4(ds, group_ids, groups),
    ]
    gaps = [g for r in groups for g in r.get("data_gaps", [])]
    if gaps:  # R-G-8: unavailable data must be justified, with a qualitative risk assessment
        sections.append(
            Section(
                "Annex: information not available (R-G-8)",
                [
                    DataTable(
                        ["Product group", "Field", "Justification", "Qualitative risk assessment"],
                        [
                            [g["product_group_id"], g["field_id"], g["justification"], g["qualitative_risk"]]
                            for g in gaps
                        ],
                    )
                ],
            )
        )
    return SppDocument(
        title="Shortage Prevention Plan",
        group_ids=list(group_ids),
        header_lines=header,
        sections=sections,
        footer=f"Fictional data. Not for regulatory use. {TEMPLATE_SOURCE}",
    )


def _section_1(ds: Dataset, group_ids: list[str]) -> Section:
    rows = []
    for field_id, label, ref in SECTION_1_FIELDS:
        if len(group_ids) == 1:
            value = _section_1_value(ds, group_ids[0], field_id)
        else:
            value = "\n".join(
                f"{gid}: {v}" for gid in group_ids if (v := _section_1_value(ds, gid, field_id))
            )
        if field_id == "P-05":  # the template prints this note in place of a legal reference
            value = (value + "\n\n" if value else "") + f"Note: {KEY_INPUTS_NOTE}"
        rows.append((label, ref or "-", value))
    header = (
        "Product details",
        "Reflects section of new pharmaceutical Regulation, Annex IV Part V",
        "Information",
    )
    return Section(SECTION_TITLES[0], [FieldTable(header, rows)])


def _section_2(
    ds: Dataset, group_ids: list[str], results: dict[str, dict], cfg: dict, as_of: date
) -> Section:
    blocks: list[Block] = []
    multi = len(group_ids) > 1
    for gid in group_ids:
        r = results[gid]
        why = r["why"]
        prefix = f"{gid} {r['inn']}: " if multi else ""
        u = why["pi1"]["inputs"]["union_list"]
        pi1_detail = why["pi1"]["summary"]
        if u["matched_routes"]:
            pi1_detail += f" ({u['title']}, {u['reference']}; included {_d(u['included_on'])})"
        blocks.append(
            Heading(f"2(a) Patient impact of potential supply disruptions{' - ' + gid if multi else ''}")
        )
        blocks.append(
            FieldTable(
                ("2(a) Patient impact of potential supply disruptions", "Reference", "Assessment"),
                [
                    (
                        "Therapeutic indication and alternative marketed medicinal products",
                        "2(a)",
                        f"{prefix}{r['pi1'].value}. {pi1_detail}.",
                    ),
                    (
                        "Estimated market share by Member States in the previous 12 months",
                        "2(a)",
                        f"{prefix}{r['pi2'].value}. {why['pi2']['summary']} "
                        f"({why['pi2']['inputs']['window'][0]} to {why['pi2']['inputs']['window'][1]}).",
                    ),
                    (
                        "Impact taking into consideration the two above elements:",
                        "2(a)",
                        f"{prefix}{r['pi3'].value}",
                    ),
                ],
            )
        )
        shares = sorted(r["market_share_by_country"].items(), key=lambda kv: -kv[1])
        blocks.append(
            DataTable(
                ["Member State", "Market share (%)"],
                [[c, f"{s:.1f}"] for c, s in shares] + [["EU total", f"{r['eu_share_pct']:.1f}"]],
                caption=f"Estimated market share by Member State, {gid}, previous 12 calendar "
                f"months (EU-27). "
                + (
                    f"{len(why['pi2']['inputs']['excluded_restricted'])} country-months with "
                    f"restricted supply excluded."
                    if why["pi2"]["inputs"]["excluded_restricted"]
                    else ""
                ),
            )
        )

    blocks.append(Heading("2(b) Supply chain risk assessment"))
    for gid in group_ids:
        r = results[gid]
        why = r["why"]
        prefix = f"{gid} {r['inn']}: " if multi else ""
        criteria = "; ".join(why["structural"]["inputs"]["reasons"]) or "no structural criterion met"
        blocks.append(
            FieldTable(
                ("2(b) Supply chain risk assessment", "Reference", "Assessment"),
                [
                    (
                        "Supply chain risk assessment to include:",
                        "2(b)",
                        f"{prefix}Supply chain risk {r['sc_level'].value}: {why['sc_level']['summary']}. "
                        f"Structural criteria: {criteria}. Shortage notifications counted (past "
                        f"{cfg['notifications']['lookback_months']} months, over "
                        f"{cfg['notifications']['min_duration_days']} days, EU/EEA authorities and EMA): "
                        f"{r['notification_count']}." + _review_text(r),
                    ),
                    (
                        "Supply chain map, including: list of manufacturing sites at different steps of "
                        "manufacturing process; location of those sites; share of production volumes per "
                        "manufacturing site listed; identified supply chain vulnerabilities "
                        "and dependencies per site",
                        "2(b)(i)",
                        "See the map and site table below.",
                    ),
                ],
            )
        )
        smap = supply_map(ds, gid)
        blocks.append(MapImage(gid, f"{gid} {r['inn']} ({r['pharmaceutical_form']})", smap))
        blocks.append(DataTable(*_site_table(smap), caption=f"Supply chain sites, {gid}"))

    history_rows = []
    for gid in group_ids:
        for e in shortage_history(ds, gid, as_of, cfg):
            if not e["in_history_window"]:
                continue
            history_rows.append(
                [
                    gid,
                    e["event_id"],
                    f"{_d(e['start_date'])} to {_d(e['end_date'])}",
                    e["status"],
                    e["point_in_supply_chain_code"],
                    e["root_cause_code"],
                    e["mitigation_codes"],
                    ", ".join(n["country"] for n in e["notifications"]),
                ]
            )
    start = history_window_start(as_of, cfg)
    blocks.append(
        FieldTable(
            ("2(b) Supply chain risk assessment", "Reference", "Assessment"),
            [
                (
                    "Record of root causes of resolved shortages and mitigation measures taken "
                    "for those shortages",
                    "2(b)(ii)",
                    f"{len(history_rows)} shortage(s) over {cfg['notifications']['min_duration_days']} days "
                    f"since {start.isoformat()} (past {cfg['notifications']['history_calendar_years']} "
                    "calendar years); see the table below."
                    if history_rows
                    else f"No shortage over {cfg['notifications']['min_duration_days']} days "
                    f"since {start.isoformat()}.",
                )
            ],
        )
    )
    if history_rows:
        blocks.append(
            DataTable(
                [
                    "Group",
                    "Event",
                    "Period",
                    "Status",
                    "Point in supply chain",
                    "Root cause",
                    "Mitigation",
                    "Notified to",
                ],
                history_rows,
                caption="Shortage history (ESMP codes). Notified to: authority country, EU = EMA.",
            )
        )

    crisis_rows = []
    for gid in group_ids:
        crisis = results[gid]["why"]["completeness"]["inputs"]["crisis_list"]
        prefix = f"{gid}: " if multi else ""
        values = (
            [
                crisis.get(c, "")
                for c in (
                    "production_capacity",
                    "supply_capacity",
                    "alternative_fp_sites",
                    "alternative_api_sites",
                    "minimum_stock_level",
                )
            ]
            if crisis
            else [""] * 5
        )
        crisis_rows.append((gid, crisis, [f"{prefix}{v}" if v else "" for v in values]))
    on_list = [(gid, c) for gid, c, _ in crisis_rows if c]
    labels = (
        "Information on production capacity:",
        "Information on supply capacity:",
        "Potential alternative production sites for finished medicinal product:",
        "Potential alternative production sites for active substances:",
        "Minimum stock levels of the medicinal product:",
    )
    rows = [
        (
            "Additional information required for medicines on a critical list during a public "
            "health emergency "
            "or major event, in accordance with Regulation (EU) 2022/123:",
            "",
            CRISIS_NOTE
            + (
                ""
                if not on_list
                else " On list: " + "; ".join(f"{gid}: {c['crisis_list']}" for gid, c in on_list)
            ),
        )
    ]
    for i, label in enumerate(labels):
        rows.append((label, "", "\n".join(v[i] for _, _, v in crisis_rows if v[i])))
    blocks.append(FieldTable(("2(b) Supply chain risk assessment", "", ""), rows))
    return Section(SECTION_TITLES[1], blocks)


def _section_3(groups: list[dict]) -> Section:
    if len(groups) == 1:
        value = groups[0]["final_class"].value
    else:  # "with separate risk classification if necessary"
        value = "\n".join(f"{r['product_group_id']} {r['inn']}: {r['final_class'].value}" for r in groups)
    detail = "\n".join(
        f"{r['product_group_id']}: patient impact {r['pi3'].value} x supply chain risk {r['sc_level'].value}"
        f" = {r['final_class'].value} (combination matrix, EMA/160238/2026 §3)"
        for r in groups
    )
    return Section(
        SECTION_TITLES[2],
        [
            FieldTable(
                (
                    "Final risk classification (low, medium, high) covering both supply chain "
                    "vulnerability and "
                    "public health impact, with separate risk classification if necessary:",
                    "",
                    value,
                ),
                [],
            ),
            Note(detail, italic=False),
            Note(PROPORTIONALITY_NOTE),
        ],
    )


def _section_4(ds: Dataset, group_ids: list[str], groups: list[dict]) -> Section:
    procedures = {p["procedure_id"]: p for p in ds.tables.get("procedures", [])}
    multi = len(group_ids) > 1
    rows = []
    for code, label, ref in SECTION_4_FIELDS:
        lines = []
        for r in groups:
            m = next(
                (m for m in r["why"]["completeness"]["inputs"]["measures"] if m["measure_code"] == code), None
            )
            if m is None:
                continue
            in_place = {True: "Yes", False: "No", None: "Not answered"}[m["in_place"]]
            parts = [f"In place: {in_place}."]
            if m["description"]:
                parts.append(m["description"])
            if m["procedure_id"] in procedures:
                p = procedures[m["procedure_id"]]
                parts.append(f"Procedure: {p['title']} ({p['doc_ref']}, {p['scope']}-wide).")
            lines.append((f"{r['product_group_id']}: " if multi else "") + " ".join(parts))
        rows.append((label, ref, "\n".join(lines)))
    final_levels = {r["final_class"] for r in groups}
    note = (
        "Final class LOW: yes/no answers are sufficient (EMA/160238/2026 §3.1)."
        if final_levels == {Level.LOW}
        else "Descriptions or company procedures provided as required for MEDIUM and HIGH "
        "(EMA/160238/2026 §3.1)."
    )
    return Section(
        SECTION_TITLES[3],
        [FieldTable(("Shortage management measures", "", ""), rows), Note(note)],
    )


# ---- helpers ----------------------------------------------------------------------------------


def section_1_value(ds: Dataset, gid: str, field_id: str) -> str:
    """The text printed for one section 1 field of one group ('' when the data is missing)."""
    return _section_1_value(ds, gid, field_id)


def _section_1_value(ds: Dataset, gid: str, field_id: str) -> str:
    """The text for one section 1 field of one group. Empty string when the data is missing."""
    t = ds.tables
    products = [p for p in t.get("products", []) if p["product_group_id"] == gid]
    many = len(products) > 1

    def per_product(key: str) -> str:
        values = [(p["product_id"], str(p.get(key) or "").strip()) for p in products]
        if not many or len({v for _, v in values}) == 1:
            return values[0][1] if values else ""
        return "\n".join(f"{pid}: {v}" for pid, v in values if v)

    if field_id == "P-01":
        return per_product("trade_name")
    if field_id == "P-02":
        return per_product("inn")
    if field_id in ("P-03", "P-04"):
        step = "ActSub" if field_id == "P-03" else "FinProdMan"
        sites = {s["site_id"]: s for s in t.get("sites", [])}
        lines = []
        for lk in (
            lk
            for lk in t.get("supply_links", [])
            if lk["product_group_id"] == gid and lk["step_code"] == step
        ):
            s = sites.get(lk["site_id"], {})
            status = "active" if lk["active"] else "non-active"
            if lk["approval_status"] == "submitted":
                status += ", submitted for approval"
            material = f" - {lk['material']}" if step == "ActSub" else ""
            lines.append(
                f"{s.get('name', lk['site_id'])}, {s.get('city', '')}, "
                f"{s.get('country', '')}{material} ({status})"
            )
        return "\n".join(lines)
    if field_id == "P-05":
        sites = {s["site_id"]: s for s in t.get("sites", [])}
        return "\n".join(
            f"{k['material']} ({k['input_type']}): "
            f"{sites.get(k['supplier_site_id'], {}).get('name', k['supplier_site_id'])}"
            + (" - single source" if k["single_source"] else "")
            for k in t.get("key_inputs", [])
            if k["product_group_id"] == gid
        )
    if field_id == "P-06":
        return per_product("atc")
    if field_id == "P-07":
        return per_product("therapeutic_indication")
    if field_id == "P-08":
        return per_product("pharmaceutical_form")
    if field_id == "P-09":
        return per_product("strength")
    if field_id == "P-10":
        return per_product("routes")
    if field_id == "P-11":
        lines = []
        for p in products:
            packs: dict[str, list[str]] = {}
            for pack in t.get("pack_sizes", []):
                if pack["product_id"] == p["product_id"]:
                    packs.setdefault(pack["country"], []).append(f"{pack['pack_size']} {pack['unit']}")
            text = "; ".join(f"{c}: {', '.join(v)}" for c, v in sorted(packs.items()))
            if text:
                lines.append(f"{p['product_id']}: {text}" if many else text)
        return "\n".join(lines)
    if field_id == "P-12":
        lines = []
        for p in products:
            text = (
                f"{p['ma_procedure']}; Member State(s) involved: {p['member_states_involved']}; "
                f"MA number(s): {p['ma_numbers']}"
            )
            lines.append(f"{p['product_id']}: {text}" if many else text)
        return (
            "\n".join(lines) if all(p.get("ma_procedure") and p.get("ma_numbers") for p in products) else ""
        )
    if field_id == "P-13":
        return per_product("markets")
    mah = _mah(ds, gid)
    if field_id == "P-14":
        return mah.get("name", "")
    if field_id == "P-15":
        return mah.get("address", "")
    if field_id == "P-16":
        return mah.get("ispoc_name", "")
    if field_id == "P-17":
        details = [mah.get("ispoc_email", ""), mah.get("ispoc_phone", "")]
        return " · ".join(d for d in details if d)
    return ""


def _mah(ds: Dataset, gid: str) -> dict:
    product = next((p for p in ds.tables.get("products", []) if p["product_group_id"] == gid), {})
    return next(
        (e for e in ds.tables.get("legal_entities", []) if e["entity_id"] == product.get("mah_entity_id")), {}
    )


def _fp_sites(ds: Dataset, gid: str) -> set[str]:
    return {
        lk["site_id"]
        for lk in ds.tables.get("supply_links", [])
        if lk["product_group_id"] == gid
        and lk["step_code"] == "FinProdMan"
        and lk["approval_status"] in ("approved", "submitted")
    }


def _justified_fields(result: dict) -> set[str]:
    import re

    found = set()
    for g in result.get("data_gaps", []):
        if (g.get("justification") or "").strip():
            found.update(re.findall(r"\b(?:[A-Z]{1,2}-\d{2}|SC-MAP)\b", g["field_id"]))
    return found


def _site_table(smap: dict) -> tuple[list[str], list[list[str]]]:
    rows = []
    for step in smap["steps"]:
        for s in step["sites"]:
            share = "" if s["volume_share_pct"] is None else f"{s['volume_share_pct']:g}%"
            status = (
                "active"
                if s["active"]
                else f"non-active ({s['activation_time_days']} days to activate)"
                if s["activation_time_days"]
                else "non-active"
            )
            if s["approval_status"] == "submitted":
                status += ", submitted"
            if s.get("single_source"):
                status += ", single source"
            vulns = "; ".join(
                f"{v['type']}: {v['description']}"
                + (f" - mitigation: {v['mitigation']}" if v.get("mitigation") else " - open")
                for v in s["vulnerabilities"]
            )
            rows.append(
                [
                    STEP_NAMES.get(step["step_code"], step["step_code"]),
                    f"{s['name']} ({s['site_id']})",
                    f"{s['city']}, {s['country']}",
                    s["material"],
                    share,
                    status,
                    vulns,
                ]
            )
    return [
        "Step",
        "Site",
        "Location",
        "Material",
        "Volume share",
        "Status",
        "Vulnerabilities and dependencies",
    ], rows


def _review_text(r: dict) -> str:
    """The reviewer decision on a case EMA's text does not define (Q2), if there is one (step 12)."""
    review = r["why"].get("review")
    if not review or not review["inputs"]["status"]:
        return ""
    return f" Case not defined in {S1_REF} (needs review): {review['summary']}."


def _d(value: date | None) -> str:
    return value.isoformat() if value else "ongoing"
