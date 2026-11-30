"""Audit where a mitigation schedule spends its money: WUI or the general landscape.

The optimisation reduces average hazard over the whole timber harvesting land base. Nothing in
the objective knows where people are, so a plan that protects communities and a plan that
protects empty ground score identically. This measures which one the converged schedule is.

Spend and effect are separated exactly, without allocating costs by rate: the schedule is
simulated three times — as built, with the WUI treatments removed, and with the non-WUI
treatments removed — and the differences are the inside and outside contributions, because
treatment costs are additive.

WUI is the provincial human-interface buffer
(`WHSE_LAND_AND_NATURAL_RESOURCE.PROT_WUI_HMN_INTRFCE_BUFFR_SP`), joined at the block centroid.

Usage::

    python scripts/wui_audit.py --dataset runtime/ws4/compiled_hfi_v4 \
        --fragments runtime/ws4/compiled_hfi_v4/fragments.parquet \
        --schedule runtime/ws4/cost_all_years_minw/chunk-5/schedule.csv \
        --wui /tmp/opencode/wui.json
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

import geopandas as gpd
import pandas as pd

DEFAULT_WS4 = Path("/srv/shared-data/gep/iversen-jamie-msc-thesis/ws4/.venv/bin/ws4")


def against_baseline(
    group_only: pd.DataFrame, baseline: pd.DataFrame, year: int
) -> dict[str, float]:
    """Return a group's reduction against the untreated landscape, at one year.

    ``group_only`` is a schedule containing only that group's treatments, so the difference from
    the untreated baseline is the absolute reduction it buys — the quantity the audit was asked
    for. It is not the same as the marginal contribution, which is measured against the full
    schedule with the group removed.
    """
    value = lambda frame, account: float(
        frame.loc[(frame["account"] == account) & (frame["offset"] == year), "value"].sum()
    )
    return {
        "hfi_reduction_vs_baseline": value(baseline, "feature.HeadFireIntensity")
        - value(group_only, "feature.HeadFireIntensity"),
        "hazard_reduction_vs_baseline": value(baseline, "feature.FuelHazard")
        - value(group_only, "feature.FuelHazard"),
    }


def contribution(full: pd.DataFrame, without: pd.DataFrame, year: int) -> dict[str, float]:
    """Return what the removed treatments contributed, by difference.

    ``full`` is the whole schedule's account table and ``without`` the same schedule with one
    group of treatments deleted, so the difference is that group's exact contribution.
    """
    spend = lambda frame: float(
        frame.loc[frame["account"].str.contains("Cost", na=False), "value"].sum()
    )
    value = lambda frame, account: float(frame.loc[frame["account"] == account, "value"].sum())
    return {
        "spend": spend(full) - spend(without),
        "hfi_contribution": value(without, "feature.HeadFireIntensity")
        - value(full, "feature.HeadFireIntensity"),
        "hazard_contribution": value(without, "feature.FuelHazard")
        - value(full, "feature.FuelHazard"),
    }


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--fragments", type=Path, required=True)
    parser.add_argument("--schedule", type=Path, required=True)
    parser.add_argument("--wui", type=Path, required=True)
    parser.add_argument("--year", type=int, default=3)
    parser.add_argument("--ws4", type=Path, default=DEFAULT_WS4)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    schedule = pd.read_csv(args.schedule)
    fragments = pd.read_parquet(args.fragments)
    geometry = gpd.read_file(
        Path(args.fragments).parents[3] / "output/patchworks_ft/fragments/fragments.shp",
        columns=["BLOCK", "geometry"],
    ).rename(columns={"BLOCK": "block_id"})
    centroids = geometry.set_geometry(geometry.geometry.centroid)
    wui = gpd.read_file(args.wui).to_crs(geometry.crs)
    inside = set(
        gpd.sjoin(
            centroids[["block_id", "geometry"]], wui[["geometry"]], how="inner", predicate="within"
        )["block_id"]
    )

    area = fragments.groupby("block_id")["area_ha"].sum()
    schedule["in_wui"] = schedule["block_id"].astype(int).isin(inside)
    treated_area = schedule.assign(area_ha=schedule["block_id"].astype(int).map(area))
    inside_schedule = schedule[schedule["in_wui"]]
    outside_schedule = schedule[~schedule["in_wui"]]

    work = Path(tempfile.mkdtemp(prefix="wui_audit_"))
    columns = ["block_id", "treatment", "offset"]

    def simulate(rows: pd.DataFrame, name: str) -> Path:
        path = work / f"{name}.csv"
        rows[columns].to_csv(path, index=False)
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
                str(work / name),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return work / name

    empty = schedule.iloc[0:0]
    baseline_products = simulate(empty, "untreated")
    full_products = simulate(schedule, "full")
    without_inside = simulate(outside_schedule, "no_wui")
    without_outside = simulate(inside_schedule, "no_landscape")

    def accounts(run: Path) -> pd.DataFrame:
        return pd.read_csv(run / "account_values.csv")

    baseline = accounts(baseline_products)
    inside_contrib = contribution(accounts(full_products), accounts(without_inside), args.year)
    outside_contrib = contribution(accounts(full_products), accounts(without_outside), args.year)
    # WUI-only is the schedule with the non-WUI rows deleted, and vice versa.
    inside_only = accounts(without_outside)
    outside_only = accounts(without_inside)
    inside_base = against_baseline(inside_only, baseline, args.year)
    outside_base = against_baseline(outside_only, baseline, args.year)
    inside_ha = float(treated_area.loc[treated_area["in_wui"], "area_ha"].sum())
    outside_ha = float(treated_area.loc[~treated_area["in_wui"], "area_ha"].sum())
    total_ha = float(area.sum())
    wui_ha = float(area.reindex(list(inside)).sum())

    rows = []
    for name, contrib, base, hectares in (
        ("inside WUI buffer", inside_contrib, inside_base, inside_ha),
        ("outside WUI buffer", outside_contrib, outside_base, outside_ha),
    ):
        rows.append(
            {
                "group": name,
                "treated_ha": round(hectares, 1),
                "spend": round(contrib["spend"], 0),
                "spend_per_ha": round(contrib["spend"] / hectares, 1) if hectares else None,
                "hfi_reduction": round(contrib["hfi_contribution"], 0),
                "hfi_reduction_per_ha": round(contrib["hfi_contribution"] / hectares, 1)
                if hectares
                else None,
                "hazard_reduction": round(contrib["hazard_contribution"], 2),
                "hazard_reduction_per_ha": round(contrib["hazard_contribution"] / hectares, 4)
                if hectares
                else None,
                # Absolute reduction against the untreated landscape, which is what the audit
                # was asked for. The two columns above are marginal contributions to the full
                # schedule and are kept alongside because they answer a different question.
                "hfi_vs_baseline": round(base["hfi_reduction_vs_baseline"], 0),
                "hfi_vs_baseline_per_ha": round(base["hfi_reduction_vs_baseline"] / hectares, 1)
                if hectares
                else None,
                "hazard_vs_baseline": round(base["hazard_reduction_vs_baseline"], 2),
                "hazard_vs_baseline_per_ha": round(
                    base["hazard_reduction_vs_baseline"] / hectares, 4
                )
                if hectares
                else None,
            }
        )
    table = pd.DataFrame(rows)
    table["share_of_spend"] = (table["spend"] / table["spend"].sum()).round(4)
    table["share_of_treated_ha"] = (table["treated_ha"] / table["treated_ha"].sum()).round(4)

    print(table.to_string(index=False))
    print()
    print(
        f"WUI share of the block land base: {wui_ha:,.0f} of {total_ha:,.0f} ha ({100 * wui_ha / total_ha:.1f}%)"
    )
    print(f"WUI share of treated area: {100 * inside_ha / (inside_ha + outside_ha):.1f}%")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(args.out, index=False)
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
