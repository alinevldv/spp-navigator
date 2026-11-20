"""Speed test at real-company size (PLAN.md step 39).

Builds a fictional portfolio of about 500 product groups by copying the Alpenrose groups with new
IDs (G01 -> G01-02, P01 -> P01-02, ...; sites, MAHs and procedures are shared), then times the
steps a user waits for. Run:

    python scripts/benchmark.py            # 25 copies = 525 groups
    python scripts/benchmark.py --copies 5

Nothing is written to your database: the API runs on a throwaway in-memory one.
"""

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Columns holding an ID that must be new in each copy. Everything else (sites, MAHs, procedures,
# customers) is shared, as one company's plants make many products.
COPIED_IDS = (
    "product_group_id",
    "product_id",
    "rim_product_code",
    "event_id",
    "notification_id",
    "vulnerability_id",
)
SKIPPED = {"erp_material_map", "national_critical_lists", "expected_results"}


def scaled_files(copies: int) -> dict[str, str]:
    """The Alpenrose CSV files with every product group repeated copies times under new IDs."""
    import csv
    import io

    out = {}
    for path in sorted((ROOT / "data" / "alpenrose").glob("*.csv")):
        if path.stem in SKIPPED:
            continue
        text = path.read_text(encoding="utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(text)))
        header = next(csv.reader(io.StringIO(text)))
        copied_columns = [c for c in COPIED_IDS if c in header]
        result = list(rows)
        if copied_columns:
            for k in range(2, copies + 1):
                for row in rows:
                    new = dict(row)
                    for c in copied_columns:
                        if new[c]:
                            new[c] = f"{new[c]}-{k:02d}"
                    result.append(new)
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(result)
        out[path.name] = buffer.getvalue()
    return out


def run(copies: int) -> list[tuple[str, float]]:
    """Import the scaled dataset into a throwaway API and time what a user waits for."""
    import warnings

    warnings.filterwarnings("ignore")
    sys.path.insert(0, str(ROOT))
    from fastapi.testclient import TestClient

    from api.main import create_app
    from spp_navigator.database import import_csv_texts

    app = create_app("sqlite://")
    client = TestClient(app)
    files = scaled_files(copies)
    started = time.perf_counter()
    did = import_csv_texts(app.state.engine.db, "Scaled", files, "benchmark")
    times = [("import the CSV files", time.perf_counter() - started)]
    q = {"as_of": "2026-11-19"}
    base = f"/datasets/{did}"
    edit = {
        "table": "sites",
        "row_key": "S11",
        "field": "city",
        "value": "Zibo (edited)",
        "user": "benchmark",
    }
    what_if = {"site_id": "S05", "months": 6, "demand_increase_pct": 0}
    steps = [
        ("portfolio, first time (loads and scores)", "GET", f"{base}/portfolio", {"params": q}),
        ("portfolio, again (cached)", "GET", f"{base}/portfolio", {"params": q}),
        ("one product page", "GET", f"{base}/groups/G01-07", {"params": q}),
        ("my tasks", "GET", f"{base}/tasks", {"params": q}),
        ("search 'amoxicillin'", "GET", f"{base}/search", {"params": {**q, "q": "amoxicillin"}}),
        (
            "export G01-07 (Word)",
            "POST",
            f"{base}/export",
            {"params": q, "json": {"group_ids": ["G01-07"], "format": "docx"}},
        ),
        ("what-if: site S05 stops", "POST", f"{base}/what-if", {"params": q, "json": what_if}),
        ("edit a value", "PATCH", f"{base}/records", {"json": edit}),
        ("portfolio after the edit (scores again)", "GET", f"{base}/portfolio", {"params": q}),
    ]
    groups = 0
    for label, method, url, kwargs in steps:
        started = time.perf_counter()
        response = client.request(method, url, **kwargs)
        times.append((label, time.perf_counter() - started))
        if response.status_code >= 400:
            raise RuntimeError(f"{label}: {response.status_code} {response.text[:200]}")
        if url.endswith("/portfolio"):
            groups = len(response.json()["rows"])
    return [(f"{groups} product groups", 0.0), *times]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--copies", type=int, default=25)
    args = parser.parse_args()
    for label, seconds in run(args.copies):
        print(f"{label:45} {seconds:6.2f} s" if seconds else label)


if __name__ == "__main__":
    main()
