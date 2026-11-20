"""Notification assistant (PLAN.md step 54, R-NT-1 to R-NT-8). It prepares; a person sends."""

from dataclasses import asdict
from datetime import date

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import Response

from spp_navigator import database as db
from spp_navigator.crisis import crisis_groups
from spp_navigator.early_warning import stock_warnings
from spp_navigator.notifications import (
    assistant_tasks,
    draft,
    follow_ups,
    market_action_views,
    national_rule,
    notification_gaps,
    regime,
)
from spp_navigator.render_notification import draft_docx, draft_fields_csv

from . import schemas

DEMO_AS_OF = date(2026, 11, 19)
AsOf = Query(DEMO_AS_OF, description="Assessment date (YYYY-MM-DD)")
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def assistant(e, dataset_id: int, as_of: date) -> dict:
    """Everything the assistant found, as dataclasses (used by the page and by My tasks)."""
    ds, results = e.assessed(dataset_id, as_of)
    red = sorted({w.group_id for w in stock_warnings(ds, results, as_of, e.cfg) if w.level == "red"})
    return {
        "actions": market_action_views(ds, results, as_of, e.cfg),
        "gaps": notification_gaps(ds, e.cfg, set(crisis_groups(ds, as_of))),
        "follow_ups": follow_ups(ds, as_of, e.cfg),
        "red": red,
    }


def task_inputs(e, dataset_id: int, as_of: date) -> list[tuple[str, str, str, str]]:
    a = assistant(e, dataset_id, as_of)
    return assistant_tasks(a["actions"], a["gaps"], a["follow_ups"], a["red"])


def _draft(e, dataset_id: int, body: schemas.DraftIn, as_of: date):
    ds, results = e.assessed(dataset_id, as_of)
    try:
        return draft(ds, results, body.event_id, body.country, e.cfg, body.not_yet_known, body.alternatives)
    except KeyError as err:
        raise HTTPException(404, str(err.args[0])) from err


def register(app: FastAPI) -> None:
    def engine(request: Request):
        return request.app.state.engine

    @app.get("/datasets/{dataset_id}/notifications", response_model=schemas.NotificationsOut)
    def overview(dataset_id: int, request: Request, as_of: date = AsOf):
        """Market actions with their latest dates, shortages missing a notification, follow-ups and
        stock warnings to check, plus the national rules table and which notice periods apply."""
        e = engine(request)
        ds, _ = e.assessed(dataset_id, as_of)
        a = assistant(e, dataset_id, as_of)
        name, periods = regime(e.cfg, as_of)
        rules = []
        for r in ds.tables.get("national_notification_rules", []):
            usable, warning = national_rule(r["country"], [r])
            rules.append(
                {
                    "country": r["country"],
                    "authority": r.get("authority") or "",
                    "portal": r.get("portal") or "",
                    "notice_months": r.get("notice_months"),
                    "legal_source": r.get("legal_source") or "",
                    "verified_by": r.get("verified_by") or "",
                    "verified_on": r.get("verified_on"),
                    "national_period_used": usable is not None,
                    "warning": warning,
                }
            )
        return {
            "regime": name,
            "regime_source": periods["source"],
            "new_regulation_applies_from": str(
                e.cfg["notification_assistant"].get("new_regulation_applies_from") or ""
            ),
            "market_actions": [asdict(v) for v in a["actions"]],
            "gaps": [
                {**asdict(g), "missing": [{"country": c, "authority": au} for c, au in g.missing]}
                for g in a["gaps"]
            ],
            "follow_ups": [asdict(f) for f in a["follow_ups"]],
            "stock_checks": a["red"],
            "national_rules": rules,
            "events": [
                {
                    "event_id": ev["event_id"],
                    "group_id": ev["product_group_id"],
                    "status": ev.get("status") or "",
                }
                for ev in ds.tables.get("shortage_events", [])
            ],
        }

    @app.post("/datasets/{dataset_id}/notifications/draft", response_model=schemas.DraftOut)
    def make_draft(dataset_id: int, body: schemas.DraftIn, request: Request, as_of: date = AsOf):
        """A draft for one authority, with the minimum fields still missing (R-NT-4)."""
        return asdict(_draft(engine(request), dataset_id, body, as_of))

    @app.post(
        "/datasets/{dataset_id}/notifications/draft-file",
        responses={200: {"content": {DOCX: {}, "text/csv": {}}}},
        response_class=Response,
    )
    def draft_file(
        dataset_id: int, body: schemas.DraftIn, request: Request, format: str = "docx", as_of: date = AsOf
    ):
        """The draft as a Word file, or as a field list (CSV) to copy into a portal or ESMP."""
        d = _draft(engine(request), dataset_id, body, as_of)
        stem = f"notification_{d.event_id}_{d.country}"
        if format == "csv":
            content, media, name = draft_fields_csv(d).encode(), "text/csv", f"{stem}.csv"
        else:
            content, media, name = draft_docx(d), DOCX, f"{stem}.docx"
        return Response(
            content,
            media_type=media,
            headers={
                "Content-Disposition": f'attachment; filename="{name}"',
                "Access-Control-Expose-Headers": "Content-Disposition",
            },
        )

    @app.post("/datasets/{dataset_id}/notifications/record", status_code=201)
    def record(
        dataset_id: int, body: schemas.RecordNotificationIn, request: Request, as_of: date = AsOf
    ) -> dict[str, str]:
        """R-NT-5: a person sent it; this records the date and the authority's reference as a notification."""
        e = engine(request)
        ds, _ = e.assessed(dataset_id, as_of)
        if not any(ev["event_id"] == body.event_id for ev in ds.tables.get("shortage_events", [])):
            raise HTTPException(404, f"Shortage event {body.event_id} not found")
        taken = {n["notification_id"] for n in ds.tables.get("shortage_notifications", [])}
        n = 1
        while f"{body.event_id}-{n}" in taken:
            n += 1
        nid = f"{body.event_id}-{n}"
        values = {
            "notification_id": nid,
            "event_id": body.event_id,
            "authority": body.authority.strip(),
            "country": body.country,
            "notified_on": body.notified_on.isoformat(),
            "authority_reference": body.authority_reference.strip(),
        }
        try:
            db.add_row(e.db, dataset_id, "shortage_notifications", values, body.user, e.cfg)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        return {"notification_id": nid}

    @app.post("/datasets/{dataset_id}/market-actions/{market_action_id}/notified")
    def action_notified(
        dataset_id: int, market_action_id: str, body: schemas.MarketActionNotifiedIn, request: Request
    ) -> dict[str, str]:
        """R-NT-5 for a market action: a person notified the authority; record when and its reference."""
        e = engine(request)
        values = {
            "status": "notified",
            "notified_on": body.notified_on.isoformat(),
            "authority_reference": body.authority_reference.strip(),
        }
        try:
            db.update_values(e.db, dataset_id, "market_actions", market_action_id, values, body.user, e.cfg)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        except KeyError as err:
            raise HTTPException(404, str(err.args[0])) from err
        return {"status": "notified"}
