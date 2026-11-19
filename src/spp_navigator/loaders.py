"""Load a company dataset (a folder of CSVs) and report data problems."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Dataset:
    """All tables as lists of dicts with converted types (int, float, date, bool for Y/N).

    One attribute per CSV file, named after it (products, supply_links, vulnerabilities, ...).
    vulnerabilities rows get an added 'site_id' resolved from 'site_ref' via site_aliases.
    issues: data problems found while loading (unknown site refs, ERP codes with no or retired
    RIM code, ...). Loading never stops on a data problem; it records it here.
    """

    tables: dict[str, list[dict]] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)

    def __getattr__(self, name: str) -> list[dict]:
        try:
            return self.tables[name]
        except KeyError as e:
            raise AttributeError(name) from e


def load_dataset(data_dir: str | Path) -> Dataset:
    """Read every CSV in data_dir (except expected_results.csv). PLAN.md step 1."""
    raise NotImplementedError("PLAN.md step 1")
