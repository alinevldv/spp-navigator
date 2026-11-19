"""Render an SppDocument as a Word (.docx) file laid out like EMA's template."""

import io

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from .spp_document import DataTable, FieldTable, Heading, MapImage, Note, SppDocument
from .supply_map_image import render_supply_map_png

EMA_BLUE = "003399"
ROW_SHADE = "E1E4F2"  # the light blue-grey of the template's field rows


def render_docx(doc: SppDocument) -> bytes:
    """Word file bytes for the document."""
    word = Document()
    section = word.sections[0]
    section.orientation = WD_ORIENT.PORTRAIT
    section.left_margin = section.right_margin = Cm(2)
    style = word.styles["Normal"]
    style.font.name = "Verdana"  # EMA documents use Verdana
    style.font.size = Pt(9)

    title = word.add_heading(doc.title, level=0)
    title.runs[0].font.color.rgb = RGBColor.from_string(EMA_BLUE)
    for line in doc.header_lines:
        word.add_paragraph(line).runs[0].font.size = Pt(8.5)
    footer = section.footer.paragraphs[0]
    footer.text = doc.footer
    footer.runs[0].font.size = Pt(7)

    for sec in doc.sections:
        word.add_heading(sec.title, level=1)
        for block in sec.blocks:
            if isinstance(block, Heading):
                word.add_heading(block.text, level=2)
            elif isinstance(block, Note):
                run = word.add_paragraph().add_run(block.text)
                run.italic = block.italic
                run.font.size = Pt(8.5)
            elif isinstance(block, FieldTable):
                _field_table(word, block)
            elif isinstance(block, DataTable):
                _data_table(word, block)
            elif isinstance(block, MapImage):
                png = render_supply_map_png(block.supply_map, block.title)
                word.add_picture(io.BytesIO(png), width=Cm(17))
                word.add_paragraph(f"Supply chain map, {block.title}").runs[0].italic = True

    out = io.BytesIO()
    word.save(out)
    return out.getvalue()


def _field_table(word: Document, block: FieldTable) -> None:
    """Template-style table: blue header row, shaded field rows, label | reference | value."""
    table = word.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    widths = (Cm(5.6), Cm(2.9), Cm(8.5))
    for i, (cell, text, width) in enumerate(zip(table.rows[0].cells, block.header, widths, strict=True)):
        if not block.rows and i > 0:  # a single answer box (section 3): white, like the template
            _set(cell, text, bold=True, width=width)
        else:
            _set(cell, text, bold=True, colour="FFFFFF", fill=EMA_BLUE, width=width)
    if not block.rows:
        table.rows[0].cells[1].merge(table.rows[0].cells[2])
    for row in block.rows:
        cells = table.add_row().cells
        for cell, text, width in zip(cells, row, widths, strict=True):
            _set(cell, text, fill=ROW_SHADE, width=width)
    word.add_paragraph()


def _data_table(word: Document, block: DataTable) -> None:
    if block.caption:
        word.add_paragraph(block.caption).runs[0].italic = True
    table = word.add_table(rows=1, cols=len(block.columns))
    table.style = "Table Grid"
    for cell, text in zip(table.rows[0].cells, block.columns, strict=True):
        _set(cell, text, bold=True, colour="FFFFFF", fill=EMA_BLUE, size=7.5)
    for row in block.rows:
        for cell, text in zip(table.add_row().cells, row, strict=True):
            _set(cell, text, size=7.5)
    word.add_paragraph()


def _set(
    cell,
    text: str,
    bold: bool = False,
    colour: str | None = None,
    fill: str | None = None,
    width=None,
    size: float = 8.5,
) -> None:
    cell.text = ""
    lines = str(text).split("\n")
    paragraph = cell.paragraphs[0]
    for i, line in enumerate(lines):
        run = paragraph.add_run(line)
        run.bold = bold
        run.font.size = Pt(size)
        if colour:
            run.font.color.rgb = RGBColor.from_string(colour)
        if i < len(lines) - 1:
            run.add_break()
    if width is not None:
        cell.width = width
    if fill:
        shading = OxmlElement("w:shd")
        shading.set(qn("w:val"), "clear")
        shading.set(qn("w:color"), "auto")
        shading.set(qn("w:fill"), fill)
        cell._tc.get_or_add_tcPr().append(shading)
