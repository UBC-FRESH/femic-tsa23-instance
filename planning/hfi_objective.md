# The HFI objective and the clearcut trap

Status: first optimizer run done; the objective as posed has a perverse incentive.
Date: 2026-11-28.
Config: `config/hfi_objective.yaml`. Dataset: `runtime/ws4/compiled_hfi_v3`.

> **Cost figures in this file use a single-year hazard bound.** Every objective here bounds
> `feature.FuelHazard` at year 4 only, at 996,237 — the untreated baseline hazard *in that
> year*. The baseline falls to 988,816 by year 10, so plans can sit on the year-4 bound and
> still exceed no management later; the converged least-cost plan does, by up to 3.5%. The
> restated price, with hazard bounded in every year, is in `planning/concurrent_harvest.md`
> ("Restating the price with hazard bounded in every year"). Read the per-year figures there
> before quoting any cost from this file.
>
> The curve itself remains a curve of an **HFI-only** world: in these runs HFI was the only fire
> constraint, so it was binding by construction. In the concurrent setting, with hazard bounded
> every year, the HFI target is **slack** — removing it altogether changes the converged spend
> by 1.0%, inside the convergence tolerance.
>
> **This curve is no longer the headline trade-off.** The binding constraint is the per-year
> hazard rule, and its price curve — linear at about $5.4M per 0.1 point up to 2% of allowed
> headroom, then slack — is in `planning/concurrent_harvest.md`, "The price of hazard
> protection: a response curve". Quote that curve, not this one, for the cost of fire
> protection.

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
<= 21,335,000,000 kW/m-ha and `feature.FuelHazard` <= 996,237, under the same cost
ceilings. A clearcut's age reset is credited by one target and its slash pulse is charged
by the other, so the incentive that dominated the HFI-only run disappears. The HFI target
sits just below what the seed achieves (21,335,237,900), so the search has to improve on it.

Seeded with the 421-block fuel-break schedule (`runtime/ws4/risk_opt_noCC_seeded/schedule.csv`),
8 minutes, `--years 10` (the target is at year 4):

```
feature.HeadFireIntensity 21,334,873,612  <= 21,335,000,000   met (penalty 0)
feature.FuelHazard           994,647      <= 996,237          met
product.FuelBreakCost     12,618,346      <= 25,000,000       met
product.FuelTreatmentCost     72,408      <= 50,000,000       met
```

446 treatments: 436 FB, 7 CC, 2 FT, 1 SF. Simulated independently over 50 years:

| offset | HFI baseline | HFI optimised | change | hazard baseline | hazard optimised | change |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 20,875,269,427 | 20,821,396,497 | -0.258% | 1,015,743 | 1,014,210 | -0.151% |
| 1 | 21,052,287,261 | 20,996,424,671 | -0.265% | 1,008,222 | 1,006,627 | -0.158% |
| 3 | 21,391,009,377 | 21,334,873,612 | -0.262% | 996,237 | 994,647 | -0.160% |
| 4 | 21,553,336,040 | 21,497,343,668 | -0.260% | 992,334 | 990,744 | -0.160% |
| 9 | 22,277,797,685 | 22,221,144,983 | -0.254% | 988,816 | 987,260 | -0.157% |

Both accounts improve at every period, and the optimizer's reported year-4 values match the
simulation at offset 3 exactly.

### The frontier (superseded)

These four points were computed **before** the WS4 same-year-chain and relative-age fixes
(`UBC-FRESH/ws4#1440`). At that time the evaluator under-priced FT by 2x and surface fuel
entirely, so the spend column is not trustworthy and the points must not be quoted. They are
kept only to show the shape the old model produced.

Same objective and seed, three tighter HFI targets, 10 minutes each
(`runtime/ws4/hfi_frontier.csv`, produced by `scripts/hfi_frontier_report.py`):

| HFI target | achieved | reduction | target met | FB cost | total spend | FB | FT | SF | CC |
| ---: | ---: | ---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 21,335,000,000 | 21,334,873,612 | 0.262% | yes | $12.62M | $12.71M | 436 | 2 | 1 | 7 |
| 21,330,000,000 | 21,330,666,168 | 0.282% | no | $12.92M | $13.63M | 460 | 17 | 11 | 45 |
| 21,325,000,000 | 21,325,915,611 | 0.304% | no | $13.36M | $14.59M | 479 | 32 | 18 | 79 |
| 21,320,000,000 | 21,322,955,229 | 0.318% | no | $13.67M | $14.91M | 482 | 36 | 22 | 84 |

`feature.FuelHazard` met its ceiling in every run (994,647-994,731 against 996,237), so the
frontier is a genuine HFI-versus-spend trade rather than a hazard-versus-spend one.

Two things to read off it. Returns diminish sharply: the first 0.26% costs $12.7M and the
next 0.06% costs $2.2M, because the fuel-break count saturates near 480 while the search
starts substituting clearcuts and thinning. And the fuel-break ceiling is *not* binding
($13.7M of $25M), so the plateau is a search limit, not a budget limit.

### The response curve (no invented budget)

`config/hfi_response_curve.yaml`: two bounds only — HFI at the target year, hazard no worse
than the untreated baseline. No budget, no yield floor, no cost weight. Each target was run
to convergence (window 5, tolerance 1e-4, 5 chunks, none truncated) and then **simulated** to
measure what it actually spent.

