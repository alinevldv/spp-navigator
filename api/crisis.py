"""Crisis actions, their deadlines and the rehearsal (PLAN.md step 53, R-CR-1 to R-CR-8)."""

from dataclasses import asdict
from datetime import date, timedelta

from fastapi import FastAPI, HTTPException, Query, Request

from spp_navigator import database as db
from spp_navigator.company_data import CHOICES
from spp_navigator.crisis import (
    action_views,
    groups_in_scope,
    local_text,
    local_to_utc,
    now_for,
)
from spp_navigator.early_warning import stock_warnings
from spp_navigator.spp_document import export_blockers

from . import schemas

DEMO_AS_OF = date(2026, 11, 19)
AsOf = Query(DEMO_AS_OF, description="Assessment date (YYYY-MM-DD)")


def board_actions(e, dataset_id: int, as_of: date) -> list:
    """The crisis actions with their deadlines as of as_of (also used for My tasks)."""
    ds, results = e.assessed(dataset_id, as_of)
    warned = {w.group_id for w in stock_warnings(ds, results, as_of, e.cfg) if w.level != "ok"}
    return action_views(ds, now_for(as_of, e.cfg), e.cfg, warned)


def _utc_text(moment) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _next_id(rows: list[dict], column: str, prefix: str) -> str:
    used = {r.get(column, "") for r in rows}
    n = 1
    while f"{prefix}{n:02d}" in used:
        n += 1
    return f"{prefix}{n:02d}"


def _add(e, dataset_id: int, table: str, values: dict, user: str) -> str:
    try:
        key, _ = db.add_row(e.db, dataset_id, table, values, user, e.cfg)
    except ValueError as err:
        raise HTTPException(422, str(err)) from err
    except KeyError as err:
        raise HTTPException(404, str(err.args[0])) from err
    return key


def create_action(e, dataset_id: int, body: schemas.CrisisActionIn, as_of: date) -> str:
    """Record a crisis action (R-CR-1) and give each product in scope a crisis-list row to fill (R-CR-4)."""
    missing = [
        label
        for label, value in (
            ("a name", body.name),
            ("the legal basis", body.legal_basis),
            ("the authority's reference", body.reference),
        )
        if not value.strip()
    ]
    if missing:
        raise HTTPException(422, "Give " + ", ".join(missing) + ".")
    if body.action_type not in CHOICES[("crisis_actions", "action_type")]:
        raise HTTPException(422, f"Unknown kind of action '{body.action_type}'")
    ds, _ = e.assessed(dataset_id, as_of)
    action_id = body.action_id or _next_id(ds.tables.get("crisis_actions", []), "action_id", "CA")
    values = {
        "action_id": action_id,
        "name": body.name.strip(),
        "action_type": body.action_type,
        "legal_basis": body.legal_basis.strip(),
        "reference": body.reference.strip(),
        "launched_on": body.launched_on.isoformat(),
        "reporting_start_month": body.reporting_start_month,
        "product_group_ids": "; ".join(body.product_group_ids),
        "atc_codes": "; ".join(body.atc_codes),
        "routes": body.routes,
        "rehearsal": "Y" if body.rehearsal else "N",
        "closed_on": "",
    }
    _add(e, dataset_id, "crisis_actions", values, body.user)
    have = {c["product_group_id"] for c in ds.tables.get("crisis_list_info", [])}
    known = {g["product_group_id"] for g in ds.tables.get("product_groups", [])}
    new_rows = [
        (n, {"product_group_id": gid, "crisis_list": body.name.strip()})
        for n, gid in enumerate(groups_in_scope(ds, values), start=1)
        if gid not in have and gid in known
    ]
    if new_rows:
        db.add_rows(e.db, dataset_id, "crisis_list_info", new_rows, body.user, e.cfg, apply=True)
    return action_id


def add_deadline(e, dataset_id: int, action_id: str, body: schemas.CrisisDeadlineIn, as_of: date) -> str:
    """A deadline as the request sets it (R-CR-3), typed in Brussels time and stored in UTC (R-CR-8)."""
    ds, _ = e.assessed(dataset_id, as_of)
    if not any(a["action_id"] == action_id for a in ds.tables.get("crisis_actions", [])):
        raise HTTPException(404, f"Crisis action {action_id} not found")
    if not body.what.strip() or not body.source_reference.strip():
        raise HTTPException(422, "Say what is due and where the request sets it.")
    try:
        due = local_to_utc(body.due_local, e.cfg)
    except ValueError as err:
        raise HTTPException(422, "Give the due date and time as YYYY-MM-DDTHH:MM") from err
    mine = [d for d in ds.tables.get("crisis_deadlines", []) if d["action_id"] == action_id]
    deadline_id = body.deadline_id or f"D{len(mine) + 1}"
    values = {
        "action_id": action_id,
        "deadline_id": deadline_id,
        "what": body.what.strip(),
        "due_utc": _utc_text(due),
        "repeat_days": str(body.repeat_days or ""),
        "source_reference": body.source_reference.strip(),
        "owner_role": body.owner_role or "SPP coordinator",
    }
    _add(e, dataset_id, "crisis_deadlines", values, body.user)
    return deadline_id


