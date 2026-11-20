"""People, roles and the yearly oversight summary (PLAN.md step 52)."""

from datetime import date, datetime

from fastapi import FastAPI, HTTPException, Request

from spp_navigator import database as db
from spp_navigator.roles import DEMO_PEOPLE, ROLE_TEXT, ROLES

from . import schemas
from .access import actor_of


def oversight_status(e, dataset_id: int, as_of: date) -> dict:
    """The last acknowledgment of the oversight summary, and whether a new one is due (R-RO-9)."""
    last = next(
        (
            c
            for c in db.change_history(e.db, dataset_id, limit=100_000)
            if c["action"] == "oversight_acknowledged"
        ),
        None,
    )
    months = e.cfg["roles"]["oversight_every_months"]
    due = last is None or (as_of - last["when"].date()).days > months * 30.4
    return {
        "last_by": last["user"] if last else "",
        "last_on": last["when"].date() if last else None,
        "due": due,
        "every_months": months,
    }


def register(app: FastAPI) -> None:
    def engine(request: Request):
        return request.app.state.engine

    @app.get("/roles", response_model=list[schemas.RoleOut])
    def roles():
        """Every role and what it may do."""
        return [{"role": r, "text": ROLE_TEXT[r]} for r in ROLES]

    @app.get("/datasets/{dataset_id}/people", response_model=list[schemas.PersonOut])
    def people(dataset_id: int, request: Request):
        """The people who may sign in to this dataset (fictional demo people on first use)."""
        e = engine(request)
        if dataset_id not in {d["id"] for d in db.list_datasets(e.db)}:
            raise HTTPException(404, f"Dataset {dataset_id} not found")
        db.ensure_demo_people(e.db, dataset_id, DEMO_PEOPLE)
        return db.list_people(e.db, dataset_id)

    @app.post("/datasets/{dataset_id}/people", response_model=schemas.PersonOut, status_code=201)
    def add_person(dataset_id: int, body: schemas.PersonIn, request: Request):
        return _save(request, dataset_id, body, None)

    @app.patch("/datasets/{dataset_id}/people/{person_id}", response_model=schemas.PersonOut)
    def change_person(dataset_id: int, person_id: int, body: schemas.PersonIn, request: Request):
        return _save(request, dataset_id, body, person_id)

    def _save(request: Request, dataset_id: int, body: schemas.PersonIn, person_id: int | None) -> dict:
        unknown = [r for r in body.roles if r not in ROLES]
        if unknown:
            raise HTTPException(422, f"Unknown role {', '.join(unknown)}")
        e = engine(request)
        try:
            pid = db.save_person(e.db, dataset_id, body.name, body.email, body.roles, body.user, person_id)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        except KeyError as err:
            raise HTTPException(404, str(err.args[0])) from err
        return next(p for p in db.list_people(e.db, dataset_id) if p["id"] == pid)

    @app.get("/me", response_model=schemas.MeOut)
    def me(request: Request):
        """Who the web app is signed in as, and their roles (empty for an unsigned local call)."""
        a = actor_of(request)
        return {"name": a.name if a else "", "roles": a.roles if a else [], "signed_in": a is not None}

    @app.get("/datasets/{dataset_id}/oversight", response_model=schemas.OversightOut)
    def oversight(dataset_id: int, request: Request):
        """The yearly oversight summary for senior management (R-RO-9)."""
        from api.main import DEMO_AS_OF

        e = engine(request)
        ds, results = e.assessed(dataset_id, DEMO_AS_OF)
        in_scope = [r for r in results.values() if r["in_scope"]]
        classes: dict[str, int] = {}
        for r in in_scope:
            c = getattr(r.get("final_class"), "value", "")
            classes[c] = classes.get(c, 0) + 1
        tasks = request.app.state.build_tasks(dataset_id, DEMO_AS_OF)
        return {
            **oversight_status(e, dataset_id, DEMO_AS_OF),
            "products_in_scope": len(in_scope),
            "classes": classes,
            "open_reviews": sum(
                1 for r in in_scope if r.get("needs_review") and r.get("review_status") != "decided"
            ),
            "plans_to_review": sum(1 for t in tasks if t.kind == "plan review"),
            "exports_blocked": sum(1 for t in tasks if t.kind == "export"),
            "urgent_tasks": sum(1 for t in tasks if t.priority == "urgent"),
            "shortages_12_months": sum(
                1
                for ev in ds.tables.get("shortage_events", [])
                if ev["start_date"] and (DEMO_AS_OF - ev["start_date"]).days <= 365
            ),
        }

    @app.post("/datasets/{dataset_id}/oversight", status_code=201)
    def acknowledge(dataset_id: int, body: schemas.UndoRequest, request: Request) -> dict[str, str]:
        """Senior management confirms they reviewed the summary (logged)."""
        if not body.user.strip():
            raise HTTPException(422, "Say who acknowledges")
        db.log_change(
            engine(request).db,
            dataset_id,
            body.user,
            "oversight_acknowledged",
            f"oversight summary acknowledged on {datetime.now().date()}",
        )
        return {"status": "acknowledged"}
