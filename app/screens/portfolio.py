"""Portfolio page: every product group with its classes, review flag and open issues."""

import pandas as pd
import streamlit as st
from api_client import api_url, client, fetch_portfolio
from ui import help_text, info, style_levels, tiles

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

cfg = data.cfg
tiles(
    [
        ("In scope", counts["in_scope"], "in_scope"),
        ("High", counts["HIGH"], "final_class"),
        ("Medium", counts["MEDIUM"], "final_class"),
        ("Low", counts["LOW"], "final_class"),
        ("Out of scope", counts["out_of_scope"], "out_of_scope"),
        ("Needs review", counts["needs_review"], "needs_review"),
        ("Export blocked", counts["export_blocked"], "export_blocked"),
    ],
    cfg,
)
st.markdown(
    "<div style='margin:6px 0 2px;font-size:13px;opacity:.8'>"
    f"What HIGH, MEDIUM and LOW mean{info(cfg, 'levels')}"
    f" · how the classes combine{info(cfg, 'matrix')}</div>",
    unsafe_allow_html=True,
)

f1, f2 = st.columns([2, 1])
classes = f1.multiselect(
    "Final class",
    ["HIGH", "MEDIUM", "LOW", "OUT OF SCOPE"],
    default=["HIGH", "MEDIUM", "LOW", "OUT OF SCOPE"],
    help=help_text(cfg, "final_class"),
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
# Table headers with an explanation (hover the header).
COLUMN_HELP = {
    "Patient impact": "patient_impact",
    "Supply risk": "supply_risk",
    "Final class": "final_class",
    "Review": "needs_review",
    "EU share %": "eu_share",
    "Notifications": "notifications",
    "Completeness issues": "completeness_issues",
    "Data gaps": "data_gaps",
}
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
    column_config={
        column: st.column_config.Column(f"{column} ⓘ", help=help_text(cfg, key))
        for column, key in COLUMN_HELP.items()
    },
    on_select="rerun",
    selection_mode="single-row",
    height=min(38 + 35 * len(table), 780),
)
st.caption("Select a row to open the product page. Hover a column title marked ⓘ for what it means.")
if event.selection.rows:
    st.session_state["group"] = table.iloc[event.selection.rows[0]]["Group"]
    st.switch_page(st.session_state["pages"]["Product"])
