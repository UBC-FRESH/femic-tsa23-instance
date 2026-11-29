"""Report fuel hazard against the untreated baseline in every year, not one year.

The objective files in this repository carried a single hazard bound — 996,237 at year 4,
which is the untreated baseline hazard *at that year*. Because the baseline is not flat (it
falls from 1,015,743 in year 1 to 988,816 by year 10 as the existing stands age), a one-year
bound hid a real regression: the converged least-cost plan sat up to 3% above the untreated
landscape from year 5 onward while reporting "hazard at baseline".

This script makes that visible and testable: it prints, for every year, the plan's hazard, the
baseline hazard for the same year, the ratio, and whether the plan is no worse than no
management. Exit status is 1 if any year regresses.

Usage::

    python scripts/hazard_by_year.py \
        --baseline runtime/ws4/hfi_v3_baseline/account_values.csv \
        --run runtime/ws4/cost_all_years/chunk-7 \
        --dataset runtime/ws4/compiled_hfi_v4
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import pandas as pd

DEFAULT_WS4 = Path("/srv/shared-data/gep/iversen-jamie-msc-thesis/ws4/.venv/bin/ws4")


def account_table(path: Path) -> pd.DataFrame:
    """Read an account_values frame indexed by offset."""
    return pd.read_csv(path).pivot_table(
        index="offset", columns="account", values="value", aggfunc="sum"
    )


def plan_table(
    run: Path, dataset: Path | None, ws4: Path, simulate_dir: Path | None
) -> pd.DataFrame:
    """Return the plan's accounts, simulating the schedule when no simulation exists."""
    direct = run / "account_values.csv"
    if direct.is_file():
        return account_table(direct)
    if simulate_dir is not None and (simulate_dir / "account_values.csv").is_file():
        return account_table(simulate_dir / "account_values.csv")
    if dataset is None:
        raise SystemExit("no account_values.csv; pass --dataset to simulate the schedule")
    target = run / "simulate"
    subprocess.run(
        [
            str(ws4),
            "simulate",
            "--dataset",
            str(dataset),
            "--schedule",
            str(run / "schedule.csv" if run.is_dir() else run),
            "--years",
            "50",
            "--out",
            str(target),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return account_table(target / "account_values.csv")


def compare(
    plan: pd.DataFrame, baseline: pd.DataFrame, years: int, hazard: str, hfi: str
) -> list[dict[str, object]]:
    """Return one row per year comparing plan with baseline."""
    rows: list[dict[str, object]] = []
    for offset in range(years):
        plan_hazard = float(plan.loc[offset, hazard])
        base_hazard = float(baseline.loc[offset, hazard])
        rows.append(
            {
                "offset": offset,
                "year": offset + 1,
                "plan_hazard": round(plan_hazard, 1),
                "baseline_hazard": round(base_hazard, 1),
                "ratio": round(plan_hazard / base_hazard, 4),
                "no_regression": plan_hazard <= base_hazard,
                "plan_hfi": round(float(plan.loc[offset, hfi])),
            }
        )
    return rows


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, default=None)
    parser.add_argument("--ws4", type=Path, default=DEFAULT_WS4)
    parser.add_argument("--years", type=int, default=10)
    parser.add_argument("--hazard", default="feature.FuelHazard", help="Hazard account name.")
    parser.add_argument("--hfi", default="feature.HeadFireIntensity")
    args = parser.parse_args()

    baseline = account_table(args.baseline)
    plan = plan_table(args.run, args.dataset, args.ws4, None)
    rows = compare(plan, baseline, args.years, args.hazard, args.hfi)
    frame = pd.DataFrame(rows)
    print(frame.to_string(index=False, float_format=lambda v: f"{v:,.3f}"))
    over = frame[~frame["no_regression"]]
    print()
    if over.empty:
        print(f"no regression in any of {args.years} years")
        return
    print(
        f"REGRESSION in {len(over)} of {args.years} years; worst ratio "
        f"{over['ratio'].max():.3f} at year {int(over.loc[over['ratio'].idxmax(), 'year'])}"
    )
    sys.exit(1)


if __name__ == "__main__":
    main()
