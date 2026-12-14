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
    if max(values) == min(values):
        # A perfect plateau, including the all-zero case: a schedule that needs no mitigation
        # spends nothing in every chunk, and dividing by a zero mean used to report an
        # infinite range so that point could never converge.
        return 0.0
    mean = sum(values) / len(values)
    if mean == 0:
        return float("inf")
    return (max(values) - min(values)) / abs(mean)


def _violation_penalty(records: list[dict[str, object]]) -> float:
    """Return the unweighted spatial penalty implied by a violation list.

    Opening violations contribute their excess area in hectares; green-up violations their
    shortfall in years, matching ``ws4.patch.constraints.spatial_penalty``.
    """
    total = 0.0
    for record in records:
        kind = record.get("kind")
        if kind == "opening":
            total += float(record["area_ha"]) - float(record["limit"])
        elif kind == "green_up":
            total += float(record["limit"]) - float(record["years"])
    return total


def _spatial_flags(spatial: dict[str, object]) -> list[str]:
    """Return the optimizer flags for the configured spatial rules."""
    flags: list[str] = []
    if spatial.get("topology"):
        flags += ["--topology", str(spatial["topology"])]
    if spatial.get("max_opening_ha") is not None:
        flags += ["--max-opening-ha", str(spatial["max_opening_ha"])]
    if spatial.get("min_green_up_years") is not None:
        flags += ["--min-green-up-years", str(spatial["min_green_up_years"])]
    if spatial.get("spatial_weight") is not None:
        flags += ["--spatial-weight", str(spatial["spatial_weight"])]
    if spatial.get("constraint_strategy"):
        flags += ["--constraint-strategy", str(spatial["constraint_strategy"])]
    return flags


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
    spatial: dict[str, object] | None = None,
    hazard_account: str = "feature.FuelHazard",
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
    command += _spatial_flags(spatial or {})
    subprocess.run(command, check=True, capture_output=True, text=True)
    report = pd.read_csv(run_dir / "report_targets.csv")
    schedule = pd.read_csv(run_dir / "schedule.csv")

    def value(account: str) -> float | None:
        row = report[report["account"] == account]
        return None if row.empty else float(row.iloc[0]["value"])

    summary = json.loads((run_dir / "summary.json").read_text())
    violations = None
    feasible = None
    penalty = None
    constraint_path = run_dir / "constraint_report.json"
    if constraint_path.is_file():
        constraint = json.loads(constraint_path.read_text())
        records = constraint.get("violations", [])
        violations = len(records)
        feasible = bool(constraint.get("feasible", False))
        penalty = _violation_penalty(records)
    return {
        "hfi": value(TRACKED),
        "hazard": value(hazard_account),
        "fuel_break_cost": value("product.FuelBreakCost"),
        "fuel_treatment_cost": value("product.FuelTreatmentCost"),
        "surface_fuel_cost": value("product.SurfaceFuelCost"),
        "treatments": len(schedule),
        "iterations": int(summary.get("iterations", 0)),
        "time_limit_reached": bool(summary.get("time_limit_reached", False)),
        "spatial_violations": violations,
        "spatial_feasible": feasible,
        "spatial_penalty": penalty,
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
        choices=("hfi", "spend", "spatial"),
        default="hfi",
        help=(
            "Quantity whose windowed range decides convergence. `hfi` suits a feasibility pass; "
            "`spend` is required for a cost pass, where HFI is pinned at the target and the "
            "spend is what is still falling. `spatial` tracks the unweighted spatial penalty "
            "and converges only when it is zero across the whole window, because a plateau "
            "above zero is a violated constraint, not a solution."
        ),
    )
    parser.add_argument(
        "--hazard-account",
        default="feature.FuelHazard",
        help="Hazard account to read from each chunk's report; use "
        "feature.FuelHazard.RiskWeighted for the burn-probability-weighted objective.",
    )
    parser.add_argument("--window", type=int, default=10)
    parser.add_argument("--tolerance", type=float, default=1e-4)
    parser.add_argument("--max-chunks", type=int, default=8)
    parser.add_argument("--years", type=int, default=10)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--ws4", type=Path, default=DEFAULT_WS4)
    parser.add_argument(
        "--topology",
        type=Path,
        default=None,
        help="Block topology for the spatial rules; required by any --max-opening-ha or "
        "green-up interval.",
    )
    parser.add_argument("--max-opening-ha", type=float, default=None)
    parser.add_argument("--min-green-up-years", type=int, default=None)
    parser.add_argument(
        "--spatial-weight",
        type=float,
        default=1.0,
        help="Weight on the opening/green-up penalty. A cost pass needs this large, or "
        "spatial violations trade one-for-one against dollars.",
    )
    parser.add_argument(
        "--constraint-strategy", choices=("penalize", "reject", "repair"), default="penalize"
    )
    args = parser.parse_args()

    spatial = {
        "topology": args.topology,
        "max_opening_ha": args.max_opening_ha,
        "min_green_up_years": args.min_green_up_years,
        "spatial_weight": args.spatial_weight
        if (args.max_opening_ha is not None or args.min_green_up_years is not None)
        else None,
        "constraint_strategy": args.constraint_strategy,
    }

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
            spatial,
            args.hazard_account,
        )
        record["chunk"] = index
        current = Path(str(record["schedule"]))
        chunks.append(record)
        if args.track == "spatial":
            tracked = float(record["spatial_penalty"] or 0.0)
        elif args.track == "spend":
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
        elif args.track == "spatial":
            window = history[-args.window :]
            if len(window) >= args.window and max(window) == 0.0:
                converged = True
                status = "CONVERGED spatial penalty zero across the window"
            elif len(window) >= args.window:
                status = f"spatial penalty {window[-1]:,.1f} (not zero)"
        elif len(history) >= args.window:
            rel = _relative_range(history[-args.window :])
            record["window_relative_range"] = rel
            status = f"window range {rel:.2e} (tol {args.tolerance:.2e})"
            if rel < args.tolerance:
                converged = True
                status = f"CONVERGED {status}"
        spatial_note = ""
        if record.get("spatial_violations") is not None:
            spatial_note = (
                f" | spatial {'OK' if record['spatial_feasible'] else 'VIOLATED'}"
                f" ({record['spatial_violations']} records)"
            )
        print(
            f"chunk {index}: HFI {float(record['hfi']):,.0f} hazard {float(record['hazard']):,.0f} "
            f"treatments {record['treatments']}{spatial_note} | {status}",
            flush=True,
        )
        if converged:
            break

    result = {
        "converged": converged,
        "chunks": len(chunks),
        "window": args.window,
        "tolerance": args.tolerance,
        "tracked": args.track if args.track in ("spend", "spatial") else TRACKED,
        "spatial": {
            "topology": str(args.topology) if args.topology else None,
            "max_opening_ha": args.max_opening_ha,
            "min_green_up_years": args.min_green_up_years,
            "spatial_weight": spatial["spatial_weight"],
            "constraint_strategy": args.constraint_strategy,
        },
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
