"""Edit data, sign off sections, and see the change history (PLAN.md step 7)."""

import pandas as pd
import streamlit as st
from app_state import selected_group
from ui import labelled

from spp_navigator.database import change_history, rows_for_editing, sign_off, stored_tables, update_value
from spp_navigator.views import signoff_status

data = st.session_state["data"]
st.title("Edit data and sign off")
st.caption(
    f"{data.name}. Every change is logged; editing data clears the sign-offs of the sections that use it."
)
if not data.user:
    st.info("Enter your name in the sidebar to edit or sign off.")

gid = selected_group(data)
if gid is None:
    st.stop()
tab_signoff, tab_edit, tab_history = st.tabs(["Sign-off", "Edit a value", "Change history"])

with tab_signoff:
    labelled("<small>What a sign-off means</small>", data.cfg, "signoff")
    status = signoff_status(data.ds, data.cfg, gid)
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Section": s["section"],
                    "Owner role": s["owner_role"],
                    "Signed": "✅" if s["signed"] else "—",
                    "By": s["user"],
                    "On": s["signed_at"] or "",
                }
                for s in status
            ]
        ),
        hide_index=True,
        use_container_width=True,
    )
    c1, c2 = st.columns([3, 1])
    section = c1.selectbox("Section to sign", [s["section"] for s in status])
    role = next(s["owner_role"] for s in status if s["section"] == section)
    c1.caption(f"Signing as {data.user or '…'} for {role}.")
    if c2.button("Sign off", disabled=not data.user, type="primary"):
        sign_off(data.engine, data.dataset_id, gid, section, data.user, data.cfg)
        st.rerun()

with tab_edit:
    tables = stored_tables(data.engine, data.dataset_id)
    default = tables.index("management_measures") if "management_measures" in tables else 0
    table = st.selectbox("Table", tables, index=default)
    rows = rows_for_editing(data.engine, data.dataset_id, table, gid)
    if not rows:
        st.info("No rows for this group in this table.")
    else:
        row_key = st.selectbox("Row", [r["row_key"] for r in rows])
        row = next(r for r in rows if r["row_key"] == row_key)
        fields = [f for f in row if f != "row_key"]
        field = st.selectbox("Field", fields)
        new_value = st.text_input("New value", value=row[field], key=f"value-{table}-{row_key}-{field}")
        st.caption("Numbers as 12 or 12.5, dates as YYYY-MM-DD, yes/no as Y or N.")
        if st.button("Save", disabled=not data.user or new_value == row[field], type="primary"):
            try:
                result = update_value(
                    data.engine, data.dataset_id, table, row_key, field, new_value, data.user, data.cfg
                )
            except (ValueError, KeyError) as e:
                st.error(str(e))
            else:
                st.session_state["last_edit"] = result
                st.rerun()
    last = st.session_state.pop("last_edit", None)
    if last:
        st.success(f"Saved: '{last.old_value}' → '{last.new_value}'. The scores have been recalculated.")
        for c in last.cleared_signoffs:
            st.warning(
                f"Sign-off cleared: {c['product_group_id']} {c['section']} (was signed by {c['user']})."
            )

with tab_history:
    history = change_history(data.engine, data.dataset_id)
    st.dataframe(pd.DataFrame(history), hide_index=True, use_container_width=True)
