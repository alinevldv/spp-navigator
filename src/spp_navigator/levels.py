"""Risk levels and the EMA combination matrix."""

from enum import StrEnum


class Level(StrEnum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


def combine(row: Level, column: Level) -> Level:
    """Matrix M (S1 §2.2.1 and §3). Used for R-PI-3 and R-FC-1.

    HIGH+HIGH, HIGH+MEDIUM, MEDIUM+HIGH -> HIGH; LOW+LOW -> LOW; everything else -> MEDIUM.
    """
    raise NotImplementedError("PLAN.md step 2")
