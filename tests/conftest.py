from datetime import date
from pathlib import Path

import pytest

from spp_navigator.config import load_config

ROOT = Path(__file__).resolve().parents[1]
AS_OF = date(2026, 11, 19)
UNION_LIST = ROOT / "docs" / "sources" / "union-list-critical-medicines-en.xlsx"
ALPENROSE = ROOT / "data" / "alpenrose"


@pytest.fixture(scope="session")
def cfg():
    return load_config(ROOT / "config" / "rules.yaml")


@pytest.fixture(scope="session")
def union_list():
    from spp_navigator.reference import load_union_list

    return load_union_list(UNION_LIST)
