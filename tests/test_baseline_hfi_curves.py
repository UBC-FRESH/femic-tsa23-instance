"""Tests for the baseline HFI curve builder.

Three load-bearing claims:

1. The custom HFI path that carries an explicit SFC reproduces ``fbp()`` exactly
   when fed the FBP default SFC. If this fails, the injected SFC is not going
   through the reference equations and every curve is suspect.
2. HFI is invariant to crown closure for the TSA23 fuel types, so crown closure
   cannot be the age signal.
3. HFI responds to crown fuel load and surface fuel consumption, which is why the
   curve is built through them.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from cffdrs.fbp import FBPInput, fbp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from baseline_hfi_curves import (
    _cfl_curve,
    _default_cfl,
    _default_sfc,
    _fit_tau,
    _hfi_with_sfc,
    _sat_ramp,
    _steady_state_age,
    _steady_state_attributes,
    _step_curve,
)

FUEL_TYPES = ["C2", "C3", "C7", "M2"]


@pytest.mark.parametrize("fuel_type", FUEL_TYPES)
@pytest.mark.parametrize("cc,cbh,cfl", [(45.0, 5.0, 0.0), (1.0, 0.5, 0.3), (80.0, 12.0, 1.2)])
def test_custom_hfi_matches_cffdrs_when_sfc_is_the_default(fuel_type, cc, cbh, cfl):
    """Parity: injecting the FBP default SFC must reproduce ``fbp()`` exactly."""
    ffmc, bui, ws = 91.0, 70.0, 15.0
    reference = fbp(
        FBPInput(
            fuel_type=fuel_type,
            ffmc=ffmc,
            bui=bui,
            ws=ws,
            elv=1000.0,
            cc=cc,
            cbh=cbh,
            cfl=cfl,
        )
    )[0].hfi
    custom = _hfi_with_sfc(
        fuel_type=fuel_type,
        ffmc=ffmc,
        bui=bui,
        ws=ws,
        cc=cc,
        cbh=cbh,
        cfl=cfl,
        sfc=_default_sfc(fuel_type, ffmc, bui),
    )
    assert custom == pytest.approx(reference, rel=1e-9)


@pytest.mark.parametrize("fuel_type", FUEL_TYPES)
def test_hfi_is_invariant_to_crown_closure(fuel_type):
    """FBP uses CC only for C6 (rate_of_spread.py, the cf branch)."""
    kwargs = {
        "fuel_type": fuel_type,
        "ffmc": 91.0,
        "bui": 70.0,
        "ws": 15.0,
        "cbh": 5.0,
        "cfl": 0.0,
        "sfc": _default_sfc(fuel_type, 91.0, 70.0),
    }
    lo = _hfi_with_sfc(cc=1.0, **kwargs)
    hi = _hfi_with_sfc(cc=95.0, **kwargs)
    assert lo == pytest.approx(hi, rel=1e-9)


def test_hfi_responds_to_crown_fuel_load():
    """CFL is a live lever, so the age curve is carried through it."""
    common = {
        "fuel_type": "C7",
        "ffmc": 91.0,
        "bui": 70.0,
        "ws": 15.0,
        "cc": 45.0,
        "cbh": 5.0,
        "sfc": _default_sfc("C7", 91.0, 70.0),
    }
    lo = _hfi_with_sfc(cfl=0.2, **common)
    hi = _hfi_with_sfc(cfl=1.8, **common)
    assert hi > lo * 1.05


def test_hfi_responds_to_surface_fuel_consumption():
    """SFC is a live lever, so the seral/accumulation signal reaches HFI."""
    common = {
        "fuel_type": "C7",
        "ffmc": 91.0,
        "bui": 70.0,
        "ws": 15.0,
        "cc": 45.0,
        "cbh": 5.0,
        "cfl": 0.5,
    }
    lo = _hfi_with_sfc(sfc=0.5, **common)
    hi = _hfi_with_sfc(sfc=3.0, **common)
    assert hi > lo * 1.05


def test_default_cfl_is_in_the_accepted_range():
    """A supplied CFL outside (0, 2] is silently replaced by cffdrs."""
    for fuel_type in FUEL_TYPES:
        value = _default_cfl(fuel_type)
        assert 0 < value <= 2, (fuel_type, value)


def test_steady_state_on_hfi_finds_the_first_flat_age():
    """A curve that plateaus at 900 from age 60 returns 60 at 1% tolerance."""
    ages = np.arange(0, 201)
    hfi = np.where(ages < 60, ages / 60.0 * 900.0, 900.0)
    assert _steady_state_age(hfi, ages, tol=0.01) == 60


def test_steady_state_on_hfi_is_tolerance_driven():
    """A slowly rising curve reaches 'steady' later at a tighter tolerance."""
    ages = np.arange(0, 201)
    hfi = 1000.0 * (1.0 - np.exp(-ages / 80.0))
    tight = _steady_state_age(hfi, ages, tol=0.005)
    loose = _steady_state_age(hfi, ages, tol=0.10)
    assert tight > loose


def test_steady_state_attributes_pins_to_last_age_when_still_rising():
    attrs = pd.DataFrame(
        {"age": [0, 10, 20, 30], "height_m": [0.0, 5.0, 11.0, 18.0], "cc_pct": [0.0, 5, 11, 18]}
    )
    assert _steady_state_attributes(attrs, tol=0.01) == 30


def test_cfl_curve_reaches_the_tabular_value_at_the_reference():
    """CFL equals the FBP fuel-type default when BA equals the reference."""
    got = _cfl_curve(np.array([30.0]), 30.0, 0.8, 1.0)[0]
    assert got == pytest.approx(0.8)


def test_cfl_curve_keeps_between_stand_differences():
    """Two stands with different BA must get different CFL at a shared reference.

    This is the property the per-AU normalisation destroys.
    """
    lo = _cfl_curve(np.array([15.0]), 30.0, 0.5, 1.0)[0]
    hi = _cfl_curve(np.array([45.0]), 30.0, 0.5, 1.0)[0]
    assert hi > lo
    assert hi == pytest.approx(0.75)
    assert lo == pytest.approx(0.25)


def test_cfl_curve_respects_the_cffdrs_ceiling():
    """Above 2 kg/m2 cffdrs would silently substitute the default."""
    got = _cfl_curve(np.array([200.0]), 30.0, 0.8, 1.0)[0]
    assert got == pytest.approx(2.0)


def test_sat_ramp_is_normalised_to_one_at_a_ss():
    """The ramp must land exactly on HFI_ss at a_ss, not approach it."""
    ages = np.arange(0, 201)
    curve = _sat_ramp(ages, 120, 30.0)
    assert curve[0] == 0.0
    assert curve[120] == pytest.approx(1.0)
    assert np.all(np.diff(curve) >= 0)


def test_fit_tau_recovers_a_known_timescale():
    """Synthetic data generated with tau=25 must be fitted back near 25."""
    ages = np.arange(0, 201)
    a_ss, hfi_ss = 150, 4000.0
    truth = hfi_ss * _sat_ramp(ages, a_ss, 25.0)
    tau, r2 = _fit_tau(ages, truth, a_ss, hfi_ss)
    assert tau == pytest.approx(25.0, rel=0.05)
    assert r2 > 0.999


def test_saturating_ramp_beats_linear_on_a_convex_curve():
    """The whole point: less error than the straight line on a convex curve."""
    ages = np.arange(0, 201)
    a_ss, hfi_ss = 120, 10000.0
    raw = hfi_ss * _sat_ramp(ages, a_ss, 30.0)
    tau, _ = _fit_tau(ages, raw, a_ss, hfi_ss)
    lin = _step_curve(a_ss, hfi_ss, ages, ramp="linear")
    sat = _step_curve(a_ss, hfi_ss, ages, ramp="saturating", tau=tau)
    mask = ages <= a_ss
    assert np.abs(sat[mask] - raw[mask]).mean() < 0.25 * np.abs(lin[mask] - raw[mask]).mean()


def test_saturating_step_curve_keeps_the_contract():
    """Starts at 0, quantised to whole kW/m, held at HFI_ss past a_ss."""
    ages = np.arange(0, 201)
    curve = _step_curve(120, 500.0, ages, ramp="saturating", tau=30.0)
    assert curve[0] == 0.0
    assert curve[120] == pytest.approx(500.0)
    assert curve[200] == pytest.approx(500.0)
    assert np.all(np.diff(curve) >= 0)
    assert np.allclose(curve, np.round(curve))


def test_step_curve_starts_at_zero_and_ends_at_hfi_ss():
    ages = np.arange(0, 201)
    curve = _step_curve(a_ss=100, hfi_ss=500.0, ages=ages)
    assert curve[0] == 0.0
    assert curve[100] == pytest.approx(500.0)
    assert curve[200] == pytest.approx(500.0)
    assert np.all(np.diff(curve) >= -1e-9), "curve must be non-decreasing"


def test_step_curve_has_unit_steps_on_a_fine_grid():
    """n = HFI_ss + 1 steps, so each step is just under 1 kW/m on a fine grid."""
    ages = np.arange(0, 100 + 1e-9, 0.01)
    curve = _step_curve(a_ss=100, hfi_ss=500.0, ages=ages)
    increments = np.unique(np.round(np.diff(curve), 9))
    non_zero = increments[increments > 0]
    assert len(non_zero) == 1, non_zero
    assert 500.0 / 501 == pytest.approx(non_zero[0], rel=1e-6)


def test_step_curve_is_a_ramp_at_annual_resolution():
    """Sampled yearly, the same curve rises smoothly to HFI_ss and then holds."""
    ages = np.arange(0, 201)
    curve = _step_curve(a_ss=100, hfi_ss=500.0, ages=ages)
    ramp = curve[:101]
    assert np.all(np.diff(ramp) > 0), "annual samples must rise through the ramp"
    assert float(np.median(np.diff(ramp))) == pytest.approx(5.0, abs=0.6)
