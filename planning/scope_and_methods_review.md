# Scope and methods review against the spatial planning literature

Date: 2026-12-14. Evidence base: Baskent, Borges & Kašpar (2024), *Current Forestry Reports*
10:299–321 (`tmp/s40725-024-00222-8.pdf`); Ferreira et al. (2023) and Belavenutti et al. (2023),
both read at source; Troncoso et al. (2016) and Altamimi et al. (2022), abstracts; and this
project's own measured results. Positioning detail is in `planning/literature_positioning.md`.

This document proposes changes. Nothing here is done.

## 1. What the review says the field still owes, and where we stand

| review's challenge | our state | verdict |
| --- | --- | --- |
| Fire risk should come from spread, ignition and suppression models, not stand indices | Hazard and HFI are static per-treatment-state accounts from FBP curves | **absent** — our largest gap |
| Uncertainty analysis and sensitivity of schedules | Convergence criteria, A/B controls, coverage checks; no uncertainty analysis | **absent** |
| Operational constraints: roads, fire breaks, equipment, budgets | None in the objective; scheduled blocks average ~819 m3 | **absent** |
| Dynamic models accounting for growth and disturbance over time | Ten-year horizon, static curves | **absent**, and expensive |
| Climate-change adaptation | None | **absent**, out of scope |
| Multiple objectives and ecosystem services, with trade-off analysis | Timber floor, hazard bound, spend; one trade-off curve (hazard vs spend) | **partial** |
| Metaheuristic parameter determination | SA with declared convergence; parameters not reported or tuned | **partial** |
| Spatial data quality (remote sensing, LiDAR) | VRI-derived stands | **limitation to declare** |
| Exact methods for spatial constraints | Heuristic, at a scale where exact methods are impractical (Ferreira: 14,765 ha needed decomposition and 27,109 s) | **justified** |

## 2. Scope changes to make

### S1. Risk-weight the hazard account with the burn probability we already have — do this first

`runtime/fire/burn_probability_mean.json` holds a weather-ladder-averaged per-block burn
probability for all 102,128 blocks (10 scenarios, 200 ignitions, wind 225°, untreated spread).
Belavenutti et al. define their hazard as flame-length probability from FSim multiplied by annual
burn probability — the same family of quantity. Our objective optimises an **unweighted**
aggregate hazard account, which is the difference between us and the literature.

Proposal: add a risk-weighted hazard account (hazard × untreated burn probability), re-run the
headline plan and the interface check, and report both metrics side by side.

- Cost: one objective variant, one converged run, one interface re-check — about 1.5 hours.
- Acceptance: headline price and the WUI and interface findings reported under both metrics, with
  a statement of which claims survive the change.
- Risk: the burn probability is for the untreated landscape, so it is a static weight, not a
  treatment-dependent risk. That must be stated, not glossed.

### S2. Audit operational feasibility of the schedule

The review lists operational constraints as a standing gap. Our own numbers make it concrete.
Measured on the converged plan (`runtime/ws4/cost_all_years_minw/chunk-5`):

```
12,609 treatments: 9,782 clearcuts, 2,827 fuel breaks
scheduled area 80,090 ha | median block 3.4 ha | mean 6.4 ha
62.6% of scheduled blocks are under 5 ha
793 m3 per scheduled block | 1,022 m3 per clearcut block
```

Belavenutti et al. found 300 ha projects the most efficient implementation scale; our median
scheduled block is 3.4 ha. Nothing in our objective penalises fragmentation.

Proposal: an audit, not an optimisation — distribution of scheduled block areas and volumes,
share below a stated operational threshold, adjacency of scheduled blocks, and a plain statement
of whether the plan is implementable as scheduled.

- Cost: about 1 hour, no optimiser change.
- Acceptance: the distribution, the threshold used, and the verdict.
- This is a diagnostic that belongs in the thesis regardless of what it finds.

### S3. Uncertainty and sensitivity analysis

The review names this as an outstanding gap and we have none. Proposed sensitivities, cheapest
first:

1. Green-up age 14 / 17 / 20 years — already measured for the area share (8.80 / 12.02 / 14.17%
   against a 35% cap); extend to the cap verdict.
