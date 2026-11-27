"""Head-fire-intensity curves per TSA23 analysis unit **and silvicultural state**.

`baseline_hfi_curves.py` answers "what is HFI for an untreated stand at age a".
This script answers "what is HFI for a stand in state s at age a", and therefore
"what does the treatment buy": ``delta = baseline - state``.

Why it matters: WS4's metaheuristic optimises schedules against feature accounts.
If the post-treatment account is flat, the solver has no gradient. The delta curve
is that gradient, so it has to be a real function of age and state, not a scalar.

State model
-----------

The compiled dataset carries 19 state names. They reduce to six effect classes:

- ``baseline`` — untreated TIPSY trajectory.
- ``ftNN`` — commercial thinning with ``NN``% basal-area removal, read from the
  state name (``cc_pl_ft30`` -> 30%). Crown fuel load follows basal area; the
  crown base rises because thinning from below removes suppressed trees; surface
  fuel is unchanged (removal is the SF treatment's job).
- ``sf_ftNN`` — the FT state plus surface-fuel removal, ``--sfc-reduction 0.8``
  of the surface fuel load.
- ``fb`` — fuel break: canopy fuel removed and the surface kept bare.
- ``cc`` — clearcut: no canopy, slash pulse for the first ``--slash-decay`` years,
  then the stand re-develops along the baseline trajectory.

Documented simplifications, not hidden: FT and SF effects persist for the rotation
rather than decaying after the 20 yr hazard window used by
``complete_hazard_feature.py``; the regrowth of a thinned stand onto the baseline
trajectory is not modelled (the stand keeps the same age axis).

Usage::

    python scripts/treatment_hfi_curves.py --scenario p90 \
        --out runtime/fire/treatment_hfi_curves.csv \
        --summary runtime/fire/treatment_hfi_summary.csv
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from baseline_hfi_curves import (
    CBH_FLOOR,
    CBH_RATIO,
    CC_FLOOR,
    CFL_FLOOR,
    _cfl_curve,
    _default_cfl,
    _default_sfc,
    _fit_tau,
    _hfi_with_sfc,
    _steady_state_age,
    _step_curve,
)

FT_RE = re.compile(r"ft(\d+)$")


def state_effect(state: str, *, sfc_reduction: float, slash_decay: float) -> dict:
    """Return the attribute-modifying effect for a state name."""
    state = state.lower()
    if state.startswith("baseline") and "_ft" not in state:
        return {"kind": "baseline"}
    if state in ("cc_pl", "cc"):
        return {"kind": "clearcut", "slash_decay": slash_decay}
    if state.startswith("fb"):
        return {"kind": "fuel_break"}
    match = FT_RE.search(state)
    if match:
        removal = float(match.group(1)) / 100.0
        if state.startswith("sf_"):
            return {"kind": "surface_fuel", "removal": removal, "sfc_reduction": sfc_reduction}
        return {"kind": "thin", "removal": removal}
    raise ValueError(f"unmapped silvicultural state: {state!r}")


def state_attributes(
    effect: dict,
    *,
    age: np.ndarray,
    height: np.ndarray,
    ba: np.ndarray,
    cfl_mature: float,
    cfl_exponent: float,
    sfc_mature: float,
    sfc_tau: float,
    ba_ref: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (cfl, sfc, cbh) for one state, all functions of stand age."""
    ba_eff = ba.astype(float).copy()
    cbh = np.maximum(CBH_FLOOR, CBH_RATIO * height)
    sfc = sfc_mature * (1.0 - np.exp(-age / max(sfc_tau, 1e-6)))
    kind = effect["kind"]

    if kind == "thin":
        removal = effect["removal"]
        ba_eff = ba * (1.0 - removal)
        # Thinning from below removes suppressed trees, so the crown base rises;
        # keep it physically bounded by half the stand height.
        cbh = np.minimum(0.5 * height, cbh * (1.0 + removal))
    elif kind == "surface_fuel":
        removal = effect["removal"]
        ba_eff = ba * (1.0 - removal)
        cbh = np.minimum(0.5 * height, cbh * (1.0 + removal))
        sfc = sfc * (1.0 - effect["sfc_reduction"])
    elif kind == "fuel_break":
        ba_eff = np.zeros_like(ba)
        cbh = np.full_like(height, 10.0)
        sfc = sfc * 0.1
    elif kind == "clearcut":
        decay = np.clip(1.0 - age / max(effect["slash_decay"], 1e-6), 0.0, 1.0)
        sfc = sfc * (1.0 + decay)  # up to 2x surface fuel in the slash year
        ba_eff = np.where(age < effect["slash_decay"], 0.0, ba)

    cfl = _cfl_curve(ba_eff, ba_ref, cfl_mature, cfl_exponent)
    if kind in ("fuel_break", "clearcut"):
        cfl = np.where(ba_eff <= 0, CFL_FLOOR, cfl)
    return cfl, sfc, cbh


