# Build plan

Work through the steps in order, one per session. Each step lists its goal, what to build, and when it is done. Stop after each step for the owner to review.

**Phase A (steps 0–8): Python tool with a Streamlit interface.** This gives a working public demo.
**Phase B (steps 9–10): FastAPI back end and a TypeScript front end** for a product-quality look. The rules engine from phase A is reused unchanged.
**Phase C (steps 11–24): perfect the tool before publishing.** New features in the engine, the API and the web app; deployment (the rest of steps 8 and 10) comes after step 24.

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

Progress: `web/` has every Streamlit page plus an interactive map, typed from the OpenAPI schema; it builds and runs against the API locally. Container files (`Dockerfile.api`, `web/Dockerfile`, `docker-compose.yml`) are written. Hosting (20 Dec 2026, owner chose a free container host): the root `Dockerfile` runs the web app and the API in one container (the web server passes `/api/...` on to the API), `render.yaml` deploys it on Render's free plan, and CI builds and smoke-tests the container. See `docs/HOSTING.md`. On the same day the owner chose GitHub only: `npm run build:pages` makes a fixed-file site in which the same Python API runs in the visitor's browser (`scripts/build_browser_engine.py`, `api/browser.py`, `web/browser-engine/worker.mjs`), and `.github/workflows/pages.yml` tests and publishes it on GitHub Pages; the container setup stays as the alternative. Remaining: the owner makes the repository public and turns Pages on; then add the link to the README.

---

# Phase C: perfect the tool before publishing

Decided with the owner (2026-11-19):

- **Interfaces:** the web app (`web/`) is the main interface. Every new feature goes into the engine (`src/spp_navigator/`), the API (`api/`) and the web app. The Streamlit app stays as it is, as the quick demo; it must keep working and its tests must keep passing.
- **Publishing waits** until phase C is done. Steps 8 and 10 stay ◐ until then.

Rules for every phase C step (on top of CLAUDE.md):

- **No new EMA rules.** These features are company tools built on the scores. Where a step needs a number or a policy EMA does not give, it goes in `config/rules.yaml` marked "company policy" and the step lists it under "Decisions".
- **The answer key must not change.** New fields in the fictional dataset are added through `generate_dataset.py` only. `tests/test_answer_key.py` keeps passing unchanged.
- Each step adds an "i" explanation (`explanations.py`) for every new flag or term, API endpoints with typed responses, `api/openapi.json` regenerated, and tests (engine, API and, where useful, the web build).
- "Decisions" below are the defaults the step will use. The owner can change them before the step starts.

Order: foundations first (11), then what fixes today's gaps (12–13), the portfolio insights (14–19), the record-keeping (20–21), the full request workflow that needs all of them (22), batch work (23), and final hardening (24).

---

## ☑ Step 11: Foundations

**Goal:** a safety net and clean data before adding features.

- GitHub Actions: on every push run `ruff`, `pytest`, the web type check and build; badge in the README.
- Fix in `generate_dataset.py`: pack-size units follow the pharmaceutical form (G01 capsules, not tablets). Regenerate; the answer key must come out identical.
- Run `docker compose up --build` once and fix what fails.

**Done when:** CI is green on GitHub, the answer key is unchanged, both containers start and serve the portfolio.

Progress: CI workflow written and every job's commands pass locally; it runs on GitHub at the next push (owner asked to hold pushes). Pack units fixed (capsules, ampoules, cartridges, bottles), answer key byte-identical. Both containers built and served the portfolio and a G01 PDF.

---

## ☑ Step 12: Needs-review decision log

**Goal:** a person can resolve a "needs review" case (Q2) with a recorded reason.

- New database table: group, computed level, decided level, reason, who, when. The computed class always stays visible next to the decision; the decision never changes the rules.
- The final class used for export and portfolio counts is the decided one once a decision exists, marked "decided by reviewer". A data change that alters the computed result reopens the decision.
- Web: decision form on the product page; portfolio shows "review open / decided". Export prints the decision and its reason.

**Decisions:** only cases with `needs_review = true` can be decided (no free overrides of other classes). The reason is required, minimum 20 characters.

**Done when:** tests cover decide, reopen-on-change, export text, and that groups without `needs_review` cannot be overridden.

---

## ☑ Step 13: Guided forms and completeness meter

**Goal:** owners fill in the plan section by section instead of editing raw tables.

- One form per SPP section (product details, measures M-01 to M-04, crisis-list block, data-gap justification), showing the owning role from `config/rules.yaml`.
- Completeness meter per section and per group: required fields filled or justified (R-G-8).
- Data-gap form requires both the justification and the qualitative risk assessment (R-G-8).
- Saves go through `database.update_value` (validation, history, sign-off reset).

**Done when:** tests cover the meter for G04 and G15 before and after filling the missing field; the forms work in the web app.

---

## ☑ Step 14: Risk matrix and "near the threshold"

**Goal:** see the portfolio at a glance and spot products about to change class.

- Risk matrix: 3×3 grid of patient impact × supply chain risk with counts; click a cell to list its groups.
- Sensitivity: for each group, rerun the existing rules on small changes and list which change would move the final class: market share at the next boundary (25%, 50%, single country 50%), notifications +1, one structural criterion added or removed.
- No new rule: only the existing rules applied to changed inputs.

**Decisions:** "near" = within 3 percentage points of a market-share boundary, or one notification from the 5/6 boundary (config, company policy).

**Done when:** tests show G08 (EU share exactly 50%) and G05 (exactly 5 notifications) flagged near a boundary, and a group far from all boundaries not flagged.

---

## ☑ Step 15: Single points of failure

**Goal:** rank the sites and suppliers the portfolio depends on most.

- Per site (including key-input suppliers): groups served, how many of them HIGH, share of volume per group, whether each group has an alternative approved site at that step.
- A site is a single point of failure for a group when it holds all volume of a step with no other approved or submitted site.
- Web: ranked table and a portfolio-wide network map (sites linked to groups), click a site to open its what-if.

**Done when:** tests show S11 serving G01 and G02 and being a single point of failure for G01 only, and S28 for G01's capsule shells.

---

## ☑ Step 16: More what-if scenarios

**Goal:** test realistic disruptions beyond one site.

- Generalise `whatif.py` to a scenario of several site stops, then add: "all sites in country X stop for N months" and "demand rises by X% for N months" (for one group or all).
- Same outputs as today: affected groups, months of cover, gap, countries and tenders at risk, classes before and after.

**Decisions:** a demand surge does not change market shares or classes (it changes cover only); a country stop uses each site's country from `sites.csv`.