| HFI target | achieved | reduction | hazard | measured spend | treatments | penalty |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 21,350,000,000 | 21,335,237,900 | 0.2607% | 994,636 | $12.64M | 435 | 0.00 |
| 21,250,000,000 | 21,249,820,877 | 0.6600% | 994,948 | $72.25M | 1,679 | 0.00 |
| 21,150,000,000 | 21,149,983,348 | 1.1268% | 994,402 | $133.40M | 3,039 | 0.00 |
| 21,050,000,000 | 21,050,129,706 | 1.5936% | 994,050 | $186.92M | 4,209 | 129,706 |

Marginal cost, between adjacent points:

| step | reduction gained | spend added | per percentage point |
| --- | ---: | ---: | ---: |
| 0.26% -> 0.66% | +0.399 pp | +$59.6M | $149M |
| 0.66% -> 1.13% | +0.467 pp | +$61.2M | $131M |
| 1.13% -> 1.59% | +0.467 pp | +$53.5M | $115M |

So roughly **$1.1-1.5M per 0.01% of landscape HFI reduction** over this range, with the
marginal rate easing slightly at larger programs. Hazard stays flat (994,050-994,948, all
below the 996,237 baseline), so nothing is being traded into slash.

Three caveats that belong with these numbers:

- **Spend is an upper bound.** The objective has no cost term, so the search had no reason to
  economise. A lexicographic cost pass on the same targets previously reached 0.66% for
  $22.9M against the $72.25M here, so the true least-cost curve lies well below this one. The
  shape and the ordering are meaningful; the absolute spend is not a floor.
- **The 0.26% point is the seed, not an optimum.** The existing 435-block fuel-break schedule
  already satisfies that target, so the search returned it unchanged.
- **The 1.59% point misses by 0.0006%** (129,706 kW/m-ha on a 21e9 account). It is the only
  point with a non-zero penalty.

With no time limit worth spending on every point, three earlier runs show where the floor
sits: the residual is consistently around 6.5e5 kW/m-ha (0.003%) and does not shrink with a
tighter target.

| HFI target | achieved | residual | time |
| ---: | ---: | ---: | ---: |
| 21,330,000,000 | 21,330,666,168 | 666,168 | 12 min |
| 21,320,000,000 | 21,332,654,457 | 654,457 | 10 min |
| 21,300,000,000 | 21,322,955,229 | 2,295,523 | 15 min |

Budget is not the binding constraint (about $13M of the $25M break ceiling is used), so the
floor is search granularity: each move adds or removes whole blocks, and the last block that
would close the gap overshoots. Reaching a genuinely tighter target needs either a longer
run or block aggregation. *(The ceiling quoted here is the invented split; it is noted only
to show it was not binding. See `config/README.md`.)*

### The lower bracket (cost pass)

The response curve above has no cost term, so its spend is an upper bound. A lexicographic
cost pass — the same fire bounds at weight 1e5, spend at weight 1, so the bounds are met
first and cost is then minimised — gives the other side. Both columns are measured by
simulation; the spend-tracking harness decided convergence on the spend, not on HFI (which is
pinned at the target during a cost pass).

| target | upper (no cost term) | lower (cost pass) | ratio | lower converged |
| ---: | ---: | ---: | ---: | :---: |
| 21,350,000,000 (0.26%) | $12.64M | **$4.49M** | 2.8x | yes, 7 chunks |
| 21,250,000,000 (0.66%) | $72.25M | **$18.97M** | 3.8x | yes, 7 chunks |
| 21,150,000,000 (1.13%) | $133.40M | $32.15M | 4.1x | no, 10-chunk cap |
| 21,050,000,000 (1.59%) | $186.92M | $46.37M | 4.0x | no, 10-chunk cap |

So the no-cost curve overstates the achievable cost by roughly **3-4x**, and the overstatement
grows with the target. The true least-cost schedule lies at or below the lower column; for
the two unconverged points the spend was still falling when the run stopped, so those are
ceilings on the lower bracket, not the bracket.

Three caveats on the lower column. The cost pass lets hazard drift a few units above the
996,237 bound (996,244-996,248, about 0.001%) — the weight ladder trades a hair of the bound
for spend, and that is visible in `report_targets.csv` rather than hidden. The cost pass
prefers many small cheap blocks, so the least-cost schedules are far more fragmented than
the feasibility ones; nothing in the objective penalises fragmentation.

The third is the serious one. These runs have **no harvest constraint and no cost on
clearcuts**, so the search clearcuts freely, and a clearcut buys HFI reduction for nothing
because it resets stand age. The 0.66% lower-bracket schedule
(`runtime/ws4/lower2_21250000000/chunk-7`) clearcuts **25,687,670 m3 on 106,277 ha**, 2.5x the
AAC, and with every FT/SF/FB treatment removed it still reaches **0.3509%** of the 0.66%
target. So the $18.97M is buying only the remaining ~0.31 pp of real mitigation, about $0.62M
per 0.01% — not 0.66 pp. Any cost-per-0.01% read off this column without that correction is
understated. The harvest-constrained version, where harvest is banded at the AAC so the
substitution is unavailable, is in `planning/concurrent_harvest.md`.

### Seeding matters

Unseeded over 10 minutes on ~100k blocks the search met the hazard target but reached only
0.06% of the HFI target on $4M. Seeding with a known fuel-break schedule is part of the
method, not a convenience: the metaheuristic refines a good schedule far better than it
builds one from nothing at this scale.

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
