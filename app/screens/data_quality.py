"""Data quality page: loading problems, data gaps, completeness and sign-off status."""

import pandas as pd
import streamlit as st
from ui import plain

from spp_navigator.views import signoff_overview

data = st.session_state["data"]
st.title("Data quality")
st.caption(data.name)

st.subheader("Problems found while loading")
if data.ds.issues:
    st.dataframe(pd.DataFrame({"Problem": data.ds.issues}), hide_index=True, use_container_width=True)
else:
    st.success("No loading problems.")

st.subheader("Export blockers")
blockers = [
    {"Group": gid, "Active substance": r["inn"], "Final class": r["final_class"].value, "Missing": issue}
    for gid, r in data.results.items()
    if r["in_scope"]
    for issue in r["completeness_issues"]
]
if blockers:
    st.dataframe(pd.DataFrame(blockers), hide_index=True, use_container_width=True)
else:
    st.success("Every in-scope group is complete.")

st.subheader("Data gaps with justification (R-G-8)")
gaps = data.ds.tables.get("data_gaps", [])
if gaps:
    st.dataframe(pd.DataFrame(plain(gaps)), hide_index=True, use_container_width=True)
else:
    st.info("No data gaps recorded.")

st.subheader("Sign-off status")
st.caption("Sections and owner roles are company policy (config/rules.yaml, 'signoffs'), not an EMA rule.")
overview = signoff_overview(data.ds, data.cfg, data.results)
if overview:
    st.dataframe(pd.DataFrame(overview), hide_index=True, use_container_width=True)
