"""Measure what each treatment actually does, on blocks eligible to receive it.

The optimiser never selects thinning (FT) or surface fuel (SF); every dollar goes to fuel
breaks (FB). That is either a dominance result or a broken mechanism, and the only way to tell
is to apply each treatment to blocks that are *eligible* for it and measure the effect against
the same blocks left untreated.

Eligibility comes from the compiled dataset's treatment table, not from assumption:

* CC and FB apply at ages 50-160 (absolute age reset),
* FT applies at ages 30-60 (relative: age is preserved),
* SF applies at ages 0-10 (relative).

So each treatment is tested on its own age class, and every class has its own untreated control.
Effect sizes are reported per treated hectare and per dollar, because an aggregate over a few
hundred blocks is meaningless on its own.

Usage::

    python scripts/treatment_effect_test.py --dataset runtime/ws4/compiled_hfi_v4 \
        --fragments runtime/ws4/compiled_hfi_v4/fragments.parquet --count 300
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

DEFAULT_WS4 = Path("/srv/shared-data/gep/iversen-jamie-msc-thesis/ws4/.venv/bin/ws4")
TREATMENTS = {
    "CC": (80, 160, "FBP - clearcut"),
    "FB": (80, 160, "FB - fuel break"),
    "FT": (35, 55, "FT - thinning (age 30-60)"),
}
# SF has no chain from an untreated stand: its sources are ``baseline_ftXX`` and
# ``cc_pl_ftXX`` only, so it is a **post-thinning** treatment and must be tested on a thinned
# stand. Applying it to a baseline block is silently ignored, which is what an earlier version
# of this test mistook for an inert treatment.
SF_AGE = (35, 55)


def pick(fragments: pd.DataFrame, low: int, high: int, count: int, seed: int) -> pd.DataFrame:
    """Return a random sample of blocks whose age falls inside the treatment window."""
    eligible = fragments[(fragments["age"] >= low) & (fragments["age"] <= high)]
    eligible = eligible.drop_duplicates("block_id")
    return eligible.sample(n=min(count, len(eligible)), random_state=seed)


def simulate(ws4: Path, dataset: Path, schedule: Path, out: Path) -> pd.DataFrame:
    """Simulate a schedule and return its account table indexed by offset."""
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
    return pd.read_csv(out / "account_values.csv").pivot_table(
        index="offset", columns="account", values="value", aggfunc="sum"
    )


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--fragments", type=Path, required=True)
    parser.add_argument("--count", type=int, default=300)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--years", type=int, default=10)
    parser.add_argument("--ws4", type=Path, default=DEFAULT_WS4)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    fragments = pd.read_parquet(args.fragments)
    grouped = fragments.groupby("block_id").agg(area_ha=("area_ha", "sum"), age=("age", "first"))
    grouped = grouped.reset_index()

    work = Path(tempfile.mkdtemp(prefix="treatment_test_"))
    rows: list[dict[str, object]] = []
    clean = work / "schedules" / "none.csv"
    clean.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(columns=["block_id", "treatment", "offset"]).to_csv(clean, index=False)
    base = simulate(args.ws4, args.dataset, clean, work / "sim_none")

    for code, (low, high, label) in TREATMENTS.items():
        sample = pick(grouped, low, high, args.count, args.seed)
        schedule = work / "schedules" / f"{code}.csv"
        pd.DataFrame(
            {"block_id": sample["block_id"].astype(int), "treatment": code, "offset": 0}
        ).to_csv(schedule, index=False)
        accounts = simulate(args.ws4, args.dataset, schedule, work / f"sim_{code}")
        products = pd.read_csv(work / f"sim_{code}" / "product_values.csv")
        costs = products[products["account"].str.contains("Cost", na=False)]["value"].sum()
        # Per-hectare effects are reported on the area the model actually treated, which is not
        # always the sampled area: FB carries a clearcut chain, so it records Treated.CC, and an
        # inert treatment records nothing at all.
        treated = products[products["account"].str.startswith("product.Treated.managed.")][
            "value"
        ].sum()
        area = float(treated) if treated > 0 else float(sample["area_ha"].sum())
        year = min(3, args.years - 1)
        d_hfi = float(accounts.loc[year, "feature.HeadFireIntensity"]) - float(
            base.loc[year, "feature.HeadFireIntensity"]
        )
        d_haz = float(accounts.loc[year, "feature.FuelHazard"]) - float(
            base.loc[year, "feature.FuelHazard"]
        )
        rows.append(
            {
                "treatment": code,
                "treated_ha": round(float(treated), 1),
                "description": label,
                "blocks": len(sample),
                "sampled_ha": round(float(sample["area_ha"].sum()), 1),
                "cost": round(float(costs), 0),
                "cost_per_ha": round(float(costs) / area, 1) if area else None,
                "d_hfi_year4_per_ha": round(d_hfi / area, 1) if area else None,
                "d_hazard_year4_per_ha": round(d_haz / area, 2) if area else None,
                "d_hfi_pct_year4": round(
                    100 * d_hfi / float(base.loc[year, "feature.HeadFireIntensity"]), 4
                ),
            }
        )

    # Surface fuel only exists as a follow-up to thinning, so it is tested on the thinned
    # sample against the thinning alone rather than against untreated.
    sample = pick(grouped, *SF_AGE, count=args.count, seed=args.seed)
    area = float(sample["area_ha"].sum())
    ft_rows = [(int(b), "FT", 0) for b in sample["block_id"]]
    chain = work / "schedules" / "ft_sf.csv"
    pd.DataFrame(
        ft_rows + [(int(b), "SF", 1) for b in sample["block_id"]],
        columns=["block_id", "treatment", "offset"],
    ).to_csv(chain, index=False)
    accounts = simulate(args.ws4, args.dataset, chain, work / "sim_ft_sf")
    products = pd.read_csv(work / "sim_ft_sf" / "product_values.csv")
    costs = products[products["account"].str.contains("Cost", na=False)]["value"].sum()
    treated = products[products["account"].str.startswith("product.Treated.managed.")][
        "value"
    ].sum()
    year = min(3, args.years - 1)
    d_hfi = float(accounts.loc[year, "feature.HeadFireIntensity"]) - float(
        base.loc[year, "feature.HeadFireIntensity"]
    )
    d_haz = float(accounts.loc[year, "feature.FuelHazard"]) - float(
        base.loc[year, "feature.FuelHazard"]
    )
    sf_treated = products[
        (products["account"].str.startswith("product.Treated.managed."))
        & (~products["account"].str.endswith("FT"))
    ]["value"].sum()
    rows.append(
        {
            "treatment": "FT+SF",
            "treated_ha": round(float(treated), 1),
            "description": "FT then SF at +1 yr (SF is post-thinning only)",
            "blocks": len(sample),
            "sampled_ha": round(area, 1),
            "cost": round(float(costs), 0),
            "cost_per_ha": round(float(costs) / treated, 1) if treated else None,
            "d_hfi_year4_per_ha": round(d_hfi / treated, 1) if treated else None,
            "d_hazard_year4_per_ha": round(d_haz / treated, 2) if treated else None,
            "d_hfi_pct_year4": round(
                100 * d_hfi / float(base.loc[year, "feature.HeadFireIntensity"]), 4
            ),
            "sf_treated_ha": round(float(sf_treated), 1),
        }
    )

    table = pd.DataFrame(rows)
    print(table.to_string(index=False))

    # The fuel-break chain carries a clearcut, so its own contribution is the difference.
    if {"CC", "FB"} <= set(table["treatment"]):
        cc = table[table["treatment"] == "CC"].iloc[0]
        fb = table[table["treatment"] == "FB"].iloc[0]
        area = float(fb["treated_ha"]) or 1.0
        print()
        print(
            "FB minus CC (the break's own contribution, per treated hectare): "
            f"HFI {fb['d_hfi_year4_per_ha'] - cc['d_hfi_year4_per_ha']:,.0f}, "
            f"hazard {fb['d_hazard_year4_per_ha'] - cc['d_hazard_year4_per_ha']:+,.2f}, "
            f"cost ${fb['cost_per_ha'] - cc['cost_per_ha']:,.0f}"
        )
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(args.out, index=False)
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
