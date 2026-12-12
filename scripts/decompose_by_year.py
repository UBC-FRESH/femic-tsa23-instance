"""Decompose a schedule's hazard and HFI year by year, not at one target year.

The within-schedule counterfactual in ``decompose_mitigation.py`` reports the target year. That
is the same one-year framing that made the old hazard bound misleading: the slash pulse is not
confined to year 4, and the mitigation's job grows as the harvest's effect accumulates. This
script tabulates, for every year of the horizon:

* the untreated baseline hazard and HFI;
* the same schedule with its mitigation treatments removed (harvest only);
* the schedule as built;
* what the harvest does to the baseline, and what the mitigation claws back.

Usage::

    python scripts/decompose_by_year.py \
        --baseline runtime/ws4/hfi_v3_baseline/account_values.csv \
        --full runtime/ws4/cost_all_years2/chunk-8/simulate \
        --harvest-only runtime/ws4/cost_all_years2/chunk-8/simulate_harvest_only \
        --years 10
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def table(
    baseline: pd.DataFrame,
    full: pd.DataFrame,
    harvest_only: pd.DataFrame,
    years: int,
    hazard: str,
    hfi: str,
) -> pd.DataFrame:
    """Return one row per year comparing baseline, harvest-only and full schedules."""
    rows: list[dict[str, object]] = []
    for offset in range(years):
        base_h = float(baseline.loc[offset, hazard])
        base_hfi = float(baseline.loc[offset, hfi])
        harv_h = float(harvest_only.loc[offset, hazard])
        full_h = float(full.loc[offset, hazard])
        rows.append(
            {
                "year": offset + 1,
                "base_hazard": round(base_h, 1),
                "harvest_only_hazard": round(harv_h, 1),
                "full_hazard": round(full_h, 1),
                "harvest_vs_base_pct": round(100.0 * (harv_h - base_h) / base_h, 3),
                "mitigation_clawback_pct": round(100.0 * (harv_h - full_h) / harv_h, 3),
                "full_vs_base_pct": round(100.0 * (full_h - base_h) / base_h, 4),
                "harvest_only_hfi_reduction_pct": round(
                    100.0 * (base_hfi - float(harvest_only.loc[offset, hfi])) / base_hfi, 3
                ),
                "full_hfi_reduction_pct": round(
                    100.0 * (base_hfi - float(full.loc[offset, hfi])) / base_hfi, 3
                ),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--full", type=Path, required=True)
    parser.add_argument("--harvest-only", type=Path, required=True)
    parser.add_argument("--years", type=int, default=10)
    parser.add_argument("--hazard", default="feature.FuelHazard")
    parser.add_argument("--hfi", default="feature.HeadFireIntensity")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    read = lambda path: pd.read_csv(path).pivot_table(
        index="offset", columns="account", values="value", aggfunc="sum"
    )
    frame = table(
        read(args.baseline),
        read(args.full / "account_values.csv"),
        read(args.harvest_only / "account_values.csv"),
        args.years,
        args.hazard,
        args.hfi,
    )
    print(frame.to_string(index=False, float_format=lambda v: f"{v:,.3f}"))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(args.out, index=False)
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