def register(app: FastAPI) -> None:
    def engine(request: Request):
        return request.app.state.engine

    @app.get("/datasets/{dataset_id}/crisis", response_model=schemas.CrisisBoard)
    def crisis_board(dataset_id: int, request: Request, as_of: date = AsOf):
        """Every crisis action with its countdowns, and what each product in scope still lacks."""
        e = engine(request)
        ds, results = e.assessed(dataset_id, as_of)
        actions = board_actions(e, dataset_id, as_of)
        cfg = e.cfg
        out = []
        for a in actions:
            item = asdict(a)
            item["immediate"] = [{"group_id": g, "why": w} for g, w in a.immediate]
            for d, view in zip(item["deadlines"], a.deadlines, strict=True):
                for s, sub in zip(d["submissions"], view.submissions, strict=True):
                    s["submitted_local"] = local_text(sub.submitted_utc, cfg)
                    s["for_due_local"] = local_text(sub.for_due_utc, cfg)
            out.append(item)
        in_crisis = sorted({g for a in actions if a.active for g in a.groups if g in results})
        products = []
        for gid in in_crisis:
            r = results[gid]
            products.append(
                {
                    "group_id": gid,
                    "inn": r.get("inn") or "",
                    "final_class": getattr(r.get("final_class"), "value", None),
                    "actions": r.get("crisis_actions", []),
                    "missing": export_blockers([gid], ds, results) if r["in_scope"] else [],
                }
            )
        return {"now_local": local_text(now_for(as_of, cfg), cfg), "actions": out, "products": products}

    @app.post("/datasets/{dataset_id}/crisis-actions", status_code=201)
    def new_action(
        dataset_id: int, body: schemas.CrisisActionIn, request: Request, as_of: date = AsOf
    ) -> dict[str, str]:
        """Record a crisis or preparedness action (R-CR-1)."""
        return {"action_id": create_action(engine(request), dataset_id, body, as_of)}

    @app.post("/datasets/{dataset_id}/crisis-actions/{action_id}/deadlines", status_code=201)
    def new_deadline(
        dataset_id: int,
        action_id: str,
        body: schemas.CrisisDeadlineIn,
        request: Request,
        as_of: date = AsOf,
    ) -> dict[str, str]:
        """Enter a deadline the request sets (R-CR-3)."""
        return {"deadline_id": add_deadline(engine(request), dataset_id, action_id, body, as_of)}

    @app.post(
        "/datasets/{dataset_id}/crisis-actions/{action_id}/deadlines/{deadline_id}/submit", status_code=201
    )
    def submit(
        dataset_id: int,
        action_id: str,
        deadline_id: str,
        body: schemas.CrisisSubmitIn,
        request: Request,
        as_of: date = AsOf,
    ) -> dict[str, str]:
        """Record what was sent for a deadline, by whom and when (R-CR-7)."""
        e = engine(request)
        actions = board_actions(e, dataset_id, as_of)
        action = next((a for a in actions if a.action_id == action_id), None)
        if action is None or not any(d.deadline_id == deadline_id for d in action.deadlines):
            raise HTTPException(404, f"Deadline {deadline_id} of {action_id} not found")
        if not body.what_sent.strip():
            raise HTTPException(422, "Say what was sent.")
        when = _utc_text(now_for(as_of, e.cfg))
        _add(
            e,
            dataset_id,
            "crisis_submissions",
            {
                "action_id": action_id,
                "deadline_id": deadline_id,
                "submitted_utc": when,
                "submitted_by": body.user,
                "what_sent": body.what_sent.strip(),
            },
            body.user,
        )
        return {"submitted_utc": when}

    @app.post("/datasets/{dataset_id}/crisis-rehearsal", status_code=201)
    def rehearsal(
        dataset_id: int, body: schemas.UndoRequest, request: Request, as_of: date = AsOf
    ) -> dict[str, int | str]:
        """Practise on a copy: a fictional crisis action on the HIGH products, with a 2-day request (D8)."""
        e = engine(request)
        if not body.user.strip():
            raise HTTPException(422, "Say who starts the rehearsal")
        _, results = e.assessed(dataset_id, as_of)
        names = {d["name"] for d in db.list_datasets(e.db)}
        n = 1
        while f"Crisis rehearsal {n}" in names:
            n += 1
        name = f"Crisis rehearsal {n}"
        new_id = db.copy_dataset(e.db, dataset_id, name, body.user)
        high = sorted(
            g
            for g, r in results.items()
            if r["in_scope"] and getattr(r["final_class"], "value", "") == "HIGH"
        )
        start = (as_of.replace(day=1) + timedelta(days=32)).replace(day=1)
        reference = f"REHEARSAL-{as_of.isoformat()} (fictional request)"
        action = schemas.CrisisActionIn(
            name="Rehearsal: fictional public health emergency",
            action_type="public health emergency",
            legal_basis="Regulation (EU) 2022/123, Articles 9 and 10 (rehearsal)",
            reference=reference,
            launched_on=as_of,
            reporting_start_month=start.strftime("%Y-%m"),
            product_group_ids=high[:3],
            rehearsal=True,
            user=body.user,
        )
        aid = create_action(e, new_id, action, as_of)
        add_deadline(
            e,
            new_id,
            aid,
            schemas.CrisisDeadlineIn(
                what="Availability, marketing status and manufacturing data (rehearsal request)",
                due_local=f"{(as_of + timedelta(days=2)).isoformat()}T16:00",
                source_reference=reference,
                user=body.user,
            ),
            as_of,
        )
        return {"dataset_id": new_id, "name": name, "action_id": aid}
