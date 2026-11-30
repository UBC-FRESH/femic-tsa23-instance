"""Tests for the WUI audit's split arithmetic.

Spend is attributed by deleting a group of treatments and differencing the accounts. That is
exact only because the accounts are linear in treatments, and the arithmetic must be pinned so
an inside/outside split cannot be silently double-counted.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from wui_audit import contribution


def accounts(spend: float, hfi: float, hazard: float) -> pd.DataFrame:
    """Return an account frame with one cost row and the two fire accounts."""
    return pd.DataFrame(
        {
            "account": ["product.FuelBreakCost", "feature.HeadFireIntensity", "feature.FuelHazard"],
            "value": [spend, hfi, hazard],
        }
    )


def test_contribution_is_the_difference_from_the_full_schedule() -> None:
    """Removing a group leaves the rest, so the difference is that group's exact share."""
    full = accounts(100.0, 1000.0, 500.0)
    without = accounts(60.0, 1060.0, 505.0)
    result = contribution(full, without, year=3)
    assert result["spend"] == 40.0
    assert result["hfi_contribution"] == 60.0
    assert result["hazard_contribution"] == 5.0


def test_removing_nothing_contributes_nothing() -> None:
    """A group that removes no treatments must contribute exactly zero."""
    full = accounts(100.0, 1000.0, 500.0)
    result = contribution(full, full.copy(), year=3)
    assert result == {"spend": 0.0, "hfi_contribution": 0.0, "hazard_contribution": 0.0}
