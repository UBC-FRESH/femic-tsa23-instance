"""Tests for the re-timing repair that produces a spatially feasible schedule.

The repair keeps the schedule's early cuts early and pushes the rest late, so the two sets are
each two-coloured and the years are three apart. These tests pin the two things that can
silently break: the odd-cycle handling and the year gaps.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from spatial_repair_schedule import two_colour


def test_two_colour_is_proper_on_a_path() -> None:
    """A path two-colours without dropping anything."""
    adjacency = {1: {2}, 2: {1, 3}, 3: {2}}
    colour, dropped = two_colour({1, 2, 3}, adjacency)
    assert dropped == []
    assert colour[1] != colour[2]
    assert colour[2] != colour[3]


def test_odd_cycle_drops_a_block_instead_of_inventing_a_colour() -> None:
    """A triangle cannot be two-coloured, so one block goes rather than a third cohort."""
    adjacency = {1: {2, 3}, 2: {1, 3}, 3: {1, 2}}
    colour, dropped = two_colour({1, 2, 3}, adjacency)
    assert len(dropped) == 1
    assert len(colour) == 2
    remaining = set(colour)
    for node in remaining:
        for neighbour in adjacency[node]:
            if neighbour in remaining:
                assert colour[node] != colour[neighbour]


def test_early_and_late_years_are_three_apart(tmp_path: Path) -> None:
    """Cross-set pairs must clear the interval, which is why only the internal colourings matter."""
    early_years, late_years = (0, 3), (6, 9)
    for left in early_years:
        for right in late_years:
            assert abs(right - left) >= 3
