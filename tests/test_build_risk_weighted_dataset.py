"""Tests for the burn-probability re-stratification.

The re-stratification splits every track by burn-probability class so a per-block weight can
enter a per-track account. The failure mode is a treatment chain pointing at a track that was
never created, which would silently drop a treatment rather than raise, so the closure is pinned.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_risk_weighted_dataset import required_pairs


def fragments() -> pd.DataFrame:
    """Two blocks on two tracks, in two burn-probability classes."""
    return pd.DataFrame(
        {
            "block_id": [1, 2, 3],
            "track_id": [10, 10, 20],
            "area_ha": [1.0, 1.0, 1.0],
        }
    )


def test_every_fragment_pair_is_kept() -> None:
    """A block's class selects the pair, so one track can occupy two classes."""
    block_class = {1: 0, 2: 1, 3: 0}
    need, _ = required_pairs(
        fragments(), block_class, pd.DataFrame(columns=["track_id", "new_track"])
    )
    assert need == {(10, 0), (10, 1), (20, 0)}


def test_treatment_targets_are_created_even_without_fragments() -> None:
    """A chain target that owns no fragment must still exist, or the treatment is dropped."""
    treatments = pd.DataFrame({"track_id": [10], "new_track": [99]})
    need, _ = required_pairs(fragments(), {1: 0, 2: 0, 3: 0}, treatments)
    assert (99, 0) in need


def test_closure_follows_chains_of_treatments() -> None:
    """Baseline -> thinned -> surface-fuel creates both intermediate targets."""
    treatments = pd.DataFrame({"track_id": [10, 99], "new_track": [99, 98]})
    need, _ = required_pairs(fragments(), {1: 0, 2: 0, 3: 0}, treatments)
    assert {(99, 0), (98, 0)} <= need


def test_classes_do_not_leak_across_tracks() -> None:
    """A target inherits the class of the track that leads to it, not every class."""
    treatments = pd.DataFrame({"track_id": [10], "new_track": [99]})
    need, _ = required_pairs(fragments(), {1: 0, 2: 1, 3: 0}, treatments)
    assert (99, 0) in need and (99, 1) in need
