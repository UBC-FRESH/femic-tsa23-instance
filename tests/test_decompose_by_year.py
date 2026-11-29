"""Tests for the per-year decomposition.

The decomposition must compare each year against the baseline *in that year*; using a single
reference year was the exact mistake that made a one-year hazard bound look adequate.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from decompose_by_year import table


def frames(
    base_h: list[float], harv_h: list[float], full_h: list[float]
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Build the three account frames with HFI ten percent below baseline when cut."""
    index = range(len(base_h))
    base = pd.DataFrame(
        {"feature.FuelHazard": base_h, "feature.HeadFireIntensity": [100.0] * len(base_h)},
        index=index,
    )
    harvest = pd.DataFrame(
        {"feature.FuelHazard": harv_h, "feature.HeadFireIntensity": [90.0] * len(base_h)},
        index=index,
    )
    full = pd.DataFrame(
        {"feature.FuelHazard": full_h, "feature.HeadFireIntensity": [80.0] * len(base_h)},
        index=index,
    )
    return base, full, harvest


def test_each_year_uses_its_own_baseline() -> None:
    """A declining baseline must not be compared against year 1."""
    base, full, harvest = frames([100.0, 80.0], [110.0, 88.0], [100.0, 80.0])
    rows = table(base, full, harvest, 2, "feature.FuelHazard", "feature.HeadFireIntensity")
    assert rows.loc[0, "harvest_vs_base_pct"] == 10.0
    assert rows.loc[1, "harvest_vs_base_pct"] == 10.0


def test_clawback_is_relative_to_the_harvest_only_state() -> None:
    """The mitigation's share is measured against the harvest, not against the baseline."""
    base, full, harvest = frames([100.0], [120.0], [100.0])
    rows = table(base, full, harvest, 1, "feature.FuelHazard", "feature.HeadFireIntensity")
    # Harvest raises hazard 20%, mitigation removes all of it: 20/120 of the harvest state.
    assert rows.loc[0, "mitigation_clawback_pct"] == 16.667
    assert rows.loc[0, "full_vs_base_pct"] == 0.0


def test_hfi_reduction_uses_the_same_year_baseline() -> None:
    """HFI reduction is against that year's baseline, so it does not drift with the horizon."""
    base, full, harvest = frames([100.0, 80.0], [110.0, 88.0], [100.0, 80.0])
    rows = table(base, full, harvest, 2, "feature.FuelHazard", "feature.HeadFireIntensity")
    assert list(rows["harvest_only_hfi_reduction_pct"]) == [10.0, 10.0]
    assert list(rows["full_hfi_reduction_pct"]) == [20.0, 20.0]
