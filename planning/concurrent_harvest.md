# Fuel mitigation scheduled concurrently with timber supply

Status: first decomposition measured.
Date: 2026-11-28.
Configs: `config/harvest_only.yaml`, `config/hfi_with_harvest.yaml`.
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

## Next

- Add a cost term and re-measure, for the least-cost version of the same decomposition.
- Report the slash-pulse timing (hazard by year) rather than a single year.
- Then the spatial constraints, which nothing here exercises yet.
