"""Attach landscape-unit, CCLUP zone, scenic/MDW and pine-composition attributes to blocks.

The green-up check cannot be done the way the TSA 23 timber supply analysis did it without
knowing, for each block, which landscape unit it is in (the 35% cap applies within each LU),
whether it is inside the multiple-use zone, a scenic area (10% cap) or another constraint
zone, and its pine composition, because the 2006 determination suspended green-up for
MPB-impacted stands.

The multiple-use zone is defined the way the 2001 analysis defines it: 2001 TSA 23 Analysis
Report, Table A-2, "Multiple use zone — This zone covers areas in the timber harvesting land
base not in any other zone. A 3-metre green-up requirement is applied to limit the rate of
harvest of this zone in each landscape unit." The same table records the CCLUP resource
management zones as "for reporting purposes only", so they are carried as an attribute and
**not** used to exclude land from the multiple-use zone.

Sources:

* landscape units — ``WHSE_LAND_USE_PLANNING.RMP_LANDSCAPE_UNIT_SVW`` (BC Geographic Warehouse);
* CCLUP zones and subunits — ``WHSE_LAND_USE_PLANNING.RMP_PLAN_NON_LEGAL_POLY_SVW``, objective
  "CCLUP Zones and Subunits - updated 2003" (``CCLUP_NAME``, ``CCLUP_SUBZONE``);
* scenic areas — ``WHSE_LAND_USE_PLANNING.RMP_PLAN_LEGAL_POLY_SVW``, objective "Scenic Areas";
* mule deer winter range — ``WHSE_WILDLIFE_MANAGEMENT.WCP_UNGULATE_WINTER_RANGE_SP``;
* pine composition — the local VRI extract (``data/ria_vri_vclr1p_checkpoint*.feather``),
  taken at the block centroid from ``SPECIES_CD_n``/``SPECIES_PCT_n``;
* block geometry — the Patchworks fragments shapefile the model was compiled from.

Not obtainable, and therefore not pretended: a stand-level mortality attribute. The historic
aerial overview survey is not published as a WFS layer (requesting it returns
``InvalidParameterValue``), and VRI carries no damage field. Pine composition is the documented
stand-in: the 2006 rationale describes the exempt population as stands "with greater than 70
percent pine which are often projected to be more than 50 percent dead by volume".

Usage::

    python scripts/build_landscape_attributes.py \
        --fragments output/patchworks_ft/fragments/fragments.shp \
        --tsa data/shp/tsa23.shp \
        --landscape-units lu.json --cclup-zones cclup_zones.geojson \
        --plan-polygons plan.json --mule-deer mdw.json \
        --vri data/ria_vri_vclr1p_checkpoint1.feather \
        --out runtime/ws4/block_landscape_attributes.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

PINE_SPECIES = ("PLI", "PY", "PA")  # lodgepole, ponderosa, whitebark pine


def load_vri(path: Path) -> gpd.GeoDataFrame:
    """Load one VRI shard, rebuilding geometry from the Arrow WKB column.

    The shards store geometry as raw WKB bytes, which ``geopandas.read_parquet`` rejects; the
    bytes have to be decoded explicitly.
    """
    if path.suffix == ".feather":
        frame = pd.read_feather(path)
        geometry = gpd.GeoSeries(
            [shapely.wkb.loads(value) for value in frame["geometry"]],
            crs="EPSG:3005",
        )
        return gpd.GeoDataFrame(
            frame.drop(columns=["geometry"]), geometry=geometry, crs="EPSG:3005"
        )
    return gpd.read_file(path)


def pine_fraction(vri: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Return each VRI polygon's pine share of the species composition."""
    total = pd.Series(0.0, index=vri.index)
    pine = pd.Series(0.0, index=vri.index)
    for index in range(1, 7):
        pct = pd.to_numeric(vri[f"SPECIES_PCT_{index}"], errors="coerce").fillna(0.0)
        code = vri[f"SPECIES_CD_{index}"].astype(str).str.strip()
        total += pct
        pine += pct.where(code.isin(PINE_SPECIES), 0.0)
    return gpd.GeoDataFrame(
        {"pine_pct": (pine / total.where(total > 0)).fillna(0.0)},
        geometry=vri.geometry,
        crs=vri.crs,
    )


def block_polygons(fragments: Path, tsa: Path) -> gpd.GeoDataFrame:
    """Dissolve the fragments to block polygons inside the TSA boundary."""
    frame = gpd.read_file(fragments)
    boundary = gpd.read_file(tsa).to_crs(frame.crs)
    frame = frame[frame.geometry.intersects(boundary.union_all())]
    dissolved = frame.dissolve(by="BLOCK").reset_index()
    dissolved["area_ha"] = dissolved.geometry.area / 10_000.0
    return dissolved.rename(columns={"BLOCK": "block_id"})


