"""Tabulate a fire-response curve: reduction against the spend it actually took.

Each run directory must hold the converged schedule and its `report_targets.csv` (the
convergence harness writes both at the run root). Spend is measured by simulating the
schedule through the WS4 CLI and summing the product cost accounts — it is an outcome,
not a constraint, so no cost target appears in the objective.

Because the objective has no cost term, the spend here is an **upper bound** on what the
reduction requires: the search had no reason to economise. The curve answers "what does a
given reduction cost when the model pursues it", not "what is the least-cost schedule".

Usage::

    python scripts/hfi_response_report.py --dataset runtime/ws4/compiled_hfi_v4 \
        --baseline 21391009376 \
        --run runtime/ws4/resp_21350000000 --run runtime/ws4/resp_21250000000 \
        --out runtime/ws4/hfi_response_curve.csv
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import pandas as pd

DEFAULT_WS4 = Path("/srv/shared-data/gep/iversen-jamie-msc-thesis/ws4/.venv/bin/ws4")


def _measure(run: Path, dataset: Path, ws4: Path, baseline: float) -> dict[str, object]:
    """Simulate a run's schedule and return its achieved accounts and spend."""
    out = run / "simulate"
    subprocess.run(
        [
            str(ws4),
            "simulate",
            "--dataset",
            str(dataset),
            "--schedule",
            str(run / "schedule.csv"),
            "--years",
            "50",
            "--out",
            str(out),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    products = pd.read_csv(out / "product_values.csv")
    costs = products[products["account"].str.contains("Cost", na=False)]
    schedule = pd.read_csv(run / "schedule.csv")
    targets = pd.read_csv(run / "report_targets.csv").set_index("account")

    def value(account: str) -> float | None:
        return None if account not in targets.index else float(targets.loc[account, "value"])

    hfi = value("feature.HeadFireIntensity")
    hazard = value("feature.FuelHazard")
    per_account = costs.groupby("account")["value"].sum().to_dict()
    return {
        "run": run.name,
        "hfi_achieved": hfi,
        "reduction_pct": round(100.0 * (baseline - hfi) / baseline, 4) if hfi else None,
        "hazard": hazard,
        "treatments": len(schedule),
        "FB": int((schedule["treatment"] == "FB").sum()),
        "FT": int((schedule["treatment"] == "FT").sum()),
        "SF": int((schedule["treatment"] == "SF").sum()),
        "CC": int((schedule["treatment"] == "CC").sum()),
        "fuel_break_cost": round(float(per_account.get("product.FuelBreakCost", 0.0)), 0),
        "fuel_treatment_cost": round(float(per_account.get("product.FuelTreatmentCost", 0.0)), 0),
        "surface_fuel_cost": round(float(per_account.get("product.SurfaceFuelCost", 0.0)), 0),
        "total_spend": round(float(costs["value"].sum()), 0),
    }


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--baseline", type=float, required=True)
    parser.add_argument("--run", type=Path, action="append", required=True)
    parser.add_argument("--ws4", type=Path, default=DEFAULT_WS4)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    table = pd.DataFrame(
        [_measure(run, args.dataset, args.ws4, args.baseline) for run in args.run]
    ).sort_values("reduction_pct")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(args.out, index=False)
    print(table.to_string(index=False))
    print(
        "\nspend is measured from the simulated schedule; the objective has no cost term, "
        "so it is an upper bound on the least-cost schedule for each reduction."
    )


if __name__ == "__main__":
    main()
