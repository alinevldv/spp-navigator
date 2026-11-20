"""FastAPI service over the SPP Navigator engine (PLAN.md step 9). Interface layer: no business logic.

Run locally:  uvicorn api.main:create_app --factory --reload   (schema at /openapi.json, docs at /docs)
Settings (environment): SPP_DB_URL (database, default a SQLite file in the project folder),
SPP_CORS_ORIGINS (comma-separated web origins allowed to call the API, default http://localhost:3000).
"""

import io
import os
import zipfile
from dataclasses import asdict, is_dataclass
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from spp_navigator.checklist import plan_checklist
from spp_navigator.company_data import parse_pasted_table, table_specs
from spp_navigator.compare import compare_datasets, snapshot_all
from spp_navigator.completeness import completeness_percent, data_gap_problems, plan_sections
from spp_navigator.config import load_config
from spp_navigator.constructor import (
    INPUT_TYPES,
    VULNERABILITY_TYPES,
    chain_from_dataset,
    diff_chains,
    evaluate_chain,
    rebalance,
    validate_chain,
    whatif_on_chain,
)
from spp_navigator.country_view import country_view
from spp_navigator.database import (
    KEY_COLUMNS,
    activate_union_list,
    active_union_list_id,
    add_row,
    add_rows,
    apply_chain,
    change_history,
    connect,
    copy_dataset,
    create_empty_dataset,
    create_request,
    dataset_csv_files,
    dataset_id_by_name,
    dataset_version,
    delete_chain_draft,
    delete_dataset,
    delete_row,
    import_csv_folder,
    import_csv_texts,
    latest_review_decisions,
    list_chain_drafts,
    list_datasets,
    list_plan_versions,
    list_requests,
    list_union_lists,
    load_from_db,
    mark_submitted,
    plan_version_file,
    record_review_decision,
    rename_dataset,
    review_decision_history,
    rows_for_editing,
    save_chain_draft,
    save_data_gap,
    save_plan_version,
    save_union_list,
    sign_off,
    stored_tables,
    undo_change,
    union_list_content,
    update_value,
    update_values,
)
from spp_navigator.decisions import apply_decisions, decision_problems, review_fingerprint
from spp_navigator.dependencies import site_dependencies
from spp_navigator.documents import document_status
from spp_navigator.early_warning import stock_warnings, tender_contracts
from spp_navigator.evidence import evidence_files, related_changes
from spp_navigator.explanations import explanations
from spp_navigator.export import export_spp
from spp_navigator.loaders import Dataset
from spp_navigator.pipeline import assess_dataset
from spp_navigator.plan_versions import compare_snapshots, plan_snapshot, review_calendar
from spp_navigator.procedures import groups_citing, next_doc_ref, procedure_library
from spp_navigator.projection import project
from spp_navigator.recovery import recovery_options
from spp_navigator.reference import UnionList, load_union_list_details
from spp_navigator.requests_workflow import can_submit, checklist, deadline, hours_left
from spp_navigator.review import demo_new_version, review_triggers
from spp_navigator.risk_events import event_views
from spp_navigator.search import search
from spp_navigator.sensitivity import risk_matrix, sensitivity
from spp_navigator.spp_document import export_blockers, shareable_groups
from spp_navigator.stress_test import stress_test
from spp_navigator.sub_tier import sub_tier_analysis
from spp_navigator.tasks import for_role, task_list
from spp_navigator.trends import class_history, delivery_kpis
from spp_navigator.union_updates import batch_export, union_list_impact
from spp_navigator.views import (
    STEP_NAMES,
    filter_rows,
    portfolio_countries,
    portfolio_rows,
    product_details,
    shortage_history,
    signoff_overview,
    signoff_status,
    summary_counts,
    supply_map,
)
from spp_navigator.whatif import run_scenario

from . import access, schemas
from . import alerts as alert_api
from . import crisis as crisis_api
from . import imports as import_api
from . import notifications as notification_api
from . import people as people_api
from . import suppliers as supplier_api

ROOT = Path(__file__).resolve().parents[1]
ALPENROSE_NAME = "Alpenrose Pharma (fictional)"
DEMO_AS_OF = date(2026, 11, 19)  # the as-of date the Alpenrose answer key assumes
MIME = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
}


class Engine:
    """Everything the endpoints share: database, rules, Union list, and a small results cache."""

    def __init__(self, db_url: str) -> None:
        self.db = connect(db_url)
        if dataset_id_by_name(self.db, ALPENROSE_NAME) is None:
            import_csv_folder(self.db, ALPENROSE_NAME, ROOT / "data" / "alpenrose", user="first start")
        self.cfg = load_config(ROOT / "config" / "rules.yaml")
        self.union_list: UnionList = load_union_list_details(
            ROOT / "docs" / "sources" / "union-list-critical-medicines-en.xlsx"
        )
        self._default_union_list = self.union_list
        self._cache: dict[tuple[int, int, date], tuple[Dataset, dict]] = {}

    def current_union_list(self) -> UnionList:
        """The activated uploaded Union list version, or the built-in file (R-REF-1, step 23)."""
        active = active_union_list_id(self.db)
        if active is None:
            return self._default_union_list
        if getattr(self, "_union_cache", (None,))[0] != active:
            self._union_cache = (active, load_union_list_details(union_list_content(self.db, active)))
        return self._union_cache[1]

    def assessed(self, dataset_id: int, as_of: date) -> tuple[Dataset, dict[str, dict]]:
        """The dataset and its assessment; cached until the dataset changes (its version grows)."""
        if dataset_id not in {d["id"] for d in list_datasets(self.db)}:
            raise HTTPException(404, f"Dataset {dataset_id} not found")
        # The dataset's change counter grows with every edit, decision and Union list activation.
        key = (dataset_id, dataset_version(self.db, dataset_id), as_of)
        if key not in self._cache:
            if len(self._cache) > 16:
                self._cache.clear()
            ds = load_from_db(self.db, dataset_id)
            self.union_list = self.current_union_list()
            results = assess_dataset(ds, self.union_list, self.cfg, as_of)
            # Reviewer decisions on "needs review" cases (Q2, step 12) are applied on top of the rules.
            self._cache[key] = (ds, apply_decisions(results, latest_review_decisions(self.db, dataset_id)))
        return self._cache[key]


