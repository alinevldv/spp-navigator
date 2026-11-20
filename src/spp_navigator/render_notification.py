"""A notification draft as a Word file and as a field list (PLAN.md step 54). Export layer."""

import csv
import io

from .notifications import Draft


def draft_docx(draft: Draft) -> bytes:
    """The draft for one authority: a title, the fields as a table, what is still missing."""
    from docx import Document  # optional dependency (pip install -e ".[export]")
    from docx.shared import Pt

    word = Document()
    word.styles["Normal"].font.size = Pt(10)
    word.add_heading(f"Shortage notification to {draft.authority} ({draft.country})", level=1)
    word.add_paragraph(
        f"Draft prepared by SPP Navigator for shortage event {draft.event_id} ({draft.group_id}). "
        "It is sent by a person through the authority's own channel; nothing has been sent yet."
    )
    table = word.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    table.rows[0].cells[0].text, table.rows[0].cells[1].text = "Field", "Value"
    for f in draft.fields:
        cells = table.add_row().cells
        cells[0].text = f.label + (" *" if f.minimum else "")
        cells[1].text = f.value or "—"
    word.add_paragraph("* minimum field")
    if draft.missing_minimum:
        word.add_paragraph("Still missing before it is ready: " + ", ".join(draft.missing_minimum) + ".")
    out = io.BytesIO()
    word.save(out)
    return out.getvalue()


def draft_fields_csv(draft: Draft) -> str:
    """The fields as a list to copy into the authority's portal or ESMP (field, value, minimum)."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["field", "value", "minimum"])
    for f in draft.fields:
        writer.writerow([f.label, f.value, "yes" if f.minimum else "no"])
    return out.getvalue()
