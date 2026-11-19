# Interface

Streamlit app (PLAN.md step 4). No business logic in this folder: every number comes from the
`spp_navigator` package (`pipeline.py` for scores, `views.py` for tables, maps and history).

```bash
pip install -e ".[app]"
streamlit run app/streamlit_app.py
```

- `streamlit_app.py`: banner, sidebar (dataset, assessment date), navigation.
- `app_state.py`: loads and caches the dataset and its assessment.
- `ui.py`: display helpers (level badges, rule | inputs | result rows, supply map drawing).
- `screens/`: Portfolio, Product, Supply chain map, Data quality.

To try another company, choose "Upload CSV files" in the sidebar and upload CSVs with the same
names and columns as `data/alpenrose/`.
