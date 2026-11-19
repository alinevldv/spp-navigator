"""Portfolio page: every product group with its classes, review flag and open issues."""

import pandas as pd
import streamlit as st
from api_client import api_url, client, fetch_portfolio
from ui import style_levels

from spp_navigator.views import filter_rows, portfolio_countries, portfolio_rows, summary_counts

data = st.session_state["data"]
source = api_url()
if source:  # optional: read through the HTTP API (PLAN.md step 9)
    with client(source) as http:
        remote = fetch_portfolio(http, data.name, data.as_of)
    rows, counts = remote["rows"], remote["summary"]
else:
    rows = portfolio_rows(data.results, data.ds)
    counts = summary_counts(rows)

st.title("Portfolio")
st.caption(
    f"{data.name} · assessed as of {data.as_of.isoformat()}"
    + (f" · data from the API at {source}" if source else "")
)

tiles = st.columns(7)
for col, (label, key, help_text) in zip(
    tiles,
    [
        ("In scope", "in_scope", "Prescription-only in at least one EU/EEA country (R-G-1)"),
        ("High", "HIGH", "Final class HIGH (R-FC-1)"),
        ("Medium", "MEDIUM", "Final class MEDIUM"),
        ("Low", "LOW", "Final class LOW"),
        ("Out of scope", "out_of_scope", "No SPP needed"),
        ("Needs review", "needs_review", "A case EMA's text does not define; a default was applied"),
        ("Export blocked", "export_blocked", "Required fields empty and not justified"),
    ],
    strict=True,
):
    col.metric(label, counts[key], help=help_text)

f1, f2 = st.columns([2, 1])
classes = f1.multiselect(
    "Final class",
    ["HIGH", "MEDIUM", "LOW", "OUT OF SCOPE"],
    default=["HIGH", "MEDIUM", "LOW", "OUT OF SCOPE"],
)
country = f2.selectbox("Marketed in", ["All countries", *portfolio_countries(rows)])
shown = filter_rows(rows, set(classes), None if country == "All countries" else country)

table = pd.DataFrame(
    [
        {
            "Group": r["group"],
            "Active substance": r["inn"],
            "Form": r["form"],
            "Patient impact": r["patient_impact"],
            "Supply risk": r["supply_risk"],
            "Final class": r["final_class"],
            "Review": "⚠️ yes" if r["needs_review"] else "",
            "EU share %": r["eu_share_pct"],
            "Notifications": r["notifications"],
            "Completeness issues": str(r["completeness_issues"] or ""),
            "Data gaps": str(r["data_gaps"] or ""),
        }
        for r in shown
    ]
)
if table.empty:
    st.info("No product group matches these filters.")
    st.stop()

event = st.dataframe(
    table.style.map(style_levels, subset=["Patient impact", "Supply risk", "Final class"]).format(
        {
            "EU share %": "{:.1f}",
            "Notifications": "{:.0f}",
        },
        na_rep="",
    ),
    hide_index=True,
    use_container_width=True,
    on_select="rerun",
    selection_mode="single-row",
    height=min(38 + 35 * len(table), 780),
)
st.caption("Select a row to open the product page.")
if event.selection.rows:
    st.session_state["group"] = table.iloc[event.selection.rows[0]]["Group"]
    st.switch_page(st.session_state["pages"]["Product"])
