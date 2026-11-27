"""Tests for the treatment-state HFI curves and their WS4 account compiler."""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from add_hfi_feature import map_state
from treatment_hfi_curves import state_attributes, state_effect


@pytest.mark.parametrize(
    "state,kind",
    [
        ("baseline", "baseline"),
        ("cc_pl", "clearcut"),
        ("fb_cc_pl", "fuel_break"),
        ("ft30", "thin"),
        ("baseline_ft40", "thin"),
        ("cc_pl_ft60", "thin"),
        ("sf_ft50", "surface_fuel"),
        ("sf_baseline_ft30", "surface_fuel"),
    ],
)
def test_state_effect_kinds(state, kind):
    effect = state_effect(state, sfc_reduction=0.8, slash_decay=10.0)
    assert effect["kind"] == kind


def test_ft_intensity_is_read_from_the_state_name():
    assert state_effect("cc_pl_ft30", sfc_reduction=0.8, slash_decay=10)["removal"] == 0.30
    assert state_effect("baseline_ft60", sfc_reduction=0.8, slash_decay=10)["removal"] == 0.60


def test_unmapped_state_raises():
    with pytest.raises(ValueError):
        state_effect("mystery_state", sfc_reduction=0.8, slash_decay=10)


@pytest.mark.parametrize(
    "state,expected",
    [
        ("baseline", "baseline"),
        ("cc_pl", "cc"),
        ("fb_cc_pl", "fb"),
        ("cc_pl_ft30", "ft30"),
        ("baseline_ft40", "ft40"),
        ("sf_cc_pl_ft50", "sf_ft50"),
        ("sf_baseline_ft60", "sf_ft60"),
    ],
)
def test_map_state_keys(state, expected):
    assert map_state(state) == expected


def _attrs(state: str, ages=(0, 10, 25)):
    ages = np.array(ages)
    height = np.array([0.0, 6.0, 15.0])
    ba = np.array([0.0, 4.0, 20.0])
    effect = state_effect(state, sfc_reduction=0.8, slash_decay=10.0)
    return (
        effect,
        state_attributes(
            effect,
            age=ages,
            height=height,
            ba=ba,
            cfl_mature=0.5,
            cfl_exponent=1.0,
            sfc_mature=3.0,
            sfc_tau=20.0,
            ba_ref=30.0,
        ),
        ages,
        ba,
        height,
    )


def test_thinning_reduces_crown_fuel_and_raises_crown_base():
    """CFL falls with basal area removal; CBH rises as suppressed trees are removed."""
    _, (cfl_b, _, cbh_b), ages, _, _ = _attrs("baseline")
    _, (cfl_t, _, cbh_t), _, _, _ = _attrs("ft50")
    mature = ages == 25
    assert cfl_t[mature] < cfl_b[mature]
    assert cfl_t[mature] == pytest.approx(0.5 * cfl_b[mature], rel=0.01)
    assert np.all(cbh_t[1:] >= cbh_b[1:])


def test_surface_fuel_reduces_sfc_on_top_of_thinning():
    _, (_, sfc_t25, _), ages, _, _ = _attrs("ft50")
    _, (_, sfc_sf, _), _, _, _ = _attrs("sf_ft50")
    mature = ages == 25
    assert sfc_sf[mature] == pytest.approx(0.2 * sfc_t25[mature], rel=0.01)


def test_fuel_break_removes_the_canopy_and_most_surface_fuel():
    _, (cfl, sfc, _), _, _, _ = _attrs("fb")
    assert np.all(cfl <= 0.002)
    assert np.all(sfc < 0.5)


def test_clearcut_raises_surface_fuel_early_and_recovers():
    """The slash pulse must be hotter than baseline, then decay back."""
    ages = (0, 5, 40)
    _, (_, sfc_b, _), _, _, _ = _attrs("baseline", ages=ages)
    _, (_, sfc_cc, _), _, _, _ = _attrs("cc", ages=ages)
    assert sfc_cc[1] > sfc_b[1]  # age 5 is inside the 10-year slash window
    assert sfc_cc[2] == pytest.approx(sfc_b[2])  # fully recovered by age 40
