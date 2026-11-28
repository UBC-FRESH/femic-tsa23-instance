"""Summarise a set of HFI optimizer runs into a frontier table.

Each run directory must contain `report_targets.csv` and `schedule.csv` (the
`ws4 optimize` outputs). The table reports, per run: the HFI and hazard targets,
the achieved values, whether each target was met, and the treatment spend, so a
set of runs reads as a reduction-versus-spend frontier.

The baseline is the optimizer's own empty-schedule report at year 4, which is
offset 3 in a `ws4 simulate` run. Pass it explicitly with `--baseline`.

Usage::

    python scripts/hfi_frontier_report.py \
        --baseline 21391009376 \
        --run runtime/ws4/frontier_21330000000 \
        --run runtime/ws4/frontier_21325000000 \
        --out runtime/ws4/hfi_frontier.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def _row(run: Path, baseline: float) -> dict[str, object]:
    """Return one frontier row for a run directory."""
    targets = pd.read_csv(run / "report_targets.csv")
    schedule = pd.read_csv(run / "schedule.csv")

    def value(account: str, column: str = "value") -> float | None:
        row = targets[targets["account"] == account]
        return None if row.empty else float(row.iloc[0][column])

    hfi = value("feature.HeadFireIntensity")
    hfi_max = value("feature.HeadFireIntensity", "maximum")
    hazard = value("feature.FuelHazard")
    hazard_max = value("feature.FuelHazard", "maximum")
    fb = value("product.FuelBreakCost") or 0.0
    ft = value("product.FuelTreatmentCost") or 0.0
    sf = value("product.SurfaceFuelCost") or 0.0
    counts = schedule["treatment"].value_counts().to_dict()

    return {
        "run": run.name,
        "hfi_target": hfi_max,
        "hfi_achieved": hfi,
        "hfi_reduction_pct": round(100.0 * (baseline - hfi) / baseline, 4) if hfi else None,
        "hfi_target_met": bool(
            targets.loc[targets["account"] == "feature.HeadFireIntensity", "status"].eq("met").all()
        ),
        "hazard_target": hazard_max,
        "hazard_achieved": hazard,
        "hazard_met": bool(
            targets.loc[targets["account"] == "feature.FuelHazard", "status"].eq("met").all()
        ),
        "treatments": len(schedule),
        "FB": int(counts.get("FB", 0)),
        "FT": int(counts.get("FT", 0)),
        "SF": int(counts.get("SF", 0)),
        "CC": int(counts.get("CC", 0)),
        "fuel_break_cost": round(fb, 0),
        "fuel_treatment_cost": round(ft, 0),
        "surface_fuel_cost": round(sf, 0),
        "total_spend": round(fb + ft + sf, 0),
    }


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=float, required=True)
    parser.add_argument("--run", type=Path, action="append", required=True)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    table = pd.DataFrame([_row(run, args.baseline) for run in args.run])
    table = table.sort_values("hfi_target", ascending=False).reset_index(drop=True)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(args.out, index=False)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
