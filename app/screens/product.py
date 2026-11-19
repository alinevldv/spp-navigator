"""Product page: details, the three scores with their 'why', shortage history and measures."""

import pandas as pd
import streamlit as st
from app_state import selected_group
from ui import help_text, info, labelled, level_badge, plain, raw_inputs, why_row

from spp_navigator.views import history_window_start, product_details, shortage_history

data = st.session_state["data"]
st.title("Product")
gid = selected_group(data)
if gid is None:
    st.stop()
r = data.results[gid]
cfg = data.cfg
details = product_details(data.ds, gid)

st.subheader(f"{r['inn']} · {r['pharmaceutical_form']}")
st.caption(f"ATC {r['atc']} · {', '.join(r['routes'])} · products: {', '.join(r['product_ids'])}")

if not r["in_scope"]:
    st.markdown(level_badge("OUT OF SCOPE") + info(cfg, "out_of_scope"), unsafe_allow_html=True)
    st.info(f"No SPP needed: {r['scope_reason']} (R-G-1, {r['why']['scope']['source']}).")
    st.stop()

# ---- the three scores
c1, c2, c3 = st.columns(3)
for col, label, level, key in (
    (c1, "Patient impact", r["pi3"], "patient_impact"),
    (c2, "Supply chain risk", r["sc_level"], "supply_risk"),
    (c3, "Final classification", r["final_class"], "final_class"),
):
    col.markdown(f"**{label}**{info(cfg, key)}<br>{level_badge(level.value)}", unsafe_allow_html=True)
st.write("")
if r["needs_review"]:
    labelled(f"⚠️ <b>Needs review.</b> {r['why']['sc_level']['summary']}", cfg, "needs_review", "div")
if r["completeness_issues"]:
    labelled("<b>Export blocked</b> until these are filled in or justified:", cfg, "export_blocked", "div")
    st.error("\n".join(f"- {i}" for i in r["completeness_issues"]))
st.markdown(
    f"<span style='font-size:13px;opacity:.75'>In scope: {r['scope_reason']} (R-G-1)</span>"
    + info(cfg, "in_scope"),
    unsafe_allow_html=True,
)

why = r["why"]
tab_pi, tab_sc, tab_final, tab_details, tab_history, tab_measures = st.tabs(
    ["Patient impact", "Supply chain risk", "Final class", "Product details", "Shortage history", "Measures"]
)

with tab_pi:

    def pi1_inputs():
        u = why["pi1"]["inputs"]["union_list"]
        st.caption(
            f"Product routes: {', '.join(why['pi1']['inputs']['routes'])} · Union list routes for "
            f"{r['atc']}: {', '.join(u['entry_routes']) or 'not listed'}"
        )
        if u["matched_routes"]:
            labelled(
                f"<small>{u['title']} ({u['reference']}); "
                f"entry included on {plain(u['included_on'])}</small>",
                cfg,
                "union_list",
            )
        for n in why["pi1"]["inputs"]["national_lists"]:
            labelled(
                f"<small>National list: {n['list_name']}, {n['country']}, version {n['version']}</small>",
                cfg,
                "national_list",
            )

    why_row(why["pi1"], r["pi1"].value, pi1_inputs, cfg)
    st.divider()

    def pi2_inputs():
        i = why["pi2"]["inputs"]
        st.caption(
            f"Window {i['window'][0]} to {i['window'][1]}, EU-27 only"
            + (
                f"; {len(i['excluded_restricted'])} restricted country-months left out"
                if i["excluded_restricted"]
                else ""
            )
        )
        labelled(
            f"<small>EU share {r['eu_share_pct']:.1f}% · highest country {r['max_country']} "
            f"{r['max_country_share_pct']:.1f}%</small>{info(cfg, 'max_country_share')}",
            cfg,
            "eu_share",
        )
        shares = pd.DataFrame(
            sorted(i["by_country"].items(), key=lambda kv: -kv[1]), columns=["Country", "Share %"]
        )
        st.dataframe(shares.style.format({"Share %": "{:.1f}"}), hide_index=True, height=200)

    why_row(why["pi2"], r["pi2"].value, pi2_inputs, cfg)
    st.divider()
    why_row(why["pi3"], r["pi3"].value, cfg=cfg)
    labelled("<small>How the two scores combine</small>", cfg, "matrix")
    raw_inputs(why["pi2"])

with tab_sc:

    def sc1_inputs():
        reasons = why["structural"]["inputs"]["reasons"]
        if reasons:
            st.markdown("\n".join(f"- {x}" for x in reasons))
        criteria = [
            ("SC-C1 few sites", r["sc_c1"], "sc_c1"),
            ("SC-C2 one country", r["sc_c2"], "sc_c2"),
            ("SC-C3 high volume at one site", r["sc_c3"], "sc_c3"),
            ("SC-C4 open vulnerability", r["sc_c4"], "sc_c4"),
            ("Limited (mitigated only)", r["limited_vulnerabilities"], "limited"),
        ]
        st.markdown(
            "".join(
                f"<div style='font-size:14px;margin:2px 0'>{'✅ met' if met else '— not met'} · {label}"
                f"{info(cfg, key)}</div>"
                for label, met, key in criteria
            ),
            unsafe_allow_html=True,
        )
        vulns = why["structural"]["inputs"]["vulnerabilities"]
        if vulns:
            st.dataframe(
                pd.DataFrame(plain(vulns))[
                    [
                        "vulnerability_id",
                        "site_id",
                        "step_code",
                        "type",
                        "description",
                        "mitigation",
                        "status",
                    ]
                ],
                hide_index=True,
            )

    why_row(why["structural"], "structural" if r["structural"] else "not structural", sc1_inputs, cfg)
    st.divider()

    def sc2_inputs():
        decisions = pd.DataFrame(why["notifications"]["inputs"]["decisions"])
        if not decisions.empty:
            decisions["counted"] = decisions["counted"].map({True: "✅ counted", False: "✗ not counted"})
            st.dataframe(decisions[["event_id", "country", "counted", "reason"]], hide_index=True)

    why_row(why["notifications"], f"n = {r['notification_count']}", sc2_inputs, cfg)
    st.divider()
    why_row(why["sc_level"], r["sc_level"].value, cfg=cfg)

