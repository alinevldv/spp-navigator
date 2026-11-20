"""Alert endpoints and the digest run (PLAN.md step 50). Digests go to the outbox; a configured
mail server also sends them (mailer, step 40)."""

from dataclasses import asdict
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request

from spp_navigator import database as db
from spp_navigator.alerts import digest, email_text, is_due, task_key
from spp_navigator.mailer import deliver

from . import schemas
from .suppliers import public_url

SETTINGS = ("role", "products", "kinds", "min_priority", "frequency")


def run_alerts(
    app: FastAPI, dataset_id: int, now: datetime, force: bool = False, only: int | None = None
) -> int:
    """Send the digests that are due (or all, with force). Returns how many were sent."""
    from api.main import DEMO_AS_OF

    e = app.state.engine
    watchers = [w for w in db.list_watchers(e.db, dataset_id) if only is None or w["id"] == only]
    if not watchers:
        return 0
    tasks = app.state.build_tasks(dataset_id, DEMO_AS_OF)
    name = next(d["name"] for d in db.list_datasets(e.db) if d["id"] == dataset_id)
    sent = 0
    for w in watchers:
        if not force and not is_due(w, now):
            continue
        d = digest(w, tasks)
        if d.new:
            subject, body = email_text(w, d, name, public_url())
            delivery = deliver(w["name"], w["email"], subject, body)
            db.add_outbox(
                e.db,
                dataset_id,
                {
                    "to_name": w["name"],
                    "to_address": w["email"],
                    "subject": subject,
                    "body": body,
                    "kind": "alert",
                    "request_id": None,
                },
                delivery,
                now,
            )
            sent += 1
        db.mark_watcher_sent(e.db, w["id"], [task_key(t) for t in d.matching], now)
    return sent


def run_all_alerts(app: FastAPI) -> None:
    """For the timer: every dataset's due digests."""
    for d in db.list_datasets(app.state.engine.db):
        run_alerts(app, d["id"], datetime.now())


def register(app: FastAPI) -> None:
    def engine(request: Request):
        return request.app.state.engine

    def watcher_out(w: dict) -> dict:
        return {k: w.get(k) for k in ("id", "name", "email", *SETTINGS, "last_sent_at", "created_by")}

    @app.get("/datasets/{dataset_id}/watchers", response_model=list[schemas.WatcherOut])
    def watchers(dataset_id: int, request: Request):
        return [watcher_out(w) for w in db.list_watchers(engine(request).db, dataset_id)]

    @app.post("/datasets/{dataset_id}/watchers", response_model=schemas.WatcherOut, status_code=201)
    def add_watcher(dataset_id: int, body: schemas.WatcherIn, request: Request):
        e = engine(request)
        try:
            wid = db.save_watcher(
                e.db, dataset_id, body.name, body.email, body.model_dump(include=set(SETTINGS)), body.user
            )
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        return watcher_out(next(w for w in db.list_watchers(e.db, dataset_id) if w["id"] == wid))

    @app.delete("/datasets/{dataset_id}/watchers/{watcher_id}", status_code=204)
    def remove_watcher(dataset_id: int, watcher_id: int, request: Request):
        db.delete_watcher(engine(request).db, dataset_id, watcher_id)

    @app.get("/datasets/{dataset_id}/watchers/{watcher_id}/preview", response_model=schemas.DigestPreview)
    def preview(dataset_id: int, watcher_id: int, request: Request):
        """What this person's next digest would contain."""
        from api.main import DEMO_AS_OF

        w = next((w for w in db.list_watchers(engine(request).db, dataset_id) if w["id"] == watcher_id), None)
        if w is None:
            raise HTTPException(404, f"Watcher {watcher_id} not found")
        d = digest(w, request.app.state.build_tasks(dataset_id, DEMO_AS_OF))
        return {
            "new": [asdict(t) for t in d.new],
            "matching": len(d.matching),
            "due": is_due(w, datetime.now()),
        }

    @app.post("/datasets/{dataset_id}/alerts/run", response_model=dict[str, int])
    def run(dataset_id: int, body: schemas.AlertRun, request: Request):
        """Send digests now: all that are due, or one person's at once."""
        return {
            "sent": run_alerts(
                request.app,
                dataset_id,
                datetime.now(),
                force=body.watcher_id is not None,
                only=body.watcher_id,
            )
        }
