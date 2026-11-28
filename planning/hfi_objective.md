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

## The combined objective (working)

`config/hfi_hazard_objective.yaml` puts both accounts in the same search: HFI at year 4
<= 21,340,000,000 kW/m-ha and `feature.FuelHazard` <= 996,237, under the same cost
ceilings. A clearcut's age reset is credited by one target and its slash pulse is charged
by the other, so the incentive that dominated the HFI-only run disappears.

The search had to be seeded. Unseeded over 10 minutes it reached the hazard target but
only 0.06% of the HFI target and spent $4M of $100M: the landscape has ~100k blocks and
10 minutes is not enough to find the high-leverage ones. Seeded with the 421-block
fuel-break schedule (`runtime/ws4/risk_opt_noCC_seeded/schedule.csv`) it converged:

```
feature.HeadFireIntensity 21,335,237,900  <= 21,340,000,000   met (penalty 0)
feature.FuelHazard           994,636      <= 996,237          met
product.FuelBreakCost     12,636,307      <= 25,000,000       met
```

435 fuel breaks, $12.6M of the $25M break ceiling, no clearcuts. Simulated independently
over 50 years:

| offset | HFI baseline | HFI optimised | change | hazard baseline | hazard optimised | change |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 20,875,269,427 | 20,821,198,672 | -0.259% | 1,015,743 | 1,014,204 | -0.152% |
| 1 | 21,052,287,261 | 20,996,227,374 | -0.266% | 1,008,222 | 1,006,621 | -0.159% |
| 3 | 21,391,009,377 | 21,335,237,900 | -0.261% | 996,237 | 994,636 | -0.161% |
| 4 | 21,553,336,040 | 21,497,698,819 | -0.258% | 992,334 | 990,733 | -0.161% |
| 9 | 22,277,797,685 | 22,222,782,763 | -0.247% | 988,816 | 987,264 | -0.157% |

Both accounts improve at every period, and the optimizer's reported year-4 values match
the simulation at offset 3 exactly. At this target and budget the solution is entirely
fuel breaks: they are the only lever that reaches a landscape-scale HFI target inside the
cost ceiling, which is consistent with the per-hectare ordering (FB 91.5%, SF 75.6%,
FT 8.8%).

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

- Raise the HFI target and record the frontier (HFI reduction vs spend) rather than a single
  point, the way the hazard objective was reported.
- Add timber/yield targets so the search has a reason to choose FT or SF instead of
  fuel breaks everywhere; at this target the fire objective alone is a pure-break decision.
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
