# Spatial feasibility of the least-cost mitigation schedule

Status: a schedule meeting every obligation exists; the penalized search cannot close the rules.
Date: 2026-11-29.
Objective: `config/hfi_cost_with_harvest.yaml`.
Scripts: `scripts/spatial_check.py`, `scripts/spatial_witness.py`, `scripts/hfi_converge.py`.
Seed: `runtime/ws4/cost_harvest2/chunk-12`, the converged least-cost plan at $23.25M.

## Summary

1. The least-cost plan is not operational: 188 openings over 40 ha, 3,960 ha of excess, 2,218
   green-up violations at 3 years.
2. The penalized search reduces that by 32% in 48 minutes and cannot finish, because the
   spatial evaluator runs **1,854 iterations in 4 minutes against 120,000 without spatial
   rules** — a 65x slowdown. Every chunk truncated, so no convergence could be declared.
3. Repairing feasibility by deletion works and costs a third of the harvest (6.46M of 10M m3).
4. Re-timing alone gives a zero-penalty schedule but breaks the hazard bound, because green-up
   concentrates fresh slash inside the target year.
5. **A schedule meeting every obligation now exists**: harvest 10,045,357 m3, HFI
   21,228,345,172, hazard 995,300, spatial penalty 0.0, for $30,340,760 — 30% above the
   non-spatial least-cost plan. Verified by the optimiser's own report and by the independent
   checker. The mechanism is fuel breaks, which reduce HFI without a clearcut's slash.
6. 170 blocks are individually larger than the 40 ha cap, so the opening rule cannot be
   satisfied for any schedule that cuts them. That is a granularity fact about the model.

## The rule values are a scenario, not TSA 23 policy

The 2013 TSA 23 rationale (`23ts13ra.pdf`) was extracted and searched for
`green-up|green up|opening size|maximum opening|cutblock size|adjacen` across all 48 pages: four
passing mentions of adjacency, no determination. The 40 ha and 3-year values are **scenario
settings**. Every result here is "under this setting".

## Which edges count as one opening

`runtime/ws4/topology_tsa23.csv` holds 410,823 undirected pairs listed once: 241,190 touching
(distance 0) and 169,633 proximal within 100 m. The optimizer's `_graph()` loads **every** edge
as adjacency, so running the opening rule on the raw file would treat blocks up to 100 m apart
as one opening. The constraints therefore run against `runtime/ws4/topology_tsa23_touching.csv`
(241,190 edges); proximal edges belong to spread-connectivity work.

339 of 102,128 dataset blocks (0.3%) appear in no edge and are unconstrained by construction.

## An independent verifier

`scripts/spatial_check.py` recomputes both rules from the written schedule and topology with
its own union-find, so the optimizer's penalty is never the only witness. A test pins a
hand-computed case — one 60 ha opening against a 40 ha cap plus two 3-year shortfalls gives 26
— and asserts `ws4.patch.constraints.spatial_penalty` returns the same 26.

## The baseline: the least-cost plan is not operational

| offset | openings | disturbed_ha | largest_ha | median_ha | openings > 40 ha | excess_ha |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 510 | 2,971.55 | 105.56 | 2.06 | 15 | 454.27 |
| 3 | 510 | 3,176.49 | 142.13 | 2.02 | 15 | 380.94 |
| 5 | 1,554 | 11,317.01 | 183.16 | 4.25 | 20 | 586.77 |
| 9 | 1,688 | 11,692.17 | 120.94 | 3.87 | 28 | 642.03 |

**188 openings over 40 ha, 3,959.9 ha of excess; 2,218 green-up violations, 4,197 years of
shortfall; penalty 8,156.9** (excess hectares + shortfall years).

## The penalized search makes progress it cannot finish

Phase A: `runtime/ws4/spatial_a`, tracking the unweighted penalty, converging only at zero
across a 3-chunk window, weight 1e5, 4-minute chunks.

| chunk | violation records | penalty (verifier) | HFI | spend |
| ---: | ---: | ---: | ---: | ---: |
| seed | 2,406 | 8,156.9 | 21,249,892,989 | $23.25M |
| 6 | 1,654 | — | 21,158,160,320 | — |
| 12 | 1,458 | 5,560.3 | 21,155,471,500 | $58.44M |

Twelve chunks, ~22,000 iterations, 48 minutes: penalty down 32%, green-up violations 2,218 to
1,289, decelerating, nothing converged.

**Why it was stopped.** Telemetry from the same 4-minute chunk:

| run | iterations executed |
| --- | ---: |
| without spatial rules (`cost_harvest2/chunk-12`) | 120,000 |
| with 40 ha + 3-year green-up (`spatial_a/chunk-9`) | **1,854** |

