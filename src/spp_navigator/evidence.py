"""Evidence pack for an inspection (PLAN.md step 37). Application layer, pure.

For one product group: the current plan (or why it cannot be exported), the reasons behind every
score with the rules and inputs used, sign-offs, reviewer decisions, the changes to the data the
plan uses, stored plan versions and authority requests. Returned as {file name: bytes} for a zip.
"""

import csv
import io
import json
from datetime import date, datetime

from .export import ExportResult
from .loaders import Dataset


def related_keys(ds: Dataset, gid: str) -> set[str]:
    """IDs of everything one group's plan uses: the group, its products, sites, MAH and procedures."""
    t = ds.tables
    products = ds.rows_for_group("products", gid)
    keys = {
        gid,
        *(p["product_id"] for p in products),
        *(p["mah_entity_id"] for p in products if p["mah_entity_id"]),
    }
    keys |= {lk["site_id"] for lk in t.get("supply_links", []) if lk["product_group_id"] == gid}
    keys |= {k["supplier_site_id"] for k in t.get("key_inputs", []) if k["product_group_id"] == gid}
    keys |= {
        m["procedure_id"]
        for m in t.get("management_measures", [])
        if m["product_group_id"] == gid and m["procedure_id"]
    }
    return keys


def related_changes(ds: Dataset, gid: str, changes: list[dict]) -> list[dict]:
    """Changes to rows the plan uses: the row's identifier (or one part of it) is a related ID, or the
    change's description names the group (sign-offs, cleared sign-offs, supply chain drafts)."""
    keys = related_keys(ds, gid)
    out = []
    for c in changes:
        parts = {part.strip() for part in (c.get("row") or "").split("|")}
        if (
            parts & keys
            or gid in (c.get("detail") or "").split()
            or (c.get("detail") or "").startswith(f"{gid} ")
        ):
            out.append(c)
    return out


def evidence_files(
    *,
    dataset_name: str,
    gid: str,
    result: dict,
    as_of: date,
    generated_at: datetime,
    user: str,
    export: ExportResult,
    signoffs: list[dict],
    decisions: list[dict],
    changes: list[dict],
    versions: list[dict],
    requests: list[dict],
) -> dict[str, bytes]:
    """The files of the evidence pack. changes: already filtered with related_changes."""
    files: dict[str, bytes] = {}
    if export.ok:
        files[f"{export.file_stem}.docx"] = export.docx
        files[f"{export.file_stem}.pdf"] = export.pdf
    else:
        files["export_blocked.txt"] = _text(
            "The plan cannot be exported yet. What must be fixed first:\n\n"
            + "\n".join(f"- {b}" for b in export.blockers)
        )
    files["scores_and_reasons.csv"] = _csv(
        ["item", "rule", "rule name", "result", "source", "inputs"],
        [
            [
                item,
                w.get("rule", ""),
                w.get("name", ""),
                w.get("summary", ""),
                w.get("source", ""),
                json.dumps(w.get("inputs", {}), default=str),
            ]
            for item, w in result.get("why", {}).items()
        ],
    )
    files["signoffs.csv"] = _csv(
        ["section", "owner_role", "signed", "user", "signed_at"],
        [
            [s["section"], s["owner_role"], "yes" if s["signed"] else "no", s["user"], s["signed_at"] or ""]
            for s in signoffs
        ],
    )
    files["review_decisions.csv"] = _csv(
        ["decided_at", "user", "computed_level", "decided_level", "reason"],
        [
            [d["decided_at"], d["user"], d["computed_level"], d["decided_level"], d["reason"]]
            for d in decisions
        ],
    )
    files["change_history.csv"] = _csv(
        ["when", "user", "action", "table", "row", "field", "old", "new", "detail"],
        [
            [
                c["when"],
                c["user"],
                c["action"],
                c["table"],
                c["row"],
                c["field"],
                c["old"],
                c["new"],
                c["detail"],
            ]
            for c in changes
        ],
    )
    files["plan_versions.csv"] = _csv(
        ["id", "created_at", "user", "reason", "as_of", "groups"],
        [
            [v["id"], v["created_at"], v["user"], v["reason"], v["as_of"], " ".join(v["group_ids"])]
            for v in versions
        ],
    )
    files["authority_requests.csv"] = _csv(
        ["id", "authority", "country", "received_at", "submitted_at", "submitted_by", "plan_version_id"],
        [
            [
                r["id"],
                r["authority"],
                r["country"],
                r["received_at"],
                r["submitted_at"] or "",
                r["submitted_by"] or "",
                r["plan_version_id"] or "",
            ]
            for r in requests
        ],
    )
    final = getattr(result.get("final_class"), "value", result.get("final_class") or "out of scope")
    files["README.txt"] = _text(
        f"Evidence pack for product group {gid} ({result.get('inn', '')}, {result.get('pharmaceutical_form', '')})\n"
        f"Dataset: {dataset_name}\n"
        f"Assessed as of: {as_of.isoformat()}\n"
        f"Generated: {generated_at:%Y-%m-%d %H:%M} by {user}\n"
        f"Final class: {final}\n\n"
        "Contents:\n"
        + (
            "- the plan in EMA's template (Word and PDF)\n"
            if export.ok
            else "- export_blocked.txt: why the plan cannot be exported yet\n"
        )
        + "- scores_and_reasons.csv: every score with the rule, its source and the inputs used\n"
        "- signoffs.csv: who certified which section, and when\n"
        "- review_decisions.csv: decisions on cases the rules leave open, with reasons\n"
        "- change_history.csv: changes to the data this plan uses (the group, its products, sites, MAH, procedures)\n"
        "- plan_versions.csv: plans stored for this group\n"
        "- authority_requests.csv: requests that included this group\n\n"
        "Fictional data. Not for regulatory use.\n"
    )
    return files


def _csv(header: list[str], rows: list[list]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows([["" if v is None else str(v) for v in row] for row in rows])
    return out.getvalue().encode("utf-8")


def _text(text: str) -> bytes:
    return text.encode("utf-8")
