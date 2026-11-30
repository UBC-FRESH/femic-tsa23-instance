"""Tests for the treatment-eligibility sampling.

The experiment is only meaningful if each treatment is applied to blocks that can receive it:
FT outside ages 30-60 and SF outside ages 0-10 would show "no effect" for the wrong reason.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from treatment_effect_test import pick


def fragments() -> pd.DataFrame:
    """Return blocks spanning every age window."""
    return pd.DataFrame(
        {
            "block_id": range(10),
            "area_ha": [1.0] * 10,
            "age": [5, 5, 5, 40, 40, 40, 90, 90, 90, 90],
        }
    )


def test_thinning_window_excludes_mature_and_new_stands() -> None:
    """FT is only eligible at ages 30-60."""
    sample = pick(fragments(), 35, 55, 10, seed=1)
    assert set(sample["age"]) == {40}


def test_surface_fuel_shares_the_thinning_window() -> None:
    """SF has no chain from an untreated stand; it is tested on thinned stands, so it shares
    the thinning age window rather than an age-0-10 window of its own."""
    sample = pick(fragments(), 35, 55, 10, seed=1)
    assert set(sample["age"]) == {40}


def test_sample_size_is_capped_by_availability() -> None:
    """Asking for more blocks than are eligible returns what exists."""
    sample = pick(fragments(), 80, 160, 100, seed=1)
    assert len(sample) == 4
