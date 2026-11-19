"""Export page: build the SPP as Word and PDF, or show what blocks it (R-G-8, R-MM-1, R-G-4)."""

import streamlit as st
from app_state import selected_group
from ui import help_text, labelled

from spp_navigator.export import export_spp
from spp_navigator.spp_document import export_blockers, shareable_groups

data = st.session_state["data"]
cfg = data.cfg
st.title("Export SPP")
labelled("<small>What the export contains</small>", data.cfg, "export")
st.caption(
    "Builds the Shortage Prevention Plan in the structure of EMA's template (EMA/122659/2026). "
    "After a request the MAH has two days to submit (R-G-3)."
)
gid = selected_group(data)
if gid is None:
    st.stop()

options = shareable_groups(gid, data.ds, data.results) if data.results[gid]["in_scope"] else []
extra = st.multiselect(
    "Add product groups that share this supply chain (R-G-4, same finished-product sites)",
    options,
    format_func=lambda g: f"{g}  {data.results[g]['inn']}",
    disabled=not options,
    help=help_text(cfg, "grouping") + ("" if options else " None available for this group."),
)
groups = [gid, *extra]

blockers = export_blockers(groups, data.ds, data.results)
if blockers:
    labelled("<small>Why an export can be blocked</small>", cfg, "export_blocked", "div")
    st.error(
        "**Export blocked.** Fill in or justify these first (R-G-8):\n\n"
        + "\n".join(f"- {b}" for b in blockers)
    )
    labelled(
        "<small>Justify unavailable data in data_gaps.csv with the field ID "
        "(for example CL-05 or P-07).</small>",
        cfg,
        "data_gaps",
    )
    st.stop()

st.success("Complete: ready to export.")
if st.button("Generate SPP (Word and PDF)", type="primary"):
    with st.spinner("Building the plan…"):
        result = export_spp(groups, data.ds, data.results, data.cfg, data.as_of)
    st.session_state["export"] = (tuple(groups), data.as_of, result)

saved = st.session_state.get("export")
if saved and saved[0] == tuple(groups) and saved[1] == data.as_of:
    result = saved[2]
    st.metric("Export took", f"{result.seconds:.2f} s")
    c1, c2 = st.columns(2)
    c1.download_button(
        "Download Word (.docx)",
        result.docx,
        file_name=f"{result.file_stem}.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    c2.download_button(
        "Download PDF", result.pdf, file_name=f"{result.file_stem}.pdf", mime="application/pdf"
    )
    st.caption("Sections: " + " · ".join(s.title for s in result.document.sections))