**Done when:** tests cover a CN stop (G01, G02, G12, G13, G16 affected through their API sites) and a 40% surge reducing cover as expected; the single-site S05 result is unchanged.

Model note: shortfall per month = normal demand x (lost share + demand increase); shares of stopped sites at the same step and material add up.

---

## ☑ Step 17: Stock and tender early warning

**Goal:** daily signals from data already loaded.

- Stock warning: months of cover below the safety-stock target (G01: 0.6 vs 2); seasonal outlook using the monthly market data (winter demand about 15% higher for some groups).
- Tender view: tender contracts per country with penalty clauses, stock obligations and end dates; renewal calendar for the next 12 months; check whether current cover meets each contractual stock obligation.
- Links to measure M-02 (early detection) in the product page.

**Decisions:** seasonal outlook = average of the same calendar months in the market data relative to the yearly average (no forecasting model); warning levels: below target = amber, below 1 month = red (config, company policy).

**Done when:** tests cover G01 flagged red, a group above target not flagged, and the stock-obligation check on G04's tenders.

---

## ☑ Step 18: Recovery options per product

**Goal:** show the fastest ways back after a disruption.

- Per group and step: registered but inactive sites with activation time, submitted sites, sites in qualification (from vulnerability mitigations and crisis-list alternatives), past mitigation codes that ended earlier shortages (ESMP vocabulary).
- Ordered by time to supply where known.

**Done when:** tests show G14's backup site (270 days) and G13's submitted site (120 days); the product page lists them.

---

## ☑ Step 19: Country view

**Goal:** everything about one Member State in one place (authorities ask per country).

- For a country: products marketed there and their classes, local market share (and where it is above 50%, like Malta for G10), national critical lists, tenders, open and past shortages notified there, months of cover for its products.

**Done when:** tests for MT (G10 at 70%) and FR (national list entry for G07); the web page works for every country in the data.

---

## ☑ Step 20: Procedure library

**Goal:** manage the company procedures (SOPs) that measures M-02 to M-04 point to.

- List procedures with version and the products that cite them.
- New version of a procedure: record it with who and when; every plan citing it gets a review trigger (R-G-7) and the "Management measures" sign-off is cleared.

**Done when:** tests show a PR01 version change flagging every group whose M-02 cites PR01.

---

## ☑ Step 21: Plan versions and review calendar

**Goal:** keep every exported plan and plan the regular reviews.

- Store each export: file, the inputs behind it (snapshot), who, when, why (request, review, change).
- Compare two versions: what changed in scores, sites, measures and history.
- Review calendar: next review date per group, aligned with the annual product quality review (R-G-6); overdue flags; a review trigger (R-G-7) brings the date forward.

**Decisions:** default review interval 12 months (config, company policy).

**Done when:** tests cover storing, comparing two G01 versions after an edit, and an overdue review.

---

## ☑ Step 22: "Request received" workflow

**Goal:** the process the regulation requires, from an authority's request to the submitted plan.

- Log a request (R-G-2): authority, country, groups, date received. The two-day deadline (R-G-3) starts.
- Checklist: export blockers, open reviews and missing sign-offs, each assigned to its owning role.
- Submit: export the plan, store it as a version (step 21) linked to the request, record when it was sent.
- Web: request list with time left, overdue in red.

**Decisions:** the deadline is two calendar days from receipt (R-G-3 says "two days"; weekends are not excluded unless the owner decides otherwise).

**Done when:** tests cover a request for G04 that stays blocked until M-02 is fixed, then submits and is stored.

Decision taken: open reviews and missing sign-offs are listed as to-dos for their owners but do not block a submission (only export blockers do), so the plan can go out within the two days.

---

## ☑ Step 23: Union list updates and batch export

**Goal:** handle new EMA list versions and many plans at once.

- Upload a new Union list XLSX: compare with the current one, list groups whose PI-1 (and final class) would change, raise review triggers; keep both versions with their references.
- Batch export: one zip of plans for a country, a class or a selection; blocked groups are listed, not exported.

**Done when:** tests with a modified Union list (one entry added, one route removed) and a batch export of all HIGH groups skipping G15.

---

## ◐ Step 24: Hardening, then publish

**Goal:** confidence before the public link.

- Boundary tests that generate many random inputs around every threshold (property-based testing).
- Browser tests of the web app clicking through every page.
- Accessibility check (keyboard, contrast, screen-reader labels).
- Then finish steps 8 and 10: deploy, add the links to the README.

**Done when:** all of the above pass in CI and the public links work.

Progress: hardening done and passing locally: 7 property-based boundary tests (Hypothesis), 24 browser tests (Playwright) over every web page, axe accessibility check (WCAG 2 AA) in light and dark mode; fixes made for contrast, keyboard access to scrollable tables, the risk-matrix ARIA role, and the "i" closing on click. All added to CI. Remaining: push (CI then runs on GitHub) and publish, which the owner has put on hold.

---

## ☑ Step 25: Sections, sub-tabs and one-screen pages

**Goal:** fewer, clearer menu entries, and every sub-tab readable without scrolling the page.

Decided with the owner (2026-11-19): four sections, each with sub-tabs.

- **Overview:** Portfolio and risk matrix · Country view · Early warnings (the product page opens from here).
- **Plans:** Authority requests · Fill in the plan · Export (single and batch) · Plans and reviews.
- **Supply chain:** Supply chain map · Single points of failure · What-if · Geo signals (step 26).
- **Data and governance:** Data quality · Edit and sign-off · Review triggers · Procedures · Union list.
- Every sub-tab fits one screen on a desktop (1440 x 900): long lists sit in small boxes that scroll on their own, with column titles kept visible. On a phone the page scrolls normally.

**Done when:** a browser test opens every sub-tab at 1440 x 900 and finds no page scrolling; all earlier tests pass.

---

## ✗ Step 26: Geo signals from public alert feeds (removed)

**Goal:** spot likely supply disruptions from events near our sites, before they become shortages.

Removed at the owner's request (2026-11-19): built and tested (GDACS and openFDA feeds matched to sites), then judged not implementable enough for this tool. Code, settings, sample feeds, site coordinates and tests were taken out; the work stays in the git history (commit 641593b) if it is ever needed again.

Decided with the owner (2026-11-19): use public structured feeds, not free-text news.

