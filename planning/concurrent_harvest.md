# Fuel mitigation scheduled concurrently with timber supply

Status: current least-cost result $124,969,268 (every-year hazard, hard harvest floor).
Date: 2026-12-01.
Current configs: `config/hfi_cost_with_harvest_all_years.yaml` (headline),
`config/hfi_cost_with_harvest_hfi_baseline.yaml` (HFI-slack test),
`config/hfi_cost_with_harvest_headroom_*.yaml` (hazard response ladder).
Historical configs (superseded, kept for provenance): `hfi_with_harvest.yaml`,
`hfi_cost_with_harvest.yaml`, `harvest_only.yaml`, `hfi_cost_with_harvest_all_years_softfloor.yaml`.
Scripts: `scripts/decompose_mitigation.py`, `scripts/decompose_by_year.py`,
`scripts/hazard_by_year.py`, `scripts/hazard_response_report.py`.

> **Current numbers (2026-12-01).** The current least-cost result is **$124,969,268** with hazard
> bounded in **every year** at the untreated baseline, a hard harvest floor, and HFI at 21.25e9:
> `runtime/ws4/cost_all_years_minw`, 5 chunks, converged (window 5.7e-3). Sections describing
> $23.25M, $127,114,771 or a year-4-only hazard bound are **historical** and were superseded by
> that run; the hazard response curve (~$55M per percentage point) is in this file too. The WUI
> programme and the interface check are in `planning/wui_programme.md`.

## The harvest level is the published AAC

The 100 Mile House TSA determination of November 2013 (`23ts13ra.pdf`, p.30) sets:

- 2,000,000 m3/yr from 7 November 2013 to 7 November 2018, of which at most 500,000 m3/yr
  from live trees;
- **1,000,000 m3/yr from 7 November 2018 until the next determination**, of which at most
  500,000 m3/yr from live trees.

For a 10-year horizon the harvest floor is therefore **10,000,000 m3**. That is a published
number, not a modelling invention.

## Why two optimisations do not decompose anything

The first attempt ran a harvest-only optimisation (harvest floor, no fire target) against a
harvest-plus-mitigation one. It failed as a control: with only a floor to satisfy, the
"harvest-only" search still bought 1,511 thinning and 1,001 surface-fuel treatments, and the
flat objective made the resulting HFI arbitrary — it even came out *lower* than the run with
fire targets. Two searches cannot isolate a treatment effect.

The defensible control is inside one schedule: take the mitigation run's **own CC blocks**,
remove every FT/SF/FB treatment, and simulate that. The difference is what the treatments
bought on the same harvest landscape.

## Result

Run: `runtime/ws4/decomp_b` — harvest floor 10,000,000 m3, HFI <= 21,250,000,000,
hazard <= 996,237, 400,000 iterations. It harvested 10,000,364 m3 with 7,978 treatments
(2,722 CC, 2,789 FB, 1,493 FT, 974 SF).

| | HFI | reduction vs untreated | hazard | hazard vs untreated |
| --- | ---: | ---: | ---: | ---: |
| untreated landscape | 21,391,009,377 | — | 996,237 | — |
| same CC blocks, mitigation removed | 21,322,854,382 | 0.32% | 999,514 | **+0.33%** |
| schedule as built | 21,189,094,490 | 0.94% | 995,251 | -0.10% |

**The harvest program alone buys 0.32% of HFI reduction and raises hazard 0.33%** — the
slash pulse, as expected. The mitigation treatments add **0.63 percentage points** of HFI
reduction and pull hazard back below the untreated baseline.

Spend on mitigation: **$329,415,748**, i.e. about **$5.27M per 0.01%** of mitigation
reduction. That is an upper bound: the objective contains no cost term, so the search had no
reason to economise, and it over-achieved the HFI target (21.189e9 against the 21.25e9
requested).

## Caveats

