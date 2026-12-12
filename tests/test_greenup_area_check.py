"""Tests for the TSA 23 green-up area check.

The check measures what the 2001 timber supply analysis measured: the area below the green-up
age, as a share of the land base, year by year. These tests pin the ageing arithmetic, which is
the part that can silently be wrong.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from greenup_area_check import area_below_green_up, zone_area_below


def frame(age: float = 100.0, area: float = 10.0) -> pd.DataFrame:
    """Return a one-block land base."""
    return pd.DataFrame({"block_id": [1], "area_ha": [area], "age": [age]})


def test_harvested_block_counts_until_green_up() -> None:
    """A block cut in year 0 is below green-up for 17 years, then is not."""
    rows = area_below_green_up(frame(), {1: 0}, green_up_age=17, years=19)
    shares = [row["share"] for row in rows]
    assert shares[:17] == [1.0] * 17
    assert shares[17] == 0.0
    assert shares[18] == 0.0


def test_unharvested_young_stand_counts_too() -> None:
    """Pre-existing young stands are below green-up, which the percentage cap is about."""
    rows = area_below_green_up(frame(age=5.0), {}, green_up_age=17, years=1)
    assert rows[0]["share"] == 1.0


def test_mature_stand_never_counts() -> None:
    """A stand older than the green-up age contributes nothing."""
    rows = area_below_green_up(frame(age=100.0), {}, green_up_age=17, years=5)
    assert all(row["share"] == 0.0 for row in rows)


def test_later_harvest_restarts_the_clock() -> None:
    """A second harvest resets the block to age 0."""
    rows = area_below_green_up(frame(age=100.0), {1: 3}, green_up_age=17, years=6)
    shares = [row["share"] for row in rows]
    assert shares[:3] == [0.0, 0.0, 0.0]
    assert shares[3:] == [1.0, 1.0, 1.0]


def test_zone_share_uses_the_zone_denominator() -> None:
    """The cap is a share of the zone, so the denominator is the zone's area, not the land base."""
    fragments = pd.DataFrame(
        {
            "block_id": [1, 2],
            "area_ha": [10.0, 30.0],
            "age": [100.0, 100.0],
        }
    )
    attributes = pd.DataFrame(
        {
            "block_id": [1, 2],
            "multiple_use": [True, False],
            "mpb_exempt": [False, False],
            "landscape_unit": ["A", "A"],
        }
    )
    rows = zone_area_below(
        fragments,
        {1: 0},
        17,
        1,
        attributes=attributes,
        zone_column="multiple_use",
        exempt_column=None,
        group_column="landscape_unit",
    )
    assert rows[0]["zone_ha"] == 10.0
    assert rows[0]["share"] == 1.0


def test_exempt_blocks_leave_the_numerator_and_denominator() -> None:
    """An MPB-exempt stand is outside the constraint entirely, not merely uncounted as young."""
    fragments = pd.DataFrame({"block_id": [1, 2], "area_ha": [10.0, 10.0], "age": [100.0, 100.0]})
    attributes = pd.DataFrame(
        {
            "block_id": [1, 2],
            "multiple_use": [True, True],
            "mpb_exempt": [False, True],
            "landscape_unit": ["A", "A"],
        }
    )
    rows = zone_area_below(
        fragments,
        {1: 0},
        17,
        1,
        attributes=attributes,
        zone_column="multiple_use",
        exempt_column="mpb_exempt",
        group_column="landscape_unit",
    )
    assert rows[0]["zone_ha"] == 10.0
    assert rows[0]["share"] == 1.0
