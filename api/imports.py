"""Import inbox endpoints (PLAN.md step 47), and the watched folder.

Files arrive by upload or, when SPP_INBOX_DIR is set, by being dropped into
SPP_INBOX_DIR/<dataset id>/ (picked up by the API's timer, then moved to processed/). Every file waits
as a pending import with its preview until someone applies or discards it.
"""

import os
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request

from spp_navigator import database as db
from spp_navigator.import_inbox import LOOKUPS, TEMPLATES, lookup_tables, preview

from . import schemas

LOOKUP_TABLES = ("products", "erp_material_map", "sites", "site_aliases")


def _preview_batch(e, dataset_id: int, profile: dict, text: str):
    raw = {t: db.rows_for_editing(e.db, dataset_id, t) for t in LOOKUP_TABLES}
    current = db.rows_for_editing(e.db, dataset_id, profile["table"])
    return preview(profile, text, current, lookup_tables(raw), db.KEY_COLUMNS.get(profile["table"], ()))


def scan_inbox(e) -> int:
    """Pick up files dropped into SPP_INBOX_DIR/<dataset id>/; returns how many were taken in."""
    root = os.environ.get("SPP_INBOX_DIR")
    if not root:
        return 0
    taken = 0
    for d in db.list_datasets(e.db):
        folder = Path(root) / str(d["id"])
        if not folder.is_dir():
            continue
        profiles = db.list_import_profiles(e.db, d["id"])
        for path in sorted(folder.glob("*.csv")):
            profile = next(
                (p for p in profiles if p.get("file_prefix") and path.name.startswith(p["file_prefix"])), None
            )
            if profile is None:
                continue  # no profile for this file yet: it waits in the folder
            db.add_import_batch(
                e.db, d["id"], profile["id"], path.name, path.read_text(encoding="utf-8-sig"), "folder"
            )
            done = folder / "processed"
            done.mkdir(exist_ok=True)
            path.rename(done / path.name)
            taken += 1
    return taken