- **Clearcuts have no cost account in this model.** CC is free, so the decomposition prices
  mitigation only; harvest cost is absent, and any "cost of the harvest program" is
  unrepresented.
- **No cost term**, so spend is an upper bound on the least-cost mitigation for the same
  harvest.
- The CC-only counterfactual holds the harvest blocks fixed. A different harvest program
  would produce a different base HFI, so the 0.32% is specific to this schedule, not a
  general property of harvesting at AAC.
- Hazard is read at the target year only; the slash pulse peaks earlier.

## What this establishes

The model now runs the two things concurrently: a harvest program at the published AAC, and
fuel mitigation scheduled inside it. The mitigation is doing measurable work — 0.63 pp of
reduction and a 0.43 pp swing in hazard against the harvest-only landscape — rather than
riding on an artefact of an empty world.

## The least-cost version (converged)

`config/hfi_cost_with_harvest.yaml`: the same obligations, with the three treatment cost
accounts minimised at weight 1 and the fire bounds and harvest band at 1e5.

The harvest band needed closing, not just for realism. CC has no cost account and resets
stand age, so an objective with a harvest *floor* alone can meet an HFI bound by clearcutting
without limit — the substitution is free. The band is `10,000,000 <= yield <= 10,100,000` m3.
The 1% headroom is a stated numerical device (block scheduling cannot land on an exact
volume); it is also small enough to be harmless, because the decomposition prices clearcutting
at 0.0375 pp of HFI reduction per million m3, so 100,000 m3 is worth 0.0037 pp against a
0.66 pp target. `tests/test_concurrent_cost_config.py` fails if the ceiling is removed or
widened.

### Run

Seeded from the feasibility schedule of the previous section (which is feasible for this
objective at zero penalty, so the cost pass can only reduce spend). Two stages, same
criterion throughout: track **spend**, `window=5`, `tolerance=1e-2`, truncated chunks reset
the window.

| stage | dir | chunks | spend | outcome |
| --- | --- | ---: | ---: | --- |
| first pass | `runtime/ws4/cost_harvest` | 10 | $51.75M -> $24.89M | not converged, chunk cap hit, still falling |
| continuation | `runtime/ws4/cost_harvest2` | 12 | $24.64M -> **$23.25M** | CONVERGED, window range 6.04e-3 |

The first pass was not converged and its $24.89M is not quoted as a result. No chunk in either
stage was truncated by the time limit.

Converged schedule (`runtime/ws4/cost_harvest2/chunk-12`):

| account | value | bound | penalty |
| --- | ---: | ---: | ---: |
| `product.Yield.managed.Total` | 10,098,099 | >= 10,000,000 | 0.00 |
| `product.Yield.managed.Total` | 10,098,099 | <= 10,100,000 | 0.00 |
| `feature.HeadFireIntensity` | 21,249,892,989 | <= 21,250,000,000 | 0.00 |
| `feature.FuelHazard` | 996,232 | <= 996,237 | 0.00 |
| `product.FuelBreakCost` | 23,252,229 | minimised | — |
| `product.FuelTreatmentCost`, `product.SurfaceFuelCost` | 0 | minimised | — |

12,424 treatments: 12,325 CC and 99 FB. **Every dollar is fuel break; thinning and surface
fuel are priced out entirely** at this target.

### A converged run can be a plateau

Chunks 10, 11 and 12 are identical in HFI, hazard and treatment count — the window range fell
below tolerance because the search stopped finding improving moves, not because it was
adjusting finely. The criterion cannot tell a plateau from an optimum, so this is a
converged *schedule*, not a proven global optimum. The upward pressure is real though: HFI
climbed from 21.189e9 at the seed to 21.2499e9, i.e. the search gave reduction back as it
bought cheaper treatments, and it stopped 107,011 kW/m-ha under the bound.

### Decomposition of the converged schedule

