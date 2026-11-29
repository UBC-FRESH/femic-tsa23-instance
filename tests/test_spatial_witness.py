"""Tests for the constructive spatial witness.

The witness exists to settle a question the local search cannot: is the green-up rule
satisfiable for a given block set? These tests pin the colouring (a proper colouring makes
touching blocks at least one interval apart) and check the emitted schedule against the
independent checker rather than against the optimizer.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from spatial_check import check
from spatial_witness import build_graph, colour


@pytest.fixture()
def case(tmp_path: Path) -> dict[str, Path]:
    """A three-block path plus an isolated block."""
    topology = tmp_path / "topology.csv"
    pd.DataFrame({"src_block": [1, 2], "dst_block": [2, 3], "distance_m": [0.0, 0.0]}).to_csv(
        topology, index=False
    )
    schedule = tmp_path / "schedule.csv"
    pd.DataFrame(
        {"block_id": [1, 2, 3, 4], "treatment": ["CC"] * 4, "offset": [0, 0, 0, 0]}
    ).to_csv(schedule, index=False)
    fragments = tmp_path / "fragments.parquet"
    pd.DataFrame({"block_id": [1, 2, 3, 4], "area_ha": [10.0, 10.0, 10.0, 10.0]}).to_parquet(
        fragments, index=False
    )
    return {"schedule": schedule, "topology": topology, "fragments": fragments}


def test_colouring_is_proper(case: dict[str, Path]) -> None:
    """No edge may join two blocks of the same colour, or the interval is not respected."""
    adjacency, edges = build_graph(pd.read_csv(case["schedule"]), case["topology"])
    assert edges == 2
    assignment = colour(adjacency, colours=4, seed=1)
    assert assignment is not None
    for node, neighbours in adjacency.items():
        for neighbour in neighbours:
            assert assignment[node] != assignment[neighbour]


def test_colouring_covers_isolated_blocks(case: dict[str, Path]) -> None:
    """A block with no neighbours still needs a colour, or it cannot be scheduled."""
    adjacency, _ = build_graph(pd.read_csv(case["schedule"]), case["topology"])
    assignment = colour(adjacency, colours=4, seed=1)
    assert set(assignment) == {1, 2, 3, 4}


def test_colouring_respects_the_colour_budget(case: dict[str, Path]) -> None:
    """Asking for fewer colours than the graph needs must fail, not silently overshoot."""
    adjacency, _ = build_graph(pd.read_csv(case["schedule"]), case["topology"])
    # A path of three needs two colours; one is impossible.
    assert colour(adjacency, colours=1, seed=1) is None


def test_retimed_schedule_has_no_green_up_violation(tmp_path: Path, case: dict[str, Path]) -> None:
    """Re-timing by colour removes the green-up violations, checked independently."""
    frame = pd.read_csv(case["schedule"])
    adjacency, _ = build_graph(frame, case["topology"])
    assignment = colour(adjacency, colours=4, seed=1)
    frame["offset"] = [assignment[int(block)] * 3 for block in frame["block_id"]]
    out = tmp_path / "retimed.csv"
    frame.to_csv(out, index=False)

    result = check(out, case["topology"], case["fragments"], 40.0, 3, 0.0)
    assert result["green_up_violations"] == 0
    assert result["green_up_shortfall_years"] == 0
    assert result["opening_excess_ha"] == pytest.approx(0.0)
