# Convergence criterion

Status: implemented in `scripts/hfi_converge.py`; adapted from the wbi-birds campaigns.
Date: 2026-11-28.


> **Reading order.** Runs are recorded chronologically and later records supersede earlier ones.
> The current least-cost result is `runtime/ws4/cost_all_years_minw` (**$124,969,268**, every-year
> hazard, hard harvest floor); the WUI-only programme is `runtime/ws4/wui_only_c` ($6,881,326).
> Figures in the "least-cost version", "every-year hazard" (soft floor) and lower-bracket sections
> are historical.

## Why

Every optimizer run in this instance so far stopped on an arbitrary limit: the CLI default
of 500 iterations, or a 10-minute wall clock. Neither is a convergence criterion. A result
is only reportable if the search has stopped because the answer stopped moving.

## The criterion (from wbi-birds)

`/srv/shared-data/gep/wbi-birds/wbi-birds/scripts/ws4_evenflow_converge.py` runs each
scenario in chunks and records a trace. It stops when the tracked quantity has plateaued:

```
converged  when  (max - min) / mean  over the last `window` trace points  <  tolerance
           defaults: window = 10, tolerance = 1e-4  (objective)
                     harvest-tolerance = 1e-3       (realised harvest)
```

It uses `run_state_sa(..., stop_when=...)` and records `converged`, `iterations`, and the
trace path in `result.json`; non-converged scenarios exit non-zero and are resubmitted at a
higher iteration budget (`repair_nonconv2.py`: last stage < 40M iterations -> resubmit at
40M, >= 40M -> 80M).

## The adaptation for this instance

This WS4 build's `run_state_sa` (`ws4/opt/model2_trajectory.py:583`) has `on_step` but **no
`stop_when`**, so the stop is implemented at the CLI level: each chunk starts from the
previous chunk's schedule via `--initial-schedule`, which is the same warm-start
continuation. `scripts/hfi_converge.py`:

- tracks `feature.HeadFireIntensity`, read from `report_targets.csv`;
- declares convergence when the relative range over the last `window` chunks is below
  `tolerance`, and stops;
- writes `trace.jsonl` (one record per chunk) and `result.json` (converged, chunks,
  history), and exits `0` when converged, `2` when not;
- defaults: `window = 10`, `tolerance = 1e-4`, matching wbi-birds.

Why HFI from `report_targets.csv` and not `summary.incumbent_objective`: the two disagree.
In the max-mitigation run the target report showed penalties of 2,300 (hazard) and 6.5e13
(fuel-treatment budget) while `incumbent_objective` printed `0.0`. Until that is
reconciled, the measured account is the trustworthy signal.

## First converged run (window 3, tolerance 5e-4)

`config/hfi_maxmitigation.yaml`, 200k-iteration / 2-minute chunks:

| chunk | HFI | hazard | treatments |
| ---: | ---: | ---: | ---: |
| 1 | 21,006,952,014 | 998,786 | 21,928 |
| 2 | 20,968,293,760 | 998,474 | 26,130 |
| 3 | 20,968,293,760 | 998,474 | 26,130 |
| 4 | 20,968,293,760 | 998,474 | 26,130 |

Window range 0.00e+00 at chunk 4 -> converged, `result.json` written, exit 0. The criterion
works: the run stopped because the answer stopped moving, not because a clock expired.

## What the converged run also exposed

The converged schedule holds HFI at 20.968e9 (2.0% below baseline) but **breaches the
hazard ceiling** (998,474 against 996,237) and ignores the cost budgets. The cause is
`UBC-FRESH/ws4#1440`: the optimizer does not price `product.*` targets. On the same
schedule the search reported `incumbent_objective: 0.0` while the run's own
`report_targets.csv`, and an independent recomputation from `account_values.csv` with
`ws4.opt.objective.penalty`, both score **4.8e9**.

So the convergence criterion is sound, and the objective under which it converged is not
yet trustworthy for anything with a budget. Until #1440 is fixed, a budget-constrained
objective cannot be searched: every schedule whose feature targets are satisfied ties at
zero. `config/hfi_aspirational.yaml` is the feature-only objective used to demonstrate the
criterion; it is explicitly not budget-constrained.

