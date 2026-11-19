"""Risk levels and the EMA combination matrix."""

from enum import StrEnum


class Level(StrEnum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


def combine(row: Level, column: Level) -> Level:
    """Matrix M (S1 §2.2.1 and §3). Used for R-PI-3 and R-FC-1.

    HIGH+HIGH, HIGH+MEDIUM, MEDIUM+HIGH -> HIGH; LOW+LOW -> LOW; everything else -> MEDIUM.
    The matrix is symmetric, so the order of row and column does not change the result.
    """
    return _MATRIX_M[(Level(row), Level(column))]


# Matrix M from SPP_REQUIREMENTS.md section 4, written out cell by cell so it can be checked
# against the table by eye. Row = first argument, column = second.
_MATRIX_M = {
    (Level.HIGH, Level.HIGH): Level.HIGH,
    (Level.HIGH, Level.MEDIUM): Level.HIGH,
    (Level.HIGH, Level.LOW): Level.MEDIUM,
    (Level.MEDIUM, Level.HIGH): Level.HIGH,
    (Level.MEDIUM, Level.MEDIUM): Level.MEDIUM,
    (Level.MEDIUM, Level.LOW): Level.MEDIUM,
    (Level.LOW, Level.HIGH): Level.MEDIUM,
    (Level.LOW, Level.MEDIUM): Level.MEDIUM,
    (Level.LOW, Level.LOW): Level.LOW,
}
