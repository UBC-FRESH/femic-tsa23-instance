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
| 0 | 20.875e9 | 20.846e9 | 20.821e9 | 0.139% | 0.259% |
| 1 | 21.052e9 | 21.023e9 | 20.996e9 | 0.140% | 0.266% |
| 2 | 21.224e9 | 21.194e9 | 21.168e9 | 0.140% | 0.263% |
| 3 | 21.391e9 | 21.361e9 | 21.335e9 | 0.141% | 0.261% |
| 4 | 21.553e9 | 21.523e9 | 21.498e9 | 0.141% | 0.258% |

The objective responds to treatment type (FT vs FB), to treated area, and to
timing (the FT reduction account grows slowly as stands move along the treated
curve; the FB effect is near-constant). That is the contrast the scheduler needs.

## The static reduction account, and the bug that blocked it

A baseline-minus-state curve evaluated at a common age reconciles with the
simulation only when the treatment preserves the fragment's age. The ForestModel
XML asks for exactly that on FT (`adjust="R"`), but WS4 did not honour it: `adjust`
was never parsed, `compiler.py` hard-coded `offset: 0`, the `treatments` schema had
no relative column, `sim/engine.py` set the offset absolutely, and
`Treatment.reset_offset` was declared but unused. Every compiled treatment reset
age to 0, FT included.

That was fixed upstream as `UBC-FRESH/ws4#1437` (branch
`fix/1437-relative-age-adjustment`). `treatments` now carries a `relative` column,
relative offset 0 preserves age, and absolute offset 0 still resets it.

Verification on this dataset, 50-year simulation:

| offset | FT HFI | FT reduction account | residual (baseline − HFI − reduction) |
| ---: | ---: | ---: | ---: |
| -1 | 20,875,269,427 | 0 | **0.00** |
| 0 | 20,846,179,879 | 29,089,549 | **0.00** |
| 1 | 21,022,880,989 | 29,406,273 | **0.00** |
| 2 | 21,194,069,125 | 29,722,996 | **0.00** |
| 3 | 21,360,969,656 | 30,039,720 | **0.00** |

The identity closes exactly for the age-preserving states. The FB schedule, which
is absolute and resets age, still carries no reduction account, by design.

**This changes the measured treatment benefit by a factor of about 7.6.** Before
the fix, FT appeared to move landscape HFI by 1.065%; the apparent benefit included
an age reset the treatment does not perform. With relative age honoured, FT moves
it by 0.139% (29.1e6 kW/m-ha). FB, being absolute either way, is unchanged at
0.259%.

## Sensitivity: `sfc_tau` and `cfl_exponent`

Both are uncalibrated, so the treatment curves were regenerated over a grid:
`sfc_tau` in {5, 10, 20, 40} years and `cfl_exponent` in {0.5, 1.0, 1.5}. Each run is one
second. The table reports the median `delta_pct_of_baseline` at the baseline steady state,
per state.

| `sfc_tau` | `cfl_exp` | ft50 | sf_ft50 | fb |
| ---: | ---: | ---: | ---: | ---: |
| 5 | 0.5 | 4.56% | 72.12% | 91.56% |
| 5 | 1.0 | 7.28% | 75.65% | 91.46% |
| 5 | 1.5 | 9.09% | 78.03% | 91.38% |
| 10 | 0.5 | 4.56% | 72.12% | 91.56% |
| 10 | 1.0 | 7.28% | 75.65% | 91.46% |
| 10 | 1.5 | 9.09% | 78.03% | 91.38% |
| 20 | 0.5 | 4.71% | 71.85% | 91.61% |
| **20** | **1.0** | **7.36%** | **75.63%** | **91.47%** |
| 20 | 1.5 | 9.12% | 78.02% | 91.41% |
| 40 | 0.5 | 5.01% | 71.34% | 91.71% |
| 40 | 1.0 | 8.09% | 75.22% | 91.60% |
| 40 | 1.5 | 10.33% | 77.85% | 91.60% |

Range across the grid: ft50 4.56-10.33%, sf_ft50 71.34-78.03%, fb 91.38-91.71%.

**`cfl_exponent` is the parameter to own.** It moves the thinning effect by a factor of
2.3 (4.56% to 10.33%), which is the difference between thinning being irrelevant and being
a plausible competitor to surface-fuel removal at the margin. `sfc_tau` moves it by less
than 1 percentage point across an eight-fold range, so the litterfall timescale is
second-order and does not need calibrating before the exponent does.

**Fuel breaks are insensitive to both** (91.4-91.7%), by construction: the break removes
the canopy and most surface fuel whatever the allometry says, so its effect is carried by
the state definition rather than by these parameters.

Implication for the objective: the ranking of levers is stable (FB > SF > FT everywhere in
the grid), but the *magnitude* of the FT lever, and therefore its cost-effectiveness against
FB, is uncertain by 2.3x. Calibrate `cfl_exponent` from measured crown biomass before
quoting an FT benefit in the thesis; `sfc_tau` can stay at 20 with a sensitivity note.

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