with tab_final:
    why_row(why["final"], r["final_class"].value, cfg=cfg)
    st.caption(
        "Template note (EMA/122659/2026 §3): the level of detail, effort and documentation is "
        "proportionate to the risk level (R-G-9)."
    )

with tab_details:
    for p in details["products"]:
        st.markdown(f"**{p['trade_name']}** ({p['product_id']}, RIM {p['rim_product_code']})")
        fields = {
            "Active substance(s)": p["inn"],
            "Strength": p["strength"],
            "Pharmaceutical form": p["pharmaceutical_form"],
            "Route(s)": p["routes"],
            "ATC": p["atc"],
            "Therapeutic indication(s)": p["therapeutic_indication"],
            "Procedure": p["ma_procedure"],
            "MA number(s)": p["ma_numbers"],
            "Member States involved": p["member_states_involved"],
            "Markets": p["markets"],
            "Legal status": p["legal_status_by_country"],
            "MAH": f"{p['mah'].get('name', '')}, {p['mah'].get('address', '')}",
            "Contact (iSPOC)": " · ".join(
                x
                for x in (
                    p["mah"].get("ispoc_name"),
                    p["mah"].get("ispoc_email"),
                    p["mah"].get("ispoc_phone"),
                )
                if x
            ),
        }
        st.dataframe(pd.DataFrame(fields.items(), columns=["Field", "Value"]), hide_index=True)
        with st.expander("Pack sizes per Member State"):
            st.dataframe(
                pd.DataFrame(
                    [(c, ", ".join(v)) for c, v in p["pack_sizes"].items()], columns=["Country", "Pack sizes"]
                ),
                hide_index=True,
            )

with tab_history:
    history = shortage_history(data.ds, gid, data.as_of, data.cfg)
    labelled("<b>Shortage history</b>", cfg, "shortage_history")
    st.caption(
        f"History list window: shortages over {data.cfg['notifications']['min_duration_days']} days since "
        f"{history_window_start(data.as_of, data.cfg).isoformat()}. Scoring (R-SC-2) uses a rolling "
        f"{data.cfg['notifications']['lookback_months']}-month window."
    )
    if not history:
        st.info("No shortages recorded.")
    else:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Event": e["event_id"],
                        "Start": plain(e["start_date"]),
                        "End": plain(e["end_date"]) or "open",
                        "Days": e["duration_days"],
                        "Status": e["status"],
                        "Root cause": e["root_cause_code"],
                        "Point in chain": e["point_in_supply_chain_code"],
                        "Mitigation": e["mitigation_codes"],
                        "Notified to": ", ".join(
                            f"{n['country']} {'✅' if n['counted'] else '✗'}" for n in e["notifications"]
                        ),
                        "Counted": e["counted_notifications"],
                        "In SPP history": "yes" if e["in_history_window"] else "no",
                        "Notes": e["notes"],
                    }
                    for e in history
                ]
            ),
            hide_index=True,
            column_config={
                "Counted": st.column_config.Column("Counted ⓘ", help=help_text(cfg, "notifications")),
                "In SPP history": st.column_config.Column(
                    "In SPP history ⓘ", help=help_text(cfg, "in_history_window")
                ),
            },
        )

with tab_measures:
    measures = why["completeness"]["inputs"]["measures"]
    labelled("<b>Shortage management measures</b>", cfg, "measures")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Measure": m["measure_code"],
                    "In place": {True: "yes", False: "no", None: "not answered"}[m["in_place"]],
                    "Description": m["description"],
                    "Procedure": m["procedure_id"],
                }
                for m in measures
            ]
        ),
        hide_index=True,
    )
    st.caption(
        f"Final class {r['final_class'].value}: "
        + (
            "yes/no is enough (R-MM-1)."
            if r["final_class"].value == "LOW"
            else "each measure needs a description or, for M-02 to M-04, a company procedure (R-MM-1)."
        )
    )
    if why["completeness"]["inputs"]["crisis_list"]:
        labelled("<b>Crisis-list block</b>", cfg, "crisis_list")
        st.dataframe(
            pd.DataFrame(
                plain(why["completeness"]["inputs"]["crisis_list"]).items(), columns=["Field", "Value"]
            ),
            hide_index=True,
        )
    if r["data_gaps"]:
        labelled("<b>Data gaps with justification (R-G-8)</b>", cfg, "data_gaps")
        st.dataframe(pd.DataFrame(r["data_gaps"]), hide_index=True)
