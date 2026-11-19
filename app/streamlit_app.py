"""SPP Navigator: Streamlit interface (PLAN.md step 4). Run: streamlit run app/streamlit_app.py

This file draws the frame (banner, sidebar, navigation). Each page lives in app/screens/.
All numbers come from the spp_navigator package; nothing is calculated here.
"""

import streamlit as st
from app_state import sidebar_and_load
from ui import banner, inject_info_css

st.set_page_config(page_title="SPP Navigator", page_icon="💊", layout="wide")

pages = [
    st.Page("screens/portfolio.py", title="Portfolio", icon="📋", default=True),
    st.Page("screens/product.py", title="Product", icon="🔎"),
    st.Page("screens/supply_map.py", title="Supply chain map", icon="🗺️"),
    st.Page("screens/export.py", title="Export SPP", icon="📄"),
    st.Page("screens/scenarios.py", title="What-if and review", icon="🧪"),
    st.Page("screens/data_quality.py", title="Data quality", icon="✅"),
    st.Page("screens/edit_data.py", title="Edit data and sign off", icon="✍️"),
]
nav = st.navigation(pages)

with st.sidebar:
    st.markdown("### SPP Navigator")
    st.caption("EU Shortage Prevention Plans, scored with EMA's rules (EMA/160238/2026).")
st.session_state["data"] = sidebar_and_load()
st.session_state["pages"] = {p.title: p for p in pages}
banner()
inject_info_css()  # styles for the "i" explanations on every page
nav.run()