| | HFI | reduction vs untreated | hazard | hazard vs untreated |
| --- | ---: | ---: | ---: | ---: |
| untreated landscape | 21,391,009,377 | — | 996,237 | — |
| same CC blocks, mitigation removed | 21,313,980,541 | 0.36% | 999,177 | **+0.30%** |
| schedule as built | 21,249,892,989 | 0.66% | 996,232 | -0.0005% |

The 10,098,099 m3 clearcut (44,860 ha) buys **0.3601%** and raises hazard 0.30%; 99 fuel-break
blocks buy the remaining **0.2996 pp** and take hazard back to the untreated level.

**Mitigation costs $23,252,229, which is $0.78M per 0.01% of mitigation.**

## Restating the price with hazard bounded in every year

The least-cost figures above were produced under an objective that bounded hazard **at year 4
only**, and 996,237 is the untreated baseline hazard *in that year*. The baseline is not flat:
it falls from 1,015,743 in year 1 to 988,816 by year 10 as existing stands age. So the plan was
checked on the one year where it was designed to sit on the bound, and it regressed by up to
3.5% above no management in years 5-10.

`config/hfi_cost_with_harvest_all_years.yaml` gives every year its own bound, read from the
untreated baseline, and makes the harvest **floor** hard with `min_weight` (WS4 prices floors
with `min_weight` and ceilings with `max_weight`; setting only the latter — as every earlier
objective in this repository did — leaves the AAC tradeable against dollars). Re-run to
convergence (`runtime/ws4/cost_all_years_minw`, 5 chunks, window range 5.7e-3, no truncated
chunk):

| obligation | value | bound | penalty |
| --- | ---: | ---: | ---: |
| harvest | 10,000,112 m3 | 10,000,000-10,100,000 | 0.00 |
| HFI, year 4 | 20,687,348,404 | <= 21,250,000,000 | 0.00 |
| hazard, every year | at or below the year's baseline | per-year baseline | 0.00 |
| spend | **$124,969,268** | minimised | — |

`scripts/hazard_by_year.py` confirms **no regression in any of the ten years**, so the
year-10 residual that the earlier version carried is gone.

### What changes, and what does not

| | year-4 bound, soft floor | every-year bound, hard floor |
| --- | ---: | ---: |
| spend | $23,252,229 | **$124,969,268** |
| mitigation increment | 0.2996 pp | **1.7058 pp** |
| cost per 0.01% of mitigation | $776,255 | **$732,614** |
| HFI at year 4 | 0.66% | 3.29% |
| hazard years 5-10 | up to +3.5% above baseline | at or below baseline in every year |

The **unit cost of mitigation barely moves**; what changes is how much of it the honest
constraint demands. The earlier $23.25M was not cheap mitigation, it was insufficient
mitigation that satisfied one year's bound.

The `$127,114,771` figure quoted earlier in this file was converged under a **soft** harvest
floor and is superseded by `$124,969,268`. That 1.7% gap is **not** the weight: a same-seed A/B
(`config/hfi_cost_with_harvest_all_years_softfloor.yaml`, only `min_weight` differs) converges
to `$124,924,188` against the hard floor's `$124,969,268` — **$45,080, or +0.04%**, well inside
the convergence tolerance. Hardening the floor is essentially free; the 1.7% was a different
search trajectory.

### The decomposition, year by year

`scripts/decompose_by_year.py` repeats the within-schedule counterfactual in every year, because
a single target year is the framing that hid the hazard regression in the first place. Each
year is compared with the untreated baseline **in that year**.

| year | harvest-only hazard vs base | mitigation clawback | full vs base | harvest-only HFI reduction | full HFI reduction |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | +0.833% | 0.826% | -0.000% | 0.994% | 1.945% |
| 2 | +1.239% | 1.224% | -0.001% | 1.405% | 2.823% |
| 3 | +1.417% | 1.398% | -0.000% | 1.550% | 3.163% |
| 4 | +1.513% | 1.490% | -0.000% | 1.584% | 3.290% |
| 5 | +1.543% | 1.520% | -0.000% | 1.691% | 3.414% |
| 6 | +1.558% | 1.534% | -0.000% | 1.832% | 3.552% |
| 7 | +1.528% | 1.545% | -0.041% | 1.965% | 3.680% |
| 8 | +1.547% | 1.551% | -0.029% | 2.135% | 3.845% |
| 9 | +1.558% | 1.560% | -0.026% | 2.317% | 4.024% |
| 10 | +1.574% | 1.550% | -0.000% | 2.520% | 4.232% |

