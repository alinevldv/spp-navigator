"""Supplier confirmation endpoints (PLAN.md step 40), and the timer that sends due requests.

Company side (under /datasets/{id}): overview, programme switch, run now, ask one supplier now,
proposals inbox, outbox. Supplier side (/supplier/{token}): the personal link, no sign-in; it only
shows and accepts the data of that one site.
"""

import asyncio
import base64
import logging
import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response

from spp_navigator import database as db
from spp_navigator.documents import document_status
from spp_navigator.mailer import sending_enabled
from spp_navigator.supplier_service import company_name, link, run_round, send_now
from spp_navigator.suppliers import (
    ANSWERED,
    OPEN,
    confirmation_form,
    document_key,
    external_sites,
    proposals_from_answer,
    site_status,
)

from . import schemas

log = logging.getLogger("spp_navigator.suppliers")


def public_url() -> str:
    """Where the web app is reached from outside: the start of every supplier link."""
    return os.environ.get("SPP_PUBLIC_URL", "http://localhost:3000")


def run_all_due(engine_holder) -> None:
    """One round for every dataset whose programme is on (called by the timer)."""
    e = engine_holder
    for d in db.list_datasets(e.db):
        if db.supplier_programme_enabled(e.db, d["id"]):
            ds = db.load_from_db(e.db, d["id"])
            counts = run_round(
                e.db,
                d["id"],
                ds,
                e.cfg,
                datetime.now(),
                public_url(),
                "automatic reminder",
                company_name(ds, d["name"]),
            )
            if any(counts.values()):
                log.info("supplier round for %s: %s", d["name"], counts)


@asynccontextmanager
async def reminder_timer(app: FastAPI):
    """Runs a supplier round now and then every check_every_minutes, while the API runs.
    Set SPP_SUPPLIER_TIMER=off to switch it off (tests do not start it)."""

    async def loop() -> None:
        minutes = app.state.engine.cfg["supplier_confirmations"]["check_every_minutes"]
        while True:
            try:
                await asyncio.to_thread(run_all_due, app.state.engine)
                from .imports import scan_inbox  # step 47: files dropped into the watched folder

                await asyncio.to_thread(scan_inbox, app.state.engine)
                from .alerts import run_all_alerts  # step 50: digests that are due

                await asyncio.to_thread(run_all_alerts, app)
            except Exception:  # noqa: BLE001 - a failed round must not stop the API; it is logged
                log.exception("supplier round failed")
            await asyncio.sleep(minutes * 60)

    task = None if os.environ.get("SPP_SUPPLIER_TIMER", "on") == "off" else asyncio.create_task(loop())
    yield
    if task:
        task.cancel()


def task_inputs(e, dataset_id: int, ds) -> dict:
    """Supplier items for My tasks (step 31): open proposals per site, and sites overdue."""
    requests = {r["id"]: r for r in db.list_supplier_requests(e.db, dataset_id)}
    answers: dict[str, int] = {}
    for p in db.list_supplier_proposals(e.db, dataset_id):
        if p["status"] == "open":
            sid = requests[p["request_id"]]["site_id"]
            answers[sid] = answers.get(sid, 0) + 1
    today = datetime.now().date()
    overdue = [
        s["site_id"]
        for s in external_sites(ds)
        if site_status(s, list(requests.values()), today, e.cfg)["status"] == "overdue"
    ]
    return {"supplier_answers": answers, "suppliers_overdue": overdue}


def _decode_file(e, doc) -> bytes | None:
    """The uploaded file's bytes, or None when no file was sent; too large is an error (step 49)."""
    if not doc.file_base64:
        return None
    content = base64.b64decode(doc.file_base64, validate=False)
    if len(content) > e.cfg["supplier_documents"]["max_file_mb"] * 1024 * 1024:
        raise HTTPException(413, f"The file is larger than {e.cfg['supplier_documents']['max_file_mb']} MB")
    return content


def _content_type(name: str) -> str:
    lower = name.lower()
    if lower.endswith(".pdf"):
        return "application/pdf"
    if lower.endswith(".png"):
        return "image/png"
    return "image/jpeg" if lower.endswith((".jpg", ".jpeg")) else "application/octet-stream"


