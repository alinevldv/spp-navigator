# CLAUDE.md

Guidance for Claude Code in this repository. Read this file, then `docs/PLAN.md`, before doing anything.

## What this project is

SPP Navigator helps a pharmaceutical company meet the EU's Shortage Prevention Plan (SPP) obligation (Article 117 of the new EU pharmaceutical Regulation, expected to apply from mid-2027). For every prescription medicine it:

1. scores patient impact and supply chain risk using EMA's rules,
2. shows why each score was given,
3. lists missing data and who owns it,
4. exports a filled SPP in EMA's template structure, fast enough to meet the two-day deadline.

It is a portfolio project. It runs only on the fictional company in `data/alpenrose/`.

## Who you are working with

The owner is a scientist (medical biology), not a software engineer. So:
- Explain what you changed and why in plain language at the end of each task. Avoid jargon or define it.
- Keep code simple and readable over clever. Short functions, clear names, type hints, a docstring on every public function.
- Comment the *why*, especially the rule ID behind any regulatory logic.
- When you need a decision (design, behaviour, anything the requirements don't settle), stop and ask. Offer 2–3 options with a recommendation.

## Commands

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"                                # install the package and dev tools
pytest                                                 # all tests
pytest tests/test_rules.py -q                          # one file
ruff check . && ruff format .                          # lint and format
streamlit run app/streamlit_app.py                     # the interface (from PLAN step 4)
python data/alpenrose/generate_dataset.py --union-list docs/sources/union-list-critical-medicines-en.xlsx   # rebuild test data
```

## Repository layout

```
CLAUDE.md                  this file
docs/PLAN.md               build plan: work through it one step at a time
docs/SPP_REQUIREMENTS.md   THE specification: every rule, field, test case and open question
docs/sources/              EMA's original PDFs and the Union list XLSX (read-only)
config/rules.yaml          every threshold and window; never hard-code these
data/alpenrose/            fictional test company (CSV) + expected_results.csv (answer key)
src/spp_navigator/         Python package
  levels.py                Level enum and combination matrix
  rules.py                 scoring rules: pure functions
  reference.py             Union list import
  loaders.py               CSV loading, type conversion, data-problem report
  database.py              SQLite/SQLAlchemy storage, sign-offs, change history
  pipeline.py              assess a whole portfolio
  views.py                 display-ready tables, maps, history for the interface
  spp_document.py          SPP content in EMA template order, export gate, R-G-4 grouping
  export.py, render_*.py   Word and PDF rendering; supply_map_image.py draws the map
  review.py, whatif.py     review triggers (R-G-7) and site-stop scenarios
app/                       Streamlit interface (later: replaced by a TypeScript front end)
api/                       FastAPI service (PLAN step 9); api/openapi.json feeds the web types
web/                       Next.js + TypeScript front end (PLAN step 10)
web/browser-engine/        runs the API in the visitor's browser for GitHub Pages (docs/HOSTING.md)
tests/                     pytest suite
```

## Architecture rules

The project is built in layers so the interface can later be replaced (Streamlit now, FastAPI + a TypeScript/React front end later) without touching the rules.

1. **Rules engine** (`levels.py`, `rules.py`): pure functions. No file access, no database, no Streamlit, no printing. Same inputs give the same outputs.
2. **Data layer** (`loaders.py`, `reference.py`, later a database module): reads and writes data; converts types; reports data problems instead of crashing on them.
3. **Application layer** (`pipeline.py`, later export and what-if modules): combines data and rules.
4. **Interface** (`app/`, later `api/` and `web/`): displays results and collects input. No business logic here; if the interface needs a calculation, add it to layers 1–3 and test it.

Dependencies only point downward: interface → application → data and rules. Rules never import from anything above them.

## Regulatory rules (non-negotiable)

- `docs/SPP_REQUIREMENTS.md` is the source of truth. Do not invent, extend or "improve" EMA rules.
- Cite the rule ID (for example `R-SC-3`) in the docstring of the code that implements it and in the test name.
- Every threshold, window or country list comes from `config/rules.yaml`.
- Where the requirements mark a case as undefined or open (section 11), implement the stated default and set `needs_review = True`. Never silently choose.
- Every score must keep the inputs that produced it (the "why"), so the interface can show it.
- If the requirements seem wrong or contradict the EMA source PDFs, stop and tell the owner. Do not change the requirements file yourself unless asked.

## Data rules

- All company data is fictional. Never add real company names, real sites or real commercial figures.
- **Never edit `data/alpenrose/expected_results.csv` or the other CSVs by hand to make a test pass.** The dataset and answer key come from `generate_dataset.py`. If the answer key looks wrong, stop and explain.
- Never modify files in `docs/sources/`.
- Do not send data to external services.

## Testing rules

- Tests come first. A step is done only when its tests pass and `pytest` passes as a whole.
- **Never delete, skip, weaken or rewrite an existing test to make it pass.** If a test seems wrong, stop and explain why.
- New behaviour gets new tests, named after the rule or test-case ID.
- The end-to-end test `tests/test_answer_key.py` must pass from PLAN step 3 onwards.

## Working style

- Work on one PLAN step at a time. At the start, restate the step's goal and "done when" criteria. At the end, run the tests, summarise what changed, and stop for review.
- Keep changes small and focused. Do not refactor unrelated code.
- Add dependencies only when needed, to `pyproject.toml`, and say why.
- Git: commit after each completed step with a clear message, for example `Step 2: scoring rules R-PI-1 to R-MM-1`. Do not push unless asked.
- Python 3.12. Format and lint with ruff.
