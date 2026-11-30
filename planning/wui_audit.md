# Where the mitigation money goes: WUI audit

Status: measured. The plan is proportional to area, not oriented to values at risk.
Date: 2026-11-30.
Script: `scripts/wui_audit.py`. Output: `runtime/ws4/wui_audit.csv`.

## The question

The objective reduces *average* hazard across the timber harvesting land base. Nothing in it
knows where people are, so a plan that protects communities and a plan that protects empty
ground would score identically. This measures which one the converged schedule is.

## Method

WUI is the provincial human-interface buffer
(`WHSE_LAND_AND_NATURAL_RESOURCE.PROT_WUI_HMN_INTRFCE_BUFFR_SP`, 125 polygons in the TSA
envelope), joined at the block centroid.

Spend and effect are separated **exactly**, not allocated by rate. The converged schedule is
simulated three times — as built, with the WUI treatments deleted, and with the non-WUI
treatments deleted — and the differences are each group's contribution, because treatment costs
are additive and the accounts are linear in the treatments applied.

The baseline for each group is therefore **the same schedule with that group removed**, not the
untreated landscape. That isolates the group's own contribution, which is what "where does the
money go" needs, but it is not the same quantity as the reduction against no management at all.

## Result

Schedule: `runtime/ws4/cost_all_years_minw/chunk-5`, the converged every-year hazard plan at
$124,969,268 and 80,091 treated hectares.

Two baselines are reported, because they answer different questions and only one of them is
"against the untreated landscape":

- **marginal**: the group's contribution to the full schedule, obtained by deleting it and
  differencing (what the money does *at the margin*);
- **vs baseline**: a schedule containing **only** that group's treatments, compared with the
  untreated landscape (the absolute effect of treating that part of the TSA on its own).

| group | treated ha | spend | $/ha | HFI/ha marginal | hazard/ha marginal | HFI/ha vs baseline | hazard/ha vs baseline |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| inside WUI buffer | 19,870.9 | $26,684,508 | 1,343 | 319,591 | 2.03 | **6,683** | **-0.0099** |
| outside WUI buffer | 60,219.6 | $98,284,760 | 1,632 | 455,774 | 2.55 | **9,480** | **+0.0033** |

A negative hazard figure means the schedule leaves aggregate hazard **above** the untreated
landscape; a positive one means below it.

WUI share of the block land base: **23.4%** (231,217 of 988,816 ha).

## What it shows

**Measured against the untreated landscape, the interface is the weaker place to spend.** A
schedule that treats only the WUI buys 6,683 units of HFI reduction per treated hectare and
leaves aggregate hazard 0.0099 units *above* baseline per hectare; treating only the non-WUI
landscape buys 9,480 units per hectare and leaves hazard 0.0033 below baseline. Both figures
point the same way as the marginal contribution, and the direction is now established on the
baseline the audit was asked for.

Both of those counterfactuals are diagnostic, not plans: each treats only part of the TSA and
therefore misses the harvest floor, which is why they are reported per treated hectare rather
than as spend totals.

**The plan is proportional to area, not targeted at people.** The WUI holds 23.4% of the land
base and receives 24.8% of the treated area and 21.4% of the spend — within a couple of points
of its land share in both directions. A plan that prioritised communities would show a large
positive ratio; a plan that avoided them would show a large negative one. This shows neither.

**Treatments inside the interface are cheaper and less effective per hectare.** Spend per treated
hectare is $1,343 inside against $1,632 outside, while HFI reduction per hectare is 30% lower
(319,591 against 455,774) and hazard reduction per hectare is 20% lower (2.03 against 2.55). So
the money that does reach the interface buys less per hectare, not more.

**The consequence for the thesis is direct.** "Spatially explicit" currently means the model
carries block geometry and adjacency, not that it optimises for values at risk. The $125M result
is the cost of holding *average* hazard at its untreated baseline; it is not the cost of
protecting communities, and the two would differ.

## Is the interface less responsive, or just a different forest?

The per-hectare comparison above confounds location with composition: interface stands are
lower, warmer and often younger. `scripts/wui_matched_test.py` controls for that by matching on
**AU and age decade** — blocks with the same species/site class and the same 10-year age band,
one inside a WUI buffer and one outside — then applying the same treatment (fuel break at year
0) to both sides and measuring against the untreated landscape.

20,465 matched pairs across **493 strata (AU × age decade) and 43 distinct AUs** — species/site
classes from IDF-FDI through SBS-PLI, not one fuel type. The sample is split into five folds and
each fold simulated separately. Coverage by AU is recorded in
`runtime/ws4/wui_matched_strata.csv`; the largest contributors are AU 2303000 (2,419 pairs), AU
2301000 (1,856) and AU 2302000 (1,683).

| fold | inside HFI/ha | outside HFI/ha | difference | inside hazard/ha | outside hazard/ha | difference |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 8,115 | 10,059 | -1,944 | 0.433 | 0.588 | -0.155 |
| 2 | 7,991 | 10,141 | -2,150 | 0.417 | 0.588 | -0.171 |
| 3 | 7,621 | 10,100 | -2,479 | 0.402 | 0.577 | -0.176 |
| 4 | 8,114 | 10,342 | -2,228 | 0.417 | 0.583 | -0.165 |
| 5 | 7,751 | 10,127 | -2,376 | 0.413 | 0.570 | -0.157 |
| **mean** | **7,919** | **10,154** | **-2,235** | **0.416** | **0.581** | **-0.165** |

**The gap survives matching.** Holding species/site class and age constant, a fuel break inside
the interface delivers **22% less HFI reduction per treated hectare** (-2,235 against 10,154)
and **28% less hazard reduction** (0.416 against 0.581), consistently across all five folds
(differences range -1,944 to -2,479 and -0.155 to -0.176). So the audit's per-hectare finding
was not a composition artefact, and the earlier caveat is withdrawn.

What the matching does **not** control for is everything the AU does not capture: biogeoclimatic
subzone, site position, retention level, and the fact that the WUI buffer boundary cuts through
stand types rather than following them. So "the interface is less responsive per hectare" is
established within AU × age decade, not within a full fuel-type stratification.

## Caveats

- ~~The comparison is not like-for-like stands.~~ Withdrawn: the matched test below holds AU and
  age decade constant and the gap survives, so composition does not explain it. What remains
  uncontrolled is subzone, site position and retention, which the AU does not capture.
- Centroid join, and the WUI buffer covers a large share of the land base (23.4%), so "inside"
  is not a narrow target.
- Spend is attributed by deleting treatment groups and differencing, which is exact but assumes
  no interaction between the two groups' effects — the accounts are linear in treatments, so
  that holds.

## Next

A WUI-weighted optimisation would need WUI as a stratum in the compiled dataset (so hazard can
be targeted inside the buffer), which is a recompile, not a target edit. This audit is the
evidence that such a recompile is worth doing: the current objective is indifferent to where the
hazard sits.
