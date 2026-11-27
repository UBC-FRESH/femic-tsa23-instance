"""Baseline HFI yield curves per TSA23 analysis unit (Paradis method).

The method, as specified in the 2026-11 Basecamp thread:

1. Take the stand attributes that constitute the input vector of the HFI
   function.
2. Find the age ``a_ss`` at which that vector first reaches an approximately
   steady state.
3. Compute ``HFI_ss = HFI(a_ss)`` and hold HFI constant for all ages past it.
4. Connect ``(0, 0)`` to ``(a_ss, HFI_ss)`` with a step function. FBP returns
   integer kW/m, so the straight line is approximated by ``HFI_ss + 1``
   equal-age, unit-height steps.

## Why the input vector is (CFL, SFC, CBH) and not (height, crown closure)

FBP head-fire intensity is invariant to crown closure for C2/C3/C7/M2: crown
closure enters only the C6 branch of ``cffdrs/rate_of_spread.py``, and TSA23 has
no C6. It responds to crown base height, and more strongly to crown fuel load and
surface fuel consumption. A curve driven by height and crown closure is therefore
near-flat, which was the original symptom.

So the age-bearing variables are made explicit:

- ``CFL(a) = CFL_mature * (BA(a) / BA_max) ** exponent``
  Crown fuel load in kg/m2. Crown biomass scales with stand basal area, and the
  mature value is anchored to the FBP fuel-type default (Table 7, FCFDG 1992) so
  the curve converges to the standard fuel-type value. CFL is held in
  ``(0, 2]`` because ``cffdrs`` replaces anything outside that range with the
  default without warning.
- ``SFC(a) = SFC_mature * (1 - exp(-age / tau))``
  Surface fuel accumulates from litterfall and decays to a steady state; ``tau``
  is the accumulation timescale. The mature value is the FBP surface fuel
  consumption for the fuel type and weather, so the moisture dependence stays
  with FBP and only the age scaling is ours.
- ``CBH(a) = max(0.1, CBH_RATIO * height(a))``

Because ``cffdrs`` computes SFC internally and offers no override, HFI is
evaluated with the same FBP equations via ``_hfi_with_sfc``. A parity test asserts
that this path reproduces ``fbp()`` exactly when the FBP default SFC is used, so
the custom path cannot silently drift from the reference implementation.

Inputs: ``runtime/fire/au_attribute_curves.csv`` from
``scripts/build_au_attribute_curves.py`` (which carries SPH, DBH and basal area
from the BatchTIPSY ``stand-structure-basic`` indicator bank).

Usage::

    python scripts/baseline_hfi_curves.py --scenario p90 \
        --out runtime/fire/baseline_hfi_curves.csv \
        --summary runtime/fire/baseline_hfi_summary.csv \
        --plot runtime/fire/baseline_hfi_curves.png
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from cffdrs.constants import D1, D2, FUEL_TYPE_CODES, O1A, O1B, S1, S2, S3
from cffdrs.crown_base_height import _crown_base_height
from cffdrs.crown_fuel_load import _crown_fuel_load
from cffdrs.fire_intensity import fire_intensity
from cffdrs.foliar_moisture_content import foliar_moisture_content
from cffdrs.fwi import initial_spread_index
from cffdrs.rate_of_spread import _rate_of_spread_extended
from cffdrs.surface_fuel_consumption import _surface_fuel_consumption
from cffdrs.total_fuel_consumption import _total_fuel_consumption

DEFAULT_ELEV = 1000.0
CBH_RATIO = 0.15
CBH_FLOOR = 0.1
CC_FLOOR = 1.0
CFL_FLOOR = 0.001
CFL_CEILING = 2.0
DEFAULT_MAX_AGE = 350
DEFAULT_HFI_TOL = 0.02
DEFAULT_ATTR_TOL = 0.01
DEFAULT_SFC_TAU = 20.0
DEFAULT_CFL_EXPONENT = 1.0
PC_DEFAULT = 50.0
PDF_DEFAULT = 35.0
GFL_DEFAULT = 0.35


def _code(fuel_type: str) -> int:
    """Return the integer FBP fuel-type code."""
    return FUEL_TYPE_CODES[fuel_type]


def _default_cfl(fuel_type: str) -> float:
    """Return the FBP tabular crown fuel load (kg/m2) for a fuel type."""
    return float(_crown_fuel_load(_code(fuel_type), 0.0))


def _default_sfc(fuel_type: str, ffmc: float, bui: float) -> float:
    """Return the FBP surface fuel consumption (kg/m2) for the weather."""
    return float(_surface_fuel_consumption(_code(fuel_type), ffmc, bui, PC_DEFAULT, GFL_DEFAULT))


def _hfi_with_sfc(
    *,
    fuel_type: str,
    ffmc: float,
    bui: float,
    ws: float,
    cc: float,
    cbh: float,
    cfl: float,
    sfc: float,
    elv: float = DEFAULT_ELEV,
    lat: float = 55.0,
    # cffdrs normalises longitude to a positive west longitude
    # (FBPInput.__post_init__: "self.lon = -self.lon if self.lon < 0").
    lon: float = 120.0,
    dj: float = 180.0,
    d0: float = 0.0,
) -> float:
    """Return head-fire intensity (kW/m) with an explicit surface fuel consumption.

    Mirrors the head-fire chain of ``cffdrs.fire_behaviour_prediction`` for a
    flat site (gs = 0, so the net wind is the 10 m wind). Parity with ``fbp()``
    is asserted in the tests.
    """
    code = _code(fuel_type)
    cc_eff = 95.0 if cc <= 0 or cc > 100 else cc
    cbh_eff = _crown_base_height(code, cbh, 0.0, 0.0)
    cfl_eff = _crown_fuel_load(code, cfl)
    fmc = foliar_moisture_content(lat, lon, elv, dj, d0)
    if code in (D1, D2, S1, S2, S3, O1A, O1B):
        fmc = 0.0
    isi = initial_spread_index(ffmc, ws, True)
    ros_vars = _rate_of_spread_extended(
        code, isi, bui, fmc, sfc, PC_DEFAULT, PDF_DEFAULT, cc_eff, cbh_eff
    )
    cfb = ros_vars.cfb if cfl_eff > 0 else 0.0
    tfc = _total_fuel_consumption(code, cfl_eff, cfb, sfc, PC_DEFAULT, PDF_DEFAULT)
    return float(fire_intensity(tfc, ros_vars.ros))


def _fuel_type_by_au(path: Path) -> dict[int, str]:
    """Return ``au_id -> FBP fuel type`` from an existing FBP curve table."""
    curves = pd.read_csv(path, usecols=["au_id", "fuel_type"])
    return {int(au): str(ft) for au, ft in curves.drop_duplicates().itertuples(index=False)}


def _steady_state_age(series: np.ndarray, ages: np.ndarray, tol: float) -> int:
    """Return the first age after which ``series`` stays within ``tol`` of its end value.

    The asymptote is the value at the last modelled age. A series still moving at
    that age pins ``a_ss`` to the last age, which is the honest answer rather than
    an extrapolated one.
    """
    if series.size == 0:
        return 0
    asymptote = float(series[-1])
    if asymptote <= 0:
        return int(ages[-1])
    within = np.abs(series - asymptote) <= tol * abs(asymptote)
    still_steady = np.cumprod(within[::-1])[::-1].astype(bool)
    hits = np.flatnonzero(still_steady)
    return int(ages[hits[0]]) if hits.size else int(ages[-1])


def _steady_state_attributes(attrs: pd.DataFrame, tol: float) -> int:
    """Return the first age after which every structural attribute is steady."""
    values = attrs[["height_m", "cc_pct"]].to_numpy(dtype=float)
    asymptote = values[-1]
    scale = np.maximum(np.abs(asymptote), 1e-9)
    within = np.abs(values - asymptote) <= tol * scale
    still_steady = np.cumprod(within[::-1], axis=0)[::-1].all(axis=1)
    hits = np.flatnonzero(still_steady)
    return int(attrs["age"].iloc[hits[0]]) if hits.size else int(attrs["age"].iloc[-1])


def _cfl_curve(ba: np.ndarray, ba_ref: float, cfl_mature: float, exponent: float) -> np.ndarray:
    """Return crown fuel load (kg/m2) scaled by basal area relative to a reference.

    ``ba_ref`` is the anchor: CFL equals the FBP tabular value when a stand's basal
    area equals the reference. Anchoring to a cohort-wide reference keeps between-AU
    differences; anchoring to each AU's own maximum would collapse every AU of a
    fuel type onto the same curve.
    """
    rel = np.divide(ba, ba_ref, out=np.zeros_like(ba), where=ba_ref > 0)
    return np.clip(cfl_mature * np.power(rel, exponent), CFL_FLOOR, CFL_CEILING)


def _sat_ramp(ages: np.ndarray, a_ss: int, tau: float) -> np.ndarray:
    """Return the normalised saturating ramp, 0 at age 0 and exactly 1 at ``a_ss``.

    Normalising by ``1 - exp(-a_ss/tau)`` keeps the method's anchor: the ramp still
    lands on ``HFI_ss`` at ``a_ss`` rather than approaching it asymptotically.
    """
    if a_ss <= 0 or tau <= 0:
        return np.zeros_like(ages, dtype=float)
    clipped = np.minimum(ages, a_ss).astype(float)
    return (1.0 - np.exp(-clipped / tau)) / (1.0 - np.exp(-a_ss / tau))


def _fit_tau(
    ages: np.ndarray,
    raw: np.ndarray,
    a_ss: int,
    hfi_ss: float,
    *,
    lower: float = 1.0,
    upper_factor: float = 5.0,
    iterations: int = 80,
) -> tuple[float, float]:
    """Least-squares fit of the ramp timescale to the raw curve, over ``0 < age <= a_ss``.

    Golden-section search on log(tau), which needs no solver dependency and is
    deterministic. Returns ``(tau, r2)``; ``r2`` is the fit quality against the raw
    curve and is reported so a bad fit is visible rather than assumed away.
    """
    if a_ss <= 0 or hfi_ss <= 0:
        return float(a_ss), 0.0
    mask = (ages > 0) & (ages <= a_ss)
    if not mask.any():
        return float(a_ss), 0.0
    a = ages[mask].astype(float)
    y = raw[mask].astype(float)

    def sse(log_tau: float) -> float:
        pred = hfi_ss * _sat_ramp(a, a_ss, float(np.exp(log_tau)))
        return float(np.sum((pred - y) ** 2))

    lo = float(np.log(max(lower, 1e-3)))
    hi = float(np.log(max(a_ss * upper_factor, lower * 2.0)))
    inv_phi = (np.sqrt(5.0) - 1.0) / 2.0
    c = hi - inv_phi * (hi - lo)
    d = lo + inv_phi * (hi - lo)
    f_c, f_d = sse(c), sse(d)
    for _ in range(iterations):
        if f_c < f_d:
            hi, d, f_d = d, c, f_c
            c = hi - inv_phi * (hi - lo)
            f_c = sse(c)
        else:
            lo, c, f_c = c, d, f_d
            d = lo + inv_phi * (hi - lo)
            f_d = sse(d)
    tau = float(np.exp(0.5 * (lo + hi)))
    pred = hfi_ss * _sat_ramp(a, a_ss, tau)
    sse_best = float(np.sum((pred - y) ** 2))
    sst = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - sse_best / sst if sst > 0 else 0.0
    return tau, r2


def _step_curve(
    a_ss: int,
    hfi_ss: float,
    ages: np.ndarray,
    *,
    ramp: str = "linear",
    tau: float | None = None,
) -> np.ndarray:
    """Return the stepwise baseline HFI curve over ``ages``.

    ``n = HFI_ss + 1`` unit-height steps, so each step is ~1 kW/m. Age 0 is 0 by
    definition and the curve is held at ``HFI_ss`` past ``a_ss``.

    - ``ramp="linear"``: steps of equal age length, approximating a straight line
      from (0, 0) to (a_ss, HFI_ss).
    - ``ramp="saturating"``: steps of equal height but unequal age length, from the
      normalised saturating ramp with timescale ``tau``. This follows the convex
      shape of the underlying fuel accumulation instead of cutting under it.
    """
    n = max(1, round(hfi_ss) + 1)
    if a_ss <= 0 or hfi_ss <= 0:
        return np.zeros_like(ages, dtype=float)
    if ramp == "saturating" and tau and tau > 0:
        continuous = hfi_ss * _sat_ramp(ages, a_ss, tau)
        out = np.ceil(continuous)
        out = np.minimum(out, float(round(hfi_ss)))
    else:
        step_age = a_ss / n
        clipped = np.minimum(ages, a_ss)
        k = np.clip(np.floor(clipped / step_age).astype(int), 0, n - 1)
        out = (k + 1) * (hfi_ss / n)
    out[ages == 0] = 0.0
    out[ages >= a_ss] = hfi_ss
    return out


def build(
    *,
    attribute_curves: Path,
    fuel_path: Path,
    scenarios_path: Path,
    scenario: str,
    steady_on: str,
    hfi_tol: float,
    attr_tol: float,
    sfc_tau: float,
    cfl_exponent: float,
    cfl_ba_reference: str,
    ramp: str,
    max_age: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (long curve table, one-row-per-AU summary)."""
    attrs_all = pd.read_csv(attribute_curves)
    fuel_type = _fuel_type_by_au(fuel_path)
    scen = pd.read_csv(scenarios_path)
    row = scen[scen["scenario"] == scenario]
    if row.empty:
        raise SystemExit(f"scenario {scenario!r} not in {scenarios_path}")
    s = row.iloc[0]
    ffmc, bui, ws = float(s.ffmc), float(s.bui), float(s.ws)

    # Cohort basal-area reference: the median of each AU's maximum basal area.
    # Used as the CFL anchor when --cfl-ba-reference is cohort-median.
    au_max_ba = (
        attrs_all[attrs_all["age"] <= max_age]
        .groupby("au_id")["ba_m2ha"]
        .max()
        .to_numpy(dtype=float)
    )
    cohort_ba_ref = float(np.nanmedian(au_max_ba)) if au_max_ba.size else 0.0

    curve_rows: list[dict[str, object]] = []
    summary_rows: list[dict[str, object]] = []

    for au_id, attrs in attrs_all.groupby("au_id"):
        attrs = attrs[attrs["age"] <= max_age].sort_values("age").reset_index(drop=True)
        if attrs.empty:
            continue
        ft = fuel_type.get(int(au_id), "C3")
        ages = attrs["age"].to_numpy(dtype=int)
        height = attrs["height_m"].to_numpy(dtype=float)
        cc = attrs["cc_pct"].to_numpy(dtype=float)
        ba = attrs["ba_m2ha"].to_numpy(dtype=float)

        # CFL(a): crown fuel load scales with basal area against a reference.
        cfl_mature = _default_cfl(ft)
        if cfl_ba_reference == "cohort-median":
            ba_ref = cohort_ba_ref
        else:
            ba_ref = float(np.nanmax(ba)) if np.isfinite(ba).any() else 0.0
        cfl = _cfl_curve(ba, ba_ref, cfl_mature, cfl_exponent)

        # SFC(a): litterfall accumulation with a decay timescale.
        sfc_mature = _default_sfc(ft, ffmc, bui)
        sfc = sfc_mature * (1.0 - np.exp(-ages / max(sfc_tau, 1e-6)))

        cbh = np.maximum(CBH_FLOOR, CBH_RATIO * height)
        hfi = np.array(
            [
                _hfi_with_sfc(
                    fuel_type=ft,
                    ffmc=ffmc,
                    bui=bui,
                    ws=ws,
                    cc=max(CC_FLOOR, c),
                    cbh=h,
                    cfl=f,
                    sfc=sf,
                )
                for c, h, f, sf in zip(cc, cbh, cfl, sfc)
            ]
        )

        if steady_on == "hfi":
            a_ss = _steady_state_age(hfi, ages, hfi_tol)
        else:
            a_ss = _steady_state_attributes(attrs[["age", "height_m", "cc_pct"]], attr_tol)

        idx = int(np.flatnonzero(ages == a_ss)[0])
        hfi_ss = float(hfi[idx])
        tau, ramp_r2 = (float("nan"), float("nan"))
        if ramp == "saturating":
            tau, ramp_r2 = _fit_tau(ages, hfi, a_ss, hfi_ss)
        step = _step_curve(a_ss, hfi_ss, ages, ramp=ramp, tau=tau)

        for i, age in enumerate(ages):
            curve_rows.append(
                {
                    "au_id": int(au_id),
                    "stratum_code": str(attrs["stratum_code"].iloc[i]),
                    "fuel_type": ft,
                    "scenario": scenario,
                    "age": int(age),
                    "height_m": round(float(height[i]), 3),
                    "cc_pct": round(float(cc[i]), 3),
                    "cbh_m": round(float(cbh[i]), 3),
                    "cfl_kg_m2": round(float(cfl[i]), 4),
                    "sfc_kg_m2": round(float(sfc[i]), 4),
                    "ba_m2ha": round(float(ba[i]), 3),
                    "hfi_raw_kw_per_m": round(float(hfi[i]), 3),
                    "hfi_step_kw_per_m": round(float(step[i]), 3),
                }
            )
        summary_rows.append(
            {
                "au_id": int(au_id),
                "stratum_code": str(attrs["stratum_code"].iloc[0]),
                "fuel_type": ft,
                "scenario": scenario,
                "steady_on": steady_on,
                "ramp": ramp,
                "ramp_tau_yr": round(tau, 2) if np.isfinite(tau) else None,
                "ramp_r2": round(ramp_r2, 4) if np.isfinite(ramp_r2) else None,
                "a_ss_yr": a_ss,
                "hfi_ss_kw_per_m": round(hfi_ss, 1),
                "n_steps": max(1, round(hfi_ss) + 1),
                "step_age_yr": round(a_ss / max(1, round(hfi_ss) + 1), 4),
                "hfi_raw_at_max_age": round(float(hfi[-1]), 1),
                "hfi_raw_at_age0": round(float(hfi[0]), 1),
                "hfi_change_0_to_max_pct": round(
                    100.0 * (float(hfi[-1]) - float(hfi[0])) / float(hfi[-1]), 2
                )
                if hfi[-1] > 0
                else 0.0,
                "cfl_mature_kg_m2": round(cfl_mature, 4),
                "cfl_ba_reference": cfl_ba_reference,
                "cfl_ba_reference_m2ha": round(float(ba_ref), 3),
                "sfc_mature_kg_m2": round(sfc_mature, 4),
                "cfl_at_a_ss": round(float(cfl[idx]), 4),
                "sfc_at_a_ss": round(float(sfc[idx]), 4),
                "ba_at_a_ss_m2ha": round(float(ba[idx]), 3),
            }
        )

    return pd.DataFrame(curve_rows), pd.DataFrame(summary_rows)