## Accounting window: the bound must span the horizon

A cost target at `year: 4, period_width: 5` covers offsets -1..3. A schedule can therefore
meet the budget *inside the window* while spending more outside it. Measured: the first
bound-satisfying run met the $25M ceiling in-window at $20.1M, but its 50-year simulation
showed **$30.5M** of lifetime spend, with treatments spread across offsets 0-9.

The fix is to align the accounting period with the simulation horizon: the cost and yield
targets now use `year: 10, period_width: 10` (offsets 0-9). The same check then binds over
the whole horizon:

| account | value | ceiling | status |
| --- | ---: | ---: | :---: |
| `feature.HeadFireIntensity` | 21,279,857,667 | 21,280,000,000 | met |
| `feature.FuelHazard` | 995,717 | 996,237 | met |
| `product.Yield.managed.Total` | 1,417,293 | floor 200,000 | met |
| `product.FuelBreakCost` | 24,899,836 | 25,000,000 | met |

with 1,189 treatments across offsets 0-9, all of them counted.

## Chunks must complete

The first convergence attempt used 1-minute chunks against a 200k-iteration request. Every
chunk hit the clock (`time_limit_reached: true`) before running its iterations, so the search
never moved off the seed and the window reported a trivial convergence at zero range. The
harness now resets the window when a chunk is truncated and cannot declare convergence from
it; chunk time must be long enough for the requested iterations.

## The converged, bound-satisfying run

`config/hfi_fb_objective.yaml` on the CC/FB dataset, 100k-iteration / 3-minute chunks,
window 5, tolerance 1e-4:

| chunk | HFI | hazard | treatments | iterations | truncated |
| ---: | ---: | ---: | ---: | ---: | :---: |
| 1 | 21,279,857,667 | 995,717 | 1,189 | 100,000 | no |
| 2 | 21,279,857,667 | 995,717 | 1,189 | 100,000 | no |
| 3 | 21,279,857,667 | 995,717 | 1,189 | 100,000 | no |
| 4 | 21,279,857,667 | 995,717 | 1,189 | 100,000 | no |
| 5 | 21,279,857,667 | 995,717 | 1,189 | 100,000 | no |

Window range 0.00 -> converged, `result.json` written, exit 0. Every chunk ran its full
100k iterations, so convergence is not an artefact of a truncated chunk.

Verification of the final schedule, independently of the search's own scalar:

| account | value | bound | penalty |
| --- | ---: | ---: | ---: |
| `feature.HeadFireIntensity` | 21,279,857,667 | <= 21,280,000,000 | 0.00 |
| `feature.FuelHazard` | 995,717 | <= 996,237 | 0.00 |
| `product.Yield.managed.Total` | 1,417,293 | >= 200,000 | 0.00 |
| `product.FuelBreakCost` | 24,899,836 | <= 25,000,000 | 0.00 |

Recomputed from `account_values.csv` with `ws4.opt.objective.penalty`:
**total 0.00**. Lifetime spend equals in-window spend ($24,899,836; nothing after year 9),
so the budget is not being met by pushing treatments outside the accounting period.

Simulated over 50 years against the empty-schedule baseline:

| offset | HFI | hazard |
| ---: | ---: | ---: |
| 0 | -0.254% | -0.077% |
| 3 | -0.520% | -0.052% |
| 9 | -0.723% | -0.107% |
| 20 | -0.579% | -0.225% |

Both accounts improve at every sampled period, and the run is a **feasible, converged**
schedule. What it is not is cost-minimal: the objective is a set of bounds, so once they are
met the penalty is zero and the search has no further gradient — it converged because no
move improved a zero. A cost-minimal result needs UBC-FRESH/ws4#1440 fixed first.

## A real data defect: thinning on natural stands was free

Found while chasing #1440. `scripts/apply_fuel_treatment_economics.py` derived its FT track
list from tracks that **already carried an FT product row**, so it only patched the planted
(`cc_pl`) lane. Every FT treatment on a `baseline` (natural) track therefore had **no
products at all**: no `FuelTreatmentCost`, no harvested volume. 42,656 of 100,388 FT
treatments were free in every account, and the search used them accordingly.