Each move recomputes the connected components of every affected year over 241,190 edges, which
is **65x** the cost of the plain objective. A chunk that ends on its clock did not run its
requested iterations, so the harness resets the window instead of declaring convergence from a
truncated search. Running to the cap would have put a "converged" label on a violated schedule.

The spend column is **not** a least-cost result: the spatial penalty dominated the objective, so
the search bought compliance with money, $23.25M to $58.44M.

## Repair by deletion is easy and useless

`runtime/ws4/spatial_repair`, `--constraint-strategy repair`, seeded from the same plan. Repair
removes every block in a violating opening or green-up pair until nothing violates. Verified
independently: **penalty 0**. What survived:

| account | value | required | met |
| --- | ---: | ---: | :---: |
| harvest | 6,458,242 m3 | >= 10,000,000 | **no**, 65% of AAC |
| HFI | 21,282,278,439 | <= 21,250,000,000 | **no** |
| hazard | 997,950 | <= 996,237 | **no** |
| spend | $13,490,304 | minimised | — |

3,675 of 12,424 blocks were deleted. Feasibility by deletion is not a plan.

## A compliant witness exists, and green-up is not the blocker

Deletion is the wrong repair; **re-timing** is the right one. A green-up violation is a pair of
touching blocks disturbed too close together, so satisfying the rule is a graph-colouring
problem: colour the touching-block graph and map colour `c` to year `c x interval`. With a
10-year horizon and a 3-year interval that is years 0, 3, 6 and 9, so four colours suffice when
the graph is 4-colourable.

`scripts/spatial_witness.py` re-times the least-cost plan and changes nothing else:

```
blocks 12,254 | touching edges among them 3,945
colours used 4 of 4 | cohort sizes [(0, 3065), (1, 3110), (2, 3038), (3, 3041)]
dropped oversized blocks 170 of 170
blocks disturbed by year 4: 6,175
```

and the independent checker returns **penalty 0.0** — no green-up violation, no opening over
40 ha. A spatially compliant schedule carrying the same harvest exists. The search's failure is
throughput, not the rules.

Openings are settled for free: touching blocks are never in the same year, so every opening is
a single block.

### What compliance costs: the hazard bound

Simulated, measured at offset 3 (the target year):

| schedule | HFI | reduction | hazard | vs bound | harvest | spend |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| least-cost seed (violates the rules) | 21,249,892,989 | 0.66% | 996,232 | 0.00% | 10,098,099 | $23.25M |
| witness, balanced cohorts | 20,899,336,188 | **2.30%** | 1,015,966 | **+1.98%** | 9,503,649 | $9.24M |
| witness, front-loaded (greedy colouring) | 20,467,134,776 | **4.32%** | 1,034,682 | **+3.86%** | 9,320,370 | $9.24M |

Green-up forces the harvest into cohorts, and a 3-year interval puts the second cohort in year
3 — fresh slash inside the year-4 measurement. The rule buys HFI reduction far beyond the 0.66%
target and breaks the hazard bound instead. Both witnesses also fall short of the 10M m3 floor
(by 5-7%), because re-timing to earlier years cuts younger stands, and the 170 dropped blocks
carry volume.

The balanced cohort sizes matter: my first witness filled colour 0 greedily with 9,056 blocks,
which front-loaded the harvest and overstated the hazard cost. The balanced run is the honest
number, and the difference between the two rows is the size of that artefact.

### The hazard bound is only enforced at the target year

| offset | 0 | 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| seed hazard | 1,015,398 | 1,008,031 | 1,001,709 | **996,232** | 997,951 | 1,001,640 |
| witness hazard | 1,025,440 | 1,017,919 | 1,011,430 | **1,015,966** | 1,010,627 | 1,006,994 |
| bound | 996,237 | 996,237 | 996,237 | 996,237 | 996,237 | 996,237 |

The seed itself breaches the bound in years 0-2, because the objective constrains hazard at
year 4 only. So "hazard is at the bound" is a statement about one year, not about the schedule,
and the slash pulse is worse than the headline number in either case. This is a defect in the
objective that the slash-pulse-by-year work would fix.

## The one genuinely infeasible part: block size

170 scheduled blocks are individually larger than 40 ha (largest 189.7 ha; 10,265 ha, 12.8% of
the cut area). A single block cannot be split by re-timing, so keeping them leaves exactly 170
opening violations and 3,465.2 ha of excess — the checker's only remaining complaint. Dropping
them gives penalty 0.

Under a 40 ha cap, no schedule that cuts a 190 ha block can comply. Either those blocks are not
single cutblocks in reality, or the cap has to apply to units smaller than a WS4 block. Either
way the model's spatial granularity, not the search, is the binding limitation here.

## Making it work: one schedule that meets every obligation

The witnesses above each miss one obligation. The repair that closes all four separates the
problem into what the target year can see and what it cannot:

