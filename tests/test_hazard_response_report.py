"""Tests for the hazard headroom ladder arithmetic.

The marginal cost is the number the thesis will quote, so its arithmetic is pinned: spend change
divided by the change in headroom, expressed per 0.1 percentage point.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from hazard_response_report import marginal


def test_marginal_cost_per_tenth_of_a_point() -> None:
    """Falling spend as headroom widens gives a negative cost per 0.1 point."""
    points = pd.DataFrame({"headroom": [0.0, 0.01, 0.02], "spend": [100.0, 90.0, 85.0]})
    out = marginal(points)
    assert out.loc[0, "marginal_per_0.1pct"] != out.loc[0, "marginal_per_0.1pct"]  # NaN
    # -10 over one point is 10 tenths, so -1.0 per tenth; -5 over one point is -0.5.
    assert out.loc[1, "marginal_per_0.1pct"] == -1.0
    assert out.loc[2, "marginal_per_0.1pct"] == -0.5


def test_points_are_sorted_before_differencing() -> None:
    """Input order must not change the answer."""
    points = pd.DataFrame({"headroom": [0.02, 0.0, 0.01], "spend": [85.0, 100.0, 90.0]})
    out = marginal(points)
    assert list(out["headroom"]) == [0.0, 0.01, 0.02]
    assert out.loc[2, "marginal_per_0.1pct"] == -0.5
