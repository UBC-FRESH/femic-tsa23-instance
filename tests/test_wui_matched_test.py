"""Tests for the matched-pair sample construction.

The matched test only means anything if the two sides really share their AU and age
distribution, so the construction is pinned: equal counts per stratum, equal composition, and
strata below the minimum excluded rather than padded.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from wui_matched_test import match


def frame() -> pd.DataFrame:
    """Two strata with unequal sides, plus one stratum with too few pairs."""
    rows = []
    block = 1
    for au, age, n_in, n_out in ((100, 45, 6, 9), (100, 85, 5, 5), (200, 45, 2, 8)):
        for _ in range(n_in):
            rows.append({"block_id": block, "au": au, "age": age, "area_ha": 1.0, "in_wui": True})
            block += 1
        for _ in range(n_out):
            rows.append({"block_id": block, "au": au, "age": age, "area_ha": 1.0, "in_wui": False})
            block += 1
    return pd.DataFrame(rows)


def test_sides_are_equal_in_size_per_stratum() -> None:
    """Every retained stratum contributes as many outside blocks as inside ones."""
    inside, outside, strata = match(frame(), min_per_stratum=5)
    assert len(inside) == len(outside)
    assert set(strata["pairs"]) == {5, 6}
    assert strata["pairs"].sum() * 2 == len(inside) + len(outside)


def test_composition_is_shared() -> None:
    """The two samples have the same AU and age distribution by construction."""
    inside, outside, _ = match(frame(), min_per_stratum=5)
    key = lambda d: sorted(zip(d["au"], d["age"] // 10))
    assert key(inside) == key(outside)


def test_thin_strata_are_excluded_not_padded() -> None:
    """A stratum with two pairs must not enter the sample when the minimum is five."""
    inside, _, _ = match(frame(), min_per_stratum=5)
    assert 200 not in set(inside["au"])
