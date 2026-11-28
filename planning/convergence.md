# Convergence criterion

Status: implemented in `scripts/hfi_converge.py`; adapted from the wbi-birds campaigns.
Date: 2026-11-28.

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

## What this changes about earlier results

The earlier frontier and combined-objective runs used the 500-iteration default or a
wall-clock limit, with `time_limit_reached` often `false` — meaning the *iteration cap* was
binding, not the clock. Those results are feasibility points, not converged optima, and are
labelled as such in `planning/hfi_objective.md`.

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