def build(
    *,
    attribute_curves: Path,
    fuel_path: Path,
    scenarios_path: Path,
    scenario: str,
    states: list[str],
    sfc_tau: float,
    cfl_exponent: float,
    sfc_reduction: float,
    slash_decay: float,
    hfi_tol: float,
    ramp: str,
    max_age: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (long curve table with state and delta, one-row-per-AU-state summary)."""
    attrs_all = pd.read_csv(attribute_curves)
    fuel = pd.read_csv(fuel_path, usecols=["au_id", "fuel_type"]).drop_duplicates()
    fuel_type = {int(a): str(f) for a, f in fuel.itertuples(index=False)}
    scen = pd.read_csv(scenarios_path)
    row = scen[scen["scenario"] == scenario]
    if row.empty:
        raise SystemExit(f"scenario {scenario!r} not in {scenarios_path}")
    s = row.iloc[0]
    ffmc, bui, ws = float(s.ffmc), float(s.bui), float(s.ws)

    cohort_ba_ref = float(
        np.nanmedian(
            attrs_all[attrs_all["age"] <= max_age].groupby("au_id")["ba_m2ha"].max().to_numpy()
        )
    )

    curve_rows: list[dict[str, object]] = []
    summary_rows: list[dict[str, object]] = []

    for au_id, attrs in attrs_all.groupby("au_id"):
        attrs = attrs[attrs["age"] <= max_age].sort_values("age").reset_index(drop=True)
        if attrs.empty:
            continue
        ft = fuel_type.get(int(au_id), "C3")
        # Short-duration effects (the clearcut slash window) fall between the
        # 10-year yield points, so refine the grid near zero.
        ages = np.array(
            sorted(set(attrs["age"].tolist()) | {a for a in (1, 2, 3, 5) if a <= max_age}),
            dtype=int,
        )
        height = np.interp(ages, attrs["age"], attrs["height_m"])
        cc = np.interp(ages, attrs["age"], attrs["cc_pct"])
        ba = np.interp(ages, attrs["age"], attrs["ba_m2ha"])
        cfl_mature = _default_cfl(ft)
        sfc_mature = _default_sfc(ft, ffmc, bui)

        per_state: dict[str, np.ndarray] = {}
        for state in states:
            effect = state_effect(state, sfc_reduction=sfc_reduction, slash_decay=slash_decay)
            cfl, sfc, cbh = state_attributes(
                effect,
                age=ages,
                height=height,
                ba=ba,
                cfl_mature=cfl_mature,
                cfl_exponent=cfl_exponent,
                sfc_mature=sfc_mature,
                sfc_tau=sfc_tau,
                ba_ref=cohort_ba_ref,
            )
            per_state[state] = np.array(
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

        # Ramp geometry is a property of stand development, so it is fitted once on
        # the baseline and shared by every state. The treatment changes the plateau
        # (amplitude), not the shape; comparing curves with different a_ss/tau would
        # put fitting noise into the delta at young ages.
        baseline = per_state["baseline"]
        base_ss = _steady_state_age(baseline, ages, hfi_tol)
        base_idx = int(np.flatnonzero(ages == base_ss)[0])
        base_ss_value = float(baseline[base_idx])
        base_tau, base_r2 = (float("nan"), float("nan"))
        if ramp == "saturating":
            base_tau, base_r2 = _fit_tau(ages, baseline, base_ss, base_ss_value)
        base_step = _step_curve(base_ss, base_ss_value, ages, ramp=ramp, tau=base_tau)

        steps: dict[str, np.ndarray] = {}
        fits: dict[str, tuple[int, float, float, float]] = {}
        for state, hfi in per_state.items():
            hfi_ss = float(hfi[base_idx])
            steps[state] = _step_curve(base_ss, hfi_ss, ages, ramp=ramp, tau=base_tau)
            fits[state] = (base_ss, hfi_ss, base_tau, base_r2)

        for state in states:
            hfi = per_state[state]
            step = steps[state]
            a_ss, hfi_ss, tau, r2 = fits[state]
            delta = baseline - hfi
            delta_step = base_step - step
            for i, age in enumerate(ages):
                curve_rows.append(
                    {
                        "au_id": int(au_id),
                        "stratum_code": str(attrs["stratum_code"].iloc[0]),
                        "fuel_type": ft,
                        "scenario": scenario,
                        "state": state,
                        "age": int(age),
                        "hfi_kw_per_m": round(float(hfi[i]), 3),
                        "hfi_step_kw_per_m": round(float(step[i]), 3),
                        "delta_vs_baseline_kw_per_m": round(float(delta[i]), 3),
                        "delta_step_kw_per_m": round(float(delta_step[i]), 3),
                    }
                )
            summary_rows.append(
                {
                    "au_id": int(au_id),
                    "stratum_code": str(attrs["stratum_code"].iloc[0]),
                    "fuel_type": ft,
                    "scenario": scenario,
                    "state": state,
                    "a_ss_yr": a_ss,
                    "hfi_ss_kw_per_m": round(hfi_ss, 1),
                    "baseline_hfi_ss_kw_per_m": round(base_ss_value, 1),
                    "delta_at_a_ss_kw_per_m": round(base_ss_value - hfi_ss, 1),
                    "delta_pct_of_baseline": round(
                        100.0 * (base_ss_value - hfi_ss) / base_ss_value, 2
                    )
                    if base_ss_value > 0
                    else 0.0,
                    "ramp_tau_yr": round(tau, 2) if np.isfinite(tau) else None,
                    "ramp_r2": round(r2, 4) if np.isfinite(r2) else None,
                }
            )

    return pd.DataFrame(curve_rows), pd.DataFrame(summary_rows)


def main() -> None:
    """Entry point."""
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
    parser.add_argument(
        "--states",
        nargs="+",
        default=["baseline", "ft30", "ft40", "ft50", "ft60", "sf_ft50", "fb", "cc"],
    )
    parser.add_argument("--sfc-tau", type=float, default=20.0)
    parser.add_argument("--sfc-reduction", type=float, default=0.8)
    parser.add_argument("--slash-decay", type=float, default=10.0)
    parser.add_argument("--cfl-exponent", type=float, default=1.0)
    parser.add_argument("--hfi-tolerance", type=float, default=0.02)
    parser.add_argument("--ramp", choices=("saturating", "linear"), default="saturating")
    parser.add_argument("--max-age", type=int, default=350)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    args = parser.parse_args()

    curves, summary = build(
        attribute_curves=args.attribute_curves,
        fuel_path=args.fuel_types,
        scenarios_path=args.scenarios,
        scenario=args.scenario,
        states=args.states,
        sfc_tau=args.sfc_tau,
        cfl_exponent=args.cfl_exponent,
        sfc_reduction=args.sfc_reduction,
        slash_decay=args.slash_decay,
        hfi_tol=args.hfi_tolerance,
        ramp=args.ramp,
        max_age=args.max_age,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    curves.to_csv(args.out, index=False)
    summary.to_csv(args.summary, index=False)
    print(
        f"wrote {args.out} ({len(curves)} rows; {curves.au_id.nunique()} AUs x "
        f"{curves.state.nunique()} states x {curves.age.nunique()} ages)"
    )


if __name__ == "__main__":
    main()
