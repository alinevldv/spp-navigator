# Build plan

Work through the steps in order, one per session. Each step lists its goal, what to build, and when it is done. Stop after each step for the owner to review.

**Phase A (steps 0–8): Python tool with a Streamlit interface.** This gives a working public demo.
**Phase B (steps 9–10): FastAPI back end and a TypeScript front end** for a product-quality look. The rules engine from phase A is reused unchanged.

Status: ☐ not started · ◐ in progress · ☑ done (update this file as you go).

---

## ☑ Step 0: Project setup

**Goal:** a working environment where the tests run, and fail because nothing is built yet.

- Create the virtual environment, install with `pip install -e ".[dev]"`, run `pytest`.
- `git init`, first commit with the starter files.

**Done when:** `pytest` runs and reports failures with `NotImplementedError` only (no import or collection errors).

---

## ☑ Step 1: Load the data

**Goal:** read the Alpenrose CSVs into Python with the right types, and report data problems instead of crashing.

- Implement `load_dataset()` in `loaders.py`.
- Convert types: numbers, dates (empty → `None`), `Y`/`N` → `bool`.
- Resolve `vulnerabilities.site_ref` to a `site_id` using `sites.csv` and `site_aliases.csv`.
- Record problems in `Dataset.issues`: unknown site references, ERP codes with no RIM code or an unknown one, supply links to unknown sites, products in unknown groups.

**Done when:** `pytest tests/test_loaders.py` passes.

---

## ☑ Step 2: Scoring rules

**Goal:** every rule in `SPP_REQUIREMENTS.md` section 4, as pure, tested functions.

- `levels.combine` (matrix M), `reference.load_union_list` (R-REF-1).
- In `rules.py`: `classify_therapeutic` (R-PI-1), `compute_market_share` and `classify_market_share` (R-PI-2), `structural_flags` (R-SC-1), `count_notifications` (R-SC-2), `classify_supply_chain` (R-SC-3), `measures_issues` (R-MM-1).
- Read all thresholds from `config/rules.yaml`.

**Done when:** `pytest tests/test_rules.py` passes.

---

## ☑ Step 3: Assess the whole portfolio

**Goal:** one call scores every product group, matching the answer key exactly.

- Implement `assess_portfolio()` in `pipeline.py`:
  - Scope check (R-G-1): prescription-only in at least one country in `scope.countries`.
  - Patient impact, supply chain risk, final class, `needs_review`.
  - Completeness issues: management measures, plus the crisis-list block when the product is on a crisis list.
- Fill a `why` dictionary per group with the inputs behind each score (for example EU share, top country, which structural criteria fired and why, which notifications were counted and which were excluded and why).

**Done when:** `pytest` passes completely, including `tests/test_answer_key.py` (all 21 groups).

---

## ☑ Step 4: Streamlit interface v1

**Goal:** a clear, clickable view of the portfolio.

- **Portfolio page:** table of product groups with impact, supply risk, final class, review flag and data issues. Filters by class and country. Summary counts at the top.
- **Product page:** product details; the three scores with a "why" panel showing the rule, its inputs and the result side by side (pilot feedback, `SPP_REQUIREMENTS.md` section 10); the shortage history, marking which notifications counted.
- **Supply chain map:** sites by step, location and volume share, highlighting the vulnerable ones (`st.graphviz_chart` or similar).
- **Data quality page:** `Dataset.issues`, data gaps with justifications, sign-off status by section and owner.
- Upload a different dataset folder as CSVs (same format) to test other companies.

**Done when:** the app runs locally on the Alpenrose data. Every number shown comes from the pipeline. No calculations live in the app.

---

## ☑ Step 5: SPP export

**Goal:** produce the plan a regulator would receive.

- Word (.docx) export following the EMA template (`docs/sources/shortage-prevention-plans-spp-template_en.pdf`): sections 1–4 in order, legal references as printed, the supply chain map as an image, and the shortage history for the past 3 calendar years.
- PDF version of the same document.
- Export one product group, or several groups that share a supply chain (R-G-4).
- **Completeness gate:** export is blocked while required fields are empty and unjustified (R-G-8, R-MM-1). Show the list of what is missing.
- Show how long the export took.

**Done when:** exports for G01, G13 and G20 open correctly and match the template. Exports for G04 and G15 are blocked with clear reasons. Tests cover the gate and the section order.

---

## ☑ Step 6: Review triggers and what-if

**Goal:** keep plans current and test scenarios.

- **Review triggers (R-G-7):** compare two dataset versions and flag groups whose plan needs updating. Triggers: a new or removed site, a volume shift, a new shortage, a change to the critical list, a market share crossing 25% or 50%.
- **What-if:** "site X stops for N months". Recompute the classes, list the affected product groups and countries, and use `stock_positions` and `sales_channels` to show months of cover and the tender contracts at risk.

**Done when:** tests cover each trigger and a what-if on S05 (Lombardia Steriles) shows the affected groups G04, G12, G13 and G15.

---

## ☑ Step 7: Saving data, sign-offs and change history

**Goal:** turn the demo into something a team could use.

- SQLite database through SQLAlchemy (swappable for PostgreSQL later). Import a CSV dataset into it.
- Sign-off per section and owner role. Editing data clears the affected sign-offs.
- Change history (who, what, when) for every edit.

**Done when:** tests cover import, sign-off reset and the change history. The app works from the database.

---

## ◐ Step 8: Publish the demo

**Goal:** a link recruiters can open.

- Deploy to Streamlit Community Cloud with the Alpenrose data.
- README with screenshots, a 3-minute demo script, and a "how this would run in a real company" section (company hosting, single sign-on, ERP and RIM connections, computer system validation).
- Banner in the app: "Fictional data. Not for regulatory use."

**Done when:** the public link works and the README is complete.

Progress: README, screenshots, sample export, banner and deployment files (`requirements.txt`, `packages.txt`, `.streamlit/config.toml`) are done. Remaining: push to GitHub and create the app on Streamlit Community Cloud (needs the owner's accounts), then add the link to the README.

---

## ☑ Step 9: API (phase B)

**Goal:** expose the engine to any front end.

- FastAPI service in `api/`, endpoints for portfolio, product detail (with why), supply map data, issues, export, what-if.
- OpenAPI schema generated automatically. Tests with FastAPI's test client.

**Done when:** API tests pass and the Streamlit app can optionally call the API.

---

## ◐ Step 10: TypeScript front end (phase B)

**Goal:** a polished interface on the same engine.

- Next.js + TypeScript in `web/`, types generated from the OpenAPI schema.
- Same pages as step 4, with an interactive supply chain map.

**Done when:** feature parity with the Streamlit app, deployed with the API.

Progress: `web/` has every Streamlit page plus an interactive map, typed from the OpenAPI schema; it builds and runs against the API locally. Container files (`Dockerfile.api`, `web/Dockerfile`, `docker-compose.yml`) are written but not yet run. Remaining: deployment (needs the owner's hosting accounts).
