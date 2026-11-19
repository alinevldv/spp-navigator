"""Render an SppDocument as a PDF with reportlab (no Word or LibreOffice needed)."""

import io
import unicodedata
from html import escape
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .spp_document import DataTable, FieldTable, Heading, MapImage, Note, SppDocument
from .supply_map_image import font_path, render_supply_map_png

EMA_BLUE = colors.HexColor("#003399")
ROW_SHADE = colors.HexColor("#E1E4F2")
BOLD_CANDIDATES = {
    "Arial Unicode.ttf": "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "Arial.ttf": "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "DejaVuSans.ttf": "DejaVuSans-Bold.ttf",
    "arial.ttf": "C:/Windows/Fonts/arialbd.ttf",
}


def _fonts() -> tuple[str, str, bool]:
    """(regular, bold, unicode) font names. Falls back to Helvetica, which covers Latin-1 only."""
    path = font_path()
    if not path:
        return "Helvetica", "Helvetica-Bold", False
    if "SPP-Regular" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("SPP-Regular", path))
        bold = BOLD_CANDIDATES.get(Path(path).name, "")
        bold_path = bold if Path(bold).is_absolute() else str(Path(path).parent / bold)
        pdfmetrics.registerFont(TTFont("SPP-Bold", bold_path if bold and Path(bold_path).exists() else path))
    return "SPP-Regular", "SPP-Bold", True


def render_pdf(doc: SppDocument) -> bytes:
    """PDF file bytes for the document."""
    regular, bold, unicode_ok = _fonts()

    def txt(text: str) -> str:
        text = str(text)
        if not unicode_ok:  # keep accents Helvetica can show; drop the rest to plain letters
            text = "".join(
                c if ord(c) < 256 else unicodedata.normalize("NFKD", c).encode("ascii", "ignore").decode()
                for c in text
            )
        return escape(text).replace("\n", "<br/>")

    base = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=base["BodyText"], fontName=regular, fontSize=8, leading=10)
    small = ParagraphStyle("small", parent=body, fontSize=7, leading=8.5)
    head_cell = ParagraphStyle("head", parent=body, fontName=bold, textColor=colors.white)
    small_head = ParagraphStyle("smallhead", parent=small, fontName=bold, textColor=colors.white)
    note = ParagraphStyle(
        "note", parent=body, fontSize=7.5, leading=9.5, textColor=colors.HexColor("#333333")
    )
    h0 = ParagraphStyle(
        "h0", parent=base["Title"], fontName=bold, textColor=EMA_BLUE, alignment=0, fontSize=18
    )
    h1 = ParagraphStyle("h1", parent=base["Heading2"], fontName=bold, fontSize=13, spaceBefore=10)
    h2 = ParagraphStyle("h2", parent=base["Heading3"], fontName=bold, fontSize=10, textColor=EMA_BLUE)
    width = A4[0] - 4 * cm

    story = [Paragraph(txt(doc.title), h0)]
    story += [Paragraph(txt(line), small) for line in doc.header_lines]
    story.append(Spacer(1, 8))
    for sec in doc.sections:
        story.append(Paragraph(txt(sec.title), h1))
        for block in sec.blocks:
            if isinstance(block, Heading):
                story.append(Paragraph(txt(block.text), h2))
            elif isinstance(block, Note):
                text = f"<i>{txt(block.text)}</i>" if block.italic else txt(block.text)
                story += [Paragraph(text, note), Spacer(1, 6)]
            elif isinstance(block, FieldTable):
                data = [[Paragraph(txt(c), head_cell) for c in block.header]]
                data += [[Paragraph(txt(c), body) for c in row] for row in block.rows]
                table = Table(data, colWidths=[width * 0.33, width * 0.17, width * 0.50], repeatRows=1)
                style = [
                    ("BACKGROUND", (0, 0), (-1, 0), EMA_BLUE),
                    ("BACKGROUND", (0, 1), (-1, -1), ROW_SHADE),
                    ("GRID", (0, 0), (-1, -1), 0.6, colors.white),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
                if (
                    not block.rows
                ):  # a single answer box (section 3): blue label, white answer, like the template
                    data[0][2] = Paragraph(f"<b>{txt(block.header[2])}</b>", body)
                    style += [
                        ("SPAN", (1, 0), (2, 0)),
                        ("BACKGROUND", (1, 0), (2, 0), colors.white),
                        ("BOX", (0, 0), (-1, -1), 0.8, colors.black),
                    ]
                    data[0][1] = data[0][2]
                table.setStyle(TableStyle(style))
                story += [table, Spacer(1, 8)]
            elif isinstance(block, DataTable):
                if block.caption:
                    story.append(Paragraph(f"<i>{txt(block.caption)}</i>", note))
                data = [[Paragraph(txt(c), small_head) for c in block.columns]]
                data += [[Paragraph(txt(c), small) for c in row] for row in block.rows]
                table = Table(data, colWidths=[width / len(block.columns)] * len(block.columns), repeatRows=1)
                table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), EMA_BLUE),
                            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d0db")),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ]
                    )
                )
                story += [table, Spacer(1, 8)]
            elif isinstance(block, MapImage):
                png = render_supply_map_png(block.supply_map, block.title)
                img = Image(io.BytesIO(png))
                ratio = img.imageHeight / img.imageWidth
                img.drawWidth, img.drawHeight = width, width * ratio
                story += [img, Paragraph(f"<i>Supply chain map, {txt(block.title)}</i>", note), Spacer(1, 6)]

    def footer(canvas, _doc) -> None:
        canvas.saveState()
        canvas.setFont(regular, 6.5)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawString(2 * cm, 1.2 * cm, txt(doc.footer).replace("<br/>", " ")[:200])
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {canvas.getPageNumber()}")
        canvas.restoreState()

    out = io.BytesIO()
    SimpleDocTemplate(
        out,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.8 * cm,
        bottomMargin=2 * cm,
        title=doc.title,
        author="SPP Navigator",
    ).build(story, onFirstPage=footer, onLaterPages=footer)
    return out.getvalue()
