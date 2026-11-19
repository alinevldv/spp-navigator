"""Reference data: the Union list of critical medicines (R-REF-1)."""

from pathlib import Path


def load_union_list(path: str | Path) -> dict[str, list[str]]:
    """Read EMA's Union list XLSX.

    Returns {ATC level-5 code: [route, ...]}, e.g. {"J01CA04": ["oral use", "intravenous use", ...]}.
    Header is on row 14; skip ATC group heading rows (column A empty) and footer rows
    (column A not a 7-character code). See SPP_REQUIREMENTS.md section 8.
    """
    raise NotImplementedError("PLAN.md step 2")
