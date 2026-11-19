"""Shared state for every page: which dataset is loaded, the assessment date, and the results.

Loading and assessing happen in the package (layers 1-3); this file only caches and hands them out.
"""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import streamlit as st

from spp_navigator.config import load_config
from spp_navigator.loaders import Dataset, load_dataset, load_dataset_from_texts
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import UnionList, load_union_list_details

ROOT = Path(__file__).resolve().parents[1]
ALPENROSE = ROOT / "data" / "alpenrose"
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


@st.cache_resource(show_spinner=False)
def _config() -> dict:
    return load_config(CONFIG)


@st.cache_resource(show_spinner=False)
def _union_list() -> UnionList:
    return load_union_list_details(UNION_LIST)


@st.cache_resource(show_spinner="Loading the Alpenrose dataset…")
def _alpenrose() -> Dataset:
    return load_dataset(ALPENROSE)


@st.cache_resource(show_spinner="Loading the uploaded dataset…")
def _uploaded(files: tuple[tuple[str, str], ...]) -> Dataset:
    return load_dataset_from_texts(dict(files))


@st.cache_resource(show_spinner="Scoring the portfolio…")
def _assess(source_key: str, _ds: Dataset, as_of: date) -> dict[str, dict]:
    # _ds is not hashed (leading underscore); source_key identifies the dataset instead.
    return assess_dataset(_ds, _union_list(), _config(), as_of)


def sidebar_and_load() -> AppData:
    """Draw the sidebar (data source, assessment date) and return the loaded, assessed dataset."""
    with st.sidebar:
        st.markdown("**Dataset**")
        source = st.radio(
            "Dataset", ["Alpenrose Pharma (built in)", "Upload CSV files"], label_visibility="collapsed"
        )
        files: tuple[tuple[str, str], ...] = ()
        if source == "Upload CSV files":
            uploads = st.file_uploader(
                "CSV files in the Alpenrose format", type="csv", accept_multiple_files=True
            )
            files = tuple(sorted((f.name, f.getvalue().decode("utf-8-sig")) for f in uploads or []))
            if not files:
                st.info("No files uploaded yet: showing Alpenrose.")
        as_of = st.date_input("Assessment date", value=DEMO_AS_OF, format="YYYY-MM-DD")
        st.caption("Alpenrose's answer key assumes 2026-11-19.")

    if files:
        key = "upload:" + str(hash(files))
        ds, name = _uploaded(files), f"Uploaded dataset ({len(files)} files)"
    else:
        key, ds, name = "alpenrose", _alpenrose(), "Alpenrose Pharma (fictional)"
    return AppData(name, ds, _assess(key, ds, as_of), _config(), _union_list(), as_of)


def selected_group(data: AppData, label: str = "Product group") -> str | None:
    """A product group picker shared by the product and map pages; remembers the last choice."""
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
