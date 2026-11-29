"""Check scenic areas against the VQO-specific disturbance limits the TSR used.

The 2001 analysis assigned every scenic area in TSA 23 a partial-retention VQO and a flat 10%
limit on young stands below green-up. The 2012 TSR data package (Table 24, "Forest cover
requirements") replaced that with class-specific maximum disturbance percentages:

    THLB   33%
    VQO P   0.5%
    VQO R   2.5%
    VQO PR  7.5%
    VQO M  20%

with a 3 m green-up height throughout, and with productive forest outside the THLB counting
toward the visual-quality requirement. This script applies the class-specific limits to each
scenic polygon in the model.

Two limitations are reported rather than hidden: the model only carries THLB blocks, so the
forested denominator is smaller than the one the TSR used and the computed share is an **upper
bound**; and polygons whose visual class is not a VQO (``NVS``, ``R0000``) are excluded.

Usage::

    python scripts/scenic_vqo_check.py \
        --schedule runtime/ws4/cost_all_years_minw/chunk-5/schedule.csv \
        --fragments runtime/ws4/compiled_hfi_v4/fragments.parquet \
        --scenic /tmp/opencode/plan.json --green-up-age 17
"""

from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import pandas as pd

# Table 24 of the 2012 TSA 23 TSR Data Package.
VQO_LIMITS = {"P": 0.005, "R": 0.025, "PR": 0.075, "M": 0.20}
NON_VQO = {"NVS", "R0000"}


def harvest_years(schedule: pd.DataFrame) -> dict[int, int]:
    """Return the latest disturbance year per block."""
    years: dict[int, int] = {}
    for block, offset in zip(schedule["block_id"], schedule["offset"]):
        block, offset = int(block), int(offset)
        years[block] = max(offset, years.get(block, offset))
    return years


def area_below(part: pd.DataFrame, years: dict[int, list[int]], year: int, age_limit: int) -> float:
    """Return the area below the green-up age in one year."""
    age = part["age"].to_numpy(dtype=float) + year
    block = part["block_id"].to_numpy()
    for index, disturbed in years.items():
        if min(disturbed) <= year:
            age[block == index] = year - max(y for y in disturbed if y <= year)
    return float(part.loc[age < age_limit, "area_ha"].sum())


def check(
    blocks: gpd.GeoDataFrame,
    scenic: gpd.GeoDataFrame,
    years: dict[int, int],
    green_up_age: int,
    horizon: int,
) -> pd.DataFrame:
    """Return one row per scenic polygon with its worst share and its class limit."""
    scenic = scenic[scenic["vqo"].isin(VQO_LIMITS)].copy()
    joined = gpd.sjoin(
        blocks[["block_id", "geometry"]],
        scenic[["vqo", "geometry"]],
        how="inner",
        predicate="within",
    )
    disturbed = {block: [year] for block, year in years.items()}
    rows: list[dict[str, object]] = []
    for index, polygon in scenic.iterrows():
        inside = joined[joined["index_right"] == index]
        if inside.empty:
            continue
        part = blocks[blocks["block_id"].isin(inside["block_id"])]
        total = float(part["area_ha"].sum())
        if total <= 0:
            continue
        worst = max(
            (area_below(part, disturbed, year, green_up_age) / total for year in range(horizon)),
            default=0.0,
        )
        limit = VQO_LIMITS[polygon["vqo"]]
        rows.append(
            {
                "vqo": polygon["vqo"],
                "blocks": len(part),
                "area_ha": round(total, 1),
                "worst_share": round(worst, 4),
                "limit": limit,
                "over": worst > limit,
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schedule", type=Path, required=True)
    parser.add_argument("--fragments", type=Path, required=True)
    parser.add_argument("--scenic", type=Path, required=True)
    parser.add_argument("--green-up-age", type=int, default=17)
    parser.add_argument("--horizon", type=int, default=10)
    args = parser.parse_args()

    schedule = pd.read_csv(args.schedule)
    fragments = pd.read_parquet(args.fragments)
    grouped = fragments.groupby("block_id").agg(area_ha=("area_ha", "sum"), age=("age", "first"))
    geometry = gpd.read_file(
        Path(args.fragments).parents[3] / "output/patchworks_ft/fragments/fragments.shp",
        columns=["BLOCK", "geometry"],
    ).rename(columns={"BLOCK": "block_id"})
    blocks = geometry.merge(grouped.reset_index(), on="block_id", how="left")
    blocks["area_ha"] = blocks["area_ha"].fillna(geometry.geometry.area / 10_000.0)
    blocks["age"] = blocks["age"].fillna(0.0)

    scenic = gpd.read_file(args.scenic)
    scenic = scenic[
        (scenic["STRGC_LAND_RSRCE_PLAN_NAME"].str.contains("Cariboo", na=False))
        & (scenic["LEGAL_FEAT_OBJECTIVE"] == "Scenic Areas")
        & (scenic["LEGAL_FEAT_ATRB_2_NAME"] == "VISUALS")
    ].copy()
    scenic["vqo"] = scenic["LEGAL_FEAT_ATRB_2_VALUE"].astype(str).str.strip()
    scenic = scenic.to_crs(blocks.crs if blocks.crs else "EPSG:3005")

    rows = check(blocks, scenic, harvest_years(schedule), args.green_up_age, args.horizon)
    summary = (
        rows.groupby("vqo")
        .agg(
            polygons=("over", "size"),
            over=("over", "sum"),
            worst=("worst_share", "max"),
            limit=("limit", "first"),
        )
        .assign(over=lambda d: d["over"].astype(int))
    )
    print(summary.to_string())
    print()
    print(f"polygons over their VQO limit: {int(rows['over'].sum())} of {len(rows)}")
    print(
        "denominator is THLB blocks only; non-THLB forested area is missing, so shares are upper bounds"
    )


if __name__ == "__main__":
    main()
