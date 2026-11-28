"""Run an optimizer objective to convergence, using the windowed-plateau criterion.

This mirrors the convergence harness used in the wbi-birds campaigns: the search is
run in chunks, a trace records the tracked quantity after each chunk, and the run is
declared converged when the **relative range over the last ``window`` chunks** falls
below ``tolerance``. Non-convergence is reported with exit status 2, not hidden.

The wbi-birds harness calls ``run_state_sa(..., stop_when=...)`` directly. This WS4
build's ``run_state_sa`` has ``on_step`` but no ``stop_when``, so the equivalent is
achieved at the CLI level: each chunk starts from the previous chunk's schedule via
``--initial-schedule``, which is the same warm-start continuation.

Tracked quantity: the achieved value of the first target account (HFI by default),
read from `report_targets.csv`, not from `summary.incumbent_objective` — that field
has been observed to disagree with the target report.

Usage::

    python scripts/hfi_converge.py \
        --dataset runtime/ws4/compiled_hfi_v3 \
        --targets config/hfi_maxmitigation.yaml \
        --initial runtime/ws4/risk_opt_noCC_seeded/schedule.csv \
        --chunk-iterations 200000 --chunk-time 00:02:00 \
        --window 3 --tolerance 0.0005 --max-chunks 8 \
        --out runtime/ws4/conv_maxmit
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd

DEFAULT_WS4 = Path("/srv/shared-data/gep/iversen-jamie-msc-thesis/ws4/.venv/bin/ws4")
TRACKED = "feature.HeadFireIntensity"


def _relative_range(values: list[float]) -> float:
    """Return (max - min) / mean for the window, or infinity when undefined."""
    mean = sum(values) / len(values)
    if mean == 0:
        return float("inf")
    return (max(values) - min(values)) / abs(mean)


def _chunk(
    ws4: Path,
    dataset: Path,
    targets: Path,
    initial: Path,
    run_dir: Path,
    iterations: int,
    time_limit: str,
    years: int,
    threads: int,
) -> dict[str, object]:
    """Run one optimizer chunk and return its measured accounts."""
    run_dir.mkdir(parents=True, exist_ok=True)
    command = [
        str(ws4),
        "optimize",
        "--dataset",
        str(dataset),
        "--targets",
        str(targets),
        "--initial-schedule",
        str(initial),
        "--iterations",
        str(iterations),
        "--time-limit",
        time_limit,
        "--years",
        str(years),
        "--threads",
        str(threads),
        "--out",
        str(run_dir),
    ]
    subprocess.run(command, check=True, capture_output=True, text=True)
    report = pd.read_csv(run_dir / "report_targets.csv")
    schedule = pd.read_csv(run_dir / "schedule.csv")

    def value(account: str) -> float | None:
        row = report[report["account"] == account]
        return None if row.empty else float(row.iloc[0]["value"])

    summary = json.loads((run_dir / "summary.json").read_text())
    return {
        "hfi": value(TRACKED),
        "hazard": value("feature.FuelHazard"),
        "fuel_break_cost": value("product.FuelBreakCost"),
        "fuel_treatment_cost": value("product.FuelTreatmentCost"),
        "surface_fuel_cost": value("product.SurfaceFuelCost"),
        "treatments": len(schedule),
        "iterations": int(summary.get("iterations", 0)),
        "time_limit_reached": bool(summary.get("time_limit_reached", False)),
        "schedule": str(run_dir / "schedule.csv"),
    }


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--targets", type=Path, required=True)
    parser.add_argument("--initial", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--chunk-iterations", type=int, default=200000)
    parser.add_argument("--chunk-time", default="00:02:00")
    parser.add_argument(
        "--track",
        choices=("hfi", "spend"),
        default="hfi",
        help=(
            "Quantity whose windowed range decides convergence. `hfi` suits a feasibility pass; "
            "`spend` is required for a cost pass, where HFI is pinned at the target and the "
            "spend is what is still falling."
        ),
    )
    parser.add_argument("--window", type=int, default=10)
    parser.add_argument("--tolerance", type=float, default=1e-4)
    parser.add_argument("--max-chunks", type=int, default=8)
    parser.add_argument("--years", type=int, default=10)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--ws4", type=Path, default=DEFAULT_WS4)
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    trace_path = args.out / "trace.jsonl"
    trace_path.write_text("")

    current = args.initial
    history: list[float] = []
    chunks: list[dict[str, object]] = []
    converged = False

    for index in range(1, args.max_chunks + 1):
        record = _chunk(
            args.ws4,
            args.dataset,
            args.targets,
            current,
            args.out / f"chunk-{index}",
            args.chunk_iterations,
            args.chunk_time,
            args.years,
            args.threads,
        )
        record["chunk"] = index
        current = Path(str(record["schedule"]))
        chunks.append(record)
        if args.track == "spend":
            tracked = sum(
                float(record[key] or 0.0)
                for key in ("fuel_break_cost", "fuel_treatment_cost", "surface_fuel_cost")
            )
        else:
            tracked = float(record["hfi"])
        history.append(tracked)
        with trace_path.open("a") as handle:
            handle.write(json.dumps(record) + "\n")

        status = "running"
        if record["time_limit_reached"]:
            # A chunk that hit its clock did not run its requested iterations, so its
            # value is not comparable with a full chunk. Restart the window rather than
            # declare convergence from a truncated search (this happened: 1-minute chunks
            # never moved off the seed and "converged" trivially).
            history = [tracked]
            status = "TRUNCATED by time limit; window reset"
        elif len(history) >= args.window:
            rel = _relative_range(history[-args.window :])
            record["window_relative_range"] = rel
            status = f"window range {rel:.2e} (tol {args.tolerance:.2e})"
            if rel < args.tolerance:
                converged = True
                status = f"CONVERGED {status}"
        print(
            f"chunk {index}: HFI {float(record['hfi']):,.0f} hazard {float(record['hazard']):,.0f} "
            f"treatments {record['treatments']} | {status}",
            flush=True,
        )
        if converged:
            break

    result = {
        "converged": converged,
        "chunks": len(chunks),
        "window": args.window,
        "tolerance": args.tolerance,
        "tracked": "spend" if args.track == "spend" else TRACKED,
        "final_hfi": chunks[-1]["hfi"] if chunks else None,
        "final_schedule": chunks[-1]["schedule"] if chunks else None,
        "trace": str(trace_path),
        "history": history,
    }
    if chunks:
        # Leave the incumbent's report at the run root so a front-end or the
        # frontier reporter reads one path instead of hunting the last chunk.
        last = args.out / f"chunk-{len(chunks)}"
        for name in ("report_targets.csv", "schedule.csv", "summary.json"):
            source = last / name
            if source.is_file():
                shutil.copy2(source, args.out / name)
    (args.out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"converged": converged, "chunks": len(chunks)}))
    raise SystemExit(0 if converged else 2)


if __name__ == "__main__":
    main()
