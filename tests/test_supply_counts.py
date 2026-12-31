"""SDWIS counts with gaps: a missing connections count is 0, whether it comes as None or as NaN (Iowa, Dec 31, 2026)."""
import math

from waterledger_data.supply import _count


def test_count_reads_missing_as_zero():
    assert _count(None) == 0
    assert _count(math.nan) == 0
    assert _count(float("nan")) == 0


def test_count_keeps_reported_values():
    assert _count(3362) == 3362
    assert _count(3362.0) == 3362
    assert _count(0) == 0
