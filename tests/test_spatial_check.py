"""Tests for the independent spatial checker.

The checker exists so that "the schedule is spatially feasible" can be verified by something
other than the optimizer that produced it. These tests pin the two rules on a hand-computed
case, and cross-check against ``ws4.patch.constraints.spatial_penalty`` where WS4 is
importable, so the two implementations cannot drift apart silently.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from spatial_check import check, opening_sizes


@pytest.fixture()
def case(tmp_path: Path) -> dict[str, Path]:
    """Write a four-block schedule and topology with a hand-computed answer."""
    topology = tmp_path / "topology.csv"
    pd.DataFrame(
        {
            "src_block": [1, 2],
            "dst_block": [2, 3],
            "distance_m": [0.0, 0.0],
        }
    ).to_csv(topology, index=False)

    schedule = tmp_path / "schedule.csv"
    pd.DataFrame(
        {
            "block_id": [1, 2, 3, 4],
            "treatment": ["CC", "CC", "CC", "FB"],
            "offset": [0, 0, 0, 1],
        }
    ).to_csv(schedule, index=False)

    fragments = tmp_path / "fragments.parquet"
    pd.DataFrame(
        {
            "block_id": [1, 2, 3, 4],
            "area_ha": [30.0, 20.0, 10.0, 5.0],
        }
    ).to_parquet(fragments, index=False)

    return {"schedule": schedule, "topology": topology, "fragments": fragments}


def test_openings_do_not_leak_through_undisturbed_blocks() -> None:
    """A neighbour that was not disturbed this year is a different opening."""
    adjacency = {1: [2], 2: [1, 3], 3: [2]}
    area = {1: 30.0, 2: 20.0, 3: 10.0}
    # 1 and 2 are disturbed; 3 is not, so the opening stops at 2.
    assert opening_sizes({1, 2}, adjacency, area) == [50.0]
    # With it, all three are one opening.
    assert opening_sizes({1, 2, 3}, adjacency, area) == [60.0]


def test_hand_computed_penalty(case: dict[str, Path]) -> None:
    """60 ha opening against a 40 ha cap, and two 3-year green-up shortfalls."""
    result = check(
        case["schedule"],
        case["topology"],
        case["fragments"],
        max_opening_ha=40.0,
        min_green_up_years=3,
        max_distance=0.0,
    )
    assert result["opening_excess_ha"] == pytest.approx(20.0)
    assert result["openings_over_limit"] == 1
    assert result["green_up_violations"] == 2
    assert result["green_up_shortfall_years"] == 6
    assert result["penalty"] == pytest.approx(26.0)


def test_no_rules_means_no_penalty(case: dict[str, Path]) -> None:
    """With both limits unset the checker reports structure but no violation."""
    result = check(
        case["schedule"],
        case["topology"],
        case["fragments"],
        max_opening_ha=None,
        min_green_up_years=None,
        max_distance=0.0,
    )
    assert result["penalty"] == pytest.approx(0.0)
    assert result["green_up_violations"] == 0


def test_proximal_edges_are_excluded_by_default(tmp_path: Path) -> None:
    """Blocks 50 m apart are not one opening when the distance limit is 0."""
    topology = tmp_path / "topology.csv"
    pd.DataFrame(
        {
            "src_block": [1, 2],
            "dst_block": [2, 3],
            "distance_m": [0.0, 50.0],
        }
    ).to_csv(topology, index=False)
    schedule = tmp_path / "schedule.csv"
    pd.DataFrame({"block_id": [1, 2, 3], "treatment": ["CC"] * 3, "offset": [0, 0, 0]}).to_csv(
        schedule, index=False
    )
    fragments = tmp_path / "fragments.parquet"
    pd.DataFrame({"block_id": [1, 2, 3], "area_ha": [20.0, 20.0, 20.0]}).to_parquet(
        fragments, index=False
    )

    touching = check(schedule, topology, fragments, 40.0, None, 0.0)
    proximal = check(schedule, topology, fragments, 40.0, None, 100.0)
    assert touching["openings_over_limit"] == 0
    assert proximal["opening_excess_ha"] == pytest.approx(20.0)


def test_matches_ws4_penalty(case: dict[str, Path]) -> None:
    """The independent penalty must equal WS4's for the same inputs."""
    constraints = pytest.importorskip("ws4.patch.constraints")
    result = check(
        case["schedule"],
        case["topology"],
        case["fragments"],
        max_opening_ha=40.0,
        min_green_up_years=3,
        max_distance=0.0,
    )
    expected = constraints.spatial_penalty(
        selected_by_year={0: [1, 2, 3], 1: [4]},
        disturbance_years={1: [0], 2: [0], 3: [0], 4: [1]},
        edges=[(1, 2), (2, 3)],
        block_area={1: 30.0, 2: 20.0, 3: 10.0, 4: 5.0},
        max_opening_ha=40.0,
        min_green_up_years=3,
    )
    assert result["penalty"] == pytest.approx(float(expected))