Three things this shows that the year-4 table did not. The harvest's hazard penalty **grows**
from +0.7% to +1.6% as the cut area accumulates, so the mitigation's job grows with it. The
mitigation tracks that growth year for year and holds the plan within 0.08% of the baseline in
every year. And the harvest's HFI benefit also grows (0.8% to 2.5%), which is why the plan ends
up far past the 0.66% target: the two fire accounts respond to the same cuts with opposite
signs, and the hazard rule is what determines how much cutting and treatment is done.

## Is the HFI target doing any work?

No. `config/hfi_cost_with_harvest_hfi_baseline.yaml` is identical to the every-year objective
except that HFI at year 4 is bounded at the **untreated baseline** — no reduction required at
all. Both objectives now carry the hard harvest floor and both converged in 5 chunks.

| objective | converged spend | HFI achieved | reduction |
| --- | ---: | ---: | ---: |
| HFI <= 21.25e9 (0.66% required) | $124,969,268 | 20,687,348,404 | 3.290% |
| HFI <= baseline (nothing required) | **$124,078,860** | 20,682,705,094 | 3.311% |

The difference is **$890,408, or 0.71% of spend** — inside the 1% convergence tolerance, and the
run told to achieve nothing on HFI achieved slightly *more* reduction on a different path. The
two are indistinguishable: **the HFI target is slack in the concurrent setting**, and that
conclusion survives the hardening of the harvest floor.

Every dollar is bought by the per-year hazard rule; the HFI reduction is a by-product of the
cutting it forces. "0.66% HFI reduction costs $125M" is wrong. "Holding hazard at or below the
untreated baseline in every year costs $125M and delivers 3.3% HFI reduction" is right.

The response curve in `planning/hfi_objective.md` is unaffected as a curve of an HFI-only
world, where HFI was the only fire constraint and therefore binding by construction.

## The price of hazard protection: a response curve

The hazard rule is the binding constraint, so its price is the trade-off the thesis needs. Each
point below allows hazard to exceed the untreated baseline by a fixed percentage in every year,
with the harvest band hard, HFI at baseline (slack), and the same convergence criterion. Spend
is simulated, not read from the optimiser's report; the treatment mix is the scheduled blocks.

| allowed headroom | spend | marginal per 0.1 point | achieved max hazard ratio | FB blocks | CC blocks |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0% | **$124,078,860** | — | 1.000 | 2,784 | 9,800 |
| +0.5% | $96,617,281 | **-$5.49M** | 1.000 | 2,155 | 10,224 |
| +1% | $69,869,303 | **-$5.35M** | 1.01 | 1,503 | 10,782 |
| +2% | $12,946,312 (ceiling) | **-$5.69M** | 1.01 | 178 | 11,897 |
| +4% | **$0** | -$0.77M | 1.03 | 0 | 13,209 |

Three things fall out.

**The price is linear at about $5.5M per 0.1 point — $55M per percentage point — across the
first two points.** Three independent intervals give -5.49, -5.35 and -5.59 million per 0.1
point, which is as close to a straight line as a stochastic search will produce.

**The constraint goes slack before 4%.** At +4% the least-cost plan buys **no mitigation at
all** — 13,209 clearcuts, zero fuel breaks — and still only reaches a hazard ratio of 1.03
against an allowed 1.04. The last two percentage points of headroom are worth only $0.77M per
0.1 point because there is nothing left to buy.

