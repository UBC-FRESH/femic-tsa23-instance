# Harvest coupling: what disposal buys, and why the optimizer could not answer it

Status: measured by controlled comparison; the optimizer test returned a null result that
matters for the formulation.
Date: 2026-11-28.
Configs: `config/harvest_hfi_objective.yaml`, `config/harvest_hfi_nohazard.yaml`.

## The question

FB and CC carry the **same harvested volume**; FB adds `product.FuelBreakCost` at
$5,000/ha. With a hazard ceiling in force, does the model choose disposal (FB) over
slash-producing harvest (CC)?

## Part 1: the optimizer could not answer it

Two seeded 10-minute runs, differing only by the hazard target:

```
config/harvest_hfi_objective.yaml   -> runtime/ws4/harvest_coupled
config/harvest_hfi_nohazard.yaml    -> runtime/ws4/harvest_nohazard
```

Both returned the **identical seed schedule**: 446 treatments (436 FB, 7 CC, 2 FT, 1 SF),
identical account values. The search accepted the seed and made no accepted moves.

Cause: every target in these objectives is a one-sided bound (HFI and hazard are ceilings,
yield is a floor, costs are ceilings). A feasible schedule has **zero penalty**, and the
search minimises penalty, so every feasible schedule is equally good. Once the seed is
feasible there is no gradient — the optimizer is solving a feasibility problem, not an
optimisation problem. That also explains why the earlier HFI runs sat on the seed until the
target was tightened past it.

Consequence for the thesis: "the optimizer chose X" is only meaningful when the objective
has something to prefer. Minimising penalty against ceilings does not. A real objective
needs a target the search is pushed against (minimise cost with a zero maximum, or maximise
reduction with a zero minimum), with weights scaled so the competing accounts are comparable.

## Part 2: controlled comparison (same blocks, same harvest)

The same 435 blocks, scheduled twice: once as CC, once as FB. Simulated over 50 years on
`compiled_hfi_v3`. Harvested volume is identical (211,494 m3) in both.

| year | CC: HFI | CC: hazard | FB: HFI | FB: hazard |
| ---: | ---: | ---: | ---: | ---: |
| 0 | -0.259% | **+0.160%** | -0.259% | **-0.152%** |
| 1 | -0.258% | +0.167% | -0.266% | -0.159% |
| 2 | -0.247% | +0.168% | -0.263% | -0.160% |
| 3 | -0.237% | +0.169% | -0.261% | -0.161% |
| 4 | -0.227% | +0.146% | -0.258% | -0.161% |

Cost: CC $0, FB $12,636,307.

## What disposal buys

1. **The hazard sign flips.** Harvesting these blocks with CC raises the hazard account by
   0.15-0.17% for the whole period; the same harvest with FB lowers it by 0.15-0.16%. The
   swing is about 0.32 percentage points, and it is the slash pulse, not the harvest itself.
2. **The HFI benefit persists.** CC and FB start at the same -0.259%, but CC's advantage
   decays (-0.227% by year 4) while FB's holds (-0.258%), because a clearcut regrows and the
   break is maintained.
3. **The price is $5,000/ha**, about $12.6M for this 435-block program, and it buys both of
   the above.

So the answer to the chapter question, measured rather than searched: yes, the model
represents the disposal trade-off, and disposal is what turns a hazard-increasing harvest
into a hazard-reducing one. The optimizer needs a re-formulated objective before it can be
credited with discovering that choice.

## Next

- Add a cost-minimisation target (`maximum: 0`, weight scaled against the HFI penalty) so a
  feasible schedule is not automatically optimal, then rerun the coupled/no-hazard pair.
- Keep the controlled comparison as the reference result: it isolates the disposal effect
  without depending on search behaviour.

## Reproduce

```bash
ws4 simulate --dataset runtime/ws4/compiled_hfi_v3 \
  --schedule runtime/ws4/seed_as_cc.csv --years 50 --out runtime/ws4/seed_as_cc_sim
ws4 simulate --dataset runtime/ws4/compiled_hfi_v3 \
  --schedule runtime/ws4/seed_as_fb.csv --years 50 --out runtime/ws4/seed_as_fb_sim
```