def register(app: FastAPI) -> None:
    """Add the supplier endpoints to the app."""

    def engine(request: Request):
        return request.app.state.engine

    def loaded(request: Request, dataset_id: int):
        from api.main import DEMO_AS_OF  # the loaded tables do not depend on the date

        ds, _ = engine(request).assessed(dataset_id, DEMO_AS_OF)
        return ds

    def name_of(request: Request, dataset_id: int) -> str:
        return next(d["name"] for d in db.list_datasets(engine(request).db) if d["id"] == dataset_id)

    @app.get("/datasets/{dataset_id}/suppliers", response_model=schemas.SupplierOverview)
    def overview(dataset_id: int, request: Request):
        """Every external site with its contact, last confirmation, next due date and status."""
        e, ds = engine(request), loaded(request, dataset_id)
        requests = db.list_supplier_requests(e.db, dataset_id)
        today = datetime.now().date()
        proposals = db.list_supplier_proposals(e.db, dataset_id)
        by_request = {r["id"]: r["site_id"] for r in requests}
        waiting: dict[str, int] = {}
        for p in proposals:
            if p["status"] == "open":
                waiting[by_request[p["request_id"]]] = waiting.get(by_request[p["request_id"]], 0) + 1
        rows = []
        for site in external_sites(ds):
            st = site_status(site, requests, today, e.cfg)
            open_ = st["open_request"]
            rows.append(
                {
                    "site_id": site["site_id"],
                    "name": site["name"],
                    "country": site["country"],
                    "relationship": site["relationship"],
                    "contact_name": (site["contact"] or {}).get("name", ""),
                    "contact_email": (site["contact"] or {}).get("email", ""),
                    "last_confirmed": st["last_confirmed"],
                    "next_due": st["next_due"],
                    "status": st["status"],
                    "open_proposals": waiting.get(site["site_id"], 0),
                    "open_request": None
                    if not open_
                    else {
                        "id": open_["id"],
                        "due_on": open_["due_on"],
                        "reminders_sent": open_["reminders_sent"],
                        "link": link(public_url(), open_["token"]),
                    },
                }
            )
        return {
            "enabled": db.supplier_programme_enabled(e.db, dataset_id),
            "sending_enabled": sending_enabled(),
            "settings": e.cfg["supplier_confirmations"],
            "sites": rows,
            "open_proposals": sum(p["status"] == "open" for p in proposals),
        }

    @app.post("/datasets/{dataset_id}/suppliers/programme", status_code=204)
    def programme(dataset_id: int, body: schemas.ProgrammeRequest, request: Request):
        """Switch automatic requests and reminders on or off."""
        loaded(request, dataset_id)
        try:
            db.set_supplier_programme(engine(request).db, dataset_id, body.enabled, body.user)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err

    @app.post("/datasets/{dataset_id}/suppliers/run", response_model=dict[str, int])
    def run(dataset_id: int, body: schemas.UndoRequest, request: Request):
        """Send what is due now (the timer does this on its own while the programme is on)."""
        if not body.user.strip():
            raise HTTPException(422, "Say who is sending")
        ds = loaded(request, dataset_id)
        e = engine(request)
        return run_round(
            e.db,
            dataset_id,
            ds,
            e.cfg,
            datetime.now(),
            public_url(),
            body.user,
            company_name(ds, name_of(request, dataset_id)),
        )

    @app.post("/datasets/{dataset_id}/suppliers/{site_id}/send", response_model=schemas.SentRequest)
    def send(dataset_id: int, site_id: str, body: schemas.UndoRequest, request: Request):
        """Ask one supplier now, whatever the schedule."""
        if not body.user.strip():
            raise HTTPException(422, "Say who is sending")
        ds = loaded(request, dataset_id)
        e = engine(request)
        try:
            r = send_now(
                e.db,
                dataset_id,
                ds,
                site_id,
                e.cfg,
                datetime.now(),
                public_url(),
                body.user,
                company_name(ds, name_of(request, dataset_id)),
            )
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        except KeyError as err:
            raise HTTPException(404, str(err.args[0])) from err
        return {"id": r["id"], "due_on": r["due_on"], "link": link(public_url(), r["token"])}

    @app.get("/datasets/{dataset_id}/supplier-proposals", response_model=list[schemas.SupplierProposal])
    def proposals(dataset_id: int, request: Request):
        """Changes suppliers proposed, newest answers first, with who answered and when."""
        loaded(request, dataset_id)
        e = engine(request)
        requests = {r["id"]: r for r in db.list_supplier_requests(e.db, dataset_id)}
        out = []
        for p in db.list_supplier_proposals(e.db, dataset_id):
            r = requests.get(p["request_id"], {})
            out.append(
                {
                    **p,
                    "site_id": r.get("site_id", ""),
                    "answered_by": r.get("answered_by", ""),
                    "answered_at": r.get("answered_at"),
                }
            )
        return sorted(out, key=lambda p: (p["status"] != "open", -(p["request_id"]), p["id"]))

    @app.post(
        "/datasets/{dataset_id}/supplier-proposals/{proposal_id}", response_model=schemas.SupplierProposal
    )
    def decide(dataset_id: int, proposal_id: int, body: schemas.ProposalDecision, request: Request):
        """Accept (applied through the normal logged path, sign-offs cleared) or reject one proposal."""
        e = engine(request)
        try:
            p = db.decide_supplier_proposal(e.db, dataset_id, proposal_id, body.accept, body.user, e.cfg)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        except KeyError as err:
            raise HTTPException(404, str(err.args[0])) from err
        r = next(r for r in db.list_supplier_requests(e.db, dataset_id) if r["id"] == p["request_id"])
        return {
            **p,
            "site_id": r["site_id"],
            "answered_by": r["answered_by"],
            "answered_at": r["answered_at"],
        }

    @app.get("/datasets/{dataset_id}/outbox", response_model=list[schemas.OutboxMessage])
    def outbox(dataset_id: int, request: Request):
        """Every e-mail written, newest first, and what happened to it."""
        loaded(request, dataset_id)
        return db.list_outbox(engine(request).db, dataset_id)

    @app.get("/datasets/{dataset_id}/supplier-documents", response_model=schemas.SupplierDocumentsOut)
    def documents(dataset_id: int, request: Request):
        """Required documents per external site and their status, and every document on file (step 49)."""
        e, ds = engine(request), loaded(request, dataset_id)
        held = db.document_files_held(e.db, dataset_id)
        status = document_status(ds, datetime.now().date(), e.cfg)
        docs = [
            {
                **{k: d.get(k) for k in ("site_id", "doc_type", "reference", "issued_on", "valid_until")},
                "issued_by": d.get("issued_by") or "",
                "row_key": document_key(d),
                "has_file": document_key(d) in held,
            }
            for d in ds.tables.get("supplier_documents", [])
        ]
        return {
            "sites": [{**asdict(x), "worst": x.worst} for x in status],
            "documents": docs,
            "expiring_within_days": e.cfg["supplier_documents"]["expiring_within_days"],
        }

    @app.post("/datasets/{dataset_id}/supplier-documents", status_code=201)
    def upload_document(dataset_id: int, body: schemas.DocumentUpload, request: Request) -> dict[str, str]:
        """Add a document (and its file) for a site, as a logged row (step 49)."""
        e = engine(request)
        content = _decode_file(e, body)
        row = {
            "site_id": body.site_id,
            "doc_type": body.doc_type,
            "reference": body.reference,
            "issued_on": body.issued_on,
            "valid_until": body.valid_until,
            "issued_by": body.issued_by,
            "note": "",
        }
        try:
            key, _ = db.add_row(e.db, dataset_id, "supplier_documents", row, body.user, e.cfg)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        except KeyError as err:
            raise HTTPException(404, str(err.args[0])) from err
        if content is not None:
            db.save_document_file(
                e.db, dataset_id, key, body.file_name, _content_type(body.file_name), content, body.user
            )
        return {"row_key": key}

    @app.get("/datasets/{dataset_id}/supplier-documents/file", response_class=Response)
    def document_download(dataset_id: int, row_key: str, request: Request):
        found = db.document_file(engine(request).db, dataset_id, row_key)
        if found is None:
            raise HTTPException(404, "No file for this document")
        content, name, kind = found
        return Response(
            content, media_type=kind, headers={"Content-Disposition": f'attachment; filename="{name}"'}
        )

    # ---- the supplier's side: personal link, no sign-in -------------------------------------

    def open_request(request: Request, token: str) -> dict:
        r = db.supplier_request_by_token(engine(request).db, token)
        if r is None:
            raise HTTPException(404, "This link is not valid. Please use the latest e-mail you received.")
        return r

    @app.get("/supplier/{token}", response_model=schemas.SupplierFormOut)
    def supplier_form(token: str, request: Request):
        """What this supplier is asked to confirm. Answered or expired links say so."""
        r = open_request(request, token)
        ds = loaded(request, r["dataset_id"])
        form = confirmation_form(ds, r["site_id"])
        return {
            "status": r["status"],
            "company": company_name(ds, name_of(request, r["dataset_id"])),
            "due_on": r["due_on"],
            "answered_at": r["answered_at"],
            **(form if r["status"] == OPEN else {**form, "materials": [], "key_inputs": [], "issues": []}),
        }

    @app.post("/supplier/{token}", response_model=schemas.SupplierAnswerResult)
    def supplier_answer(token: str, body: schemas.SupplierAnswer, request: Request):
        """Store the answer; differences become proposals for the company to review."""
        r = open_request(request, token)
        if r["status"] != OPEN:
            raise HTTPException(409, "This request was already answered or has expired. Thank you.")
        ds = loaded(request, r["dataset_id"])
        form = confirmation_form(ds, r["site_id"])
        now = datetime.now()
        found = proposals_from_answer(form, body.answer.model_dump(by_alias=True), now.date(), r["id"])
        rows = [
            {
                "kind": p.kind,
                "table_name": p.table,
                "row_key": p.row_key,
                "field": p.field,
                "old_value": p.old,
                "new_value": p.new,
                "row": p.row,
                "label": p.label,
            }
            for p in found
        ]
        for d in body.answer.new_documents:  # step 49: kept under the proposed row's key; shown once accepted
            content = _decode_file(engine(request), d)
            if content is not None and d.doc_type and d.reference.strip():
                key = document_key(
                    {"site_id": r["site_id"], "doc_type": d.doc_type, "reference": d.reference.strip()}
                )
                db.save_document_file(
                    engine(request).db,
                    r["dataset_id"],
                    key,
                    d.file_name,
                    _content_type(d.file_name),
                    content,
                    f"supplier {r['site_id']}: {body.answered_by}",
                )
        answer_data = body.answer.model_dump(by_alias=True)
        for d in answer_data.get("new_documents", []):
            d.pop("file_base64", None)  # the file is stored once, not inside the answer record
        try:
            n = db.save_supplier_answer(engine(request).db, token, body.answered_by, answer_data, rows, now)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        return {"proposals": n, "status": ANSWERED}