Fixed by deriving the track list from the `treatments` table (every track that *offers* FT).
Rebuilt the chain (`compiled_ft_econ_v4 -> compiled_sf_v4 -> compiled_hfi_v4`) and verified
coverage:

```
treatment  state            n      covered
CC         baseline     11,167    11,167
FT         baseline     42,656    42,656     <- was 0
FT         cc_pl        57,732    57,732
FB/SF/CC   ...          ...       ...
uncovered total: 0
```

This does **not** fix #1440. With the data fixed, the same full-treatment run still reports
`incumbent_objective = 230.8` against a `report_targets` penalty of `8.34e9`, and disabling
the LNS operator (so only single-block moves run) does not change it. The pricing defect is
in WS4, not in the dataset.

## Attempted workaround: a feature-based cost window (not valid)

`scripts/add_cost_window_feature.py` attaches `feature.BreakCostWindow` to the fuel-break
destination tracks: $5,000/ha for ages 0..9, zero after. Because a break resets age, the
account read at offset 9 should equal the spend of every break applied in years 0..9 — a
feature account the search *does* price, giving a genuine cost gradient without touching
`product.*` targets.

It does not reconcile. On the 435-block seed (product cost $12,636,307, all applied in years
0-1) the feature reads **$8,424,205 at offset 9 — 67% of the spend** — and still $323,072 at
offset 10, when it should be zero. An account that under-counts spend by a third is not a
valid budget surrogate, so it is not used for any result. The script is kept only as the
record of the attempt.

## Blocker

The optimisation stack is working for what it can price:

- feature accounts (HFI, hazard) price correctly;
- product accounts price correctly when they are the only target, and are badly wrong when
  mixed with feature targets at scale (`UBC-FRESH/ws4#1440`: objective 230.8 against a
  report penalty of 8.34e9 with the data defect fixed, and with the LNS operator disabled);
- the verified converged run above is therefore a bounds-only feasibility solve on CC/FB.

A full-treatment (CC/FB/FT/SF), budget-constrained, converged **optimisation** needs the
product-target pricing fixed upstream. I cannot honestly claim it until then, and the
feature-based workaround does not reproduce the spend.

## The full-treatment converged run (after the ws4 fix)

`config/hfi_full_objective.yaml` on `compiled_hfi_v4` (CC/FB/FT/SF), 100k-iteration /
4-minute chunks, window 5, tolerance 1e-4:

| chunk | HFI | hazard | treatments | truncated |
| ---: | ---: | ---: | ---: | :---: |
| 1 | 21,249,806,607 | 995,438 | 1,813 | no |
| 2 | 21,249,806,607 | 995,438 | 1,813 | no |
| 3 | 21,249,806,607 | 995,438 | 1,813 | no |
| 4 | 21,249,806,607 | 995,438 | 1,813 | no |
| 5 | 21,249,806,607 | 995,438 | 1,813 | no |

Window range 0.00 -> converged, exit 0. Independent recomputation from `account_values.csv`
with `ws4.opt.objective.penalty`:

| account | value | bound | penalty |
| --- | ---: | ---: | ---: |
| `feature.HeadFireIntensity` | 21,249,806,607 | <= 21,250,000,000 | 0.00 |
| `feature.FuelHazard` | 995,438 | <= 996,237 | 0.00 |
| `product.Yield.managed.Total` | 1,787,656 | >= 200,000 | 0.00 |
| `product.FuelTreatmentCost` | 35,831,729 | <= 50,000,000 | 0.00 |
| `product.FuelBreakCost` | 24,938,755 | <= 25,000,000 | 0.00 |
| `product.SurfaceFuelCost` | 8,828,870 | <= 25,000,000 | 0.00 |

**Total 0.00.** Lifetime spend $69,599,355, all of it inside years 0-9 ($0 after), so the
budgets are met over the horizon rather than deferred past the accounting window.

1,813 treatments across the full set: 714 FB, 567 CC, 321 FT, 211 SF.

Simulated over 50 years the HFI account runs -0.23% / -0.66% / -0.97% / -0.83% and the hazard
account -0.11% / -0.08% / -0.07% / -0.22% (offsets 0/3/9/20): both improve throughout.

