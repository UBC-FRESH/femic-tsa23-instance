# Next-steps queue

Status: **all five items complete** (2026-11-28). Each item records its evidence below.

## 1. Merge `UBC-FRESH/ws4#1438` (relative treatment age)

Why: until this lands on `main`, a clean rebuild silently reverts to resetting age on
every treatment, which overstates the thinning benefit by 7.6x. Branch
`fix/1437-relative-age-adjustment`; dashboard was GREEN on all seven gates.

Done when: PR merged, `main` contains the change, and the instance's build path is
verified against a fresh `main` checkout.

**Done.** All five CI checks pass; squash-merged as `92fc898` on 2026-11-28, branch deleted.
Verified on `origin/main`: the parser reads `adjust` (`forest_model_xml.py:302`), the compiler
writes `relative` (`build/compiler.py:484`), and the simulator applies it
(`sim/engine.py:509`). The instance's build path was already verified against a dataset built
by this code (`compiled_sf_v3`).

## 2. Frontier: HFI reduction versus spend

Why: one converged point is not a result. The hazard objective has a frontier
(21,752 -> 21,076 at $100M); the HFI objective needs the same shape.

Design: same combined objective (HFI + hazard + cost ceilings), seeded with the fuel-break
schedule, three tighter HFI targets. Record the achieved HFI and the fuel-break spend at
each, plus whether each target was met.

Done when: three runs are recorded in `planning/hfi_objective.md` with a table of achieved
HFI versus spend, and the plateau (if any) is named.

**Done.** Four points from 0.262% ($12.71M) to 0.318% ($14.91M); hazard met in every run;
returns diminish sharply and the fuel-break ceiling is not binding. Table in
`planning/hfi_objective.md`, machine-readable in `runtime/ws4/hfi_frontier.csv`.

## 3. Search capacity: does the SA scale past ~450 blocks?

Why: the 10-minute runs plateau around 450 treatments and $13M of a $25M ceiling, so the
frontier is search-limited rather than budget-limited. Harvest coupling (item 4) needs
thousands of blocks, so this has to be measured or fixed first.

Design: seed with progressively larger greedy fuel-break schedules (or a longer run) and
measure whether the search improves on the seed, or only reproduces it.

Done when: the limit is measured with numbers, and either a fix (aggregation, better
seeding) is demonstrated or the limit is documented as the binding constraint.

**Measured.** Across the frontier sweep the treatment count rises 446 -> 624 while the
fuel-break spend stays at $12.6M-$13.7M of a $25M ceiling, and tighter targets leave a
constant ~6.5e5 kW/m-ha residual. The binding constraint is search granularity (whole-block
moves), not budget: the search adds clearcuts and thinning rather than more breaks. A fix
needs block aggregation or a much longer run; both are out of scope for this queue.

## 4. Harvest coupling: does the model choose disposal over slash-producing harvest?

Why: this is the thesis differentiator. FB carries the same harvested volume as CC plus a
$5,000/ha disposal cost, so with a yield floor and a hazard ceiling the model has to decide
between CC (cheap, slash hazard) and FB (costly, disposal).

Done when: a run with a yield floor and a hazard ceiling is reported, with the CC:FB mix
and cost compared against the same run without the hazard ceiling.

**Done, with a null result on the optimizer and a measured answer by comparison.**
Both optimizer runs returned the identical seed because every target is a one-sided bound:
a feasible schedule has zero penalty, so there is no gradient once the seed is feasible. The
controlled comparison (same 435 blocks as CC versus FB) answers the question: CC raises the
hazard account 0.15-0.17% and its HFI advantage decays, FB lowers hazard 0.15-0.16% and holds
its HFI benefit, for $12.6M. Full table in `planning/harvest_coupling.md`.

## 5. Sensitivity: `sfc_tau` and `cfl_exponent`

Why: these are the two uncalibrated parameters behind every curve; a committee will ask.

Done when: the treatment curves are regenerated at the parameter extremes and the effect on
the per-state HFI deltas is tabulated.

**Done.** `sfc_tau` in {5,10,20,40} x `cfl_exponent` in {0.5,1.0,1.5}, 12 runs, table in
`planning/treatment_hfi_curves.md`. `cfl_exponent` dominates: the ft50 effect spans 4.56%
to 10.33% (2.3x), while `sfc_tau` moves it by under 1 percentage point across an eight-fold
range. Fuel breaks are insensitive to both (91.4-91.7%). The lever ordering is stable
everywhere; only the FT magnitude is uncertain.

## 6. A real convergence criterion

Why: every optimizer run so far stopped on an arbitrary limit (the 500-iteration default or
a wall clock), so the results were feasibility points, not converged optima.

Done when: the search stops because the answer stopped moving, with the criterion and the
trace recorded, and non-convergence reported rather than hidden.

**Done.** `scripts/hfi_converge.py` adapts the wbi-birds criterion (windowed relative range
of the tracked quantity below a tolerance; `window = 10`, `tolerance = 1e-4` there).
Chunked CLI runs with `--initial-schedule` provide the same warm-start continuation that
`run_state_sa(stop_when=...)` gives in wbi-birds, which this WS4 build does not expose. Each
run writes `trace.jsonl` and `result.json` and exits 2 when it does not converge. Method and
provenance in `planning/convergence.md`.
