"""Decompose a concurrent harvest-plus-mitigation schedule into harvest and mitigation.

Running two separate optimisations does not decompose anything: with a harvest floor alone
the search still buys thinning and surface fuel, and a flat objective makes the result
arbitrary. The defensible control is the run's **own** harvest blocks with the mitigation
treatments removed, simulated. The difference between that and the full schedule is what the
treatments bought on the same landscape.

Mitigation treatments are FT, SF and FB; CC is the harvest treatment. Hazard is reported
against the untreated landscape because a clearcut raises it, and mitigation may only be
clawing that back rather than improving on the untreated baseline.

Harvest is reported as a band: total volume, the CC and FT split (a clearcut and a
commercial thinning both yield volume in this model), and the area treated by each.

Usage::

    python scripts/decompose_mitigation.py --dataset runtime/ws4/compiled_hfi_v4 \\
        --baseline 21391009376 --run runtime/ws4/cost_harvest \\
        --out runtime/ws4/decomposition_cost.csv
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import pandas as pd

DEFAULT_WS4 = Path("/srv/shared-data/gep/iversen-jamie-msc-thesis/ws4/.venv/bin/ws4")
TARGET_OFFSET = 3  # the optimiser's year 4 is offset 3 in a simulate run
MITIGATION = ("FT", "SF", "FB")


def _simulate(
    schedule: Path, dataset: Path, ws4: Path, out: Path
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Simulate a schedule and return its account and product frames."""
    subprocess.run(
        [
            str(ws4),
            "simulate",
            "--dataset",
            str(dataset),
            "--schedule",
            str(schedule),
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
    return accounts, pd.read_csv(out / "product_values.csv")


def _volumes(products: pd.DataFrame) -> dict[str, float]:
    """Return the harvested volume and treated area, split by harvest treatment."""

    def total(account: str) -> float:
        rows = products[products["account"] == account]
        return float(rows["value"].sum())

    return {
        "harvest_m3": total("product.Yield.managed.Total"),
        "cc_m3": total("product.HarvestedVolume.managed.Total.CC"),
        "ft_m3": total("product.HarvestedVolume.managed.Total.FT"),
        "cc_ha": total("product.Treated.managed.CC"),
        "ft_ha": total("product.Treated.managed.FT"),
    }


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--baseline", type=float, required=True)
    parser.add_argument(
        "--baseline-hazard",
        type=float,
        default=996237.0,
        help="Untreated-landscape hazard at the target year (the no-regression bound).",
    )
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--ws4", type=Path, default=DEFAULT_WS4)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    schedule = pd.read_csv(args.run / "schedule.csv")
    harvest = schedule[~schedule["treatment"].isin(MITIGATION)]
    if harvest.empty:
        raise SystemExit("the schedule has no harvest treatments (CC) to compare against")
    harvest_only = args.run / "schedule_harvest_only.csv"
    harvest.to_csv(harvest_only, index=False)

    full_accounts, products = _simulate(
        args.run / "schedule.csv", args.dataset, args.ws4, args.run / "simulate"
    )
    base_accounts, base_products = _simulate(
        harvest_only, args.dataset, args.ws4, args.run / "simulate_harvest_only"
    )

    baseline_hfi = args.baseline
    baseline_hazard = args.baseline_hazard

    def row(
        name: str,
        accounts: pd.DataFrame,
        products: pd.DataFrame,
        spend: float,
        n: int,
    ) -> dict[str, object]:
        hfi = float(accounts.loc[TARGET_OFFSET, "feature.HeadFireIntensity"])
        hazard = float(accounts.loc[TARGET_OFFSET, "feature.FuelHazard"])
        return {
            "run": name,
            "hfi": hfi,
            "reduction_pct": round(100.0 * (baseline_hfi - hfi) / baseline_hfi, 4),
            "hazard": hazard,
            "hazard_vs_baseline_pct": round(
                100.0 * (hazard - baseline_hazard) / baseline_hazard, 4
            ),
            "treatments": n,
            "spend": spend,
            **_volumes(products),
        }

    costs = products[products["account"].str.contains("Cost", na=False)]
    table = pd.DataFrame(
        [
            row(
                "harvest only (same CC blocks)",
                base_accounts,
                base_products,
                0.0,
                len(harvest),
            ),
            row(
                "harvest + mitigation",
                full_accounts,
                products,
                float(costs["value"].sum()),
                len(schedule),
            ),
        ]
    )
    increment = table.loc[1, "reduction_pct"] - table.loc[0, "reduction_pct"]
    spend = table.loc[1, "spend"]
    print(table.to_string(index=False, float_format=lambda v: f"{v:,.2f}"))
    print()
    print(
        f"harvest {table.loc[1, 'harvest_m3']:,.0f} m3 "
        f"(CC {table.loc[1, 'cc_m3']:,.0f} on {table.loc[1, 'cc_ha']:,.0f} ha | "
        f"FT {table.loc[1, 'ft_m3']:,.0f} on {table.loc[1, 'ft_ha']:,.0f} ha)"
    )
    print(f"mitigation increment {increment:+.4f} pp for ${spend:,.0f}")
    if increment > 0:
        print(f"  = ${spend / (increment * 100):,.0f} per 0.01% of mitigation")
    else:
        print("  no positive increment, so no unit cost")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(args.out, index=False)


if __name__ == "__main__":
    main()
