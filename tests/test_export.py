"""SPP export (PLAN.md step 5): template section order, completeness gate (R-G-8, R-MM-1), R-G-4."""

import io

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

pytest.importorskip("docx", reason="install with pip install -e '.[export]'")
pytest.importorskip("reportlab", reason="install with pip install -e '.[export]'")

from docx import Document  # noqa: E402

from spp_navigator.export import export_spp  # noqa: E402
from spp_navigator.loaders import load_dataset  # noqa: E402
from spp_navigator.pipeline import assess_dataset  # noqa: E402
from spp_navigator.reference import load_union_list_details  # noqa: E402
from spp_navigator.spp_document import (  # noqa: E402
    SECTION_1_FIELDS,
    SECTION_4_FIELDS,
    SECTION_TITLES,
    DataTable,
    FieldTable,
    MapImage,
    export_blockers,
    grouping_problems,
    shareable_groups,
)


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


@pytest.fixture(scope="module")
def results(ds, cfg):
    return assess_dataset(ds, load_union_list_details(UNION_LIST), cfg, AS_OF)


@pytest.fixture(scope="module")
def exports(ds, results, cfg):
    return {g: export_spp([g], ds, results, cfg, AS_OF) for g in ("G01", "G13", "G20")}


def _docx_text(data: bytes) -> tuple[list[str], str]:
    doc = Document(io.BytesIO(data))
    headings = [p.text for p in doc.paragraphs if p.style.name == "Heading 1"]
    text = "\n".join(p.text for p in doc.paragraphs)
    text += "\n".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
    return headings, text


# ---------------------------------------------------------------- the gate
@pytest.mark.parametrize("group", ["G01", "G13", "G20"])
def test_complete_groups_export(group, exports):
    r = exports[group]
    assert r.ok and r.docx and r.pdf.startswith(b"%PDF")
    assert r.seconds < 30  # R-G-3: two days to submit; export must be quick


def test_TC21_G04_blocked_by_missing_M02(ds, results, cfg):
    r = export_spp(["G04"], ds, results, cfg, AS_OF)
    assert not r.ok and r.docx == b"" and any("M-02" in b for b in r.blockers)


def test_G15_blocked_by_crisis_minimum_stock(ds, results, cfg):
    r = export_spp(["G15"], ds, results, cfg, AS_OF)
    assert not r.ok and any("CL-05" in b for b in r.blockers)


def test_out_of_scope_group_is_blocked(ds, results):
    assert any("out of scope" in b for b in export_blockers(["G17"], ds, results))


def test_R_G_8_empty_section_1_field_blocks_unless_justified(ds, results):
    import copy

    broken = copy.deepcopy(ds)
    for p in broken.products:
        if p["product_group_id"] == "G20":
            p["therapeutic_indication"] = ""
    assert any(
        "Therapeutic indication(s) is empty" in b for b in export_blockers(["G20"], broken, results)
    )  # P-07

    justified = copy.deepcopy(results)
    justified["G20"]["data_gaps"] = [
        {
            "product_group_id": "G20",
            "field_id": "P-07",
            "justification": "Under renewal",
            "qualitative_risk": "Low",
        }
    ]
    assert not export_blockers(["G20"], broken, justified)


# ---------------------------------------------------------------- R-G-4 grouping
def test_R_G_4_groups_sharing_fp_sites_can_be_combined(ds, results, cfg):
    assert grouping_problems(["G05", "G16"], ds) == []
    assert "G16" in shareable_groups("G05", ds, results)
    r = export_spp(["G05", "G16"], ds, results, cfg, AS_OF)
    assert r.ok
    _, text = _docx_text(r.docx)
    for gid in ("G05", "G16"):  # each group keeps its own classification in section 3
        r_ = results[gid]
        assert f"{gid} {r_['inn']}: {r_['final_class'].value}" in text


def test_R_G_4_groups_with_different_sites_are_refused(ds):
    problems = grouping_problems(["G01", "G02"], ds)
    assert len(problems) == 1 and "does not share the supply chain of G01" in problems[0]  # R-G-4


# ---------------------------------------------------------------- template structure
def test_sections_follow_template_order(exports):
    doc = exports["G01"].document
    assert [s.title for s in doc.sections[:4]] == list(SECTION_TITLES)
    headings, _ = _docx_text(exports["G01"].docx)
    assert headings[:4] == list(SECTION_TITLES)


def test_section_1_rows_and_legal_references_as_printed(exports):
    table = exports["G01"].document.sections[0].blocks[0]
    assert isinstance(table, FieldTable)
    assert [(label, ref) for label, ref, _ in table.rows] == [
        (label, ref or "-") for _, label, ref in SECTION_1_FIELDS
    ]
    _, text = _docx_text(exports["G01"].docx)
    for ref in ("1(a)", "1(k)", "3(b)", "2(b)(i)", "2(b)(ii)", "2a(a)", "2a(b)", "2b", "2c"):
        assert ref in text


def test_section_4_uses_template_codes(exports):
    rows = exports["G20"].document.sections[3].blocks[0].rows
    assert [ref for _, ref, _ in rows] == [ref for _, _, ref in SECTION_4_FIELDS]
    assert all(value.startswith("In place: Yes") for _, _, value in rows)  # TC-20: LOW, yes/no only


def test_supply_chain_map_image_and_site_table(exports):
    blocks = exports["G01"].document.sections[1].blocks
    assert any(isinstance(b, MapImage) for b in blocks)
    doc = Document(io.BytesIO(exports["G01"].docx))
    assert len(doc.inline_shapes) == 1  # the map is embedded as a picture


def test_shortage_history_covers_3_calendar_years(exports):
    blocks = exports["G01"].document.sections[1].blocks
    history = next(b for b in blocks if isinstance(b, DataTable) and "Event" in b.columns)
    events = {row[1] for row in history.rows}
    assert {"SH01", "SH02", "SH04", "SH05"} <= events  # SH04 ended in January 2023
    assert "SH03" not in events  # 18 days: not a shortage over one month


def test_G13_lists_both_strengths_and_flags_submitted_site(exports):
    _, text = _docx_text(exports["G13"].docx)
    assert "1 g" in text and "2 g" in text
    assert "submitted for approval" in text


def test_final_class_and_proportionality_note(exports):
    _, text = _docx_text(exports["G01"].docx)
    assert "HIGH" in text and "proportionate to the identified level of risk" in text
    assert "Fictional data" in Document(io.BytesIO(exports["G01"].docx)).sections[0].footer.paragraphs[0].text