def create_app(db_url: str | None = None) -> FastAPI:
    """Build the API. Tests pass 'sqlite://' for a throwaway in-memory database."""
    url = db_url or os.environ.get("SPP_DB_URL", f"sqlite:///{ROOT / 'spp_navigator.sqlite'}")
    app = FastAPI(
        dependencies=[Depends(access.guard)],  # step 52: every change is checked against roles
        lifespan=supplier_api.reminder_timer,
        title="SPP Navigator API",
        version="0.1.0",
        description="EU Shortage Prevention Plans scored with EMA's rules (EMA/160238/2026). "
        "Fictional data. Not for regulatory use.",
    )
    origins = os.environ.get("SPP_CORS_ORIGINS", "http://localhost:3000").split(",")
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])
    app.state.engine = Engine(url)

    def engine(request: Request) -> Engine:
        return request.app.state.engine

    def dataset_exists(e: Engine, dataset_id: int) -> None:
        if dataset_id not in {d["id"] for d in list_datasets(e.db)}:
            raise HTTPException(404, f"Dataset {dataset_id} not found")

    def group_or_404(results: dict, gid: str) -> dict:
        if gid not in results:
            raise HTTPException(404, f"Product group {gid} not found")
        return results[gid]

    AsOf = Query(DEMO_AS_OF, description="Assessment date (YYYY-MM-DD)")

    supplier_api.register(app)  # step 40: supplier confirmations
    import_api.register(app)  # step 47: import inbox
    alert_api.register(app)  # step 50: alerts and watchlists
    people_api.register(app)  # step 52: people, roles, oversight
    crisis_api.register(app)  # step 53: crisis actions and deadlines
    notification_api.register(app)  # step 54: notification assistant

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/explanations", response_model=dict[str, schemas.Explanation])
    def explanation_texts(e: Engine = Depends(engine)):
        """Plain-language explanations of every flag and class (the "i" icons), with their sources."""
        return {k: asdict(v) for k, v in explanations(e.cfg).items()}

    @app.get("/datasets", response_model=list[schemas.Dataset])
    def datasets(e: Engine = Depends(engine)):
        return list_datasets(e.db)

    @app.post("/datasets", response_model=schemas.Dataset, status_code=201)
    def new_dataset(body: schemas.NewDatasetRequest, e: Engine = Depends(engine)):
        """Create an empty dataset, to be built in the app (step 28)."""
        try:
            new_id = create_empty_dataset(e.db, body.name, body.user)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        return next(d for d in list_datasets(e.db) if d["id"] == new_id)

    def dataset_out(e: Engine, dataset_id: int) -> dict:
        return next(d for d in list_datasets(e.db) if d["id"] == dataset_id)

    @app.post("/datasets/import", response_model=schemas.Dataset, status_code=201)
    def import_dataset(body: schemas.ImportDatasetRequest, e: Engine = Depends(engine)):
        """A new dataset from CSV files, {file name: text}, laid out like data/alpenrose (step 32)."""
        if not body.user.strip():
            raise HTTPException(422, "Say who is importing")
        usable = [f for f in body.files if f.lower().endswith(".csv")]
        if not usable:
            raise HTTPException(422, "Choose at least one CSV file")
        try:
            new_id = import_csv_texts(e.db, body.name.strip(), body.files, body.user)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        return dataset_out(e, new_id)

    @app.patch("/datasets/{dataset_id}", response_model=schemas.Dataset)
    def rename(dataset_id: int, body: schemas.NewDatasetRequest, e: Engine = Depends(engine)):
        """Rename a dataset (step 32)."""
        try:
            rename_dataset(e.db, dataset_id, body.name, body.user)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        except KeyError as err:
            raise HTTPException(404, str(err.args[0])) from err
        return dataset_out(e, dataset_id)

    @app.post("/datasets/{dataset_id}/copy", response_model=schemas.Dataset, status_code=201)
    def copy(dataset_id: int, body: schemas.NewDatasetRequest, e: Engine = Depends(engine)):
        """A copy of the data, sign-offs and review decisions under a new name (step 32)."""
        try:
            new_id = copy_dataset(e.db, dataset_id, body.name, body.user)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        except KeyError as err:
            raise HTTPException(404, str(err.args[0])) from err
        return dataset_out(e, new_id)

    @app.delete("/datasets/{dataset_id}", status_code=204)
    def remove_dataset(dataset_id: int, confirm_name: str, e: Engine = Depends(engine)) -> Response:
        """Delete a dataset and all that is stored with it; the caller must repeat its name (step 32)."""
        dataset_exists(e, dataset_id)
        if confirm_name != dataset_out(e, dataset_id)["name"]:
            raise HTTPException(422, "Type the dataset's name exactly to confirm")
        delete_dataset(e.db, dataset_id)
        return Response(status_code=204)

    @app.get("/datasets/{dataset_id}/csv", response_class=Response)
    def download_csv(dataset_id: int, e: Engine = Depends(engine)):
        """The dataset as a zip of CSV files, importable again (step 32)."""
        dataset_exists(e, dataset_id)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
            for file_name, text in dataset_csv_files(e.db, dataset_id).items():
                z.writestr(file_name, text)
        name = "".join(ch if ch.isalnum() else "_" for ch in dataset_out(e, dataset_id)["name"]).strip("_")
        return Response(
            buffer.getvalue(),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{name or "dataset"}.zip"'},
        )

    @app.get("/table-specs", response_model=list[schemas.TableSpec])
    def specs():
        """Every table in fill-in order, with what each column means and accepts (step 28)."""
        return table_specs(KEY_COLUMNS)

    @app.get("/datasets/{dataset_id}/table-counts", response_model=dict[str, int])
    def table_counts(dataset_id: int, e: Engine = Depends(engine)):
        """Number of rows in each table of the dataset (tables with no rows are left out)."""
        dataset_exists(e, dataset_id)
        return {t: len(rows_for_editing(e.db, dataset_id, t)) for t in stored_tables(e.db, dataset_id)}

    @app.post(
        "/datasets/{dataset_id}/tables/{table}/rows", response_model=schemas.AddRowResponse, status_code=201
    )
    def add_table_row(dataset_id: int, table: str, body: schemas.AddRowRequest, e: Engine = Depends(engine)):
        """Add one row (validated, logged, sign-offs of the sections using it cleared)."""
        try:
            key, cleared = add_row(e.db, dataset_id, table, body.values, body.user, e.cfg)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        except KeyError as err:
            raise HTTPException(404, str(err.args[0])) from err
        return {"row_key": key, "cleared_signoffs": cleared}

    @app.post("/datasets/{dataset_id}/tables/{table}/bulk", response_model=schemas.BulkResponse)
    def bulk_rows(dataset_id: int, table: str, body: schemas.BulkRequest, e: Engine = Depends(engine)):
        """Check pasted or uploaded rows (preview), or add the ones without problems (step 30)."""
        rows, problem = parse_pasted_table(body.text, table)
        if problem:
            raise HTTPException(422, problem)
        try:
            result = add_rows(e.db, dataset_id, table, rows, body.user, e.cfg, apply=body.apply)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        except KeyError as err:
            raise HTTPException(404, str(err.args[0])) from err
        return asdict(result)

    @app.patch("/datasets/{dataset_id}/tables/{table}/rows", response_model=schemas.EditRowResponse)
    def edit_row(dataset_id: int, table: str, body: schemas.EditRowRequest, e: Engine = Depends(engine)):
        """Change several values of one row; all are checked before any is saved (step 34)."""
        try:
            changed, cleared = update_values(
                e.db, dataset_id, table, body.row_key, body.values, body.user, e.cfg
            )
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        except KeyError as err:
            raise HTTPException(404, str(err.args[0])) from err
        return {"changed": changed, "cleared_signoffs": cleared}

    @app.delete("/datasets/{dataset_id}/tables/{table}/rows", response_model=schemas.DeleteRowResponse)
    def delete_table_row(dataset_id: int, table: str, row_key: str, user: str, e: Engine = Depends(engine)):
        """Delete one row; refused while other rows still point to it."""
        try:
            cleared = delete_row(e.db, dataset_id, table, row_key, user, e.cfg)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        except KeyError as err:
            raise HTTPException(404, str(err.args[0])) from err
        return {"cleared_signoffs": cleared}

    @app.get("/datasets/{dataset_id}/portfolio", response_model=schemas.Portfolio)
    def portfolio(
        dataset_id: int,
        as_of: date = AsOf,
        final_class: list[str] | None = Query(None, description="Keep only these classes"),
        country: str | None = Query(None, description="Keep only groups marketed here"),
        e: Engine = Depends(engine),
    ):
        ds, results = e.assessed(dataset_id, as_of)
        rows = portfolio_rows(results, ds, e.cfg)
        name = next(d["name"] for d in list_datasets(e.db) if d["id"] == dataset_id)
        return {
            "dataset_id": dataset_id,
            "dataset_name": name,
            "as_of": as_of,
            "summary": summary_counts(rows),
            "countries": portfolio_countries(rows),
            "rows": filter_rows(rows, set(final_class or []), country),
        }

    @app.get("/datasets/{dataset_id}/groups/{gid}", response_model=schemas.GroupResult)
    def group(dataset_id: int, gid: str, as_of: date = AsOf, e: Engine = Depends(engine)):
        _, results = e.assessed(dataset_id, as_of)
        return jsonable(group_or_404(results, gid))

    @app.get("/datasets/{dataset_id}/groups/{gid}/details", response_model=schemas.ProductDetails)
    def details(dataset_id: int, gid: str, as_of: date = AsOf, e: Engine = Depends(engine)):
        ds, results = e.assessed(dataset_id, as_of)
        group_or_404(results, gid)
        return jsonable(product_details(ds, gid))

    @app.get("/datasets/{dataset_id}/groups/{gid}/supply-map", response_model=schemas.SupplyMap)
    def map_(dataset_id: int, gid: str, as_of: date = AsOf, e: Engine = Depends(engine)):
        ds, results = e.assessed(dataset_id, as_of)
        group_or_404(results, gid)
        return jsonable(supply_map(ds, gid))

    @app.get(
        "/datasets/{dataset_id}/groups/{gid}/shortage-history", response_model=list[schemas.HistoryEvent]
    )
    def history(dataset_id: int, gid: str, as_of: date = AsOf, e: Engine = Depends(engine)):
        ds, results = e.assessed(dataset_id, as_of)
        group_or_404(results, gid)
        return jsonable(shortage_history(ds, gid, as_of, e.cfg))

    @app.get("/datasets/{dataset_id}/groups/{gid}/signoffs", response_model=list[schemas.SignoffStatus])
    def group_signoffs(dataset_id: int, gid: str, as_of: date = AsOf, e: Engine = Depends(engine)):
        ds, results = e.assessed(dataset_id, as_of)
        group_or_404(results, gid)
        return signoff_status(ds, e.cfg, gid)

    @app.get("/datasets/{dataset_id}/data-quality", response_model=schemas.DataQuality)
    def data_quality(dataset_id: int, as_of: date = AsOf, e: Engine = Depends(engine)):
        ds, results = e.assessed(dataset_id, as_of)
        blockers = [
            {"group": gid, "inn": r["inn"], "final_class": r["final_class"].value, "missing": issue}
            for gid, r in results.items()
            if r["in_scope"]
            for issue in r["completeness_issues"]
        ]
        return {
            "load_issues": ds.issues,
            "export_blockers": blockers,
            "data_gaps": jsonable(ds.tables.get("data_gaps", [])),
            "signoffs": signoff_overview(ds, e.cfg, results),
        }

    @app.get("/datasets/{dataset_id}/export-check", response_model=schemas.ExportCheck)
    def export_check(
        dataset_id: int, group_ids: list[str] = Query(...), as_of: date = AsOf, e: Engine = Depends(engine)
    ):
        ds, results = e.assessed(dataset_id, as_of)
        first = group_or_404(results, group_ids[0])
        return {
            "group_ids": group_ids,
            "blockers": export_blockers(group_ids, ds, results),
            "shareable_groups": shareable_groups(group_ids[0], ds, results) if first["in_scope"] else [],
        }

    @app.post(
        "/datasets/{dataset_id}/export",
        responses={
            200: {"content": {MIME["pdf"]: {}, MIME["docx"]: {}}},
            422: {"description": "Export blocked"},
        },
        response_class=Response,
    )
    def export(dataset_id: int, body: schemas.ExportRequest, as_of: date = AsOf, e: Engine = Depends(engine)):
        """The SPP as a file. Refused with 422 and the list of blockers if it is incomplete (R-G-8)."""
        ds, results = e.assessed(dataset_id, as_of)
        result = export_spp(body.group_ids, ds, results, e.cfg, as_of, formats=(body.format,))
        if not result.ok:
            raise HTTPException(422, {"message": "Export blocked", "blockers": result.blockers})
        content = result.pdf if body.format == "pdf" else result.docx
        return Response(
            content,
            media_type=MIME[body.format],
            headers={
                "Content-Disposition": f'attachment; filename="{result.file_stem}.{body.format}"',
                "X-Export-Seconds": f"{result.seconds:.3f}",
                "Access-Control-Expose-Headers": "Content-Disposition, X-Export-Seconds",
            },
        )

    @app.post("/datasets/{dataset_id}/what-if", response_model=schemas.WhatIfResponse)
    def what_if(
        dataset_id: int, body: schemas.WhatIfRequest, as_of: date = AsOf, e: Engine = Depends(engine)
    ):
        ds, results = e.assessed(dataset_id, as_of)
        known = {x["site_id"]: x for x in ds.tables.get("sites", [])}
        stopped = list(body.site_ids) + ([body.site_id] if body.site_id else [])
        unknown = [x for x in stopped if x not in known]
        if unknown:
            raise HTTPException(404, f"Site(s) not found: {', '.join(unknown)}")
        labels = [known[x]["name"] for x in stopped]
        if body.country:
            in_country = [x for x, site in known.items() if site["country"] == body.country]
            if not in_country:
                raise HTTPException(404, f"No site in {body.country}")
            stopped += in_country
            labels.append(f"all sites in {body.country}")
        if not stopped and not body.demand_increase_pct:
            raise HTTPException(422, "Choose a site, a country or a demand increase")
        if body.demand_increase_pct:
            labels.append(f"demand +{body.demand_increase_pct:g}%")
        w = run_scenario(
            ds,
            results,
            e.union_list,
            e.cfg,
            as_of,
            stopped,
            body.months,
            body.demand_increase_pct,
            body.demand_groups,
            label=" + ".join(labels),
        )
        out = jsonable(w)
        for a, src in zip(out["affected"], w.affected, strict=True):
            a["shortage_expected"] = src.shortage_expected
        return out

    @app.get("/datasets/{dataset_id}/review", response_model=schemas.ReviewResponse)
    def review(
        dataset_id: int,
        previous_id: int | None = Query(None, description="Older version to compare with; omit for the demo"),
        as_of: date = AsOf,
        e: Engine = Depends(engine),
    ):
        """R-G-7. Plans to update between an older version (previous_id) and this dataset. Without
        previous_id, compares this dataset with a fictional changed copy of it (demo)."""
        ds, results = e.assessed(dataset_id, as_of)
        if previous_id is None:
            old_ds, old_results, new_ds = ds, results, demo_new_version(ds)
            new_results = assess_dataset(new_ds, e.union_list, e.cfg, as_of)
            label = "demo changes (fictional)"
        else:
            old_ds, old_results = e.assessed(previous_id, as_of)
            new_ds, new_results = ds, results
            label = f"dataset {previous_id}"
        found = review_triggers(old_ds, old_results, new_ds, new_results, e.cfg)
        return {
            "compared_with": label,
            "triggers": [
                {"group_id": g, "code": t.code, "message": t.message} for g, ts in found.items() for t in ts
            ],
        }

    @app.get("/datasets/{dataset_id}/tables", response_model=list[str])
    def tables(dataset_id: int, e: Engine = Depends(engine)):
        return stored_tables(e.db, dataset_id)

    @app.get("/datasets/{dataset_id}/tables/{table}", response_model=list[dict[str, Any]])
    def table_rows(dataset_id: int, table: str, group_id: str | None = None, e: Engine = Depends(engine)):
        return rows_for_editing(e.db, dataset_id, table, group_id)

    @app.patch("/datasets/{dataset_id}/records", response_model=schemas.EditResponse)
    def edit(dataset_id: int, body: schemas.EditRequest, e: Engine = Depends(engine)):
        try:
            result = update_value(
                e.db, dataset_id, body.table, body.row_key, body.field, body.value, body.user, e.cfg
            )
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        except KeyError as err:
            raise HTTPException(404, str(err)) from err
        return asdict(result)

    @app.post("/datasets/{dataset_id}/signoffs", status_code=201)
    def add_signoff(
        dataset_id: int, body: schemas.SignoffRequest, e: Engine = Depends(engine)
    ) -> dict[str, str]:
        try:
            sign_off(e.db, dataset_id, body.group_id, body.section, body.user, e.cfg)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        return {"status": "signed"}

    @app.post("/datasets/{dataset_id}/groups/{gid}/review-decision", status_code=201)
    def decide_review(
        dataset_id: int,
        gid: str,
        body: schemas.ReviewDecisionRequest,
        as_of: date = AsOf,
        e: Engine = Depends(engine),
    ) -> dict[str, str]:
        """Record a reviewer decision on a 'needs review' case (Q2). Other groups are refused with 422."""
        _, results = e.assessed(dataset_id, as_of)
        r = results.get(gid)
        problems = decision_problems(r, body.decided_level, body.reason, body.user, e.cfg)
        if problems:
            raise HTTPException(422, {"message": "Decision not recorded", "problems": problems})
        computed = r["sc_level_computed"].value
        record_review_decision(
            e.db, dataset_id, gid, computed, review_fingerprint(r), body.decided_level, body.reason, body.user
        )
        return {"status": "decided"}

    @app.get("/datasets/{dataset_id}/groups/{gid}/plan-sections", response_model=schemas.PlanSections)
    def plan(dataset_id: int, gid: str, as_of: date = AsOf, e: Engine = Depends(engine)):
        """Each plan section with its required fields, their status and where to edit them (step 13)."""
        ds, results = e.assessed(dataset_id, as_of)
        r = group_or_404(results, gid)
        if not r["in_scope"]:
            raise HTTPException(422, f"{gid} is out of scope: no SPP needed")
        sections = plan_sections(ds, r, e.cfg)
        return {
            "group_id": gid,
            "percent": completeness_percent(sections),
            "sections": [{**asdict(sec), "required": sec.required, "done": sec.done} for sec in sections],
        }

    @app.post("/datasets/{dataset_id}/groups/{gid}/data-gaps", status_code=201)
    def add_data_gap(
        dataset_id: int,
        gid: str,
        body: schemas.DataGapRequest,
        as_of: date = AsOf,
        e: Engine = Depends(engine),
    ) -> dict[str, str]:
        """Justify unavailable data (R-G-8): a justification and a qualitative risk assessment."""
        _, results = e.assessed(dataset_id, as_of)
        group_or_404(results, gid)
        problems = data_gap_problems(
            body.field_id, body.justification, body.qualitative_risk, body.user, e.cfg
        )
        if problems:
            raise HTTPException(422, {"message": "Data gap not saved", "problems": problems})
        action = save_data_gap(
            e.db, dataset_id, gid, body.field_id, body.justification, body.qualitative_risk, body.user
        )
        return {"status": action}

    @app.get("/datasets/{dataset_id}/risk-matrix", response_model=dict[str, dict[str, list[str]]])
    def matrix(dataset_id: int, as_of: date = AsOf, e: Engine = Depends(engine)):
        """{patient impact: {supply chain risk: [group ids]}} for in-scope groups (step 14)."""
        _, results = e.assessed(dataset_id, as_of)
        return risk_matrix(results)

    @app.get(
        "/datasets/{dataset_id}/groups/{gid}/sensitivity", response_model=list[schemas.SensitivityChange]
    )
    def group_sensitivity(dataset_id: int, gid: str, as_of: date = AsOf, e: Engine = Depends(engine)):
        """Small changes that would move one of this group's scores (step 14; no new rule)."""
        _, results = e.assessed(dataset_id, as_of)
        return [
            {**asdict(c), "changes_final": c.changes_final}
            for c in sensitivity(group_or_404(results, gid), e.cfg)
        ]

    @app.get("/datasets/{dataset_id}/dependencies", response_model=list[schemas.SiteDependencies])
    def dependencies(dataset_id: int, as_of: date = AsOf, e: Engine = Depends(engine)):
        """Sites ranked by how much the portfolio depends on them (single points of failure, step 15)."""
        ds, results = e.assessed(dataset_id, as_of)
        return [
            {
                **asdict(sd),
                "groups": sd.groups,
                "single_point_groups": sd.single_point_groups,
                "high_single_point_groups": sd.high_single_point_groups,
            }
            for sd in site_dependencies(ds, results, e.cfg)
        ]

    @app.get("/datasets/{dataset_id}/early-warning", response_model=schemas.EarlyWarning)
    def early_warning(dataset_id: int, as_of: date = AsOf, e: Engine = Depends(engine)):
        """Stock cover against targets with a seasonal outlook, and tender contracts (step 17, M-02)."""
        ds, results = e.assessed(dataset_id, as_of)
        return {
            "stock": [asdict(w) for w in stock_warnings(ds, results, as_of, e.cfg)],
            "tenders": [asdict(t) for t in tender_contracts(ds, as_of)],
        }

    @app.get("/datasets/{dataset_id}/groups/{gid}/recovery", response_model=schemas.Recovery)
    def recovery(dataset_id: int, gid: str, as_of: date = AsOf, e: Engine = Depends(engine)):
        """The fastest ways back after a disruption (step 18)."""
        ds, results = e.assessed(dataset_id, as_of)
        group_or_404(results, gid)
        return asdict(recovery_options(ds, gid, e.cfg))

    @app.get("/datasets/{dataset_id}/countries/{country}", response_model=schemas.CountryView)
    def country(dataset_id: int, country: str, as_of: date = AsOf, e: Engine = Depends(engine)):
        """One country: products, local shares, national lists, tenders, shortages (step 19)."""
        ds, results = e.assessed(dataset_id, as_of)
        view = country_view(ds, results, country.upper(), as_of, e.cfg)
        if not view.products and not view.national_lists:
            raise HTTPException(404, f"No product is marketed in {country.upper()}")
        return asdict(view)

    @app.get("/datasets/{dataset_id}/procedures", response_model=list[schemas.ProcedureOut])
    def procedures(dataset_id: int, as_of: date = AsOf, e: Engine = Depends(engine)):
        """Company procedures (SOPs), their version and the plans citing them (step 20)."""
        ds, _ = e.assessed(dataset_id, as_of)
        history = [c for c in change_history(e.db, dataset_id, 1000) if c["table"] == "procedures"]
        out = []
        for p in procedure_library(ds):
            last = next((c for c in history if c["row"] == p.procedure_id), None)
            out.append(
                {**asdict(p), "last_changed": last and last["when"], "last_changed_by": last and last["user"]}
            )
        return out

    @app.post(
        "/datasets/{dataset_id}/procedures/{pid}/new-version", response_model=schemas.NewVersionResponse
    )
    def new_version(
        dataset_id: int,
        pid: str,
        body: schemas.NewVersionRequest,
        as_of: date = AsOf,
        e: Engine = Depends(engine),
    ):
        """Record a new version of a procedure: logged, and the citing plans' measure sign-offs cleared."""
        ds, _ = e.assessed(dataset_id, as_of)
        current = next((p for p in ds.tables.get("procedures", []) if p["procedure_id"] == pid), None)
        if current is None:
            raise HTTPException(404, f"Procedure {pid} not found")
        new_ref = (body.doc_ref or next_doc_ref(current["doc_ref"])).strip()
        try:
            result = update_value(e.db, dataset_id, "procedures", pid, "doc_ref", new_ref, body.user, e.cfg)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        return {
            "old_doc_ref": result.old_value,
            "new_doc_ref": result.new_value,
            "groups_to_review": groups_citing(ds, pid),
            "cleared_signoffs": result.cleared_signoffs,
        }

    @app.post("/datasets/{dataset_id}/plan-versions", status_code=201)
    def save_plan(
        dataset_id: int, body: schemas.SavePlanRequest, as_of: date = AsOf, e: Engine = Depends(engine)
    ) -> dict[str, float | int]:
        """Export the plan (both formats) and keep it as a version with its inputs (step 21)."""
        if not body.user.strip():
            raise HTTPException(422, "Say who is saving the plan")
        ds, results = e.assessed(dataset_id, as_of)
        result = export_spp(body.group_ids, ds, results, e.cfg, as_of)
        if not result.ok:
            raise HTTPException(422, {"message": "Export blocked", "blockers": result.blockers})
        snapshot = plan_snapshot(ds, results, body.group_ids)
        vid = save_plan_version(
            e.db, dataset_id, body.group_ids, body.user, body.reason, as_of, snapshot, result.pdf, result.docx
        )
        return {"id": vid, "seconds": round(result.seconds, 3)}

    @app.get("/datasets/{dataset_id}/plan-versions", response_model=list[schemas.PlanVersion])
    def plan_versions(dataset_id: int, group_id: str | None = None, e: Engine = Depends(engine)):
        return list_plan_versions(e.db, dataset_id, group_id)

    @app.get("/plan-versions/{version_id}/file", response_class=Response)
    def plan_file(version_id: int, format: Literal["pdf", "docx"] = "pdf", e: Engine = Depends(engine)):
        found = plan_version_file(e.db, version_id, format)
        if found is None:
            raise HTTPException(404, f"Plan version {version_id} not found")
        content, stem = found
        return Response(
            content,
            media_type=MIME[format],
            headers={
                "Content-Disposition": f'attachment; filename="{stem}.{format}"',
                "Access-Control-Expose-Headers": "Content-Disposition",
            },
        )

    @app.get("/datasets/{dataset_id}/plan-versions/compare", response_model=list[schemas.PlanDifference])
    def compare_plans(
        dataset_id: int, a: int, b: int | None = None, as_of: date = AsOf, e: Engine = Depends(engine)
    ):
        """Differences between two stored plans, or between plan a and today's data (b omitted)."""
        versions = {v["id"]: v for v in list_plan_versions(e.db, dataset_id)}
        if a not in versions or (b is not None and b not in versions):
            raise HTTPException(404, "Plan version not found")
        old = versions[a]["snapshot"]
        if b is None:
            ds, results = e.assessed(dataset_id, as_of)
            new = plan_snapshot(ds, results, versions[a]["group_ids"])
        else:
            new = versions[b]["snapshot"]
        return [asdict(d) for d in compare_snapshots(old, new)]

    @app.get("/datasets/{dataset_id}/review-calendar", response_model=list[schemas.CalendarEntry])
    def calendar(dataset_id: int, as_of: date = AsOf, e: Engine = Depends(engine)):
        """Next review per product (R-G-6 yearly; brought forward by any change, R-G-7)."""
        ds, results = e.assessed(dataset_id, as_of)
        current = plan_snapshot(ds, results, [g for g, r in results.items() if r["in_scope"]])
        return [
            asdict(c)
            for c in review_calendar(results, list_plan_versions(e.db, dataset_id), current, as_of, e.cfg)
        ]

    def request_out(req: dict, ds: Dataset, results: dict, now: datetime) -> dict:
        cfg = app.state.engine.cfg
        due = deadline(req["received_at"], cfg)
        items = checklist(ds, results, req["group_ids"], cfg)
        if req["submitted_at"]:
            status = "submitted" if req["submitted_at"] <= due else "submitted late"
        else:
            status = "open" if now <= due else "overdue"
        return {
            **req,
            "deadline": due,
            "hours_left": round(hours_left(due, now), 1),
            "status": status,
            "blockers": sum(i.blocking for i in items),
            "todos": sum(not i.blocking for i in items),
            "checklist": [asdict(i) for i in items],
        }

    @app.post("/datasets/{dataset_id}/requests", status_code=201)
    def new_request(
        dataset_id: int, body: schemas.NewRequest, as_of: date = AsOf, e: Engine = Depends(engine)
    ):
        """Log an authority's request for an SPP (R-G-2); the two-day deadline starts (R-G-3)."""
        _, results = e.assessed(dataset_id, as_of)
        unknown = [g for g in body.group_ids if g not in results]
        if unknown or not body.group_ids:
            raise HTTPException(422, f"Unknown product group(s): {', '.join(unknown) or 'none given'}")
        if not body.user.strip() or not body.authority.strip():
            raise HTTPException(422, "Give the authority and who is logging the request")
        rid = create_request(
            e.db,
            dataset_id,
            body.authority,
            body.country,
            body.group_ids,
            body.received_at or datetime.now(),
            body.user,
        )
        return {"id": rid}

    @app.get("/datasets/{dataset_id}/requests", response_model=list[schemas.RequestOut])
    def requests(dataset_id: int, as_of: date = AsOf, e: Engine = Depends(engine)):
        """Every request with its deadline, time left and checklist."""
        ds, results = e.assessed(dataset_id, as_of)
        now = datetime.now()
        return [request_out(r, ds, results, now) for r in list_requests(e.db, dataset_id)]

    @app.get("/datasets/{dataset_id}/search", response_model=list[schemas.SearchHit])
    def find(dataset_id: int, q: str = "", as_of: date = AsOf, e: Engine = Depends(engine)):
        """Product groups, products, sites, countries, procedures and events matching every word (step 33)."""
        ds, _ = e.assessed(dataset_id, as_of)  # the loaded dataset is cached, so typing stays fast
        return [asdict(h) for h in search(ds, q)]

    @app.get("/datasets/{dataset_id}/groups/{gid}/checklist", response_model=list[schemas.ChecklistStep])
    def group_checklist(dataset_id: int, gid: str, as_of: date = AsOf, e: Engine = Depends(engine)):
        """The steps from a new product to an exportable plan, with status and where to do each (step 36)."""
        ds, results = e.assessed(dataset_id, as_of)
        result = group_or_404(results, gid)
        items = plan_checklist(
            ds, result, e.cfg, export_blockers([gid], ds, results), signoff_status(ds, e.cfg, gid)
        )
        return [asdict(i) for i in items]

    @app.get("/datasets/{dataset_id}/groups/{gid}/evidence-pack", response_class=Response)
    def evidence_pack(
        dataset_id: int, gid: str, user: str = "", as_of: date = AsOf, e: Engine = Depends(engine)
    ):
        """A zip for an inspection: plan, reasons, sign-offs, decisions, changes, requests (step 37)."""
        ds, results = e.assessed(dataset_id, as_of)
        result = group_or_404(results, gid)
        files = evidence_files(
            dataset_name=dataset_out(e, dataset_id)["name"],
            gid=gid,
            result=result,
            as_of=as_of,
            generated_at=datetime.now(),
            user=user or "unknown",
            export=export_spp([gid], ds, results, e.cfg, as_of),
            signoffs=signoff_status(ds, e.cfg, gid),
            decisions=review_decision_history(e.db, dataset_id, gid),
            changes=related_changes(ds, gid, change_history(e.db, dataset_id, limit=100_000)),
            versions=list_plan_versions(e.db, dataset_id, gid),
            requests=[r for r in list_requests(e.db, dataset_id) if gid in r["group_ids"]],
        )
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
            for name, content in files.items():
                z.writestr(f"evidence_{gid}/{name}", content)
        return Response(
            buffer.getvalue(),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="evidence_{gid}_{as_of.isoformat()}.zip"'},
        )

    @app.get("/compare", response_model=schemas.Comparison)
    def compare(a: int, b: int, as_of: date = AsOf, e: Engine = Depends(engine)):
        """Two datasets side by side: classes per group and every difference in the plans (step 38)."""
        ds_a, res_a = e.assessed(a, as_of)
        ds_b, res_b = e.assessed(b, as_of)
        found = compare_datasets(
            portfolio_rows(res_a, ds_a),
            snapshot_all(ds_a, res_a),
            portfolio_rows(res_b, ds_b),
            snapshot_all(ds_b, res_b),
        )
        return {
            "a": dataset_out(e, a),
            "b": dataset_out(e, b),
            "as_of": as_of,
            "groups": found["groups"],
            "differences": [asdict(d) for d in found["differences"]],
        }

    @app.get("/datasets/{dataset_id}/sub-tier", response_model=schemas.SubTierView)
    def sub_tier(dataset_id: int, as_of: date = AsOf, e: Engine = Depends(engine)):
        """Suppliers' own sources: hidden single sources, shared sources, coverage (step 44)."""
        ds, results = e.assessed(dataset_id, as_of)
        found = sub_tier_analysis(ds, results, e.cfg)
        return {k: [asdict(x) for x in v] for k, v in found.items()}

    @app.get("/datasets/{dataset_id}/groups/{gid}/projection", response_model=schemas.ProjectionOut | None)
    def projection(dataset_id: int, gid: str, as_of: date = AsOf, e: Engine = Depends(engine)):
        """Stock month by month: receipts, demand, stock and cover (step 46). None without stock data."""
        ds, results = e.assessed(dataset_id, as_of)
        group_or_404(results, gid)
        p = project(ds, gid, as_of, e.cfg)
        return asdict(p) if p else None

    @app.get("/datasets/{dataset_id}/stress-test", response_model=schemas.StressTestOut)
    def stress(dataset_id: int, as_of: date = AsOf, e: Engine = Depends(engine)):
        """Every site: time to survive against time to recover if it stopped (step 46)."""
        ds, results = e.assessed(dataset_id, as_of)
        found = stress_test(ds, results, as_of, e.cfg)
        return {
            "sites": [asdict(s) for s in found["sites"]],
            "exposures": [asdict(x) for x in found["exposures"]],
            "horizon_months": found["horizon_months"],
        }

    @app.get("/datasets/{dataset_id}/trends", response_model=schemas.TrendsOut)
    def trends(dataset_id: int, as_of: date = AsOf, e: Engine = Depends(engine)):
        """Delivery performance by month and product, and the class history over 12 months (step 51)."""
        ds, _ = e.assessed(dataset_id, as_of)
        kpis = delivery_kpis(ds)
        history = class_history(ds, e.current_union_list(), e.cfg, as_of)
        return {
            "delivery_months": [asdict(m) for m in kpis["months"]],
            "delivery_groups": [asdict(g) for g in kpis["groups"]],
            "class_months": [asdict(m) for m in history["months"]],
            "class_changes": history["changes"],
        }

    @app.get("/datasets/{dataset_id}/risk-events", response_model=list[schemas.EventViewOut])
    def risk_events(dataset_id: int, as_of: date = AsOf, e: Engine = Depends(engine)):
        """Recorded risk events, the sites they hit and what they would do to supply (step 48)."""
        ds, results = e.assessed(dataset_id, as_of)
        return [
            {**asdict(v), "expected_shortage": v.expected_shortage}
            for v in event_views(ds, results, as_of, e.cfg)
        ]

    def build_tasks(e: Engine, dataset_id: int, as_of: date) -> list:
        """Every open task of a dataset (step 31), used by My tasks and the alert digests (step 50)."""
        ds, results = e.assessed(dataset_id, as_of)
        in_scope = sorted(g for g, r in results.items() if r["in_scope"])
        current = plan_snapshot(ds, results, in_scope)
        return task_list(
            portfolio=portfolio_rows(results, ds, e.cfg),
            requests=[request_out(r, ds, results, datetime.now()) for r in list_requests(e.db, dataset_id)],
            stock=stock_warnings(ds, results, as_of, e.cfg),
            calendar=review_calendar(results, list_plan_versions(e.db, dataset_id), current, as_of, e.cfg),
            blockers={g: export_blockers([g], ds, results) for g in in_scope},
            signoffs={g: signoff_status(ds, e.cfg, g) for g in in_scope},
            **supplier_api.task_inputs(e, dataset_id, ds),
            stockouts=[p for g in in_scope if (p := project(ds, g, as_of, e.cfg)) and p.first_stockout],
            urgent_months=e.cfg["projection"]["urgent_within_months"],
            events=[v for v in event_views(ds, results, as_of, e.cfg) if v.expected_shortage],
            documents=document_status(ds, as_of, e.cfg),
            oversight_due=people_api.oversight_status(e, dataset_id, as_of)["due"],
            crisis=crisis_api.board_actions(e, dataset_id, as_of),
            notices=notification_api.task_inputs(e, dataset_id, as_of),
            as_of=as_of,
        )

    app.state.build_tasks = lambda dataset_id, as_of: build_tasks(app.state.engine, dataset_id, as_of)

    @app.get("/datasets/{dataset_id}/tasks", response_model=schemas.TaskList)
    def tasks(dataset_id: int, as_of: date = AsOf, role: str = "", e: Engine = Depends(engine)):
        """Everything that needs someone's action, most urgent first (step 31)."""
        return {
            "roles": sorted({r["owner_role"] for r in e.cfg.get("signoffs", [])}),
            "tasks": [asdict(t) for t in for_role(build_tasks(e, dataset_id, as_of), role)],
        }

    @app.post("/datasets/{dataset_id}/requests/{rid}/submit")
    def submit_request(
        dataset_id: int,
        rid: int,
        body: schemas.SubmitRequest,
        as_of: date = AsOf,
        e: Engine = Depends(engine),
    ) -> dict[str, int | str]:
        """Export the plan, keep it as a version linked to the request, and record it as sent."""
        req = next((r for r in list_requests(e.db, dataset_id) if r["id"] == rid), None)
        if req is None:
            raise HTTPException(404, f"Request {rid} not found")
        if req["submitted_at"]:
            raise HTTPException(
                409, f"Request {rid} was already answered with plan version {req['plan_version_id']}"
            )
        if not body.user.strip():
            raise HTTPException(422, "Say who is submitting")
        ds, results = e.assessed(dataset_id, as_of)
        items = checklist(ds, results, req["group_ids"], e.cfg)
        if not can_submit(items):
            raise HTTPException(
                422,
                {
                    "message": "Export blocked",
                    "blockers": [f"{i.group_id}: {i.text}" for i in items if i.blocking],
                },
            )
        result = export_spp(req["group_ids"], ds, results, e.cfg, as_of)
        vid = save_plan_version(
            e.db,
            dataset_id,
            req["group_ids"],
            body.user,
            "request",
            as_of,
            plan_snapshot(ds, results, req["group_ids"]),
            result.pdf,
            result.docx,
        )
        mark_submitted(e.db, dataset_id, rid, vid, body.user)
        return {"status": "submitted", "plan_version_id": vid}

    @app.get("/union-lists", response_model=list[schemas.UnionListVersion])
    def union_lists(e: Engine = Depends(engine)):
        """Uploaded Union list versions; the built-in file is used while none is active."""
        return list_union_lists(e.db)

    @app.post("/union-lists", status_code=201, response_model=schemas.UnionListVersion)
    async def upload_union_list(request: Request, user: str, e: Engine = Depends(engine)):
        """Upload a new Union list XLSX (send the file as the request body). It is kept, not activated."""
        content = await request.body()
        try:
            parsed = load_union_list_details(content)
        except Exception as err:  # not an XLSX, or not EMA's layout
            raise HTTPException(422, f"Not a readable Union list file: {err}") from err
        if not parsed.entries or not user.strip():
            raise HTTPException(422, "No Union list entries found, or no user given")
        uid = save_union_list(
            e.db, content, parsed.reference, parsed.title, parsed.published_on, len(parsed.entries), user
        )
        return next(v for v in list_union_lists(e.db) if v["id"] == uid)

    @app.get("/datasets/{dataset_id}/union-lists/{uid}/impact", response_model=schemas.UnionListImpact)
    def union_impact(dataset_id: int, uid: int, as_of: date = AsOf, e: Engine = Depends(engine)):
        """What a new Union list version would change: entries, PI-1 and final classes, review triggers."""
        content = union_list_content(e.db, uid)
        if content is None:
            raise HTTPException(404, f"Union list version {uid} not found")
        ds, results = e.assessed(dataset_id, as_of)
        impact = union_list_impact(ds, results, e.union_list, load_union_list_details(content), e.cfg, as_of)
        return {
            "changes": asdict(impact.changes),
            "groups": [asdict(g) for g in impact.groups],
            "triggers": [
                {"group_id": g, "code": t.code, "message": t.message}
                for g, ts in impact.triggers.items()
                for t in ts
            ],
        }

    @app.post("/union-lists/{uid}/activate")
    def activate(uid: int, body: schemas.SubmitRequest, e: Engine = Depends(engine)) -> dict[str, str]:
        """Use this uploaded version for scoring from now on (uid 0: back to the built-in file)."""
        try:
            activate_union_list(e.db, uid or None, body.user)
        except KeyError as err:
            raise HTTPException(404, str(err)) from err
        return {"status": "active"}

    @app.post("/datasets/{dataset_id}/batch-export", response_class=Response)
    def batch(dataset_id: int, body: schemas.BatchRequest, as_of: date = AsOf, e: Engine = Depends(engine)):
        """A zip of plans (PDF and Word) for a selection, a country or a class; blocked groups listed."""
        ds, results = e.assessed(dataset_id, as_of)
        rows = filter_rows(
            portfolio_rows(results, ds), {body.final_class} if body.final_class else None, body.country
        )
        chosen = body.group_ids or [r["group"] for r in rows if r["in_scope"]]
        if not chosen:
            raise HTTPException(422, "No product group matches")
        result = batch_export(chosen, ds, results, e.cfg, as_of)
        return Response(
            result.zip_bytes,
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="SPP_batch_{as_of.isoformat()}.zip"',
                "X-Exported": ",".join(result.exported),
                "X-Skipped": ",".join(result.skipped),
                "Access-Control-Expose-Headers": "Content-Disposition, X-Exported, X-Skipped",
            },
        )

    # ---- supply chain constructor (step 27) ----------------------------------------------------

    def chain_dict(chain: schemas.Chain) -> dict:
        return chain.model_dump()

    @app.get("/datasets/{dataset_id}/constructor/{gid}", response_model=schemas.ConstructorStart)
    def constructor_start(dataset_id: int, gid: str, as_of: date = AsOf, e: Engine = Depends(engine)):
        """The group's current supply chain as a draft, what the editor can choose from, and its scores."""
        ds, results = e.assessed(dataset_id, as_of)
        if not group_or_404(results, gid)["in_scope"]:
            raise HTTPException(422, f"{gid} is out of scope: no SPP needed")
        chain = chain_from_dataset(ds, gid)
        return {
            "chain": chain,
            "catalog": {
                "sites": [
                    {k: s[k] for k in ("site_id", "name", "city", "country")} for s in ds.tables["sites"]
                ],
                "steps": [{"code": c, "name": n} for c, n in STEP_NAMES.items()],
                "vulnerability_types": list(VULNERABILITY_TYPES),
                "input_types": list(INPUT_TYPES),
            },
            "evaluation": jsonable(evaluate_chain(ds, e.union_list, e.cfg, as_of, chain)),
        }

    @app.post("/datasets/{dataset_id}/constructor/evaluate", response_model=schemas.ChainEvaluation)
    def constructor_evaluate(
        dataset_id: int, body: schemas.EvaluateRequest, as_of: date = AsOf, e: Engine = Depends(engine)
    ):
        """Score a draft with the same rules as the real data (nothing is saved)."""
        ds, results = e.assessed(dataset_id, as_of)
        group_or_404(results, body.chain.group_id)
        return jsonable(evaluate_chain(ds, e.union_list, e.cfg, as_of, chain_dict(body.chain)))

    @app.post("/constructor/rebalance", response_model=schemas.Chain)
    def constructor_rebalance(body: schemas.RebalanceRequest):
        """Share a step's volume among its active, approved sites (proportional or even)."""
        return rebalance(chain_dict(body.chain), body.step_code, body.material, body.mode)

    @app.post("/datasets/{dataset_id}/constructor/whatif", response_model=schemas.WhatIfResponse)
    def constructor_whatif(
        dataset_id: int, body: schemas.ChainWhatIfRequest, as_of: date = AsOf, e: Engine = Depends(engine)
    ):
        """Stop sites of the draft for N months: stock cover and shortage for this product."""
        ds, _ = e.assessed(dataset_id, as_of)
        w = whatif_on_chain(
            ds, e.union_list, e.cfg, as_of, chain_dict(body.chain), body.site_ids, body.months
        )
        out = jsonable(w)
        for a, src in zip(out["affected"], w.affected, strict=True):
            a["shortage_expected"] = src.shortage_expected
        return out

    @app.get("/datasets/{dataset_id}/constructor/{gid}/drafts", response_model=list[schemas.ChainDraft])
    def drafts(dataset_id: int, gid: str, e: Engine = Depends(engine)):
        return list_chain_drafts(e.db, dataset_id, gid)

    @app.post("/datasets/{dataset_id}/constructor/drafts", status_code=201)
    def save_draft(
        dataset_id: int, body: schemas.SaveDraftRequest, e: Engine = Depends(engine)
    ) -> dict[str, int]:
        """Keep a draft under a name (warnings never block saving)."""
        try:
            return {"id": save_chain_draft(e.db, dataset_id, body.name, chain_dict(body.chain), body.user)}
        except ValueError as err:
            raise HTTPException(422, str(err)) from err

    @app.delete("/datasets/{dataset_id}/constructor/drafts/{draft_id}", status_code=204)
    def remove_draft(dataset_id: int, draft_id: int, e: Engine = Depends(engine)) -> Response:
        try:
            delete_chain_draft(e.db, dataset_id, draft_id)
        except KeyError as err:
            raise HTTPException(404, str(err)) from err
        return Response(status_code=204)

    @app.post("/datasets/{dataset_id}/constructor/apply", response_model=schemas.ApplyChainResponse)
    def apply(
        dataset_id: int, body: schemas.ApplyChainRequest, as_of: date = AsOf, e: Engine = Depends(engine)
    ):
        """Write a draft into the data (refused while it has errors): logged, sign-offs cleared."""
        ds, results = e.assessed(dataset_id, as_of)
        chain = chain_dict(body.chain)
        group_or_404(results, chain["group_id"])
        errors, _ = validate_chain(ds, chain, e.cfg)
        if errors:
            raise HTTPException(422, {"message": "Draft has errors", "problems": errors})
        changes = diff_chains(chain_from_dataset(ds, chain["group_id"]), chain)
        try:
            cleared = apply_chain(e.db, dataset_id, chain, changes, body.user, e.cfg, body.draft_id)
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        return {"changes": changes, "cleared_signoffs": cleared}

    @app.post("/datasets/{dataset_id}/changes/{change_id}/undo")
    def undo(
        dataset_id: int, change_id: int, body: schemas.UndoRequest, e: Engine = Depends(engine)
    ) -> dict[str, str]:
        """Reverse one change by making the opposite change, logged (step 35)."""
        try:
            return {"done": undo_change(e.db, dataset_id, change_id, body.user, e.cfg)}
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        except KeyError as err:
            raise HTTPException(404, str(err.args[0])) from err

    @app.get("/datasets/{dataset_id}/changes", response_model=list[schemas.Change])
    def changes(dataset_id: int, limit: int = 200, e: Engine = Depends(engine)):
        return change_history(e.db, dataset_id, limit)

    return app


def jsonable(value: Any) -> Any:
    """Plain JSON-ready values: levels as their names, dates as dates, dataclasses as dicts."""
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value) and not isinstance(value, type):
        return jsonable(asdict(value))
    if isinstance(value, dict):
        return {k: jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [jsonable(v) for v in value]
    return value
