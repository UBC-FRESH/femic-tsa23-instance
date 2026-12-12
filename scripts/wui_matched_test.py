"""Matched-pair test: is the WUI interface less responsive, or just a different forest?

The WUI audit compared treated interface blocks with treated landscape blocks and found the
interface bought less HFI and hazard reduction per hectare. Interface stands are lower, warmer
and often younger, so that gap could be composition rather than location. This controls for
composition by matching on AU and age decade, then applying the *same* treatment to both sides.

Design:

* stratify blocks by ``(AU, age decade)``;
* keep strata that have at least ``--min-per-stratum`` blocks on both sides of the WUI boundary;
* take an equal number from each side of every retained stratum, so the inside and outside
  samples share their AU and age distribution by construction;
* simulate fuel breaks on each sample (and an untreated control), and compare the HFI and hazard
  reduction per treated hectare;
* split the matched sample into folds and repeat, so the spread across folds is reported rather
  than a single number.

Usage::

    python scripts/wui_matched_test.py --dataset runtime/ws4/compiled_hfi_v4 \
        --blocks output/patchworks_ft/fragments/fragments.shp \
        --wui /tmp/opencode/wui.json --min-per-stratum 5 --folds 5
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

import geopandas as gpd
import pandas as pd

DEFAULT_WS4 = Path("/srv/shared-data/gep/iversen-jamie-msc-thesis/ws4/.venv/bin/ws4")


def match(
    frame: pd.DataFrame, min_per_stratum: int, seed: int = 11
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return matched inside/outside samples and the stratum table they came from.

    ``frame`` needs ``block_id``, ``au``, ``age``, ``area_ha`` and ``in_wui``.
    """
    frame = frame.copy()
    frame["stratum"] = list(zip(frame["au"], (frame["age"] // 10).astype(int)))
    rows = []
    inside_parts = []
    outside_parts = []
    for stratum, group in frame.groupby("stratum"):
        inside = group[group["in_wui"]].sort_values("block_id")
        outside = group[~group["in_wui"]].sort_values("block_id")
        take = min(len(inside), len(outside))
        if take < min_per_stratum:
            continue
        chosen_inside = inside.sample(n=take, random_state=seed)
        chosen_outside = outside.sample(n=take, random_state=seed)
        inside_parts.append(chosen_inside)
        outside_parts.append(chosen_outside)
        rows.append(
            {
                "au": stratum[0],
                "age_decade": stratum[1] * 10,
                "pairs": take,
                "inside_ha": round(float(chosen_inside["area_ha"].sum()), 1),
                "outside_ha": round(float(chosen_outside["area_ha"].sum()), 1),
            }
        )
    if not rows:
        raise SystemExit("no stratum had enough blocks on both sides of the WUI boundary")
    return (
        pd.concat(inside_parts, ignore_index=True),
        pd.concat(outside_parts, ignore_index=True),
        pd.DataFrame(rows),
    )


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--blocks", type=Path, required=True)
    parser.add_argument("--wui", type=Path, required=True)
    parser.add_argument("--min-per-stratum", type=int, default=5)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--year", type=int, default=3)
    parser.add_argument("--ws4", type=Path, default=DEFAULT_WS4)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    blocks = gpd.read_file(args.blocks)
    blocks = blocks.rename(
        columns={"BLOCK": "block_id", "AU": "au", "F_AGE": "age", "AREA_HA": "area_ha"}
    )
    centroids = blocks.set_geometry(blocks.geometry.centroid)
    wui = gpd.read_file(args.wui).to_crs(blocks.crs)
    inside_ids = set(
        gpd.sjoin(
            centroids[["block_id", "geometry"]], wui[["geometry"]], how="inner", predicate="within"
        )["block_id"]
    )
    frame = pd.DataFrame(blocks.drop(columns="geometry")).assign(
        in_wui=lambda d: d["block_id"].isin(inside_ids)
    )

    inside, outside, strata = match(frame, args.min_per_stratum)
    aus = strata["au"].nunique()
    print(
        f"matched {len(inside)} pairs across {len(strata)} strata "
        f"and {aus} distinct AUs (species/site classes)"
    )
    print(
        strata.groupby("au")
        .agg(strata=("pairs", "size"), pairs=("pairs", "sum"))
        .sort_values("pairs", ascending=False)
        .head(8)
        .to_string()
    )

    work = Path(tempfile.mkdtemp(prefix="wui_matched_"))

    def run(name: str, rows: pd.DataFrame) -> pd.DataFrame:
        path = work / f"{name}.csv"
        rows[["block_id", "treatment", "offset"]].to_csv(path, index=False)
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
        return pd.read_csv(out / "account_values.csv")

    def fire(accounts: pd.DataFrame) -> tuple[float, float]:
        hfi = float(
            accounts.loc[
                (accounts["account"] == "feature.HeadFireIntensity")
                & (accounts["offset"] == args.year),
                "value",
            ].sum()
        )
        hazard = float(
            accounts.loc[
                (accounts["account"] == "feature.FuelHazard") & (accounts["offset"] == args.year),
                "value",
            ].sum()
        )
        return hfi, hazard

    empty = pd.DataFrame(columns=["block_id", "treatment", "offset"])
    base_hfi, base_hazard = fire(run("untreated", empty))

    def measure(name: str, sample: pd.DataFrame) -> dict[str, float]:
        rows = pd.DataFrame(
            {"block_id": sample["block_id"].astype(int), "treatment": "FB", "offset": 0}
        )
        hfi, hazard = fire(run(name, rows))
        area = float(sample["area_ha"].sum())
        return {
            "treated_ha": area,
            "hfi_per_ha": (base_hfi - hfi) / area,
            "hazard_per_ha": (base_hazard - hazard) / area,
        }

    folds = [f for f in range(args.folds)]
    inside = inside.assign(fold=[i % args.folds for i in range(len(inside))])
    outside = outside.assign(fold=[i % args.folds for i in range(len(outside))])
    records = []
    for fold in folds:
        i_fold = inside[inside["fold"] == fold]
        o_fold = outside[outside["fold"] == fold]
        if i_fold.empty or o_fold.empty:
            continue
        mi = measure(f"in_{fold}", i_fold)
        mo = measure(f"out_{fold}", o_fold)
        records.append(
            {
                "fold": fold,
                "inside_hfi_per_ha": round(mi["hfi_per_ha"], 1),
                "outside_hfi_per_ha": round(mo["hfi_per_ha"], 1),
                "diff_hfi_per_ha": round(mi["hfi_per_ha"] - mo["hfi_per_ha"], 1),
                "inside_hazard_per_ha": round(mi["hazard_per_ha"], 4),
                "outside_hazard_per_ha": round(mo["hazard_per_ha"], 4),
                "diff_hazard_per_ha": round(mi["hazard_per_ha"] - mo["hazard_per_ha"], 4),
            }
        )
    table = pd.DataFrame(records)
    print()
    print(table.to_string(index=False))
    print()
    print(
        f"matched pairs {len(inside)}; HFI difference inside-outside per ha: "
        f"mean {table['diff_hfi_per_ha'].mean():,.0f} (range {table['diff_hfi_per_ha'].min():,.0f} to {table['diff_hfi_per_ha'].max():,.0f})"
    )
    print(
        f"hazard difference inside-outside per ha: mean {table['diff_hazard_per_ha'].mean():,.4f} "
        f"(range {table['diff_hazard_per_ha'].min():,.4f} to {table['diff_hazard_per_ha'].max():,.4f})"
    )
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(args.out, index=False)
        strata.to_csv(args.out.with_name(args.out.stem + "_strata.csv"), index=False)
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
