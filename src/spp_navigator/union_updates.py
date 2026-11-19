"""New Union list versions and batch export (PLAN.md step 23). Application layer.

Union list: EMA publishes new versions (R-REF-1). Before a new version is used, compare it with the
current one and show which product groups' therapeutic indication score (R-PI-1) and final class
would change, with the review triggers (R-G-7) that follow.

Batch export: one zip with a plan per product group (PDF and Word). Groups the completeness gate
blocks (R-G-8) are not exported; the zip's index lists them with their reasons.
"""

import io
import zipfile
from dataclasses import dataclass, field
from datetime import date

from .export import export_spp
from .loaders import Dataset
from .pipeline import assess_dataset
from .reference import UnionList
from .review import Trigger, review_triggers


@dataclass
class UnionListChanges:
    added: list[str]  # ATC codes
    removed: list[str]
    routes_changed: list[dict]  # {atc, substance, added_routes, removed_routes}


@dataclass
class GroupImpact:
    group_id: str
    inn: str
    pi1_before: str
    pi1_after: str
    final_before: str
    final_after: str


@dataclass
class UnionListImpact:
    changes: UnionListChanges
    groups: list[GroupImpact]
    triggers: dict[str, list[Trigger]]


@dataclass
class BatchResult:
    zip_bytes: bytes
    exported: list[str] = field(default_factory=list)
    skipped: dict[str, list[str]] = field(default_factory=dict)  # group -> blockers


def compare_union_lists(old: UnionList, new: UnionList) -> UnionListChanges:
    """Entries added, removed, and entries whose listed routes changed."""
    added = sorted(set(new.entries) - set(old.entries))
    removed = sorted(set(old.entries) - set(new.entries))
    changed = []
    for atc in sorted(set(old.entries) & set(new.entries)):
        before, after = set(old.entries[atc].routes), set(new.entries[atc].routes)
        if before != after:
            changed.append(
                {
                    "atc": atc,
                    "substance": new.entries[atc].substance,
                    "added_routes": sorted(after - before),
                    "removed_routes": sorted(before - after),
                }
            )
    return UnionListChanges(added, removed, changed)


def union_list_impact(
    ds: Dataset, results: dict[str, dict], old: UnionList, new: UnionList, cfg: dict, as_of: date
) -> UnionListImpact:
    """What a new Union list version would change in this portfolio (R-PI-1, R-FC-1, R-G-7)."""
    after = assess_dataset(ds, new, cfg, as_of)
    groups = [
        GroupImpact(
            gid,
            r["inn"],
            _v(r["pi1"]),
            _v(after[gid]["pi1"]),
            _v(r["final_class"]),
            _v(after[gid]["final_class"]),
        )
        for gid, r in sorted(results.items())
        if r.get("in_scope")
        and (r["pi1"] != after[gid]["pi1"] or r["final_class"] != after[gid]["final_class"])
    ]
    return UnionListImpact(
        compare_union_lists(old, new), groups, review_triggers(ds, results, ds, after, cfg)
    )


def batch_export(
    group_ids: list[str], ds: Dataset, results: dict[str, dict], cfg: dict, as_of: date
) -> BatchResult:
    """One zip: a PDF and a Word plan per exportable group, and index.txt listing what was skipped."""
    out = BatchResult(b"")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for gid in group_ids:
            result = export_spp([gid], ds, results, cfg, as_of)
            if not result.ok:
                out.skipped[gid] = result.blockers
                continue
            z.writestr(f"{result.file_stem}.pdf", result.pdf)
            z.writestr(f"{result.file_stem}.docx", result.docx)
            out.exported.append(gid)
        lines = [
            f"SPP batch export, assessment as of {as_of.isoformat()}.",
            "Fictional data. Not for regulatory use.",
            "",
            f"Exported ({len(out.exported)}): {', '.join(out.exported) or 'none'}",
            f"Not exported ({len(out.skipped)}):",
        ]
        for gid, blockers in out.skipped.items():
            lines += [f"  {gid}:"] + [f"    - {b}" for b in blockers]
        z.writestr("index.txt", "\n".join(lines) + "\n")
    out.zip_bytes = buffer.getvalue()
    return out


def _v(level: object) -> str:
    return getattr(level, "value", str(level))