def _plot(curves: pd.DataFrame, summary: pd.DataFrame, out: Path) -> None:
    """Write a multi-panel diagnostic: one panel per AU, shared scale per fuel type."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    order = summary.sort_values(["fuel_type", "au_id"])
    aus = list(order["au_id"])
    ymax = {
        ft: float(curves[curves["fuel_type"] == ft]["hfi_raw_kw_per_m"].max())
        for ft in summary["fuel_type"].unique()
    }
    cols = 5
    rows = int(np.ceil(len(aus) / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(cols * 3.2, rows * 2.4), squeeze=False)
    for ax, au in zip(axes.ravel(), aus):
        sub = curves[curves["au_id"] == au]
        s = summary[summary["au_id"] == au].iloc[0]
        ax.plot(sub["age"], sub["hfi_raw_kw_per_m"], lw=0.9, color="0.55", label="FBP (raw)")
        ax.step(sub["age"], sub["hfi_step_kw_per_m"], where="post", lw=1.4, label="step")
        ax.axvline(s["a_ss_yr"], ls=":", lw=0.8, color="C3")
        ax.set_ylim(0, ymax[s["fuel_type"]] * 1.05)
        ax.set_title(f"AU {au} {s['stratum_code']} ({s['fuel_type']})", fontsize=7)
        ax.tick_params(labelsize=6)
    for ax in axes.ravel()[len(aus) :]:
        ax.axis("off")
    fig.suptitle(
        "Baseline HFI by AU, grouped by FBP fuel type (shared y within type); dotted line = a_ss",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    fig.savefig(out, dpi=150)
    plt.close(fig)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--attribute-curves",
        type=Path,
        default=Path("runtime/fire/au_attribute_curves.csv"),
    )
    parser.add_argument(
        "--fuel-types", type=Path, default=Path("runtime/fire/fbp_stand_curves.csv")
    )
    parser.add_argument("--scenarios", type=Path, default=Path("runtime/fire/fwi_scenarios.csv"))
    parser.add_argument("--scenario", default="p90")
    parser.add_argument("--steady-on", choices=("hfi", "attributes"), default="hfi")
    parser.add_argument("--hfi-tolerance", type=float, default=DEFAULT_HFI_TOL)
    parser.add_argument("--attr-tolerance", type=float, default=DEFAULT_ATTR_TOL)
    parser.add_argument("--sfc-tau", type=float, default=DEFAULT_SFC_TAU)
    parser.add_argument("--cfl-exponent", type=float, default=DEFAULT_CFL_EXPONENT)
    parser.add_argument(
        "--cfl-ba-reference",
        choices=("au-max", "cohort-median"),
        default="cohort-median",
        help=(
            "Basal-area anchor for CFL. cohort-median uses the cohort-wide median of AU "
            "maximum basal area, so the tabular CFL belongs to the median-density mature "
            "stand and between-AU differences survive; au-max normalises each AU to its "
            "own maximum, which collapses every AU of a fuel type onto the same curve."
        ),
    )
    parser.add_argument(
        "--ramp",
        choices=("saturating", "linear"),
        default="saturating",
        help=(
            "Shape of the step curve between (0, 0) and (a_ss, HFI_ss). saturating fits "
            "a normalised exponential to the raw curve and quantises it to 1 kW/m steps "
            "of unequal age length; linear reproduces the equal-age-length straight line."
        ),
    )
    parser.add_argument("--max-age", type=int, default=DEFAULT_MAX_AGE)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--plot", type=Path, default=None)
    return parser


def main() -> None:
    """Entry point."""
    args = _build_parser().parse_args()
    curves, summary = build(
        attribute_curves=args.attribute_curves,
        fuel_path=args.fuel_types,
        scenarios_path=args.scenarios,
        scenario=args.scenario,
        steady_on=args.steady_on,
        hfi_tol=args.hfi_tolerance,
        attr_tol=args.attr_tolerance,
        sfc_tau=args.sfc_tau,
        cfl_exponent=args.cfl_exponent,
        cfl_ba_reference=args.cfl_ba_reference,
        ramp=args.ramp,
        max_age=args.max_age,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    curves.to_csv(args.out, index=False)
    summary.to_csv(args.summary, index=False)
    if args.plot:
        _plot(curves, summary, args.plot)
    print(
        f"wrote {args.out} ({len(curves)} rows) and {args.summary} "
        f"({len(summary)} AUs, scenario {args.scenario}, steady_on {args.steady_on})"
    )


if __name__ == "__main__":
    main()
