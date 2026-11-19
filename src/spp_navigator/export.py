"""Export a Shortage Prevention Plan as Word and PDF, behind the completeness gate (PLAN.md step 5).

R-G-3 gives the MAH two days to submit an SPP once requested, so the export reports how long it took.
"""

import time
from dataclasses import dataclass, field
from datetime import date

from .loaders import Dataset
from .render_docx import render_docx
from .render_pdf import render_pdf
from .spp_document import SppDocument, build_spp, export_blockers


@dataclass
class ExportResult:
    blockers: list[str]  # non-empty = export refused; nothing was generated
    docx: bytes = b""
    pdf: bytes = b""
    seconds: float = 0.0
    file_stem: str = ""
    document: SppDocument | None = field(default=None, repr=False)

    @property
    def ok(self) -> bool:
        return not self.blockers


def export_spp(
    group_ids: list[str],
    ds: Dataset,
    results: dict[str, dict],
    cfg: dict,
    as_of: date,
    generated_on: date | None = None,
    formats: tuple[str, ...] = ("docx", "pdf"),
) -> ExportResult:
    """Build the SPP for the groups and render it, unless the completeness gate blocks it (R-G-8)."""
    started = time.perf_counter()
    blockers = export_blockers(group_ids, ds, results)
    if blockers:
        return ExportResult(blockers=blockers, seconds=time.perf_counter() - started)
    doc = build_spp(group_ids, ds, results, cfg, as_of, generated_on or as_of)
    return ExportResult(
        blockers=[],
        docx=render_docx(doc) if "docx" in formats else b"",
        pdf=render_pdf(doc) if "pdf" in formats else b"",
        seconds=time.perf_counter() - started,
        file_stem=f"SPP_{'_'.join(group_ids)}_{as_of.isoformat()}",
        document=doc,
    )