def area_weighted(
    blocks: gpd.GeoDataFrame,
    layer: gpd.GeoDataFrame,
    columns: list[str],
) -> pd.DataFrame:
    """Return per-block area-weighted means of ``columns`` over the intersecting polygons.

    A model block is a single fragment polygon from the Patchworks bundle, not a forest
    inventory polygon, and the two coverage sets do not align. Averaging at the centroid would
    take one inventory polygon's value for a block that may straddle several, so the value is
    weighted by the area of each intersection instead.
    """
    pieces = gpd.overlay(
        blocks[["block_id", "geometry"]],
        layer[columns + ["geometry"]],
        how="intersection",
        keep_geom_type=True,
    )
    pieces["overlap_ha"] = pieces.geometry.area / 10_000.0
    total = pieces.groupby("block_id")["overlap_ha"].sum()
    out = pd.DataFrame(index=total.index)
    for column in columns:
        weighted = (pieces[column] * pieces["overlap_ha"]).groupby(pieces["block_id"]).sum()
        out[column] = weighted / total
    return out


def flag(centroids: gpd.GeoDataFrame, layer: gpd.GeoDataFrame) -> set[int]:
    """Return the block ids whose centroid falls inside the layer."""
    joined = gpd.sjoin(
        centroids[["block_id", "geometry"]], layer[["geometry"]], how="inner", predicate="within"
    )
    return set(joined["block_id"])


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fragments", type=Path, required=True)
    parser.add_argument("--tsa", type=Path, required=True)
    parser.add_argument("--landscape-units", type=Path, required=True)
    parser.add_argument("--cclup-zones", type=Path, required=True)
    parser.add_argument("--plan-polygons", type=Path, required=True)
    parser.add_argument("--mule-deer", type=Path, default=None)
    parser.add_argument(
        "--vri-checkpoint",
        type=Path,
        required=True,
        help="The FEMIC VRI checkpoint the fragments were built from. Fragments are subsets of "
        "these polygons, so the join is by containment and is 1:1 by construction.",
    )
    parser.add_argument("--scenic-objective", default="Scenic Areas")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    frame = block_polygons(args.fragments, args.tsa)
    centroids = frame.set_geometry(frame.geometry.centroid)

    lus = gpd.read_file(args.landscape_units).to_crs(frame.crs)
    joined = gpd.sjoin(
        centroids[["block_id", "area_ha", "geometry"]],
        lus[["LANDSCAPE_UNIT_NAME", "LANDSCAPE_UNIT_NUMBER", "geometry"]],
        how="left",
        predicate="within",
    ).drop_duplicates("block_id")

    zones = gpd.read_file(args.cclup_zones).to_crs(frame.crs)
    zone_join = gpd.sjoin(
        centroids[["block_id", "geometry"]],
        zones[["NON_LEGAL_FEAT_ATRB_1_VALUE", "NON_LEGAL_FEAT_ATRB_2_VALUE", "geometry"]],
        how="left",
        predicate="within",
    ).drop_duplicates("block_id")
    zone_join = zone_join.rename(
        columns={
            "NON_LEGAL_FEAT_ATRB_1_VALUE": "cclup_zone",
            "NON_LEGAL_FEAT_ATRB_2_VALUE": "cclup_subzone",
        }
    )

    plans = gpd.read_file(
        args.plan_polygons,
        columns=["STRGC_LAND_RSRCE_PLAN_NAME", "LEGAL_FEAT_OBJECTIVE", "geometry"],
    ).to_crs(frame.crs)
    scenic = plans[
        plans["STRGC_LAND_RSRCE_PLAN_NAME"].str.contains("Cariboo", na=False)
        & (plans["LEGAL_FEAT_OBJECTIVE"] == args.scenic_objective)
    ]
    scenic_ids = flag(centroids, scenic)
    mdw_ids = (
        flag(centroids, gpd.read_file(args.mule_deer).to_crs(frame.crs))
        if args.mule_deer
        else set()
    )

    checkpoint = pd.read_feather(args.vri_checkpoint)
    dead = pd.to_numeric(checkpoint["DEAD_STAND_VOLUME_175"], errors="coerce").fillna(0.0)
    live = pd.to_numeric(checkpoint["LIVE_STAND_VOLUME_175"], errors="coerce").fillna(0.0)
    checkpoint["dead_share"] = (dead / (dead + live).replace(0, np.nan)).fillna(0.0).astype(float)
    pine = pd.Series(0.0, index=checkpoint.index)
    total_pct = pd.Series(0.0, index=checkpoint.index)
    for index in range(1, 7):
        pct = pd.to_numeric(checkpoint[f"SPECIES_PCT_{index}"], errors="coerce").fillna(0.0)
        code = checkpoint[f"SPECIES_CD_{index}"].astype(str).str.strip()
        total_pct += pct
        pine += pct.where(code.isin(PINE_SPECIES), 0.0)
    checkpoint["pine_pct"] = (pine / total_pct.replace(0, np.nan)).fillna(0.0)
    inventory = gpd.GeoDataFrame(
        checkpoint[["FEATURE_ID", "dead_share", "pine_pct"]],
        geometry=[shapely.wkb.loads(value) for value in checkpoint["geometry"]],
        crs="EPSG:3005",
    ).to_crs(frame.crs)
    vri_join = gpd.sjoin(
        frame[["block_id", "geometry"]], inventory, how="left", predicate="within"
    ).drop_duplicates("block_id")
    matched = int(vri_join["FEATURE_ID"].notna().sum())

    out = pd.DataFrame(
        {
            "block_id": joined["block_id"].to_numpy(),
            "area_ha": joined["area_ha"].to_numpy(),
            "landscape_unit": joined["LANDSCAPE_UNIT_NAME"].to_numpy(),
            "landscape_unit_number": joined["LANDSCAPE_UNIT_NUMBER"].to_numpy(),
            "cclup_zone": zone_join.set_index("block_id")["cclup_zone"]
            .reindex(joined["block_id"])
            .to_numpy(),
            "cclup_subzone": zone_join.set_index("block_id")["cclup_subzone"]
            .reindex(joined["block_id"])
            .to_numpy(),
            "pine_pct": vri_join.set_index("block_id")["pine_pct"]
            .reindex(joined["block_id"])
            .to_numpy(),
            "dead_share": vri_join.set_index("block_id")["dead_share"]
            .reindex(joined["block_id"])
            .to_numpy(),
        }
    )
    # Share of each landscape unit's area that the model actually represents. A unit whose
    # blocks cover a small fraction of it cannot support a per-LU share test; the builder
    # carries the number so downstream checks can exclude those units instead of reporting
    # a share of a sliver.
    lu_area = (
        lus.assign(lu_ha=lus.geometry.area / 10_000.0).groupby("LANDSCAPE_UNIT_NAME")["lu_ha"].sum()
    )
    model_area = out.groupby("landscape_unit")["area_ha"].sum()
    coverage = (model_area / lu_area).reindex(out["landscape_unit"]).to_numpy()
    out["lu_coverage"] = coverage

    out["scenic"] = out["block_id"].isin(scenic_ids)
    out["mule_deer_winter_range"] = out["block_id"].isin(mdw_ids)
    # Table A-2: the multiple-use zone is THLB not in any other *constraint* zone. CCLUP
    # resource management zones are reporting only, so they do not exclude land here.
    out["multiple_use"] = ~out["scenic"] & ~out["mule_deer_winter_range"]
    # 2006 AAC Rationale: green-up "was not in effect" for stands 50% or more dead by volume.
    # Where the VRI damage fields are supplied this uses measured dead volume; otherwise it
    # falls back to the pine share the rationale uses to describe that population, and the
    # fallback is labelled in the output column name.
    out["mpb_exempt_mortality"] = out["dead_share"].fillna(0.0) >= 0.50
    out["mpb_exempt_pine"] = out["pine_pct"] >= 0.70

    args.out.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.out, index=False)

    total = out["area_ha"].sum()
    print(f"blocks {len(out):,} | {total:,.0f} ha")
    print(
        f"landscape units {out['landscape_unit'].nunique()} | unmatched {int(out['landscape_unit'].isna().sum()):,}"
    )
    print(f"cclup zones {out['cclup_zone'].nunique()} | subzones {out['cclup_subzone'].nunique()}")
    print(
        f"scenic {out['scenic'].mean():.1%} of blocks | mule deer WR {out['mule_deer_winter_range'].mean():.1%}"
    )
    print(
        f"multiple-use (no scenic, no MDW) {out['multiple_use'].mean():.1%} of blocks, "
        f"{out.loc[out['multiple_use'], 'area_ha'].sum() / total:.1%} of area"
    )
    print(
        f"pine share mean {out['pine_pct'].mean():.3f} | >=70% pine {int(out['mpb_exempt_pine'].sum()):,} blocks"
    )
    print(
        f"dead share mean {out['dead_share'].mean():.3f} | VRI match {matched:,} of {len(out):,} "
        f"blocks | >=50% dead {int(out['mpb_exempt_mortality'].sum()):,} blocks"
    )
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
