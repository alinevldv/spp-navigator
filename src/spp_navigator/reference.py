"""Reference data: the Union list of critical medicines (R-REF-1)."""

import io
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import openpyxl

HEADER_ROW = 14  # R-REF-1: rows 1-13 are title rows
ATC5_LENGTH = 7  # an ATC level-5 code, e.g. J01CA04


@dataclass
class UnionListEntry:
    """One Union list row: an ATC level-5 code with its substance name, routes and inclusion date."""

    atc: str
    substance: str  # display only; matching uses the ATC code (Q10)
    routes: list[str]
    included_on: date | None


@dataclass
class UnionList:
    """The whole Union list with the document details needed to cite it (R-REF-1)."""

    reference: str  # e.g. EMA/229885/2026
    title: str  # e.g. "Union list of critical medicines - version 2.1 (revision 2)"
    published_on: date | None
    entries: dict[str, UnionListEntry] = field(default_factory=dict)

    def routes_by_atc(self) -> dict[str, list[str]]:
        """{ATC code: [route, ...]}, the shape the scoring rules use."""
        return {atc: e.routes for atc, e in self.entries.items()}


def load_union_list(path: str | Path) -> dict[str, list[str]]:
    """Read EMA's Union list XLSX.

    Returns {ATC level-5 code: [route, ...]}, e.g. {"J01CA04": ["oral use", "intravenous use", ...]}.
    Header is on row 14; skip ATC group heading rows (column A empty) and footer rows
    (column A not a 7-character code). See SPP_REQUIREMENTS.md section 8.
    """
    return load_union_list_details(path).routes_by_atc()


def load_union_list_details(path: str | Path | bytes) -> UnionList:
    """R-REF-1. Read the Union list with its reference, title, date and each entry's inclusion date.

    path may also be the file's contents (an uploaded new version). The rules only need ATC codes
    and routes; the extra details are kept so a match can be shown with the list version and
    inclusion date, as R-REF-1 asks.
    """
    source = io.BytesIO(path) if isinstance(path, bytes) else path
    wb = openpyxl.load_workbook(source, read_only=True)
    try:
        ws = wb.worksheets[0]
        title_cells = [row[0] for row in ws.iter_rows(max_row=HEADER_ROW - 1, values_only=True) if row[0]]
        union_list = UnionList(
            reference=_first_text(title_cells, startswith="EMA/"),
            title=_first_text(title_cells, startswith="Union list"),
            published_on=next((_as_date(c) for c in title_cells if isinstance(c, datetime)), None),
        )
        for row in ws.iter_rows(min_row=HEADER_ROW + 1, values_only=True):
            code = str(row[0] or "").strip()
            # Group headings have column A empty; footer rows hold contact text, not a code.
            if len(code) != ATC5_LENGTH or " " in code:
                continue
            union_list.entries[code] = UnionListEntry(
                atc=code,
                substance=str(row[1] or "").strip(),
                routes=split_routes(str(row[2] or ""), separator=","),
                included_on=_as_date(row[3]),
            )
    finally:
        wb.close()
    return union_list


def split_routes(text: str, separator: str = ";") -> list[str]:
    """Split a route list such as 'intravenous use; intramuscular use' into clean, lower-case routes.

    The Union list separates routes with commas; the company data uses semicolons.
    """
    return [r.strip().lower() for r in text.split(separator) if r.strip()]


def _first_text(cells: list, startswith: str) -> str:
    """The first title cell that is text starting with the given prefix, or ''."""
    return next((c.strip() for c in cells if isinstance(c, str) and c.strip().startswith(startswith)), "")


def _as_date(value: object) -> date | None:
    """Excel gives dates as datetime; keep only the date part."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None