2. Hazard baseline definition — no-regression per year versus a fixed value.
3. Treatment cost assumptions — FB at the measured $7,500/ha, and the effect of the cost
   account on the price curve.
4. Burn-probability weighting from S1.

- Cost: mostly re-analysis of existing runs plus a few cheap re-runs.
- Acceptance: each sensitivity reported as a range on the headline price, not a single number.

### S4. Decide explicitly what our cost side does and does not mean

Every cited work optimises NPV or volume with costs inside it: Acuna et al. report +8.1% NPV,
Ferreira et al. −46.75 M€ when maximising resistance, Belavenutti et al. USD 3,495–6,642/ha net
revenue. Our cost side covers **treatment spend only** — clearcuts carry no cost account and
harvest carries no revenue.

Proposal: state in the methods that our "cost of mitigation" is not comparable with their NPV or
net-revenue results, and that a welfare claim would need a revenue and harvest-cost layer that
the model does not have. Build that layer only if the thesis needs a welfare claim.

- Cost: writing only, unless the layer is built (large).
- Acceptance: the limitation is in the methods, and the comparison table in
  `planning/literature_positioning.md` is not read as a like-for-like.

## 3. Methods changes to make

### M1. Report a frontier, and name the missing side

The hazard price curve (~$55M per percentage point, slack by 4%) is already a trade-off
frontier, which is what the review's multi-objective bullet asks for. What it lacks is the other
axis: we price hazard against spend, not against timber revenue. Either add the revenue axis
(S4) or label the curve as a partial frontier in every figure caption.

### M2. Report the metaheuristic configuration

The review flags "meticulous parameter determination" for simulated annealing, tabu search and
genetic algorithms. We declare a convergence criterion but do not report the SA configuration or
its sensitivity. Add temperature schedule, iteration counts, chunking and reversion settings to
`planning/convergence.md`, with one sensitivity run if cheap.

### M3. Keep the verification discipline and say it is unusual

Independent spatial verifier cross-checked against the optimiser, windowed convergence with
truncated-chunk resets, a coverage checker that fails on undeclared evidence, and a clean-room
reproduction are ahead of what the cited papers report. That belongs in the methods as a
contribution, not as housekeeping.

### M4. Move the fire constraint toward the form the literature uses

Ferreira et al. impose a **minimum resistance per period** on an area-weighted index; Troncoso
et al. put a threat index in the objective. Our per-year no-regression bound on an aggregate
account is defensible and is what the price curve is built on, but after S1 it should be
re-expressed on the weighted account so the comparison is meaningful.

## 4. What to scope out, and say so

- **Climate-driven fire projections** ([47], [48] and the review's adaptation bullet). Our
  horizon is ten years with static curves; a climate layer is a different project.
- **Dynamic disturbance modelling.** Same reason, and the review itself frames it as future work.
- **Exact methods.** Ferreira et al.'s evidence at 14,765 ha is the argument; at 988,816 ha it is
  not a live option.
- **Deep reinforcement learning** ([98]). A different paradigm, not needed to defend this thesis.

## 5. Refreshed queue

`planning/next-steps-queue.md` is stale — it records five items completed on 2026-11-28 and
predates everything since. Replace it with:

1. S1 — risk-weighted hazard, re-run headline and interface check.
2. S2 — operational feasibility audit.
3. S3 — sensitivities, cheapest first.
4. S4 — state the cost-side limitation in the methods.
5. M2 — report the SA configuration.
6. Opening size with real cutblock geometry (queued earlier, unchanged).

## 6. What this changes about the thesis claims

After S1, the thesis can say the fire metric is spread-derived and weighted, rather than a
stand index. After S2, it can say whether the schedule is implementable. After S3, the
$124,969,268 price becomes a range rather than a point. After S4, the cost claim is bounded
explicitly to mitigation spend.

None of these change the mechanism result — a clearcut raises hazard by 1.00/ha and a fuel break
lowers it by 0.95/ha, so the money buys the hazard sign — but they change how far that result can
be generalised, which is exactly what the review's literature would be used to test.