This was impossible before the WS4 fix: the evaluator under-priced FT by 2x and SF entirely,
so the search could spend without bound and still read an objective near zero. With
`block_chain` applying every treatment in a year and honouring relative age, the products
reconcile and the budgets bind.

The run is still a **feasibility solve at a binding HFI target**, not a cost minimisation:
the HFI ceiling is active, so the penalty is zero at the boundary and the search has no
further gradient. A cost-minimising objective is now possible — the mechanism works — but it
is a separate experiment.

## The chain-versus-simulate residual (closed)

The evaluator's `block_chain` path and the full simulator are now within floating-point noise
of each other. Measured across three schedules, loading each with the canonical
`load_schedule_csv` (which sorts events stably by offset):

| schedule | HFI | hazard | yield | FT | FB | SF |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `v4_fixed` | 0.00095% | 0.00097% | 0 | 0 | 0 | 0 |
| `v4_check` | 0.00523% | 0.00661% | 0 | 0 | 0 | 0 |
| `v4_nolns` | 0.00428% | 0.00605% | 0 | 0 | 0 | 0 |

Every product account reconciles exactly; the feature accounts differ by at most 0.007%,
which is accumulation order rather than a modelling difference.

**The earlier 0.04% HFI and $1.9M surface-fuel figures were an artefact of my comparison
harness**, not of WS4: it built the schedule with `pandas.sort_values`, which is not stable,
so two treatments in the same year could be presented to the evaluator in the opposite order
from the CSV. `load_schedule_csv` sorts stably, and with it the gap is three orders of
magnitude smaller. This is worth remembering: when comparing the evaluator to the simulator,
load the schedule through the library, never with an ad-hoc slice.

The HFI target margin in `config/hfi_full_objective.yaml` (30M, about 0.14%) was set for the
old 0.04% figure and is now more than the residual requires. It is kept because a margin
costs nothing and protects against the accumulation noise.

## What this changes about earlier results

The earlier frontier and combined-objective runs used the 500-iteration default or a
wall-clock limit, with `time_limit_reached` often `false` — meaning the *iteration cap* was
binding, not the clock. Those results are feasibility points, not converged optima, and are
labelled as such in `planning/hfi_objective.md`.

## The concurrent least-cost run (converged)

Objective `config/hfi_cost_with_harvest.yaml` — harvest banded at the published AAC, HFI and
hazard bounded, spend minimised. Criterion declared before the run: track **spend**,
`window=5`, `tolerance=1e-2`, 120k iterations and 4-minute chunks; a truncated chunk resets
the window.

| stage | dir | chunk | spend | note |
| --- | --- | ---: | ---: | --- |
| first pass | `runtime/ws4/cost_harvest` | 10 | $51.75M -> $24.89M | cap hit, window range 4.9e-2, **not converged** |
| continuation | `runtime/ws4/cost_harvest2` | 12 | $24.64M -> $23.25M | window range 6.04e-3, **converged** |

The first pass is reported as not converged and not used as a result; the continuation reused
the same criterion, window and tolerance from the last schedule of the first pass. No chunk
was truncated.

Two properties worth remembering about this run. Chunks 10-12 are identical in HFI, hazard
and treatment count, so convergence was declared on a **plateau** (the search stopped finding
improving moves), not on fine adjustment — the criterion cannot distinguish the two. And HFI
*rose* from 21.189e9 at the seed to 21.2499e9 at convergence, because giving reduction back
is how the search paid for cheaper treatments; it finished 107,011 kW/m-ha under the bound.

Decomposition (within-schedule counterfactual) and the comparison against the unconstrained
cost pass are in `planning/concurrent_harvest.md`.

## The every-year hazard run (converged)

Objective `config/hfi_cost_with_harvest_all_years.yaml`: harvest banded at the AAC, HFI at year
4, hazard bounded in **each** year at that year's untreated baseline, spend minimised.

| stage | dir | chunks | spend | note |
| --- | --- | ---: | ---: | --- |
| first pass | `runtime/ws4/cost_all_years` | 12 | $147.2M -> $130.3M | cap hit, window range 2.5e-2, **not converged** |
| continuation | `runtime/ws4/cost_all_years2` | 8 | $129.7M -> **$127.1M** | window range 9.8e-3, **converged** |

