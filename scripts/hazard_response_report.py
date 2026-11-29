"""Turn a hazard-headroom ladder into a cost curve.

The thesis needs the shape of the trade-off, not one point: what the last increment of hazard
protection costs. This reads a ladder of converged runs, each with a different allowed headroom
above the untreated baseline in every year, and reports spend, the marginal cost per 0.1 point
of headroom, the achieved maximum hazard ratio, and the treatment mix.

Every run is simulated rather than read from the optimiser's own report, so the spend and the
hazard ratios come from the same simulator for every point.

Usage::

    python scripts/hazard_response_report.py \
        --baseline runtime/ws4/hfi_v3_baseline/account_values.csv \
        --dataset runtime/ws4/compiled_hfi_v4 \
        --run "0.000:runtime/ws4/cost_hfi_baseline_minw" \
        --run "0.005:runtime/ws4/headroom_0p005" \
        --run "0.010:runtime/ws4/headroom_0p01" \
        --run "0.020:runtime/ws4/headroom_0p02" \
        --run "0.040:runtime/ws4/headroom_0p04" \
        --out runtime/ws4/hazard_response.csv
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import pandas as pd

DEFAULT_WS4 = Path("/srv/shared-data/gep/iversen-jamie-msc-thesis/ws4/.venv/bin/ws4")


def latest_chunk(run: Path) -> Path:
    """Return the converged chunk directory of a run, or the run itself if it has none."""
    chunks = sorted(run.glob("chunk-*"), key=lambda p: int(p.name.split("-")[1]))
    return chunks[-1] if chunks else run


def measure(run: Path, dataset: Path, ws4: Path, baseline: pd.DataFrame) -> dict[str, float]:
    """Simulate one run's schedule and return its spend, accounts and treatment mix."""
    chunk = latest_chunk(run)
    out = chunk / "simulate"
    if not (out / "account_values.csv").is_file():
        subprocess.run(
            [
                str(ws4),
                "simulate",
                "--dataset",
                str(dataset),
                "--schedule",
                str(chunk / "schedule.csv"),
                "--years",
                "50",
                "--out",
                str(out),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    accounts = pd.read_csv(out / "account_values.csv").pivot_table(
        index="offset", columns="account", values="value", aggfunc="sum"
    )
    products = pd.read_csv(out / "product_values.csv")
    costs = products[products["account"].str.contains("Cost", na=False)]["value"].sum()
    schedule = pd.read_csv(chunk / "schedule.csv")
    ratios = [
        float(accounts.loc[offset, "feature.FuelHazard"])
        / float(baseline.loc[offset, "feature.FuelHazard"])
        for offset in range(10)
    ]
    return {
        "spend": float(costs),
        "harvest_m3": float(
            products.loc[products["account"] == "product.Yield.managed.Total", "value"].sum()
        ),
        "max_hazard_ratio": round(max(ratios), 6),
        "hfi_year4": float(accounts.loc[3, "feature.HeadFireIntensity"]),
        "treatments": float(len(schedule)),
        "fb": float((schedule["treatment"] == "FB").sum()),
        "ft": float((schedule["treatment"] == "FT").sum()),
        "sf": float((schedule["treatment"] == "SF").sum()),
        "cc": float((schedule["treatment"] == "CC").sum()),
    }


def marginal(points: pd.DataFrame) -> pd.DataFrame:
    """Add the marginal cost per 0.1 point of headroom between consecutive points."""
    points = points.sort_values("headroom").reset_index(drop=True)
    deltas = []
    for index in range(1, len(points)):
        spend_change = points.loc[index, "spend"] - points.loc[index - 1, "spend"]
        headroom_change = points.loc[index, "headroom"] - points.loc[index - 1, "headroom"]
        per_point = spend_change / (headroom_change * 1000) if headroom_change else float("nan")
        deltas.append(round(per_point, 0))
    points["marginal_per_0.1pct"] = [float("nan")] + deltas
    return points


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--run", action="append", required=True, metavar="HEADROOM:PATH")
    parser.add_argument("--ws4", type=Path, default=DEFAULT_WS4)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    baseline = pd.read_csv(args.baseline).pivot_table(
        index="offset", columns="account", values="value", aggfunc="sum"
    )
    rows: list[dict[str, float]] = []
    for item in args.run:
        headroom, path = item.split(":", 1)
        measured = measure(Path(path), args.dataset, args.ws4, baseline)
        rows.append({"headroom": float(headroom), **measured})

    points = marginal(pd.DataFrame(rows))
    points["headroom_pct"] = (points["headroom"] * 100).round(2)
    view = points[
        [
            "headroom_pct",
            "spend",
            "marginal_per_0.1pct",
            "max_hazard_ratio",
            "harvest_m3",
            "hfi_year4",
            "treatments",
            "fb",
            "ft",
            "sf",
            "cc",
        ]
    ]
    print(view.to_string(index=False, float_format=lambda v: f"{v:,.2f}"))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        points.to_csv(args.out, index=False)
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
