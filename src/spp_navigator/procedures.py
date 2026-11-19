"""Procedure library (PLAN.md step 20). Application layer, pure functions.

Company procedures (SOPs) that measures M-02 to M-04 may point to instead of a product-specific
description (R-MM-1). The library shows each procedure, its version, and every plan that cites it.
A new version is recorded through database.update_value on the procedure's doc_ref, which logs who
and when and clears the "Management measures" sign-off of every citing group. review.py then raises
a PROCEDURE_CHANGED trigger (R-G-7) for those groups when two dataset versions are compared.
"""

import re
from dataclasses import dataclass, field

from .loaders import Dataset

VERSION = re.compile(r"\bv(\d+)\b", re.IGNORECASE)


@dataclass
class Procedure:
    procedure_id: str
    title: str
    doc_ref: str
    version: str  # e.g. 'v5', '' when the reference has none
    scope: str
    cited_by: list[dict] = field(default_factory=list)  # {group_id, measure_code}


def procedure_library(ds: Dataset) -> list[Procedure]:
    """Every procedure with the measures that cite it."""
    citations: dict[str, list[dict]] = {}
    for m in ds.tables.get("management_measures", []):
        pid = (m.get("procedure_id") or "").strip()
        if pid:
            citations.setdefault(pid, []).append(
                {"group_id": m["product_group_id"], "measure_code": m["measure_code"]}
            )
    return [
        Procedure(
            p["procedure_id"],
            p["title"],
            p["doc_ref"],
            version_of(p["doc_ref"]),
            p.get("scope", ""),
            sorted(citations.get(p["procedure_id"], []), key=lambda c: (c["group_id"], c["measure_code"])),
        )
        for p in ds.tables.get("procedures", [])
    ]


def version_of(doc_ref: str) -> str:
    """'SOP-SC-014 v5' -> 'v5'."""
    found = VERSION.search(doc_ref or "")
    return f"v{found.group(1)}" if found else ""


def next_doc_ref(doc_ref: str) -> str:
    """The reference with the version number raised by one ('SOP-SC-014 v5' -> 'SOP-SC-014 v6')."""
    found = VERSION.search(doc_ref or "")
    if not found:
        return f"{doc_ref} v2".strip()
    return f"{doc_ref[: found.start()]}v{int(found.group(1)) + 1}{doc_ref[found.end() :]}"


def groups_citing(ds: Dataset, procedure_id: str) -> list[str]:
    """Product groups with a measure pointing to this procedure."""
    return sorted(
        {
            m["product_group_id"]
            for m in ds.tables.get("management_measures", [])
            if m.get("procedure_id") == procedure_id
        }
    )