No chunk was truncated. The continuation reused the same criterion, window and tolerance from
the first pass's last schedule. Final state: harvest 10,000,212 m3, HFI 20,692,544,387, hazard
at or below baseline in years 1-9 and 0.109 units above it in year 10 (penalty 10,917),
spend $127,114,771.

## The hard-floor runs (converged)

After discovering that WS4 prices a floor with ``min_weight`` and a ceiling with ``max_weight``
(default 1.0 each), the harvest band was made hard on both sides and both every-year objectives
were re-run from the previous converged schedules.

| run | chunks | spend | window range | harvest | penalties |
| --- | ---: | ---: | ---: | ---: | --- |
| `runtime/ws4/cost_all_years_minw` | 5 | $124,969,268 | 5.7e-3 | 10,000,112 | 0.00 |
| `runtime/ws4/cost_hfi_baseline_minw` | 5 | $124,078,860 | 5.6e-3 | 10,000,006 | 0.00 |

Both converged with no truncated chunk. `hazard_by_year.py` reports no regression in any of the
ten years for the every-year run. The HFI-slack result survives: removing the HFI requirement
changes the spend by 0.71%, inside the convergence tolerance.

## The floor-weight A/B (converged)

Does making the harvest floor hard cost anything? Same seed, same criterion, `min_weight` the
only difference (`runtime/ws4/cost_all_years_softfloor_ab`, 5 chunks, window range 5.9e-3):

| floor | spend | harvest | penalty |
| --- | ---: | ---: | ---: |
| soft (`min_weight: 1.0`) | $124,924,188 | 10,000,089 | 0.00 |
| hard (`min_weight: 1e5`) | $124,969,268 | 10,000,112 | 0.00 |

**$45,080, or +0.04%** — inside the convergence tolerance. Hardening the floor is free; the
1.7% gap between the soft-floor run and the hard-floor run earlier in this file was a different
search trajectory, not the weight.

## The hazard headroom ladder

Spend-tracking runs, window 5, tolerance 1e-2, no truncated chunk.

| headroom | dir | chunks | spend | status |
| --- | --- | ---: | ---: | --- |
| 0% | `cost_hfi_baseline_minw` | 5 | $124,078,860 | converged, 5.6e-3 |
| +0.5% | `headroom_0p005` (12) then `_b` (5) | 17 | $96,617,281 | converged, 5.7e-3 |
| +1% | `headroom_0p01` (12) then `_b` (5) | 17 | $69,869,303 | converged, 9.2e-3 |
| +2% | `headroom_0p02` (12), `_b` (12), `_c` (12), `_d` (12) | 48 | $12,946,312 | **ceiling**, 2.8e-2, still falling ~0.7%/chunk |
| +4% | `headroom_0p04` | 12 | $0 | converged after the all-zero-plateau fix |

The +4% point could not converge before the fix: with zero spend in every chunk the relative
range divided by a zero mean and returned infinity. The corrected rule recognises a plateau
before dividing, and applied to the existing trace gives a range of 0.0.

## The WUI-only programme

| stage | dir | chunks | spend | note |
| --- | --- | ---: | ---: | --- |
| 1 | `runtime/ws4/wui_only` | 12 | $19.01M -> $10.13M | cap hit, window 1.0e-1 |
| 2 | `runtime/ws4/wui_only_b` | 12 | $9.93M -> $7.62M | cap hit, window 1.0e-1 |
| 3 | `runtime/ws4/wui_only_c` | 8 | $7.41M -> **$6.88M** | converged, window 4.4e-3 |

Final three chunks identical (HFI 4,069,691,397, hazard 235,397, 957 treatments), so this is a
plateau. No chunk truncated in any stage.

## Reproduce

```bash
python scripts/hfi_converge.py \
    --dataset runtime/ws4/compiled_hfi_v3 \
    --targets config/hfi_maxmitigation.yaml \
    --initial runtime/ws4/risk_opt_noCC_seeded/schedule.csv \
    --chunk-iterations 200000 --chunk-time 00:01:00 \
    --window 10 --tolerance 1e-4 --max-chunks 30 \
    --out runtime/ws4/conv_maxmit
```
