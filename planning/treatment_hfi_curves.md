# Treatment-state HFI curves and the WS4 objective gradient

Status: implemented; 45 AUs x 11 states, compiled into the estate model and
verified to move the simulated objective.
Date: 2026-11-27.
Scripts: `scripts/treatment_hfi_curves.py`, `scripts/add_hfi_feature.py`.
Tests: `tests/test_treatment_hfi_curves.py`.

## Purpose

Chapter 2 asks whether a spatially explicit estate model can schedule fuel
mitigation optimally. The scheduler only has a solution space if the objective
distinguishes treated from untreated blocks. A flat post-treatment account gives
the metaheuristic no gradient, so treatment effect has to be a **curve**, not a
scalar.

`baseline_hfi_curves.py` produces the untreated curve. This layer produces the
treated curves and compiles them into the model as `feature.HeadFireIntensity`.

## State model

The compiled dataset carries 19 silvicultural state names. They reduce to six
effect classes, mapped in `state_effect()`:

| dataset state | effect class | attribute change |
| --- | --- | --- |
| `baseline` | baseline | none |
| `cc_pl_ftNN`, `baseline_ftNN` | thin, `NN`% basal-area removal | BA x (1-r); CBH rises; CFL follows BA |
| `sf_cc_pl_ftNN`, `sf_baseline_ftNN` | surface fuel | thinning plus SFC x (1-0.8) |
| `fb_cc_pl` | fuel break | canopy and CFL removed; SFC x 0.1 |
| `cc_pl` | clearcut | no canopy; SFC up to 2x for the first 10 yr |

FT intensity is read from the state name (`ft30` = 30% basal-area removal). Open
item: `config/silviculture.tsa23.yaml` declares low/medium/high as
0.35/0.45/0.55, which does not match the `ft30..ft60` labels; the label is used
because that is what the compiled dataset carries.

## Curve construction

Ramp geometry (steady-state age and timescale) is fitted **once on the baseline**
and shared by every state. The treatment changes the plateau, not the shape.
Fitting each state separately put fitting noise into the delta at young ages
(treated stands appeared hotter than baseline below age 20, which is a
construction artefact, not physics).

The 10-year yield grid also cannot represent the clearcut slash window, so the
grid is refined to `0, 1, 2, 3, 5` before the 10-year points.

## Result: effect size by state

Median at the baseline steady-state age, 45 AUs, p90 weather:

| state | HFI (kW/m) | delta (kW/m) | % of baseline |
| --- | ---: | ---: | ---: |
| baseline | 34,749 | 0 | 0 |
| ft30 | 32,718 | 1,880 | 4.4 |
| ft40 | 32,041 | 2,507 | 5.9 |
| ft50 | 31,364 | 3,134 | 7.4 |
| ft60 | 30,687 | 3,760 | 8.8 |
| sf_ft50 | 8,928 | 25,821 | 75.6 |
| fb | 2,786 | 31,951 | 91.5 |
| cc | 34,749 | 0 | 0 (at plateau) |

Two things follow. **Thinning is a weak HFI lever**: a 60% basal-area removal buys
8.8%. That is not a defect; it matches the instance's cost-effectiveness finding
that thinning is not a hazard tool at its price, because surface fuel dominates
total fuel consumption. **Surface-fuel removal and fuel breaks are strong**
(76% and 92%). The clearcut carries no plateau delta but is *hotter* early, as it
should be: raw HFI is +420 kW/m at age 1 and +1,060 at age 5 relative to baseline,
returning to baseline by age 10.

## WS4 wiring

`add_hfi_feature.py` parses `AU(<id>)` and `SILV_STATE(<state>)` from track names
and attaches the `feature.HeadFireIntensity` curve for every track:

```
tracks with the feature: 258825 of 258825 (missing 0)
distinct (au, state) curves: 471
```

The account is kW/m summed over hectares, so it is area-weighted and minimising it
is the scheduling objective.

## Measured gradient

Three schedules simulated on the compiled dataset, 50 years:

| offset | baseline | FT schedule | FB schedule | FT drop | FB drop |
| ---: | ---: | ---: | ---: | ---: | ---: |
| -1 | 20.875e9 | 20.875e9 | 20.875e9 | 0.000% | 0.000% |
| 0 | 20.875e9 | 20.653e9 | 20.821e9 | 1.065% | 0.259% |
| 1 | 21.052e9 | 20.836e9 | 20.996e9 | 1.025% | 0.266% |
| 2 | 21.224e9 | 21.014e9 | 21.168e9 | 0.988% | 0.263% |
| 3 | 21.391e9 | 21.187e9 | 21.335e9 | 0.953% | 0.261% |
| 4 | 21.553e9 | 21.355e9 | 21.498e9 | 0.920% | 0.258% |

The objective responds to treatment type (FT vs FB), to treated area, and to
timing (the FT effect decays as stands regrow; the FB effect is near-constant).
That is the contrast the scheduler needs.

## Why there is no static "reduction" account (yet)

A baseline-minus-state curve evaluated at a common age only reconciles with the
simulation when both are read at the same age, which requires the treatment to
preserve age. The ForestModel XML asks for exactly that for FT (`adjust="R"`), but
**WS4 does not implement relative age adjustment**:

1. `ws4/io/forest_model_xml.py:289-290` parses `minage`, `maxage` and `<assign>`
   transitions; the `adjust` attribute is never read.
2. `ws4/build/compiler.py` writes `"offset": 0` hard-coded for every treatment row.
3. `ws4/model/schema.py:113-125` has no relative/reset column on `treatments`.
4. `ws4/sim/engine.py:471` sets `offsets[index] = treatment[1]` (absolute).
5. `ws4/model/types.py:119` declares `reset_offset: bool = True`, unused anywhere.

So every compiled treatment resets age to 0, FT included. Measured consequence: the
static delta under-reported the FT drop by 2.2e8 kW/m-ha and the FB drop by 5.4e7,
with a residual that changes over time. The reduction account is therefore compiled
only for age-preserving states once WS4 honours relative adjustment; until then it
is an approximation that the simulator does not confirm.

The fix belongs in WS4, not in the instance: carry `adjust` through the parser and
compiler into a `relative` column, and apply `offset = offset + delta` instead of
`offset = delta` when relative. That is the change that makes `adjust="R"` mean
what Patchworks means by it.

## Caveats

- FT and SF effects persist for the rotation; the hazard feature uses a 20 yr
  window. The two representations are not yet reconciled.
- Regrowth of a thinned stand back onto the baseline trajectory is not modelled;
  the stand keeps the same age axis.
- The clearcut slash pulse is visible in the raw curve and in `feature.FuelHazard`,
  not in the monotone step curve.
- `sfc_reduction = 0.8`, `slash_decay = 10`, and the FT removal fractions are
  parameters, not calibrated values.

## Reproduce

```bash
python scripts/treatment_hfi_curves.py --scenario p90 \
    --states baseline ft30 ft40 ft50 ft60 sf_ft30 sf_ft40 sf_ft50 sf_ft60 fb cc \
    --out runtime/fire/treatment_hfi_curves.csv \
    --summary runtime/fire/treatment_hfi_summary.csv
python scripts/add_hfi_feature.py --dataset runtime/ws4/compiled_sf \
    --curves runtime/fire/treatment_hfi_curves.csv \
    --scenario p90 --out runtime/ws4/compiled_hfi
ws4 simulate --dataset runtime/ws4/compiled_hfi \
    --schedule runtime/ws4/ft_cap_new/schedule.csv --years 50 \
    --out runtime/ws4/hfi_final_ft
python -m pytest tests/test_treatment_hfi_curves.py -q
```
