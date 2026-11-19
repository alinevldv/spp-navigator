# SPP Navigator

**Prototype.** Helps pharmaceutical companies prepare the Shortage Prevention Plans that the new EU pharmaceutical legislation will require for every prescription medicine (Article 117, expected to apply from mid-2027).

When a regulator asks for a plan, the company has two days to send it. The data it needs is spread across regulatory, manufacturing, quality, commercial and supply teams. SPP Navigator joins that data, applies EMA's scoring rules ([EMA/160238/2026](https://www.ema.europa.eu/en/documents/regulatory-procedural-guideline/guidance-industry-implementing-shortage-prevention-plans-spp_en.pdf)), shows why each product scored as it did, and exports the plan in EMA's template structure.

> All company data in this repository is fictional (Alpenrose Pharma). Not for regulatory use.

## Status

In development. See [docs/PLAN.md](docs/PLAN.md).

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## How it is built

- `docs/SPP_REQUIREMENTS.md`: the specification, traced to EMA's guidance section by section.
- `src/spp_navigator/`: a rules engine of pure functions, separate from data loading and from the interface.
- `data/alpenrose/`: a fictional company with 21 product families, 32 sites, 50 customers, planted data problems, and an answer key.
- `tests/`: unit tests for every rule, plus an end-to-end test against the answer key.

## Sources

EMA documents in `docs/sources/` are © European Medicines Agency; reproduction is authorised provided the source is acknowledged. See [NOTICE.md](NOTICE.md).
