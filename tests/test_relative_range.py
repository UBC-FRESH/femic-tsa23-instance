"""Tests for the convergence harness's windowed relative range.

The rule decides when a run is declared converged, so its edge cases matter. The all-zero case
is not hypothetical: the +4% hazard-headroom point needs no mitigation at all, spends nothing
in every chunk, and used to report an infinite range so it could never converge.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import pytest
from hfi_converge import _relative_range


def test_all_zero_plateau_is_converged() -> None:
    """A schedule that needs no mitigation spends nothing, and that is a plateau, not a gap."""
    assert _relative_range([0.0, 0.0, 0.0, 0.0, 0.0]) == 0.0


def test_nonzero_plateau_is_converged() -> None:
    """An unchanged spend is convergence whatever its level."""
    assert _relative_range([5.0, 5.0, 5.0]) == 0.0


def test_range_is_relative_to_the_mean() -> None:
    """A widening window reads as not converged."""
    assert _relative_range([1.0, 2.0]) == pytest.approx((2.0 - 1.0) / 1.5)
