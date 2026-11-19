"""What-if and review triggers (PLAN.md step 6)."""

import pandas as pd
import streamlit as st
from app_state import _uploaded

from spp_navigator.pipeline import assess_dataset
from spp_navigator.review import demo_new_version, review_triggers
from spp_navigator.whatif import site_stops

data = st.session_state["data"]
st.title("What-if and review")
tab_whatif, tab_review = st.tabs(["What-if: a site stops", "Review triggers (R-G-7)"])

with tab_whatif:
    sites = {s["site_id"]: s for s in data.ds.tables.get("sites", [])}
    used = sorted({lk["site_id"] for lk in data.ds.tables.get("supply_links", [])} & set(sites))
    c1, c2 = st.columns([3, 1])
    site_id = c1.selectbox(
        "Site",
        used,
        index=used.index("S05") if "S05" in used else 0,
        format_func=lambda s: f"{s} {sites[s]['name']} ({sites[s]['country']})",
    )
    months = c2.number_input("Stops for (months)", min_value=1, max_value=36, value=6)
    w = site_stops(data.ds, data.results, data.union_list, data.cfg, data.as_of, site_id, months)
    st.caption(
        "Assumptions: the site stays registered; other sites keep their current capacity; stock lasts "
        "on-hand stock / (lost share x monthly demand)."
    )
    if not w.affected:
        st.info("No product group loses supply: this site has no volume share anywhere.")
    else:
        short = [a for a in w.affected if a.shortage_expected]
        m1, m2, m3 = st.columns(3)
        m1.metric("Groups losing supply", len(w.affected))
        m2.metric("Shortage expected", len(short))
        m3.metric("Tender contracts at risk", len(w.tenders_at_risk))
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Group": a.group_id,
                        "Active substance": a.inn,
                        "Supply lost %": a.lost_share_pct,
                        "Steps": ", ".join(a.steps),
                        "Stock lasts (months)": a.cover_months,
                        "Gap (months)": a.gap_months,
                        "Shortage expected": "⚠️ yes" if a.shortage_expected else "no",
                        "Final class": f"{a.class_before} → {a.class_after}",
                        "Supply risk": f"{a.supply_before} → {a.supply_after}",
                        "Countries": ", ".join(a.countries),
                    }
                    for a in w.affected
                ]
            ).style.format(
                {"Supply lost %": "{:g}", "Stock lasts (months)": "{:.1f}", "Gap (months)": "{:.1f}"}
            ),
            hide_index=True,
            use_container_width=True,
        )
        if w.registered_only:
            st.caption(f"Registered here but with no volume (backup only): {', '.join(w.registered_only)}.")
        if w.countries_at_risk:
            st.markdown(f"**Countries at risk:** {', '.join(w.countries_at_risk)}")
        if w.tenders_at_risk:
            st.markdown("**Tender contracts at risk** (penalty clauses first)")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Group": t["product_group_id"],
                            "Country": t["country"],
                            "Customer": t["customer_id"],
                            "Share of country volume %": t["share_of_country_volume_pct"],
                            "Contract end": t["contract_end"],
                            "Penalty clause": "yes" if t["penalty_clause"] else "no",
                            "Stock obligation (months)": t["stock_obligation_months"],
                            "Gap (months)": round(t["gap_months"], 1),
                        }
                        for t in w.tenders_at_risk
                    ]
                ),
                hide_index=True,
                use_container_width=True,
            )

with tab_review:
    st.caption(
        "Compare the current dataset with another version and list the plans that need updating: a new or "
        "removed site, a volume shift, a new shortage, a critical-list change, or a market share crossing "
        "25% or 50%."
    )
    mode = st.radio("Compare with", ["Demo changes (fictional)", "Upload the other version"], horizontal=True)
    if mode == "Demo changes (fictional)":
        new_ds = demo_new_version(data.ds)
        st.caption(
            "Demo: G01 gets a second API site, G13's volume shifts, G05 has a new shortage, "
            "G10 joins a national list, G09's market share falls."
        )
    else:
        uploads = st.file_uploader("CSV files of the newer version", type="csv", accept_multiple_files=True)
        files = tuple(sorted((f.name, f.getvalue().decode("utf-8-sig")) for f in uploads or []))
        new_ds = _uploaded(files) if files else None
    if new_ds is not None:
        new_results = assess_dataset(new_ds, data.union_list, data.cfg, data.as_of)
        found = review_triggers(data.ds, data.results, new_ds, new_results, data.cfg)
        if not found:
            st.success("No plan needs updating.")
        else:
            st.metric("Plans to update", len(found))
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Group": gid,
                            "Active substance": (new_results.get(gid) or data.results[gid])["inn"],
                            "Trigger": t.code,
                            "What changed": t.message,
                        }
                        for gid, ts in found.items()
                        for t in ts
                    ]
                ),
                hide_index=True,
                use_container_width=True,
            )
