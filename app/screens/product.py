"""Product page: details, the three scores with their 'why', shortage history and measures."""

import pandas as pd
import streamlit as st
from app_state import selected_group
from ui import level_badge, plain, raw_inputs, why_row

from spp_navigator.views import history_window_start, product_details, shortage_history

data = st.session_state["data"]
st.title("Product")
gid = selected_group(data)
if gid is None:
    st.stop()
r = data.results[gid]
details = product_details(data.ds, gid)

st.subheader(f"{r['inn']} · {r['pharmaceutical_form']}")
st.caption(f"ATC {r['atc']} · {', '.join(r['routes'])} · products: {', '.join(r['product_ids'])}")

if not r["in_scope"]:
    st.markdown(level_badge("OUT OF SCOPE"), unsafe_allow_html=True)
    st.info(f"No SPP needed: {r['scope_reason']} (R-G-1, {r['why']['scope']['source']}).")
    st.stop()

# ---- the three scores
c1, c2, c3 = st.columns(3)
for col, label, level in (
    (c1, "Patient impact", r["pi3"]),
    (c2, "Supply chain risk", r["sc_level"]),
    (c3, "Final classification", r["final_class"]),
):
    col.markdown(f"**{label}**<br>{level_badge(level.value)}", unsafe_allow_html=True)
st.write("")
if r["needs_review"]:
    st.warning(f"**Needs review.** {r['why']['sc_level']['summary']}")
if r["completeness_issues"]:
    st.error(
        "**Export blocked** until these are filled in or justified:\n\n"
        + "\n".join(f"- {i}" for i in r["completeness_issues"])
    )
st.caption(f"In scope: {r['scope_reason']} (R-G-1).")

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
            st.caption(f"{u['title']} ({u['reference']}); entry included on {plain(u['included_on'])}")
        for n in why["pi1"]["inputs"]["national_lists"]:
            st.caption(f"National list: {n['list_name']}, {n['country']}, version {n['version']}")

    why_row(why["pi1"], r["pi1"].value, pi1_inputs)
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
        shares = pd.DataFrame(
            sorted(i["by_country"].items(), key=lambda kv: -kv[1]), columns=["Country", "Share %"]
        )
        st.dataframe(shares.style.format({"Share %": "{:.1f}"}), hide_index=True, height=200)

    why_row(why["pi2"], r["pi2"].value, pi2_inputs)
    st.divider()
    why_row(why["pi3"], r["pi3"].value)
    raw_inputs(why["pi2"])

with tab_sc:

    def sc1_inputs():
        reasons = why["structural"]["inputs"]["reasons"]
        if reasons:
            st.markdown("\n".join(f"- {x}" for x in reasons))
        crit = pd.DataFrame(
            [
                {"Criterion": "SC-C1 few sites", "Met": r["sc_c1"]},
                {"Criterion": "SC-C2 one country", "Met": r["sc_c2"]},
                {"Criterion": "SC-C3 high volume at one site", "Met": r["sc_c3"]},
                {"Criterion": "SC-C4 open vulnerability", "Met": r["sc_c4"]},
                {"Criterion": "Limited (mitigated only)", "Met": r["limited_vulnerabilities"]},
            ]
        )
        st.dataframe(crit, hide_index=True)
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

    why_row(why["structural"], "structural" if r["structural"] else "not structural", sc1_inputs)
    st.divider()

    def sc2_inputs():
        decisions = pd.DataFrame(why["notifications"]["inputs"]["decisions"])
        if not decisions.empty:
            decisions["counted"] = decisions["counted"].map({True: "✅ counted", False: "✗ not counted"})
            st.dataframe(decisions[["event_id", "country", "counted", "reason"]], hide_index=True)

    why_row(why["notifications"], f"n = {r['notification_count']}", sc2_inputs)
    st.divider()
    why_row(why["sc_level"], r["sc_level"].value)

with tab_final:
    why_row(why["final"], r["final_class"].value)
    st.caption(
        "Template note (EMA/122659/2026 §3): the level of detail, effort and documentation is "
        "proportionate to the risk level (R-G-9)."
    )

with tab_details:
    for p in details["products"]:
        st.markdown(f"**{p['trade_name']}** ({p['product_id']}, RIM {p['rim_product_code']})")
        info = {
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
        st.dataframe(pd.DataFrame(info.items(), columns=["Field", "Value"]), hide_index=True)
        with st.expander("Pack sizes per Member State"):
            st.dataframe(
                pd.DataFrame(
                    [(c, ", ".join(v)) for c, v in p["pack_sizes"].items()], columns=["Country", "Pack sizes"]
                ),
                hide_index=True,
            )

with tab_history:
    history = shortage_history(data.ds, gid, data.as_of, data.cfg)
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
        )

with tab_measures:
    measures = why["completeness"]["inputs"]["measures"]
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
        st.markdown("**Crisis-list block**")
        st.dataframe(
            pd.DataFrame(
                plain(why["completeness"]["inputs"]["crisis_list"]).items(), columns=["Field", "Value"]
            ),
            hide_index=True,
        )
    if r["data_gaps"]:
        st.markdown("**Data gaps with justification (R-G-8)**")
        st.dataframe(pd.DataFrame(r["data_gaps"]), hide_index=True)
