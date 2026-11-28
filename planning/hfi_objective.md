# The HFI objective and the clearcut trap

Status: first optimizer run done; the objective as posed has a perverse incentive.
Date: 2026-11-28.
Config: `config/hfi_objective.yaml`. Dataset: `runtime/ws4/compiled_hfi_v3`.

## What was run

```
ws4 optimize --dataset runtime/ws4/compiled_hfi_v3 \
  --targets config/hfi_objective.yaml --time-limit 00:04:00 --threads 8 \
  --out runtime/ws4/hfi_opt
```

Target: `feature.HeadFireIntensity` at year 4 <= 21,340,000,000 kW/m-ha, with the usual
$100M cost ceilings (FT $50M, FB $25M, SF $25M).

Indexing note: the optimizer's "year 4" equals offset 3 in a `ws4 simulate` run
(-1, 0, 1, ...). A target copied from simulate's offset 4 is already met at baseline
and returns an empty schedule. Both numbers are recorded in the config.

## Result

The search produced a schedule of 228 treatments:

| treatment | count |
| --- | ---: |
| CC | 95 |
| FT | 54 |
| FB | 44 |
| SF | 35 |

It did not reach the target (penalty 4.7e7, status `above`), and it spent almost
nothing ($221k FT, $318k FB, $0 SF), so the search had not converged.

Simulated, the schedule moves the accounts by very little:

| account | baseline (year 4) | optimised | change |
| --- | ---: | ---: | ---: |
| `feature.HeadFireIntensity` | 21,391,009,377 | 21,387,316,808 | -0.017% |
| `feature.FuelHazard` | 996,237 | 996,318 | **+0.008%** |

## The finding

**The solver chose 95 clearcuts, and clearcutting is free HFI reduction in this
account.** `feature.HeadFireIntensity` is compiled from the monotone step curve, which
starts at 0 and rises; a clearcut resets the stand to age 0, so the account sees a young
stand with low intensity. The slash pulse that makes a fresh clearcut the hottest state
in the model (raw HFI +420 kW/m at age 1, +1,060 at age 5) is a transient the monotone
step curve cannot represent. `feature.FuelHazard` carries that pulse as a 2.0 multiplier
for three years, and it goes *up* under the optimised schedule.

So an HFI-only objective rewards the one treatment that raises near-term fire hazard.
That is a representation artefact, not a result about fuel management.

## What this means for Chapter 2

The gradient is real and the scheduler uses it: the account moves, and the solver
trades treatments against cost. That answers "can the estate model optimise against a
fire-response account" in the affirmative.

But the objective must not be HFI alone. Two options, not exclusive:

1. **Combine the accounts**: target `feature.HeadFireIntensity` *and* `feature.FuelHazard`
   at the same year, so a clearcut's slash spike is priced in the same objective that its
   age reset is credited in.
2. **Exclude CC from the fire objective** (keep it eligible for the timber objective), and
   let FB, which is a clearcut *plus disposal*, be the only way to reset a stand's fuel
   state.

Option 1 is the honest one: it keeps every state in the solution space and lets the
optimizer decide, which is what the thesis is asking. Option 2 is a defensible
simplification for a first result.

## Next

- Build the combined objective and rerun seeded, with a time limit long enough to converge
  (the 4-minute run did not).
- Report the frontier: HFI reduction vs spend, with the hazard account held or bounded.
- Compare against the hazard-objective frontier already measured (21,752 -> 21,076 at $100M).
- Decide whether the step-curve HFI is the right account for the objective at all, or
  whether the raw curve should be compiled alongside it for short-horizon effects.

## Reproduce

```bash
ws4 optimize --dataset runtime/ws4/compiled_hfi_v3 \
  --targets config/hfi_objective.yaml --time-limit 00:04:00 --threads 8 \
  --out runtime/ws4/hfi_opt
ws4 simulate --dataset runtime/ws4/compiled_hfi_v3 \
  --schedule runtime/ws4/hfi_opt/schedule.csv --years 50 --out runtime/ws4/hfi_opt_sim
```
