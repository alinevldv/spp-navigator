# SPP Navigator

[![CI](https://github.com/alinevldv/spp-navigator/actions/workflows/ci.yml/badge.svg)](https://github.com/alinevldv/spp-navigator/actions/workflows/ci.yml)

**Prototype.** Helps pharmaceutical companies prepare the Shortage Prevention Plans that the new EU pharmaceutical legislation will require for every prescription medicine (Article 117, expected to apply from mid-2027).

When a regulator asks for a plan, the company has two days to send it. The data it needs is spread across regulatory, manufacturing, quality, commercial and supply teams. SPP Navigator joins that data, applies EMA's scoring rules ([EMA/160238/2026](https://www.ema.europa.eu/en/documents/regulatory-procedural-guideline/guidance-industry-implementing-shortage-prevention-plans-spp_en.pdf)), shows why each product scored as it did, lists what is missing, and exports the plan in EMA's template structure in under a second.

> All company data in this repository is fictional (Alpenrose Pharma). Not for regulatory use.

**Live demo:** <https://alinevldv.github.io/spp-navigator/> (runs in your own browser; the first visit downloads about 20 MB).
**Sample output:** [SPP for G01 Amoxicillin, PDF](docs/examples/SPP_G01_2026-11-19.pdf) · [Word](docs/examples/SPP_G01_2026-11-19.docx)

| Portfolio | Why a product scored as it did |
| --- | --- |
| ![Portfolio page](docs/screenshots/portfolio.jpg) | ![Product page](docs/screenshots/product.jpg) |
| **Supply chain map** | **What-if: a site stops for 6 months** |
| ![Supply chain map](docs/screenshots/supply_map.jpg) | ![What-if page](docs/screenshots/what_if.jpg) |

## What it does

1. **Scores every medicine** with EMA's rules: patient impact (Union list, national lists, market share by Member State), supply chain risk (structural criteria, counted shortage notifications), and the final class from EMA's combination matrix.
2. **Shows why.** Each score is displayed as rule | inputs | result, with the EMA reference. That is what companies in EMA's pilot asked for.
3. **Lists what is missing and blocks export** until each required field is filled or justified (R-G-8), and tracks sign-off by section and owner role.
4. **Exports the plan** as Word and PDF, following EMA's template section by section, with the supply chain map and 3 years of shortage history.
5. **Keeps plans current:** compares two data versions and flags the plans that need updating (R-G-7), and runs "site X stops for N months" scenarios with months of stock cover and tender contracts at risk.

In the web app (the main interface) it also:

- **Runs the request process (R-G-2, R-G-3):** log an authority's request, watch the two-day clock, work a checklist where every item names its owning team, and submit; the plan is stored as a version linked to the request.
- **Guides owners through the plan** section by section, with a completeness meter and a "justify instead" form for data that cannot be provided (R-G-8).
- **Records reviewer decisions** on the one case EMA's text does not define (Q2); a decision reopens when its data changes.
- **Shows the portfolio as a risk matrix** and flags products near a threshold, found by rerunning EMA's rules on slightly changed numbers.
- **Supply chain constructor:** model a product's supply chain in a draft (add, remove, switch sites on or off, change shares, key inputs, vulnerabilities, new sites), see the scores, warnings, map and a what-if update live, save drafts, and apply one to the data with history and sign-off reset.
- **Ranks single points of failure** across the portfolio (S16, an API supplier, comes first in Alpenrose) and runs what-ifs for a site, a whole country or a demand surge.
- **Warns early (M-02):** stock below target with a seasonal outlook, and tender contracts whose stock obligation is not met.
- **Lists recovery options** per product (inactive and submitted sites with activation times, alternatives the company named, measures that ended past shortages).
- **Gives a country view** for authorities that ask per Member State.
- **Keeps every plan version** with what it rested on, compares versions, and schedules reviews (R-G-6, R-G-7).
- **Manages company procedures** (a new SOP version flags every plan citing it) and **new Union list versions** (shows the impact before activating).
- **Exports in batch** (a zip per class or country; blocked products listed with reasons).

## A 3-minute demo

1. **Portfolio (30 s).** 21 product families: 8 HIGH, 8 MEDIUM, 3 LOW, 2 out of scope. One needs review, two cannot be exported yet. Filter on Malta: Levothyroxine has 0.8% EU share but 70% in Malta, so it is MEDIUM.
2. **Product G01 Amoxicillin (45 s).** Click the row. On the Union list for oral use (HIGH); 7.7% EU share but 55% in Portugal (MEDIUM); so patient impact HIGH. Open "Supply chain risk": one API source in China, one plant, and 7 counted notifications. One shortage was notified to 4 authorities and counts 4 times. A Swissmedic notification, an 18-day shortage and a 2022 shortage are listed as not counted, with the reason.
3. **Supply chain map (20 s).** Pick G13 Ceftriaxone: the third filling site is only *submitted* for approval (dashed). It still counts, which keeps the chain diversified.
4. **Export (30 s).** G01 exports in about 0.2 s; open the PDF. Then pick G04 Esomeprazole: export is blocked because M-02 has neither a description nor a company procedure.
5. **Edit and sign off (30 s).** Enter a name in the sidebar. On "Edit data and sign off", give G04's M-02 the procedure PR01: G04 becomes exportable. Edit a market volume for G01: the Market share sign-off is cleared and the change is logged.
6. **What-if (25 s).** Stop S05 Lombardia Steriles for 6 months: G04, G12, G13 and G15 lose supply; G04 and G12 run out of stock; 13 tender contracts are at risk. G13 moves from MEDIUM to HIGH because its other site would carry 100% of volume.
7. **Review triggers (10 s).** Compare with the demo changes: new site, volume shift, new shortage, new national list entry, market share falling below 25%.

## How it is built

- `docs/SPP_REQUIREMENTS.md`: the specification, traced to EMA's guidance section by section. Every rule has an ID (for example `R-SC-2`) that appears in the code and the test names.
- `config/rules.yaml`: every threshold and window, plus company-policy settings (sign-off owners, review-trigger size). Nothing is hard-coded.
- `src/spp_navigator/`, in layers so the interface can be replaced without touching the rules:
  - **rules** (`levels.py`, `rules.py`): pure functions, no files, no database, no UI.
  - **data** (`loaders.py`, `reference.py`, `database.py`): CSV and database reading, type conversion, data-problem reports. SQLite through SQLAlchemy, so PostgreSQL is a URL change.
  - **application** (`pipeline.py`, `views.py`, `spp_document.py`, `export.py`, `review.py`, `whatif.py`): combines data and rules; every number the interface shows comes from here.
  - **interface**: Streamlit pages (`app/`), the HTTP API (`api/`) and the Next.js front end (`web/`), all display-only.
- `data/alpenrose/`: a fictional company with 21 product families, 32 sites, 50 customers, 15 planted data traps, and an answer key generated independently of the app.
- `tests/`: 325 Python tests. Every rule and worked test case from the specification, the end-to-end answer key for all 21 groups, property-based boundary tests that try thousands of inputs around every threshold, export structure and gate, database sign-off reset, every phase C feature, and smoke tests of every Streamlit page.
- `web/e2e/`: 48 browser tests (Playwright) that click through every page of the web app, check that every sub-tab fits one screen, and run an accessibility check (axe, WCAG 2 AA) in light and dark mode. `npm run e2e` in `web/`.
- CI (GitHub Actions) runs all of it on every push.

## Run it locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[app,export,dev]"
pytest
streamlit run app/streamlit_app.py
```

The app creates `spp_navigator.sqlite` in the project folder and imports Alpenrose on first start. Set `SPP_DB_URL` to use another database (for example `postgresql+psycopg://…`). To try another company, import CSV files with the same names and columns as `data/alpenrose/` from the sidebar.

## The API

The same engine is available over HTTP (FastAPI), for the TypeScript front end or any other client:

```bash
pip install -e ".[api]"
uvicorn api.main:create_app --factory --reload      # docs at http://localhost:8000/docs
python -m api.export_openapi                        # refresh api/openapi.json after changing the API
```

Endpoints cover the portfolio, product detail with the "why", supply map, shortage history, data quality, export (file, or 422 with the blockers), what-if, review triggers, edits, sign-offs and the change history. Set `SPP_API_URL=http://localhost:8000` before starting Streamlit to make its portfolio page read through the API.

## The TypeScript front end

`web/` is a Next.js + TypeScript interface with the same pages as the Streamlit app and an interactive supply chain map (click a site for its details). It reads everything from the API; its types are generated from `api/openapi.json`, so the build fails if the two drift apart.

```bash
uvicorn api.main:create_app --factory --port 8000      # terminal 1, project root
cd web && npm install && npm run dev                   # terminal 2, http://localhost:3000
```

Or run both in containers: `docker compose up --build`.

## Deploying

**GitHub Pages (chosen).** GitHub Pages cannot run a server, so the Python API and scoring engine run in the visitor's own browser ([Pyodide](https://pyodide.org)): the same code and rules, with changes kept in that browser only. `.github/workflows/pages.yml` builds, tests and publishes the site on every push to `main`. One-time setup and how it works: [docs/HOSTING.md](docs/HOSTING.md).

**On a container host (alternative).** `Dockerfile` builds one container with the web app and the API; `render.yaml` runs it on Render's free plan. See the same guide.

**The older Streamlit app** (frozen) can still go on Streamlit Community Cloud: at share.streamlit.io choose "Create app", select this repository, branch `main`, main file `app/streamlit_app.py`, and Python 3.11 under advanced settings. `requirements.txt` and `packages.txt` install what it needs.

## How this would run in a real company

- **Hosting:** inside the company's cloud tenant or data centre, not a public service. The database becomes a managed PostgreSQL instance with backups and encryption at rest. The Streamlit interface is replaced by the planned FastAPI service and TypeScript front end, which reuse the same rules engine.
- **Single sign-on:** users log in with the corporate identity provider (for example Entra ID via OpenID Connect). Sign-off roles (Regulatory Affairs, Supply Chain, Commercial Excellence, Quality Assurance) come from directory groups instead of a typed name, so only an owner of a section can sign it.
- **Data connections:** product, authorisation and pack-size data from the RIM system; sites, volumes and supply links from ERP and the supply network master; vulnerabilities from the QMS; shortage history from the company's ESMP submissions; market data from the commercial data provider. Each feed lands in the same tables the CSVs fill today. The loader's data-problem report (unknown site names, ERP codes without a RIM code) becomes a daily data-quality task list.
- **Computer system validation:** the tool supports a GxP-relevant process, so it would be validated under EU GMP Annex 11 using a GAMP 5 risk-based approach. That means user requirements traced to `SPP_REQUIREMENTS.md` rule IDs, the existing automated tests as the core of operational and performance qualification, a change-control process for `rules.yaml` and the rules code, and the change history extended into a full audit trail with electronic signatures.
- **Governance:** a named business owner keeps the rules in step with EMA's guidance. Each new Union list version is imported and triggers a review (R-G-7). The plans are reviewed with the annual product quality review (R-G-6).

## Decisions where EMA's text leaves room

These follow the defaults in `docs/SPP_REQUIREMENTS.md` section 11 or are marked as company policy in `config/rules.yaml`:

- Diversified chain with 5 or more notifications: MEDIUM with `needs_review` (Q2).
- Scoring window rolling 36 months; shortage history list from 1 January three calendar years back, including shortages that overlap it (Q3).
- Market share counts EU-27 only; Norway, Iceland and Liechtenstein are in scope but not in the share (Q11).
- Several product groups share one SPP only when they have the same finished-product sites (R-G-4); each keeps its own class.
- Sign-off sections, their owners and the 10-point volume-shift trigger are company policy.

## Sources

EMA documents in `docs/sources/` are © European Medicines Agency; reproduction is authorised provided the source is acknowledged. See [NOTICE.md](NOTICE.md).