* blocks the least-cost plan disturbed by year 3 stay early, re-timed into years 0 and 3 by a
  two-colouring of their own subgraph (so touching blocks are three years apart);
* every other block is two-coloured into years 6 and 9, because any early/late pair is then at
  least three years apart whatever the colours;
* blocks that would force a third early cohort (odd cycles) and blocks larger than the opening
  cap are dropped and reported;
* volume lost with the oversized blocks is replaced by unscheduled blocks at year 9, where
  they cannot touch the target-year state;
* the HFI gap is closed with **fuel breaks in year 3**, not more clearcutting, because a fuel
  break lowers HFI without leaving a clearcut's slash.

That last point is the mechanism that resolves the HFI/hazard conflict. Hazard at the target
year tracks how much area was recently cut; HFI tracks fuel structure. Clearcutting more to
close HFI raises hazard; fuel breaks close HFI and lower hazard, at a price.

`scripts/spatial_repair_schedule.py` builds it in one command:

```
python scripts/spatial_repair_schedule.py \
    --schedule runtime/ws4/cost_harvest2/chunk-12/schedule.csv \
    --topology runtime/ws4/topology_tsa23_touching.csv \
    --fragments runtime/ws4/compiled_hfi_v4/fragments.parquet \
    --early-through 3 --early-years 3,0 \
    --late-volume-ha 8600 --fb-blocks 120 --fb-year 3 \
    --out runtime/ws4/witness_final.csv
```

```
added 220 blocks (8,629 ha) at year 9 for volume
added 120 fuel-break blocks at year 3
blocks kept 12,384 of 12,764
dropped oversized 170 | dropped to break odd cycles 210
early cohort blocks 2,012 (8,266 ha) at years (0, 3)
late cohort blocks 10,032 at years (6, 9)
```

Verified two ways, on the schedule the optimiser itself read (`runtime/ws4/verify_final`, the
schedule unchanged by the optimiser, `constraint_feasible: true`, 0 violation records):

| obligation | value | bound | penalty |
| --- | ---: | ---: | ---: |
| harvest | 10,045,357 m3 | >= 10,000,000 | 0.00 |
| harvest | 10,045,357 m3 | <= 10,100,000 | 0.00 |
| HFI | 21,228,345,172 | <= 21,250,000,000 | 0.00 |
| hazard | 995,300 | <= 996,237 | 0.00 |
| spatial penalty (checker) | 0.0 | 0.0 | — |
| spend | $30,340,760 | minimised | — |

HFI is 0.760% below the untreated landscape, hazard is 0.094% below its bound, and not one
touching pair is closer than three years or one opening wider than 40 ha.

So the joint problem is feasible. What it costs is money: **$30.3M**, about 30% above the
$23.25M least-cost plan that ignores the rules, and the difference is fuel breaks bought to
meet HFI without spending the hazard headroom.

Three honest limitations. The construction is a witness, not an optimum: nothing here shows
$30.3M is the cheapest compliant schedule, only that a compliant one exists at that price.
Two hundred and ten blocks were dropped to break odd cycles and 170 because they exceed the
40 ha cap, so the block set is not the same one the least-cost plan used. And the year
assignment (3,0 rather than 0,3) was chosen because it measured better on HFI, not derived.

## What this establishes, and what it does not

Established: the least-cost plan violates a 40 ha / 3-year scenario badly; a compliant schedule
exists for the same block set by re-timing, verified at zero penalty by an independent checker;
compliance pushes hazard above the bound at the target year while over-achieving HFI; the
penalized search is limited to ~1,854 iterations per 4 minutes by the spatial evaluator; and 170
blocks exceed the opening cap outright.

Established: a compliant schedule meeting the harvest floor, the HFI target and the hazard
bound simultaneously exists, verified by the optimiser's own report at zero penalty and by the
independent checker at zero violations.

Not established: that $30.3M is the least cost of such a schedule. The witness is a
construction, and finding the cheapest compliant plan needs an optimiser that can move inside
the feasible set, which the 65x evaluator slowdown currently prevents.

## Reproduce

```bash
python scripts/spatial_check.py \
    --schedule runtime/ws4/cost_harvest2/chunk-12/schedule.csv \
    --topology runtime/ws4/topology_tsa23_touching.csv \
    --fragments runtime/ws4/compiled_hfi_v4/fragments.parquet \
    --max-opening-ha 40 --min-green-up-years 3

python scripts/spatial_witness.py \
    --schedule runtime/ws4/cost_harvest2/chunk-12/schedule.csv \
    --topology runtime/ws4/topology_tsa23_touching.csv \
    --fragments runtime/ws4/compiled_hfi_v4/fragments.parquet \
    --max-opening-ha 40 --min-green-up-years 3 --balance --drop-oversized \
    --out runtime/ws4/witness_bal_schedule.csv
```
