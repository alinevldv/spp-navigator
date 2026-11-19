"""Shared state for every page: the database, which dataset is open, the assessment date, the results.

Loading and assessing happen in the package (layers 1-3); this file only caches and hands them out.
The database location comes from the SPP_DB_URL environment variable (default: a SQLite file in the
project folder). On first start the Alpenrose dataset is imported into it.
"""

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import streamlit as st
from sqlalchemy.engine import Engine

from spp_navigator.config import load_config
from spp_navigator.database import (
    connect,
    dataset_id_by_name,
    dataset_version,
    import_csv_folder,
    import_csv_texts,
    latest_review_decisions,
    list_datasets,
    load_from_db,
)
from spp_navigator.decisions import apply_decisions
from spp_navigator.loaders import Dataset, load_dataset_from_texts
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import UnionList, load_union_list_details

ROOT = Path(__file__).resolve().parents[1]
ALPENROSE = ROOT / "data" / "alpenrose"
ALPENROSE_NAME = "Alpenrose Pharma (fictional)"
UNION_LIST = ROOT / "docs" / "sources" / "union-list-critical-medicines-en.xlsx"
CONFIG = ROOT / "config" / "rules.yaml"
DEMO_AS_OF = date(2026, 11, 19)  # the as-of date the Alpenrose answer key assumes


@dataclass
class AppData:
    name: str
    ds: Dataset
    results: dict[str, dict]
    cfg: dict
    union_list: UnionList
    as_of: date
    engine: Engine
    dataset_id: int
    user: str


@st.cache_resource(show_spinner=False)
def _config() -> dict:
    return load_config(CONFIG)


@st.cache_resource(show_spinner=False)
def _union_list() -> UnionList:
    return load_union_list_details(UNION_LIST)


@st.cache_resource(show_spinner="Opening the database…")
def _engine(url: str) -> Engine:
    engine = connect(url)
    if dataset_id_by_name(engine, ALPENROSE_NAME) is None:
        import_csv_folder(engine, ALPENROSE_NAME, ALPENROSE, user="first start")
    return engine


@st.cache_resource(show_spinner="Loading the dataset…", max_entries=8)
def _load(_engine: Engine, url: str, dataset_id: int, version: int, as_of: date) -> tuple[Dataset, dict]:
    # version changes with every edit or sign-off, so cached results never go stale.
    ds = load_from_db(_engine, dataset_id)
    results = assess_dataset(ds, _union_list(), _config(), as_of)
    return ds, apply_decisions(results, latest_review_decisions(_engine, dataset_id))  # Q2 decisions


@st.cache_resource(show_spinner=False)
def _uploaded(files: tuple[tuple[str, str], ...]) -> Dataset:
    """An uploaded dataset held in memory only (used to compare versions on the review page)."""
    return load_dataset_from_texts(dict(files))


def sidebar_and_load() -> AppData:
    """Draw the sidebar (dataset, import, user, assessment date) and return the loaded, assessed dataset."""
    url = os.environ.get("SPP_DB_URL", f"sqlite:///{ROOT / 'spp_navigator.sqlite'}")
    engine = _engine(url)
    with st.sidebar:
        datasets = list_datasets(engine)
        names = [d["name"] for d in datasets]
        current = st.session_state.get("dataset_name", ALPENROSE_NAME)
        name = st.selectbox("Dataset", names, index=names.index(current) if current in names else 0)
        st.session_state["dataset_name"] = name
        user = st.text_input("Your name (for edits and sign-offs)", key="user_name")
        as_of = st.date_input("Assessment date", value=DEMO_AS_OF, format="YYYY-MM-DD")
        st.caption("Alpenrose's answer key assumes 2026-11-19.")
        with st.expander("Import a dataset (CSV files)"):
            new_name = st.text_input("Name for the new dataset")
            uploads = st.file_uploader(
                "CSV files in the Alpenrose format", type="csv", accept_multiple_files=True
            )
            if st.button("Import", disabled=not (new_name and uploads and user)):
                files = {f.name: f.getvalue().decode("utf-8-sig") for f in uploads}
                try:
                    import_csv_texts(engine, new_name, files, user=user)
                    st.session_state["dataset_name"] = new_name
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
            if not user:
                st.caption("Enter your name above to import.")

    dataset_id = next(d["id"] for d in datasets if d["name"] == name)
    ds, results = _load(engine, url, dataset_id, dataset_version(engine, dataset_id), as_of)
    return AppData(name, ds, results, _config(), _union_list(), as_of, engine, dataset_id, user.strip())


def selected_group(data: AppData, label: str = "Product group") -> str | None:
    """A product group picker shared by several pages; remembers the last choice."""
    options = list(data.results)
    if not options:
        st.warning("This dataset has no product groups.")
        return None
    current = st.session_state.get("group")
    index = options.index(current) if current in options else 0
    gid = st.selectbox(
        label,
        options,
        index=index,
        format_func=lambda g: f"{g}  {data.results[g]['inn']} ({data.results[g]['pharmaceutical_form']})",
    )
    st.session_state["group"] = gid
    return gid