**The mitigation is almost entirely fuel breaks, and it trades off against clearcutting.** FB
blocks fall 2,784 -> 2,155 -> 1,503 -> 178 -> 0 as headroom widens, and CC blocks rise 9,800 ->
13,209. With no hazard rule the model clearcuts more, because a clearcut is free in this model
and only the hazard account punishes it. That is the mechanism the whole result rests on, and it
is a straight statement about the model's accounts, not a forestry recommendation.

Caveats carried: the +2% point did **not** converge after four successive 12-chunk stages
(spend 17.9M -> 15.5M -> 13.95M -> 12.95M, still falling about 0.7% per chunk, final window
range 2.8e-2). It is reported as a **ceiling**, and the reason is mechanical rather than
mysterious: at that point the optimiser has used a hazard ratio of 1.0126 of the 1.02 it was
allowed, so it can still shed mitigation and keeps doing so slowly. Its true value is at or
below $12.95M, which steepens the 1-2% interval; the +4% point
needed the all-zero-plateau fix to the convergence rule before it could be declared converged;
and the achieved hazard ratios show the optimiser using less headroom than allowed, so the
ladder measures the cost of *permitting* a relaxation, not of using all of it.

## The comparison: with and without the AAC obligation

The unconstrained cost pass in `planning/hfi_objective.md` reached the same 0.66% target for
$18.97M, which looks 18% cheaper. It is not, once the free-clearcut substitution is netted
out: that schedule clearcuts 25,687,670 m3 (2.5x the AAC), and those clearcuts alone produce
0.3509% of the target. So both schedules buy about 0.30 pp of actual mitigation:

| | total spend | free CC reduction | paid mitigation | $ per 0.01% of mitigation |
| --- | ---: | ---: | ---: | ---: |
| unconstrained | $18.97M | 0.3509% | 0.3083 pp | **$0.62M** |
| harvest at AAC | $23.25M | 0.3601% | 0.2996 pp | **$0.78M** |

So the published-AAC obligation raises the unit price of mitigation by about **1.26x**. The
mechanism is plausible — a fixed harvest program arguably removes the cheapest-to-treat stands
from the pool — but it is not proven here, and the two runs differ in seed and search
history.

Framed as total spend per point of *total* reduction the difference is similar: $0.352M per
0.01% under the AAC band versus $0.288M unconstrained.

The no-cost concurrent run earlier in this file spent **$329.4M** for 0.94%. The least-cost
version reaches the 0.66% target for **$23.25M**, so the no-cost figure was **14x** the cost of
the same job done economically, and reached a target that was not the one asked for.

## Limitations of the least-cost result

- **The solution is all clearcut, because clearcutting is free in this model.** With no CC
  cost account, the cost pass replaces thinning with clearcutting wherever it can: FT volume
  in the feasibility run was 1.5M m3 and here it is zero. The treatment mix is therefore an
  artefact of the missing cost, not a management recommendation.
- **Block fragmentation has no penalty.** 12,325 CC rows across the decade, mean 819 m3 per
  block-year, is far below operational block size. Nothing in the objective discourages it.
- **The band ceiling is used**: 10,098,099 against a 10,100,000 ceiling, worth about
  0.004 pp. If the AAC is to be met exactly, that headroom should be closed, which needs block
  aggregation rather than a wider band.
- Hazard is read at the target year only; the slash pulse peaks earlier.
- The CC-only counterfactual holds the clearcut blocks fixed and, because FT is zero here, it
  is 9,544,721 m3 of the 10,098,099 m3 harvest. It is a "same clearcuts, no fuel breaks"
  landscape, not a full-AAC landscape.

## Next

- Report the slash-pulse timing (hazard by year) rather than a single year.
- Then the spatial constraints — `--topology runtime/ws4/topology_tsa23.csv` — since nothing
  in this file exercises adjacency or patch shape, and the fragmenting solution above is
  exactly what a spatial constraint would discipline.
