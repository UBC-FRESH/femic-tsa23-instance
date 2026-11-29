# Fuel mitigation scheduled concurrently with timber supply

Status: decomposition measured; least-cost version converged.
Date: 2026-11-29.
Configs: `config/hfi_with_harvest.yaml` (no cost term), `config/hfi_cost_with_harvest.yaml`
(least-cost), `config/harvest_only.yaml` (failed control, kept for provenance).
Script: `scripts/decompose_mitigation.py`.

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
untreated baseline. Re-run to convergence (`runtime/ws4/cost_all_years2`, 8 chunks, window range
9.8e-3 against a 1e-2 tolerance, no truncated chunk):

| obligation | value | bound | penalty |
| --- | ---: | ---: | ---: |
| harvest | 10,000,212 m3 | 10,000,000-10,100,000 | 0.00 |
| HFI, year 4 | 20,692,544,387 | <= 21,250,000,000 | 0.00 |
| hazard, years 1-9 | at or below baseline | per-year baseline | 0.00 |
| hazard, year 10 | 988,816.4 | 988,816.3 | 10,917 (0.109 units) |
| spend | **$127,114,771** | minimised | — |

Verified independently with `scripts/hazard_by_year.py`: no regression in nine of ten years,
the tenth over by 0.109 units (1.1e-7 relative), which is below any precision the model can
claim but is reported rather than rounded away.

### The decomposition, year by year

`scripts/decompose_by_year.py` repeats the within-schedule counterfactual in every year, because
a single target year is the framing that hid the hazard regression in the first place. Each
year is compared with the untreated baseline **in that year**.

| year | harvest-only hazard vs base | mitigation clawback | full vs base | harvest-only HFI reduction | full HFI reduction |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | +0.708% | 0.704% | -0.002% | 0.841% | 1.660% |
| 2 | +1.156% | 1.143% | -0.000% | 1.312% | 2.628% |
| 3 | +1.363% | 1.345% | -0.000% | 1.492% | 3.043% |
| 4 | +1.492% | 1.470% | -0.000% | 1.577% | 3.265% |
| 5 | +1.535% | 1.512% | -0.000% | 1.678% | 3.396% |
| 6 | +1.560% | 1.537% | -0.000% | 1.817% | 3.543% |
| 7 | +1.527% | 1.553% | -0.050% | 1.928% | 3.660% |
| 8 | +1.513% | 1.566% | -0.077% | 2.082% | 3.813% |
| 9 | +1.523% | 1.581% | -0.082% | 2.257% | 3.993% |
| 10 | +1.605% | 1.580% | +0.000% | 2.519% | 4.267% |

Three things this shows that the year-4 table did not. The harvest's hazard penalty **grows**
from +0.7% to +1.6% as the cut area accumulates, so the mitigation's job grows with it. The
mitigation tracks that growth year for year and holds the plan within 0.08% of the baseline in
every year. And the harvest's HFI benefit also grows (0.8% to 2.5%), which is why the plan ends
up far past the 0.66% target: the two fire accounts respond to the same cuts with opposite
signs, and the hazard rule is what determines how much cutting and treatment is done.

### What changes, and what does not

| | year-4 bound only | every-year bound |
| --- | ---: | ---: |
| spend | $23,252,229 | **$127,114,771** |
| mitigation increment | 0.2996 pp | **1.6884 pp** |
| cost per 0.01% of mitigation | $776,255 | **$752,871** |
| HFI at year 4 | 0.66% | 3.27% |
| hazard years 5-10 | up to +3.5% above baseline | at or below baseline |

The **unit cost of mitigation barely moves** ($0.78M vs $0.75M per 0.01%). What changes is how
much mitigation the honest constraint demands: about **5.6 times** as much treatment, and
therefore 5.5 times the spend. The earlier $23.25M was not cheap mitigation; it was
*insufficient* mitigation that satisfied one year's bound while letting hazard rise afterwards.

The HFI consequence is worth stating plainly: with hazard bounded every year the optimiser
buys 3.27% HFI reduction against a 0.66% target. The next section tests that directly by
removing the HFI requirement altogether; the answer is that it changes the spend by 1.0%, which
is the convergence tolerance, so the hazard rule is what costs the money and the HFI target is
slack.

## Is the HFI target doing any work?

No. `config/hfi_cost_with_harvest_hfi_baseline.yaml` is identical to the every-year objective
except that HFI at year 4 is bounded at the **untreated baseline** — no reduction required at
all. Seeded from the converged schedule, same criterion, converged in 5 chunks (window range
8.2e-3).

| objective | converged spend | chunks | HFI achieved | reduction |
| --- | ---: | ---: | ---: | ---: |
| HFI <= 21.25e9 (0.66% required) | $127,114,771 | 8 | 20,692,544,387 | 3.265% |
| HFI <= baseline (nothing required) | **$125,824,145** | 5 | 20,685,958,488 | 3.294% |

The difference is **$1,290,626, or 1.0% of spend** — exactly the convergence tolerance the run
was declared at. The two runs are indistinguishable, and the run that was told to achieve
nothing on HFI achieved slightly *more* (3.294% against 3.265%) because the search took a
different path. That is noise, and it is the honest way to read it.

So: **the 0.66% HFI target is slack in the concurrent setting.** Every dollar of the $127M is
bought by the per-year hazard rule; the HFI reduction is a side effect of the cutting that rule
forces. Any sentence of the form "0.66% HFI reduction costs $127M" is wrong. The correct
sentence is "holding hazard at or below the untreated baseline in every year costs $127M, and
delivers 3.3% HFI reduction as a by-product."

This does not invalidate the response curve in `planning/hfi_objective.md` — those runs had HFI
as the *only* fire constraint, so it was binding by construction — but it does mean the curve
prices an HFI-only world, not the concurrent one.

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