def register(app: FastAPI) -> None:
    def engine(request: Request):
        return request.app.state.engine

    def profile_or_404(e, dataset_id: int, profile_id: int) -> dict:
        p = next((p for p in db.list_import_profiles(e.db, dataset_id) if p["id"] == profile_id), None)
        if p is None:
            raise HTTPException(404, f"Import profile {profile_id} not found")
        return p

    def batch_out(e, dataset_id: int, b: dict) -> dict:
        profile = next(
            (p for p in db.list_import_profiles(e.db, dataset_id) if p["id"] == b["profile_id"]), None
        )
        entries, problems = (
            ([], ["The import profile was deleted"])
            if profile is None
            else _preview_batch(e, dataset_id, profile, b["text"])
        )
        counts = {
            a: sum(x.action == a for x in entries) for a in ("add", "change", "same", "remove", "problem")
        }
        return {
            **{
                k: b[k]
                for k in (
                    "id",
                    "profile_id",
                    "file_name",
                    "received_at",
                    "received_via",
                    "status",
                    "decided_by",
                    "decided_at",
                    "summary",
                )
            },
            "profile_name": profile["name"] if profile else "",
            "table": profile["table"] if profile else "",
            "problems": problems,
            "counts": counts,
            "entries": [asdict(x) for x in entries] if b["status"] == "pending" else [],
        }

    @app.get("/import-templates", response_model=schemas.ImportTemplates)
    def templates():
        """Starting points for common exports, and the lookups a mapping can use."""
        return {"templates": TEMPLATES, "lookups": LOOKUPS}

    @app.get("/datasets/{dataset_id}/import-profiles", response_model=list[schemas.ImportProfileOut])
    def profiles(dataset_id: int, request: Request):
        return db.list_import_profiles(engine(request).db, dataset_id)

    @app.post(
        "/datasets/{dataset_id}/import-profiles", response_model=schemas.ImportProfileOut, status_code=201
    )
    def new_profile(dataset_id: int, body: schemas.ImportProfileIn, request: Request):
        """Save a profile, from a template or written in full."""
        e = engine(request)
        base = dict(TEMPLATES[body.template]) if body.template else {}
        if body.template and body.template not in TEMPLATES:
            raise HTTPException(404, f"Unknown template {body.template}")
        profile = {
            k: v
            for k, v in {**base, **(body.profile or {})}.items()
            if k in ("table", "file_prefix", "mode", "mapping")
        }
        try:
            pid = db.save_import_profile(
                e.db, dataset_id, body.name or base.get("title", ""), profile, body.user
            )
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        return profile_or_404(e, dataset_id, pid)

    @app.delete("/datasets/{dataset_id}/import-profiles/{profile_id}", status_code=204)
    def remove_profile(dataset_id: int, profile_id: int, request: Request):
        db.delete_import_profile(engine(request).db, dataset_id, profile_id)

    @app.post("/datasets/{dataset_id}/imports", response_model=schemas.ImportBatchOut, status_code=201)
    def upload(dataset_id: int, body: schemas.ImportUpload, request: Request):
        """Receive a file: it waits as a pending import, with its preview, until applied or discarded."""
        e = engine(request)
        profile_or_404(e, dataset_id, body.profile_id)
        bid = db.add_import_batch(e.db, dataset_id, body.profile_id, body.file_name, body.text, "upload")
        return batch_out(
            e, dataset_id, next(b for b in db.list_import_batches(e.db, dataset_id) if b["id"] == bid)
        )

    @app.get("/datasets/{dataset_id}/imports", response_model=list[schemas.ImportBatchOut])
    def batches(dataset_id: int, request: Request):
        """Every received file, newest first; pending ones with their preview against today's data."""
        e = engine(request)
        scan_inbox(e)
        return [batch_out(e, dataset_id, b) for b in db.list_import_batches(e.db, dataset_id)]

    @app.post("/datasets/{dataset_id}/imports/{batch_id}/apply", response_model=schemas.ImportBatchOut)
    def apply(dataset_id: int, batch_id: int, body: schemas.UndoRequest, request: Request):
        """Apply a pending import: rows with problems are left out; everything is logged."""
        e = engine(request)
        if not body.user.strip():
            raise HTTPException(422, "Say who is applying the import")
        b = next((b for b in db.list_import_batches(e.db, dataset_id) if b["id"] == batch_id), None)
        if b is None:
            raise HTTPException(404, f"Import {batch_id} not found")
        if b["status"] != "pending":
            raise HTTPException(409, f"This import was already {b['status']}")
        profile = profile_or_404(e, dataset_id, b["profile_id"])
        entries, problems = _preview_batch(e, dataset_id, profile, b["text"])
        if problems:
            raise HTTPException(422, "; ".join(problems))
        counts = db.apply_import(
            e.db, dataset_id, profile["table"], entries, f"{body.user} (import {b['file_name']})", e.cfg
        )
        skipped = sum(x.action == "problem" for x in entries)
        db.close_import_batch(
            e.db,
            batch_id,
            "applied",
            body.user,
            f"{counts['added']} added, {counts['changed']} changed, {counts['removed']} removed, {skipped} left out",
        )
        return batch_out(
            e, dataset_id, next(x for x in db.list_import_batches(e.db, dataset_id) if x["id"] == batch_id)
        )

    @app.post("/datasets/{dataset_id}/imports/{batch_id}/discard", response_model=schemas.ImportBatchOut)
    def discard(dataset_id: int, batch_id: int, body: schemas.UndoRequest, request: Request):
        e = engine(request)
        try:
            db.close_import_batch(e.db, batch_id, "discarded", body.user or "unknown")
        except ValueError as err:
            raise HTTPException(409, str(err)) from err
        return batch_out(
            e, dataset_id, next(x for x in db.list_import_batches(e.db, dataset_id) if x["id"] == batch_id)
        )
