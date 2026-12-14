"""Check the interface's own hazard under a landscape-wide plan, and price a top-up.

The landscape-wide objective holds *aggregate* hazard at the TSA's untreated baseline. That is a
single number over 989,000 hectares and cannot see where the hazard is, so it can be satisfied
while a sub-area sits above its own baseline. This measures the interface directly:

* simulate the plan's WUI subset on the WUI sub-dataset, and the untreated landscape on the same
  sub-dataset, so the comparison is interface-to-interface;
* report the per-year ratio, not a single year;
* optionally add fuel breaks until the interface is back at its own baseline, and report what
  that top-up costs.

The top-up is a bounded ladder, not an optimisation: it answers "how much extra treatment closes
the gap" without pretending to be least-cost.

Usage::

    python scripts/interface_hazard_check.py --dataset runtime/ws4/compiled_hfi_wui \
        --plan runtime/ws4/cost_all_years_minw/chunk-5/schedule.csv \
        --topup 0 25 50 100 --out runtime/ws4/interface_check.csv
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

DEFAULT_WS4 = Path("/srv/shared-data/gep/iversen-jamie-msc-thesis/ws4/.venv/bin/ws4")


def accounts(run: Path) -> pd.DataFrame:
    """Read a simulation's accounts, indexed by offset."""
    return pd.read_csv(run / "account_values.csv").pivot_table(
        index="offset", columns="account", values="value", aggfunc="sum"
    )


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--topup", type=int, nargs="*", default=[])
    parser.add_argument("--year", type=int, default=None)
    parser.add_argument(
        "--hazard-account",
        default="feature.FuelHazard",
        help="Hazard account to compare; use feature.FuelHazard.RiskWeighted for the "
        "burn-probability-weighted metric.",
    )
    parser.add_argument("--ws4", type=Path, default=DEFAULT_WS4)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    blocks = set(pd.read_parquet(args.dataset / "fragments.parquet")["block_id"])
    plan = pd.read_csv(args.plan)
    inside = plan[plan["block_id"].isin(blocks)].copy()
    print(
        f"plan treatments {len(plan):,} | inside the interface {len(inside):,} ({len(inside) / len(plan):.1%})"
    )

    work = Path(tempfile.mkdtemp(prefix="interface_check_"))

    def simulate(rows: pd.DataFrame, name: str) -> tuple[pd.DataFrame, float]:
        path = work / f"{name}.csv"
        rows.to_csv(path, index=False)
        out = work / name
        subprocess.run(
            [
                str(args.ws4),
                "simulate",
                "--dataset",
                str(args.dataset),
                "--schedule",
                str(path),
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
        return accounts(out), float(
            products[products["account"].str.contains("Cost", na=False)]["value"].sum()
        )

    baseline, _ = simulate(pd.DataFrame(columns=["block_id", "treatment", "offset"]), "untreated")
    plan_accounts, plan_cost = simulate(inside, "plan")
    hazard = args.hazard_account
    ratios = [
        float(plan_accounts.loc[offset, hazard]) / float(baseline.loc[offset, hazard])
        for offset in range(10)
    ]
    hfi_ratios = [
        float(plan_accounts.loc[offset, "feature.HeadFireIntensity"])
        / float(baseline.loc[offset, "feature.HeadFireIntensity"])
        for offset in range(10)
    ]
    table = pd.DataFrame(
        {
            "year": range(1, 11),
            "plan_hazard": [round(float(plan_accounts.loc[o, hazard]), 2) for o in range(10)],
            "baseline_hazard": [round(float(baseline.loc[o, hazard]), 2) for o in range(10)],
            "hazard_ratio": [round(r, 6) for r in ratios],
            "hfi_ratio": [round(r, 6) for r in hfi_ratios],
        }
    )
    print(table.to_string(index=False))
    above = sum(1 for r in ratios if r > 1.0)
    print()
    print(f"plan spend inside the interface: ${plan_cost:,.0f}")
    print(f"years above the interface baseline: {above} of 10 (worst ratio {max(ratios):.6f})")

    if args.topup:
        pool = sorted(set(blocks) - set(inside["block_id"]))
        print()
        print("top-up ladder (fuel breaks added at year 0):")
        for n in args.topup:
            rows = pd.concat(
                [
                    inside,
                    pd.DataFrame({"block_id": pool[:n], "treatment": "FB", "offset": 0}),
                ],
                ignore_index=True,
            )
            add_accounts, add_cost = simulate(rows, f"topup_{n}")
            worst = max(
                float(add_accounts.loc[o, hazard]) / float(baseline.loc[o, hazard])
                for o in range(10)
            )
            print(
                f"  +{n:3d} blocks: worst ratio {worst:.5f} | spend ${add_cost:,.0f} | "
                f"{'AT OR BELOW' if worst <= 1.0 else 'above'}"
            )

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(args.out, index=False)
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
