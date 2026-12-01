"""Build a WUI-only sub-dataset from a compiled WS4 dataset.

The landscape-wide objective holds *average* hazard at its untreated baseline. That answers a
different question from "what would it cost to protect the interface alone", which needs an
optimisation on the interface's own land base.

Building it does not need the upstream TIPSY/Patchworks pipeline: the compiled tables are keyed
by track and block, and the simulator aggregates over the fragments that are present. Linking
every table except ``fragments`` and ``blocks`` and writing WUI-filtered versions of those two
produces a valid sub-landscape that the optimiser will search over, because tracks that no
fragment references are simply never scheduled.

The result is **not** an AAC-compliant plan: 23.4% of the land base cannot carry the TSA-wide
harvest floor. Callers must supply a targets file without one.

Usage::

    python scripts/build_wui_submodel.py --dataset runtime/ws4/compiled_hfi_v4 \
        --blocks output/patchworks_ft/fragments/fragments.shp \
        --wui /tmp/opencode/wui.json --out runtime/ws4/compiled_hfi_wui
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import geopandas as gpd
import pandas as pd


def wui_blocks(blocks: Path, wui: Path) -> set[int]:
    """Return the block ids whose centroid falls inside a WUI buffer."""
    frame = gpd.read_file(blocks, columns=["BLOCK", "geometry"])
    centroids = frame.set_geometry(frame.geometry.centroid)
    buffers = gpd.read_file(wui).to_crs(frame.crs)
    joined = gpd.sjoin(
        centroids[["BLOCK", "geometry"]], buffers[["geometry"]], how="inner", predicate="within"
    )
    return {int(block) for block in joined["BLOCK"]}


def subset(dataset: Path, keep: set[int], out: Path) -> tuple[int, int, float]:
    """Write a dataset containing only ``keep`` blocks and return its size summary."""
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for path in dataset.iterdir():
        if not path.is_file() or path.name in ("fragments.parquet", "blocks.parquet"):
            continue
        (out / path.name).symlink_to(path.resolve())
    fragments = pd.read_parquet(dataset / "fragments.parquet")
    blocks = pd.read_parquet(dataset / "blocks.parquet")
    kept_fragments = fragments[fragments["block_id"].isin(keep)]
    kept_blocks = blocks[blocks["block_id"].isin(keep)]
    kept_fragments.to_parquet(out / "fragments.parquet", index=False)
    kept_blocks.to_parquet(out / "blocks.parquet", index=False)
    # blocks.parquet carries one row per track, so the block count is the distinct block_id
    # count, not the row count.
    return (
        int(kept_blocks["block_id"].nunique()),
        len(kept_fragments),
        float(kept_fragments["area_ha"].sum()),
    )


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--blocks", type=Path, required=True)
    parser.add_argument("--wui", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    keep = wui_blocks(args.blocks, args.wui)
    n_blocks, n_fragments, area = subset(args.dataset, keep, args.out)
    print(f"WUI blocks {n_blocks:,} | fragments {n_fragments:,} | area {area:,.0f} ha")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
