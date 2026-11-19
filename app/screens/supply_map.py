"""Supply chain map page (SC-MAP, SC-01 to SC-04): sites by step, location, volume share, vulnerabilities."""

import pandas as pd
import streamlit as st
from app_state import selected_group
from ui import help_text, info, labelled, plain, supply_map_dot

from spp_navigator.views import supply_map

data = st.session_state["data"]
cfg = data.cfg
st.title("Supply chain map")
gid = selected_group(data)
if gid is None:
    st.stop()
r = data.results[gid]
smap = supply_map(data.ds, gid)

if not smap["steps"]:
    st.info("No supply chain recorded for this group.")
    st.stop()

st.markdown(
    "<span style='font-size:13px;opacity:.8'>Each box is one step of the supply chain"
    f"{info(cfg, 'supply_map')} · <b>Red border</b>: open vulnerability without mitigation"
    f"{info(cfg, 'map_vulnerable')} · <b>Dashed</b>: site not active, or only submitted for approval"
    f"{info(cfg, 'map_inactive')}</span>",
    unsafe_allow_html=True,
)
st.graphviz_chart(
    supply_map_dot(smap, f"{gid} {r['inn']} ({r['pharmaceutical_form']})"), use_container_width=True
)

rows = []
for step in smap["steps"]:
    for s in step["sites"]:
        rows.append(
            {
                "Step": step["step_name"],
                "Site": f"{s['site_id']} {s['name']}",
                "Location": f"{s['city']}, {s['country']}",
                "Material": s["material"],
                "Volume %": "" if s["volume_share_pct"] is None else f"{s['volume_share_pct']:g}",
                "Approval": s["approval_status"],
                "Active": "yes" if s["active"] else "no",
                "Activation days": ""
                if s["activation_time_days"] is None
                else str(s["activation_time_days"]),
                "Vulnerabilities": "; ".join(
                    f"{v['vulnerability_id']} {v['type']} ({v['status']})" for v in s["vulnerabilities"]
                ),
                "Mitigation": "; ".join(v["mitigation"] for v in s["vulnerabilities"] if v.get("mitigation")),
            }
        )
st.dataframe(
    pd.DataFrame(rows),
    hide_index=True,
    use_container_width=True,
    column_config={
        "Volume %": st.column_config.Column("Volume % ⓘ", help=help_text(cfg, "volume_share")),
        "Vulnerabilities": st.column_config.Column("Vulnerabilities ⓘ", help=help_text(cfg, "sc_c4")),
    },
)

if smap["unplaced_vulnerabilities"]:
    st.warning("Vulnerabilities whose site could not be identified:")
    st.dataframe(pd.DataFrame(plain(smap["unplaced_vulnerabilities"])), hide_index=True)
if r["in_scope"] and r["why"]["structural"]["inputs"]["reasons"]:
    labelled("<b>Structural criteria met (R-SC-1)</b>", cfg, "structural")
    st.markdown("\n".join(f"- {x}" for x in r["why"]["structural"]["inputs"]["reasons"]))
