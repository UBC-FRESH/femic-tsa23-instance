"""Tests for the per-year hazard comparison.

The comparison is the checker that stops a one-year bound from being reported as a
no-regression claim, so its arithmetic and its flag must be pinned.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from hazard_by_year import compare


def tables(plan: list[float], baseline: list[float]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return plan and baseline account frames with hazard and HFI columns."""
    index = range(len(plan))
    return (
        pd.DataFrame(
            {"feature.FuelHazard": plan, "feature.HeadFireIntensity": [1e10] * len(plan)},
            index=index,
        ),
        pd.DataFrame(
            {"feature.FuelHazard": baseline, "feature.HeadFireIntensity": [1e10] * len(plan)},
            index=index,
        ),
    )


def test_equal_hazard_is_no_regression() -> None:
    """A plan that tracks the baseline passes every year."""
    plan, baseline = tables([100.0, 90.0], [100.0, 90.0])
    rows = compare(plan, baseline, 2, "feature.FuelHazard", "feature.HeadFireIntensity")
    assert all(row["no_regression"] for row in rows)
    assert [row["ratio"] for row in rows] == [1.0, 1.0]


def test_regression_is_flagged_even_if_one_year_matches() -> None:
    """Matching at the constrained year does not excuse a later regression."""
    plan, baseline = tables([100.0, 95.0, 80.0], [100.0, 90.0, 82.0])
    rows = compare(plan, baseline, 3, "feature.FuelHazard", "feature.HeadFireIntensity")
    assert [row["no_regression"] for row in rows] == [True, False, True]
    assert rows[1]["ratio"] == round(95.0 / 90.0, 4)


def test_year_numbering_is_one_based() -> None:
    """Year 1 is offset 0, matching the target files."""
    plan, baseline = tables([100.0, 90.0], [100.0, 90.0])
    rows = compare(plan, baseline, 2, "feature.FuelHazard", "feature.HeadFireIntensity")
    assert [row["year"] for row in rows] == [1, 2]