- Sources: GDACS (UN global disaster alerts: earthquakes, cyclones, floods, volcanoes, droughts, wildfires, with coordinates and affected countries) and openFDA drug enforcement (drug recalls with the manufacturer's city and country). Only public, generic requests are sent; no company or site data leaves the tool. Matching to sites happens locally.
- Sites get coordinates (city-level, public geography) through `generate_dataset.py`; the answer key must not change.
- Each event is matched to sites by distance (natural hazards) or by country and city (recalls), given an expected disruption length by type and alert level (config, company assumptions), and turned into a what-if: affected products, months of cover, shortage expected.
- Feeds are fetched on request and stored with the time fetched, so results can be reproduced and the tool works offline. Tests use fictional sample feeds in the real formats.
- These are signals for a person to judge, not predictions: fictional data cannot show how accurate they are.

**Done when:** tests show a fictional red earthquake near Zibo flagging S11 (and through it G01 and G02) with G01 shortage expected, a recall in India flagging the Indian API sites, an event far from every site ignored, and the web sub-tab working.

Decision taken after testing on the real GDACS feed: country-wide hazards (droughts) raise a regional watch, not a site stop, since a continent-wide drought alert would otherwise "stop" 20 European sites. Recalls are a quality watch on active-substance sites in the same country.

---

## ☑ Step 27: Supply chain constructor

**Goal:** model a product's supply chain, try changes safely, and see at once what they do to the scores.

Asked by the owner (2026-11-19): model the supply chain of a product, activate or deactivate suppliers, plus useful extras.

- **Drafts, not live edits:** the constructor starts from the product's current supply chain. Changes go into a draft and are re-scored immediately; the data changes only when someone clicks Apply.
- **Model:** sites per step and material (add, remove, switch active or inactive, approved or submitted, volume share, activation time); new steps; new sites; key-input suppliers (single source or not); vulnerabilities per site (add, mitigate).
- **Live result:** structural criteria with reasons (R-SC-1), supply chain risk (R-SC-3) and final class (R-FC-1), before and after; single points of failure; warnings (shares of a step not adding up to 100%, volume on an inactive or only submitted site, no finished-product site); the map of the draft; a what-if on the draft (a site stops for N months).
- **Helpers:** spread a step's volume evenly or in proportion when a site is switched off.
- **Drafts are kept** by name per product, compared with the current data, and applied later.
- **Apply** writes the changes through the validated path: logged with who and when, and the "Supply chain map" sign-off of every affected product is cleared.

**Decisions:** shares of a step and material must add up to 100% within 0.5 points (config, company policy); warnings never block saving a draft; Apply is refused while a draft has errors (no finished-product site, unknown site).

**Done when:** tests show that removing S11 from G02 makes SC-C1 apply (two amoxicillin API sites left) while only switching it off does not (inactive registered sites still count, R-SC-1); adding a third G01 API source in another country removing SC-C1 and SC-C2 for the API; a draft saved, compared and applied with history and sign-off reset; the web sub-tab fits one screen.

---

## ☑ Step 28: Build a new dataset in the app

**Goal:** start a new company from nothing and enter its data in the web app, without preparing CSV files.

Asked by the owner (2026-11-19): make it possible to create another dataset. Decided with the owner: start empty and build it in the app (not a copy of Alpenrose, not a CSV upload).

- **New dataset:** a name and who creates it; it starts with every table empty and becomes the selected dataset.
- **Company data sub-tab** (Data and governance): every table in fill-in order, in five stages (company and sites, products, supply chain, market and history, plan content), with its row count. Each table shows its rows and a form to add one: required identifier fields marked, a dropdown for fixed values (steps, measure codes, ESMP root causes and event statuses from SPP_REQUIREMENTS.md sections 6, 7 and 9, Y/N) and for links to other tables (a product's group, a supply link's site), and a plain description of every column. Supply chains can also be modelled in the constructor (step 27).
- **Checks:** values are validated by column type as in editing; identifiers are required and may not repeat; a row that other rows still point to (a site in a supply chain, a group with products) cannot be deleted. Every added or deleted row is logged with who and when, and clears the sign-offs of the sections that use it.
- Tables without rows are empty, not missing, so a half-built company is scored with what it has; the data quality and completeness checks show what is still missing.

**Decisions:** the column list of each table is fixed in the code and checked against the Alpenrose files; values the rules depend on are dropdowns, other codes stay free text with a description.

**Done when:** tests show an empty dataset scored with no groups and no errors, a small company built row by row scored (in scope, 10% EU share), wrong values and duplicate identifiers refused, deletion refused while a row is in use, sign-offs cleared by an added row; the browser test creates a dataset, adds a group and a product and sees it in the portfolio; the sub-tab fits one screen.

---

## ☑ Step 29: Training tour on first opening

**Goal:** people new to SPPs and to the tool learn where everything is the first time they open it.

Asked by the owner (2026-11-20): a training tour when the app is opened for the first time.

- Opens by itself on the first visit in a browser; "Take the tour" at the bottom of the sidebar starts it again at any time.
- Twelve steps: what the tool is for, the four sections, sub-tabs, the settings (dataset, assessment date, your name), the portfolio, the "i" icons, the risk matrix, authority requests (two-day deadline, R-G-3), filling in and exporting, the supply chain constructor, company data, and how to retake it.
- Each step opens its page and highlights one part of it; the rest of the screen is dimmed. If that part is not there (an empty dataset has no portfolio table), the step shows in the middle.
- Next, Back, Skip; arrow keys and Escape work; the step is announced to screen readers.
- Remembered per browser (local storage), like the other settings; the tour texts are in the web app, the rule explanations stay in the "i" icons.

**Done when:** a browser test on a first visit sees the tour, walks through every step across the pages and does not see it again after finishing; skipping closes it and the sidebar button reopens it; the open tour passes the accessibility check; all earlier tests pass.

---

## ☑ Step 30: Paste or upload many rows

**Goal:** enter large tables (thousands of market volume rows) without typing them one by one.

Asked by the owner (2026-11-20), with steps 31 to 39: the list of usability and tool improvements.

- In Company data, "Add many rows": paste rows copied from Excel (tab-separated) or choose a CSV file (comma or semicolon). The first line names the columns, in any order; missing columns are left empty.
- "Check" shows every line's result first: OK, or the problem (wrong type, missing identifier, a row that already exists, a repeat within the paste, too many values). Nothing is written until "Add".
- "Add" writes only the lines without problems, logged as one change (so it can be undone as a whole, step 35), and clears the sign-offs of the sections that use the table.

**Done when:** tests show tab, comma and semicolon text read by header, each problem reported on its line, a preview writing nothing, and the good rows added as one logged change with the sign-off cleared; a browser test pastes three rows and adds the two good ones.

---

## ☑ Step 31: My tasks

**Goal:** one list of what needs doing, for people who open the tool once a week.

- A "My tasks" sub-tab in Overview gathers what the other screens already work out, most urgent first:
  - **urgent:** open authority requests (two-day deadline, R-G-3), stock below one month;
  - **soon:** stock below target, open review decisions (step 12), plan reviews overdue or due because the data changed (R-G-6, R-G-7);
  - **to do:** plans whose export is blocked (R-G-8, R-MM-1) with the first reason, plan reviews due soon or with no plan stored, missing sign-offs.
- Choosing a role shows that role's sign-offs (the owner roles in `config/rules.yaml`) plus the tasks anyone can do; the choice is remembered. Each task links to the page where it is done.
- Nothing new is calculated: no new thresholds.

**Done when:** tests show every kind gathered and ordered, finished items (decided, submitted, signed, stock ok) left out, the role filter, and on Alpenrose G01's low stock as the first task; the sub-tab fits one screen.

---

## ☑ Step 32: Manage datasets

**Goal:** keep datasets tidy and move them between computers.

- A "Datasets" sub-tab in Data and governance lists every dataset with: select, rename, copy, download as CSV files (a zip, laid out like `data/alpenrose`), and delete.
- New datasets: empty (step 28), or imported from CSV files (one file per table, the same layout); a downloaded dataset imports back unchanged.
- A copy keeps the data, sign-offs and review decisions, so it can serve as a scenario (compared in step 38); history, stored plans, requests and drafts stay with the original.
- Delete removes the dataset and everything stored with it; the name must be typed to confirm. If the selected dataset is gone, the first one is selected. The Alpenrose demo is imported again at start-up if no dataset has its name.

**Done when:** tests show renaming unique and logged, a copy scored the same and changed independently, delete removing everything of that dataset only, a downloaded dataset importing back to the same data; a browser test copies, renames, imports and deletes with confirmation.

---

## ☑ Step 33: Search everywhere

**Goal:** jump to any product, site or page without knowing where it lives.

- Ctrl+K (Cmd+K on a Mac) anywhere, or "Search" at the top of the sidebar, opens a search box.
- It finds pages (by sub-tab and section name), product groups (ID, substance, form, ATC, route), products (ID, trade name, RIM code, MA number), sites (ID, name, city, country and the other names used for them in ERP, QMS or procurement), countries where products are sold, procedures and shortage events. Every word must match, in any order; an exact ID comes first.
- Each result opens where it is shown: a group's product page, a site's what-if, a country's view.
- The training tour has a step for it (now 13 steps).

**Done when:** tests show a substance finding its groups and products, exact IDs first, a site found by its alias with the groups that use it, every word required; a browser test opens the box with Ctrl+K, finds S05 by "LSB Bergamo" and opens its what-if, and the box passes the accessibility check.

---

## ☑ Step 34: Edit rows in place

**Goal:** change a row where it is shown, with all its fields visible, instead of one value at a time on another tab.

- In Company data each row has "Edit": a form with every column (also those not shown in the table), with the same dropdowns and descriptions as when adding. Identifying fields are shown but cannot change (delete and re-add instead).
- All changed values are checked first; if one is wrong, none is saved. Each saved value is logged on its own (so each can be undone, step 35) and clears the sign-offs of the sections that use the table.
- "Edit a value" in Edit and sign-off stays for single changes.

**Done when:** tests show a wrong value stopping the whole save, identifiers refused, and two changed values logged separately with the sign-off cleared; a browser test edits two fields of a product.

---

## ☑ Step 35: Undo a change

**Goal:** put a mistake right in one click, without losing the audit trail.

- In Edit and sign-off → Change history, changes that can be reversed have "Undo": edited values, added rows, deleted rows (the whole row is kept in the history from step 30 on), rows added together from a paste (step 30), and dataset renames.
- Undo makes the opposite change, logged with the user's name like any other (so it can itself be reversed), and marks the original as undone.
- Refused when the value has changed again since (undo the later change first), when a row to remove is still used, or for imports, sign-offs, review decisions and applied supply chain drafts.
- Sign-offs cleared by the original change stay cleared: the data changed twice, so the section is checked again.

**Done when:** tests show an edit, an added row, a deleted row, a pasted block and a rename undone and logged, a second undo refused, undo refused after a later change or while a row is used, imports not undoable; a browser test undoes an added row.

---

## ☑ Step 36: First-plan checklist

**Goal:** show someone building a product's first plan what to do next.

- A "Checklist" sub-tab in Plans: for one product group, the steps in order, each done, to do or not needed, with a link to where it is done: products and scope (R-G-1); every product linked to a known MAH; finished-product and active substance sites; market volumes (R-PI-2); each plan section (the completeness meter, step 13); an open review case, if any; sign-offs; whatever still blocks the export (R-G-8, R-MM-1).
- The first step still to do is marked "next". An out-of-scope group stops after the scope step: no SPP needed.
- Links into Company data open the right table.
- Found while testing: a CSV file that leaves columns out made loading fail; missing columns now count as empty.

**Done when:** tests show G04's next step being its management measures (M-02) and its export blocked, a new group with most steps to do, an out-of-scope group stopping at the scope step, and an import with columns left out loading and scoring; a browser test follows G04's next step to the plan form.

---

## ☑ Step 37: Evidence pack for an inspection

**Goal:** answer an auditor's "show me how this plan was made" with one file.

- On the Export page, "Download evidence pack" gives a zip for the chosen product group:
  - the plan in EMA's template (Word and PDF), or `export_blocked.txt` with what blocks it (R-G-8, R-MM-1);
  - `scores_and_reasons.csv`: every score with its rule, source and the inputs used (the "why");
  - `signoffs.csv`, `review_decisions.csv` (every decision, with reasons), `plan_versions.csv`, `authority_requests.csv`;
  - `change_history.csv`: the changes to the data the plan uses: the group, its products, its sites (supply chain and key inputs), its MAH and its procedures, plus sign-offs naming the group;
  - `README.txt`: what is inside, the dataset, the assessment date, who generated it and when.

**Done when:** tests show the related IDs and changes picked correctly (another group's site left out), and the pack for G01 holding the plan, the reasons with R-G-1 to R-FC-1 and a site edit, while G04's pack explains the block; a browser test downloads it from the Export page.

---

## ☑ Step 38: Compare datasets

**Goal:** see what a scenario changes before deciding on it: copy the data (step 32), change the copy, compare.

- A "Compare" sub-tab in Overview: choose dataset A and B. Each product group shows its final class in A and B (flagged when it changed), supply risk A → B and the number of differences; groups in only one dataset are marked.
- Clicking a group lists its differences: scores and criteria, market share, sites, management measures, procedures and shortages, using the same comparison as stored plan versions (step 21).

**Done when:** tests show a copy with no differences, a copy without S11 for G02 showing only G02's differences (the site and SC-C1, R-SC-1), and groups present in only one dataset; a browser test compares such a copy.

---

## ☑ Step 39: Speed test at real-company size

**Goal:** know the tool stays usable with a real portfolio before publishing it.

- `python scripts/benchmark.py` builds a fictional portfolio of 525 product groups (the Alpenrose groups copied 25 times with new IDs, sharing sites, MAHs and procedures; about 100,000 market-volume rows), loads it into a throwaway in-memory API and times what a user waits for. Nothing touches your database.
- Found and fixed: scoring read the whole market-volume table once per product group. Rows are now indexed by group once (`Dataset.rows_for_group`), with identical results.

| At 525 groups | Before | After |
| --- | --- | --- |
| Portfolio, first load | 2.8 s | 1.0 s |
| Portfolio after an edit (all scores again) | 3.6 s | 1.0 s |
| What-if: one site stops | 2.0 s | 0.3 s |
| Search | 0.8 s | instant (uses the loaded data) |
| My tasks · product page · export (Word) · edit | | 0.3 s · instant · 0.1 s · instant |

Importing the 525-group CSV files takes about 3 s, once.

**Done when:** a test scores 525 groups within a generous limit and finds every copy scored exactly like its original; the answer key and all earlier tests pass unchanged.

---

## ☑ Usability session script

Not code: `docs/USABILITY_TEST.md` is a ready-to-run 30-minute session with one colleague at a time (setup on a dataset copy, what to say, eight tasks taken from real work with what to watch for, closing questions, a note sheet, and how to turn the notes into a plan step).

---

## ☑ Step 40: Supplier confirmations

**Goal:** keep supplier data current by having each supplier confirm it from time to time.

Asked by the owner (2026-11-20): suppliers confirm their supply metrics; an automatic e-mail reminder goes to the supplier's contact person, who fills in the data, and the company's data is updated. Decided with the owner: answers wait for review before they change the data.

- **Contacts:** a new table `supplier_contacts` (site, name, e-mail, phone, own interval), made by `generate_dataset.py` for every external site of Alpenrose (fictional names, `.example` addresses that can never receive mail). The answer key is unchanged.
- **Schedule (company policy, config `supplier_confirmations`):** every 90 days per supplier (a contact may set its own), 14 days to answer, a reminder every 7 days up to 2, personal links valid 30 days. While a dataset's programme is switched on, the API checks every hour and sends what is due; "Send what is due now" and "Ask now" do it at once.
- **E-mails:** every message is kept in an Outbox readable in the app. Nothing leaves the tool unless a company sets a mail server (`SPP_SMTP_*` environment variables); the demo has none.
- **The supplier's page** (`/supplier/<link>`, no sign-in, nothing else visible): site details and GMP status; each material it supplies us, whether it supplies it now and days to restart; planned interruptions (dates, ESMP root cause); open issues at its site (status, mitigation) and a new one; contact details. "Nothing has changed: confirm" is one click. A link works once.
- **Review:** every difference becomes a proposal in "Answers to review"; accept one, all from an answer, or reject. Accepted changes go through the normal path: logged under the reviewer's name "from supplier S11, <name>", sign-offs cleared, scores recalculated. A planned interruption becomes a "Potential" shortage event for each product the site supplies. Answers and overdue suppliers appear in My tasks.

**Done when:** tests show the schedule (new, reminder, expiry, own interval), the form listing S11's two amoxicillin supplies and its open issue V01 (named by an alias), an unchanged answer proposing nothing, each kind of difference proposed, a round of 28 requests then 28 reminders kept in the Outbox, accept and reject logged with the sign-off cleared, a second answer refused; browser tests: a supplier reports an interruption through its link and the company accepts it.

---

## ☑ Step 41: Sign-in window with "I'm here to test"

**Goal:** opening the site shows a sign-in window; testers get in with one click and no credentials.

- The window offers "I'm here to test" (no account or password; the name in the sidebar becomes "Test user" if empty) and a disabled "Sign in with your company account", which stays planned; step 52 added sign-in as a demo person with roles.
- The choice is remembered in the browser; "Sign out" in the sidebar shows the window again. The training tour starts after signing in.
- Supplier links open without the window and without the company menu.

**Done when:** a browser test as a brand-new visitor sees only the window (accessibility check included), gets in with "I'm here to test", sees the tour, stays signed in after a reload and is back at the window after "Sign out"; a supplier link opens without signing in.

---

## ☑ Step 42: Dashboard as the first page

**Goal:** the first page shows only what matters, once.

Asked by the owner (2026-11-20).

- **Filters, each shown once:** In scope / Out of scope (with counts); when in scope, the classes HIGH, MEDIUM, LOW (with counts) can be switched on and off; a country filter. The "needs review" and "export blocked" tiles are gone from this page (still in My tasks, the product page and Export).
- **Table:** the group ID with a small white warning flag when the product is near a threshold; hovering or tabbing to it says which small change would move which score, and the final class if it moves (step 14, no new rule). The active substance in bold, its form underneath in small italics. The final class as a large badge with "patient impact × supply risk" underneath; the separate patient, supply and review columns are gone. Share, notifications, completeness, issues and data gaps stay, narrower. With a country chosen, the share column shows that country's R-PI-2 share (EU countries only, Q11). Out of scope shows why no SPP is needed.
- **Risk matrix:** a heat map: each cell shows only its count, shaded by that count and coloured by the final class it gives (matrix M), so it stays readable with thousands of products. Clicking a cell filters the table.
- **My tasks** (step 31): urgent, soon and to-do counts and the most urgent items, with a link to all.
- **Supplier answers** (step 40): every supplier with its status or changes to review, sorted unanswered first, to review first, or by site.
- The sub-tab is now called "Dashboard"; it still fits one screen.

**Done when:** tests show the per-country shares and the near-threshold reasons with what they move (G05: one more notification moves supply risk MEDIUM → HIGH), and changes to review counted per supplier; a browser test uses the scope and class filters, the PT share, the flag's hover text, a matrix cell, the out-of-scope view, tasks and supplier sorting; all pages still pass the accessibility and one-screen checks.

---

## ☑ Step 43: Plain words, short explanations and a compendium

**Goal:** people see plain words while working; rule codes and EMA references are there for whoever wants to check.

Asked by the owner (2026-11-20).

- **No codes on screen:** rule IDs (R-PI-1 and so on), criteria codes (SC-C1 to SC-C4), open-question numbers and EMA document numbers are replaced by plain names in every page and in the API's messages (export blockers, checklist steps, reasons, review texts). Each score's "why" shows the rule's plain name. The IDs stay in the code, the tests and the requirements, and in the evidence pack (with a new "rule name" column), for traceability.
- **Short "i" texts:** every explanation has a short version (at most 160 characters) for the hover, with the decisive facts and numbers from the settings. The full text is kept for the compendium.
- **"Learn more":** each hover links to its term on the new **Compendium** page (Data and governance), which shows the full explanation and what it is based on, in words: the rule's plain name with its ID, and the EMA document's title, number and section. Terms are searchable.
- The exported plan for authorities keeps EMA's own references where the template needs them; internal codes are gone from it too.
- Found while doing this: the request checklist routed a missing supply chain map by its field code; it now goes to Supply Chain by its words.

**Done when:** tests show no codes in any title, short or full text, short texts at most 160 characters, readable sources naming rule and document, the supply chain map blocker going to Supply Chain; a browser test finds no rule code or EMA number on the main pages and follows "Learn more" from the final class to its compendium entry.

---

## ☑ Step 44: Suppliers' own sources (sub-tier)

**Goal:** see the risks behind your direct suppliers: who supplies their intermediates and starting materials.

Asked by the owner (2026-11-20), with steps 45 and 46: the three biggest supply chain gaps against risk platforms such as Resilinc, Exiger or Everstream.

- **Data:** a new table `sub_tier_sources` (site, material it supplies us, input, kind, source company, city, country, single source, confirmed on), filled by `generate_dataset.py` with fictional companies; the answer key is unchanged. Editing it clears the "Supply chain map" sign-off.
- **Collected through the supplier portal** (step 40): each supplier sees its sources, corrects them, marks one as no longer used or adds a new one; every change waits for review like the rest.
- **Analysis (company analysis, never a change to EMA's scores):** a *hidden single source* when every site of a material depends on the same company for an input (a first tier that looks diversified still has one point of failure); a *shared source* when two or more, but not all, do; sub-suppliers ranked by the HIGH products, then all products, they serve; which supplies have no known sources yet. Company names are matched whatever the spelling (case, spaces).
- **Sub-tier** sub-tab in Supply chain.

**Done when:** tests show G02's three amoxicillin API sites hiding one 6-APA maker (while EMA's site count, and so its score, is unchanged), G16's heparin sites sharing one crude source, G15's paracetamol a shared source, the 6-APA maker ranked first, coverage counted per site and material, spelling ignored, and a supplier's removal, correction and new source proposed and accepted; a browser test sees the G02 finding and a supplier adds a source through its link.

---

## ☑ Step 45: Regulatory lead times in scenarios

**Goal:** scenarios say when a change really protects supply, not only when it improves a score.

- A site helps only once it may supply: a registered site that is switched off needs its activation time (recorded, else 3 months); a site submitted for approval needs the rest of the assessment (6 months, or the recorded time if longer); a site not in the marketing authorisation needs qualification, stability data and a variation (per step: 12 months for an active substance, 18 for finished-product manufacturing, 4 for secondary packaging, and so on). These are **company estimates** in `config/rules.yaml` (`regulatory_lead_times`), not EMA numbers.
- **Constructor:** the result lists each new, submitted or switched-on site with its time and the date it could supply, and notes that the scores already count these sites, as EMA does.
- **Recovery options:** where a step has no other registered site, "qualify a new site" appears with its estimated time, so the slowest way back is visible too.
- Used by the stress test (step 46) as the time to recover where no backup exists.

**Done when:** tests show the time for each kind of site, a new API site in a G01 draft available after 12 months, switching on G14's registered S05 needing its 270 recorded days, the constructor result carrying the timeline, and recovery offering a new site for G01's single API source; a browser test adds a site in the constructor and sees "new site, about 12 months".

---

## ☑ Step 46: Stock outlook and stress test

**Goal:** see a shortage coming from the plan, and know which site would hurt most if it stopped and for how long.

- **Data:** a new table `supply_plan` (product group, month, planned units, production / purchase order / transfer, planned / confirmed, note), made by `generate_dataset.py` with its own random generator so no existing number changes. Planted: G01's next API delivery slipped two months; G12 is planned slightly below demand.
- **Stock outlook** (a tab on each product page): 12 months from the assessment date: planned receipts, demand (average monthly demand shaped by the product's seasonal pattern, step 17), stock and months of cover. Unmet demand is shown as units short and not carried forward. A projected stock-out becomes a task, urgent within 3 months (settings `projection`).
- **Stress test** (Supply chain): every site that supplies a product now is stopped in turn. *Time to survive*: months until stock runs out with the planned receipts cut by the site's share. *Time to recover*: the fastest registered backup (switched off or submitted, its activation time) or a new site (regulatory lead times, step 45). A gap is expected when recovery takes longer than survival; units short is what the projection cannot supply in 12 months. Sites are ranked by the HIGH products, then all products, they would leave short. Other active sites are assumed to keep their volume, as in the what-if. No prices, so units rather than revenue.
- Company planning, not an EMA rule: no score changes.

**Done when:** tests show G01 running out in December 2026 until the delayed March batch, G12 below target without running out, a product without stock data skipped, a site stop cutting receipts only while it lasts, S16 ranked first with four HIGH products short, S11's G01 recovery as a new API site in 12 months, G14's way back through its registered S05 (270 days), and a projected stock-out as an urgent task; browser tests see G01's outlook and the stress test ranking.

---

## ☑ Step 47: Import inbox for system exports

**Goal:** keep the data current from the company's own systems without retyping and without live connections.

Asked by the owner (2026-11-20), with steps 48 to 54: the remaining gaps. Decided with the owner: local stand-ins for anything that would need outside services (no live ERP/regulatory connections, no outside risk feeds, no AI assistant); the roles proposal is built with the recommended choices.

- **Profiles:** which table a file fills and where each column comes from: a file column, optionally translated by a lookup (an ERP material code to its product group through the ERP material map and products; a site's other name to its site ID), or a fixed value. Two templates: an ERP stock report (into stock positions) and a regulatory-system product export (into products). Mode "update" adds and changes rows; "mirror" also removes rows the file no longer has.
- **Receiving files:** upload in the web app, or a watched folder (`SPP_INBOX_DIR/<dataset id>/`, files named after the profile's prefix) that the API's timer checks; picked-up files move to `processed/`.
- **Preview before anything changes:** per row add, change (each field old → new), same, remove or problem (an ERP code that is retired, has no product code or is unknown). Several file rows for one table row are added up for quantities (units); targets keep the larger value. Months of cover is derived for stock when the file has none. Only mapped columns are compared and changed.
- **Apply:** rows with problems are left out; new rows are added as one block, each changed value is logged on its own (all undoable, step 35), under the name of the person applying "(import <file>)".
- Sample exports in `data/alpenrose/samples/` (made by `generate_dataset.py`; ERP plant code AT01 added as an alias of the warehouse S30).

**Done when:** tests show the semicolon export read, ERP codes translated with the three planted problems explained, two materials of G01 added up while its target is not, the regulatory export changing only P03 (Finland added), a profile that cannot read a file saying why, mirror mode removing rows, applying logged and undoable, new rows added, and the watched folder taking a file in; a browser test previews and applies the ERP report.

---

## ☑ Step 48: Risk-event register

**Goal:** see what a disruption in the world would do to supply, from events the company records itself (no outside feeds, owner's decision).

- **Data:** a new table `risk_events` (ID, title, kind, country, city, site IDs, start, expected end, severity, source, status watching / active / closed, notes), entered in Company data or pasted from a spreadsheet; fictional examples from `generate_dataset.py` (an import alert on S13 for six months, a typhoon warning near Hangzhou, port congestion in the Netherlands, a closed outage).
- **Matching:** the sites an event names; if none, the sites in its city; if no city, every site in its country.
- **Effect:** for each product a hit site supplies, the stress test (step 46) gives the share lost, how long stock lasts and how long a backup takes. Supply is back when the event ends or the backup is ready, whichever is first; a shortage is expected if stock runs out before that or the stock outlook cannot meet demand meanwhile (a partly stopped month cuts receipts in proportion).
- **Risk events** sub-tab in Supply chain; an open event with an expected shortage becomes a task (urgent when active, soon when watched).

**Done when:** tests show matching by named site, city and country, the S13 import alert leaving G04 short and listed first, closed and short events without effect, a long event waiting for a new site instead, and the urgent task; a browser test sees RE02 first and RE01 matched by city.

---

## ☑ Step 49: Supplier documents with expiry

**Goal:** know which suppliers hold the certificates and agreements they must, and which are about to lapse.

- **Data:** a new table `supplier_documents` (site, kind, reference, issued, valid until, issued by, note) from `generate_dataset.py`, fictional; the file behind a document (a scanned certificate) is kept in the database, up to 5 MB.
- **Required documents (company policy, settings `supplier_documents`):** GMP certificate and quality agreement for contract manufacturers and suppliers, GDP certificate and quality agreement for logistics partners. Each is valid, expiring (within 60 days), expired or missing; the longest-lasting one counts, so a renewal replaces the old certificate. Planted: S13 has no quality agreement, S31's GMP certificate expired, S11's expires on 31 Dec 2026.
- **Suppliers send documents through their confirmation link** (step 40), file included; you accept them like any other change. You can also add them on the Suppliers page, Documents tab, where each file can be downloaded.
- Problems become tasks for Quality Assurance (expired: soon; missing or expiring: to do).

**Done when:** tests show the four planted cases, own plants not asked, a renewal replacing an expired certificate, a supplier's upload accepted with its file downloadable, a company upload, files over the limit refused, and the tasks; a browser test follows S13's quality agreement from missing to on file.

---

## ☑ Step 50: Alerts and watchlists

**Goal:** people hear about what concerns them without opening the tool.

- **Watchlist per person** (Overview → Alerts): name, e-mail, a role (their sign-offs plus the tasks for anyone, as in My tasks), optional products and kinds of task, the lowest priority (urgent only, soon and urgent, everything), daily or weekly.
- **Digest:** only tasks that were not in the previous digest, each with a link to where it is done; a task that went away and comes back counts as new again; nothing is sent when nothing is new. A product filter keeps that product's tasks; tasks about no product (requests, suppliers, risk events) stay only when their kind is chosen.
- The API's timer sends the digests that are due; "Send now" sends one at once. Digests go to the outbox; a company mail server, if set up, also sends them (step 40). My tasks and the digests share one task calculation.

**Done when:** tests show the role, priority, product and kind filters, only new tasks in a digest, daily and weekly timing, the e-mail text, and through the API a preview, a sent digest in the outbox and nothing new the second time; a browser test saves a watchlist, previews, sends and sees nothing new.

---

## ☑ Step 51: Trends and delivery performance

**Goal:** see whether supply is getting better or worse, and how risk classes have moved.

- **Data:** a new table `deliveries` (product group, country, month, ordered, delivered, on time in full, backordered units) from `generate_dataset.py` with its own random generator. Planted: G01 delivered short during its 2025 sea-freight shortage and in the last two months; G12 for the last four.
- **Delivery performance** (Overview → Trends): fill rate (delivered / ordered), on time in full and backorders per month, and per product the last 3 months against the 3 before, lowest fill rate first.
- **Class history:** EMA's rules rerun at each of the last 12 month-ends, on the shortage data as it was known then (shortages already started, notifications already sent, an end date only once passed), so a class moves when a notification starts counting or the market share window moves. Alpenrose: G12 moved from MEDIUM to HIGH in December 2025. Reviewer decisions are not applied to past months.
- **Charts:** a single-series line for rates (narrow range) and bars from zero for backorders, with the value of the hovered or focused month, and the numbers as a table.

**Done when:** tests show monthly fill rate, on time in full and backorders adding up, G01 and G12 worst, the month-ends, the history ending at the answer key's totals, one extra notification moving G03 from LOW to MEDIUM in the month it starts counting, and the endpoint; browser tests check the page, its accessibility in light and dark mode and one-screen fit.

## ☑ Step 52: Roles and demo sign-in

**Goal:** each person changes only what their role allows, as approved in `docs/PROPOSAL_ROLES_CRISIS_NOTIFICATIONS.md` (R-RO-1 to R-RO-9; company policy, not an EMA rule).

- **Roles** (`roles.py`, `config/rules.yaml` → `roles`): Regulatory Affairs, Commercial Excellence, Supply Chain and Quality Assurance change their own tables and sign off their own section; the Reviewer decides open cases; the SPP coordinator logs authority requests; Senior management acknowledges the yearly oversight summary; the Administrator manages people, datasets and the Union list but changes no company data; a Viewer only looks. A person may hold several roles.
- **Demo sign-in:** the sign-in window lists eight fictional people with their roles, besides "I'm here to test" (every role but Viewer, editable name). Company single sign-on stays planned. The web app sends the person with every call; the API checks every change (`api/access.py`): the role, that the change carries the signed-in name, and four eyes on sign-offs (nobody signs off a section only they changed since its last sign-off). Calls without sign-in (tests, scripts, Streamlit on your own machine) stay trusted unless `SPP_REQUIRE_SIGN_IN=true`.
- **People and roles** (Data and governance): who holds which role; the Administrator ticks roles and adds people, every change logged.
- **Oversight** (Overview): products by class, open decisions, plans due, blocked exports, urgent tasks and shortages in 12 months; Senior management records their review, and a task appears when the last one is over 12 months old.

**Done when:** tests show each role allowed and refused, the name check, four eyes, the Administrator managing people (logged), the test user, unsigned calls trusted and the oversight summary and its task; browser tests sign in as a person, see their roles, are refused in plain words and record the oversight review.

## ☑ Step 53: Crisis actions and deadlines

**Goal:** when EMA or the MSSG launches a crisis or preparedness action, every deadline counts down where everyone sees it, and nothing is assumed that the request does not say (R-CR-1 to R-CR-8 in `docs/PROPOSAL_ROLES_CRISIS_NOTIFICATIONS.md`, approved with the recommended choices).

- **Data:** three new tables (`crisis_actions`, `crisis_deadlines`, `crisis_submissions`, Company data → 6. Crisis actions). Times are stored in UTC and shown in Brussels time. Alpenrose has one fictional action, CA01 (respiratory season 2026, G15), with a weekly ESMP update due 20 Nov at 10:00 and a forecast due 27 Nov; the answer key is unchanged.
- **Clocks** (`crisis.py`, `config/rules.yaml` → `crisis`): PMS master data within 2 weeks of launch (end of day, Brussels); forecasts for 6 months from the announced start month; every other deadline and update interval only from the request, and an action without one is flagged "deadline not recorded" instead of given a default. Repeating deadlines move on with each submission; each submission keeps who sent what, when, and whether on time.
- **Products in scope** (listed, or matched by ATC code and route) need the crisis-list block CL-01 to CL-05 before export; recording an action gives each of them a row to fill. A stock warning or ongoing shortage of one becomes an "report to EMA immediately" task. A "crisis" badge shows on the dashboard and the product page.
- **Crisis board** (Plans → Crisis board): one table of deadlines per action with status and time left (red within 24 hours or overdue), "Record as sent", what each product still lacks, forms to record an action and enter a deadline, and **rehearsal**: a copy of the dataset with a fictional public health emergency on the first three HIGH products and a request due in 2 days. Deadlines are urgent tasks in My tasks; only the SPP coordinator records actions, deadlines and submissions.

**Done when:** tests show matching by list and ATC code and route, the 2-week PMS clock in Brussels time, a missing deadline flagged not defaulted, in-scope products needing CL-01 to CL-05 (and not once the action is closed), the 6 forecast months, immediate-report tasks, on-time, late and repeating submissions, UTC and Brussels time in summer and winter, the API board, badge and tasks, the SPP coordinator alone recording actions, and a rehearsal on a copy passing end to end; a browser test records G15's update and sees the next one a week later.

## ☑ Step 54: Notification assistant

**Goal:** know when each authority must be told, and have the notification drafted from data the tool already holds; a person sends it (R-NT-1 to R-NT-8 in `docs/PROPOSAL_ROLES_CRISIS_NOTIFICATIONS.md`, approved with the recommended choices).

- **Data:** `market_actions` (D7: planned cessations, suspensions and withdrawals per product and country) and `national_notification_rules` (D6: authority, portal, any national notice period, its legal source, who verified it and when), in Company data → 7. Notifications; `shortage_notifications` gains the authority's reference. Alpenrose has three fictional market actions (one overdue, one due 30 Nov, one later). The national table names each authority only: no national period ships without a source and a person's verification, so the EU rule applies. The answer key is unchanged.
- **Clocks** (`notifications.py`, `config/rules.yaml` → `notification_assistant`): 2 months before a cessation, suspension or withdrawal today; 12 or 6 months under the new Regulation, switched off until its application date is set (D5). A verified national period is used when it is longer. Under the new Regulation, a cessation of a product on the Union list first needs a statement offering a transfer of the marketing authorisation or a letter of access.
- **What it finds:** open shortages not yet notified to every impacted authority (EMA too for centrally authorised products), whatever alternatives exist; updates while a notified shortage is open; a resumption notice when one ended in the last 30 days; red stock as a question "is this a shortage to notify?". All become tasks in My tasks.
- **Drafts:** one per authority, filled from products, pack sizes, the event, market share, stock, measure M-01, other notifications and the MAH's single point of contact; alternatives are typed by a person. Minimum fields must be filled or marked "not yet known" before it is ready. Download as Word or as a field list (CSV) for a portal or ESMP. "Record as sent" adds the notification with its date and reference, which then counts for the supply-risk notification rule as usual.
- **To check:** EMA/674304/2018 Annex 1 marks the minimum fields, but it is not in `docs/sources/`; the list in config follows the proposal and should be checked against the Annex. A PDF draft and the "only active site removed" trigger are not built.

**Done when:** tests show the 2-month clock with its source, the 12- and 6-month clocks only once switched on, national periods only when verified, every impacted country and EMA listed and never removed for alternatives, minimum fields checked and "not yet known", updates and resumption follow-ups, the transfer statement under the new Regulation, the Word and CSV files, recording a notification adding one to the count and refused for a role that may not; a browser test drafts SH19 for BfArM and records it.

---

## Parked: needs requirements first

These need rules that `SPP_REQUIREMENTS.md` does not define. They can be planned once the owner adds the requirements:

A proposal for all three, with sources and decisions to take, is in `docs/PROPOSAL_ROLES_CRISIS_NOTIFICATIONS.md` (20 November 2026), built as steps 52 to 54 (approved 20 Nov 2026 with the recommended choices). All three are done.

- ~~**Notification assistant**~~: done as step 54.
- ~~**Crisis-mode deadlines**~~: done as step 53.
- ~~**Sign-in and roles in the web app**~~: done as step 52 with a demo sign-in; company single sign-on still needs a choice of identity provider.

