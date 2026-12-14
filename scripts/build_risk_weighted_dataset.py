"""Build a burn-probability-weighted copy of a compiled dataset.

The mitigation objective currently optimises an **unweighted** aggregate hazard account. The
literature this project is positioned against derives fire quantities from spread and ignition
(Ferreira et al. 2023; Belavenutti et al. 2023). This script supplies the missing weight from an
artefact the project already has — a weather-ladder-averaged per-block burn probability — and
adds a `feature.FuelHazard.RiskWeighted` account to a copy of the dataset.

WS4 evaluates an account as a sum over fragments of area x curve(age), and a curve is per
**track**. Burn probability is per **block**, and blocks inside one track differ, so a per-track
weight would discard most of the spatial signal: measured here, the median within-track standard
deviation of burn probability is two thirds of the between-track standard deviation, and 61% of
the area sits in multi-block tracks. The dataset is therefore re-stratified: every (track,
burn-probability class) pair becomes its own track, carrying duplicates of the original track's
strata, features, products and treatment chains. The new account's curve is the original hazard
curve scaled by the area-weighted mean burn probability of that (track, class) group.

Existing accounts must be **unchanged** by the re-stratification; the caller verifies that by
simulating the same schedule on both datasets.

Usage::

    python scripts/build_risk_weighted_dataset.py \
        --dataset runtime/ws4/compiled_hfi_v4 \
        --burn-probability runtime/fire/burn_probability_mean.json \
        --classes 5 --out runtime/ws4/compiled_hfi_v4_risk
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

HAZARD = "feature.FuelHazard"
RISK_HAZARD = "feature.FuelHazard.RiskWeighted"
COPY = (
    "accounts.parquet",
    "groups.parquet",
    "manifest.json",
    "messages.parquet",
    "protoaccounts.parquet",
)


def required_pairs(
    fragments: pd.DataFrame, block_class: dict[int, int], treatments: pd.DataFrame
) -> tuple[set[tuple[int, int]], dict[int, object]]:
    """Return the (track, class) pairs that must exist, and the treatment targets by track.

    Starts from every fragment's pair and closes over treatment targets, so a chain such as
    baseline -> thinned -> surface-fuel never points at a track that was not created. Targets
    carry no fragments of their own; they exist only because a treatment leads to them.
    """
    need: set[tuple[int, int]] = {
        (int(track), int(block_class[int(block)]))
        for track, block in zip(fragments["track_id"], fragments["block_id"])
    }
    targets = treatments.groupby("track_id")["new_track"].unique().to_dict()
    growing = True
    while growing:
        growing = False
        for track, cls in list(need):
            for target in targets.get(track, ()):
                pair = (int(target), cls)
                if pair not in need:
                    need.add(pair)
                    growing = True
    return need, targets


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--burn-probability", type=Path, required=True)
    parser.add_argument("--classes", type=int, default=5)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    read = lambda name: pd.read_parquet(args.dataset / name)
    fragments, blocks = read("fragments.parquet"), read("blocks.parquet")
    tracks, strata = read("tracks.parquet"), read("strata.parquet")
    features, products = read("features.parquet"), read("products.parquet")
    treatments, curves = read("treatments.parquet"), read("curves.parquet")

    probability = json.loads(args.burn_probability.read_text())["burn_probability"]
    block_bp = {int(k): float(v) for k, v in probability.items()}
    blocks = blocks.assign(bp=blocks["block_id"].map(block_bp))
    if blocks["bp"].isna().any():
        raise SystemExit("burn probability missing for some blocks")
    blocks["cls"] = pd.qcut(blocks["bp"], args.classes, labels=False, duplicates="drop")
    class_mean = (
        blocks.groupby("cls")
        .apply(lambda d: float(np.average(d["bp"], weights=d["area_ha"])), include_groups=False)
        .to_dict()
    )

    block_class = dict(zip(blocks["block_id"], blocks["cls"]))

    need, targets = required_pairs(fragments, block_class, treatments)

    order = sorted(need)
    base = (
        int(
            max(
                tracks["track_id"].max(), treatments["new_track"].max(), fragments["track_id"].max()
            )
        )
        + 1
    )
    mapping = {pair: base + index for index, pair in enumerate(order)}
    classes_of_track: dict[int, list[int]] = {}
    for track, cls in order:
        classes_of_track.setdefault(track, []).append(cls)

    def explode(frame: pd.DataFrame) -> pd.DataFrame:
        parts = []
        for track, group in frame.groupby("track_id"):
            for cls in classes_of_track.get(int(track), []):
                copy = group.copy()
                copy["track_id"] = mapping[(int(track), cls)]
                parts.append(copy)
        return pd.concat(parts, ignore_index=True)

    new_fragments = fragments.copy()
    new_fragments["track_id"] = [
        mapping[(int(t), int(block_class[int(b)]))]
        for t, b in zip(fragments["track_id"], fragments["block_id"])
    ]
    new_blocks = blocks.copy()
    new_blocks["track_id"] = [
        mapping[(int(t), int(block_class[int(b)]))]
        for t, b in zip(blocks["track_id"], blocks["block_id"])
    ]
    new_blocks = new_blocks.drop(columns=["bp", "cls"])

    names = tracks.set_index("track_id")["name"].to_dict()
    new_tracks = pd.DataFrame(
        {
            "track_id": [mapping[pair] for pair in order],
            "name": [f"{names.get(track, '?')}+BP{cls}" for track, cls in order],
        }
    )

    new_treatments = []
    for track, cls in order:
        if track in targets:
            group = treatments[treatments["track_id"] == track].copy()
            group["track_id"] = mapping[(track, cls)]
            group["new_track"] = [mapping[(int(u), cls)] for u in group["new_track"]]
            new_treatments.append(group)
    new_treatments = pd.concat(new_treatments, ignore_index=True)

    # The weighted hazard curve is the original hazard curve scaled by the group's mean burn
    # probability; groups with no fragments (treatment targets) use the class mean.
    hazard_curve = features[features["label"] == HAZARD].set_index("track_id")["curve_id"].to_dict()
    curve_index = curves.set_index("curve_id")
    group_bp: dict[int, float] = {}
    with_class = fragments.assign(cls=[block_class[int(b)] for b in fragments["block_id"]])
    for (track, cls), group in with_class.groupby(["track_id", "cls"]):
        values = np.array([block_bp[int(b)] for b in group["block_id"]])
        group_bp[mapping[(int(track), int(cls))]] = float(
            np.average(values, weights=group["area_ha"])
        )
    next_curve = int(curves["curve_id"].max()) + 1
    curve_rows = []
    feature_rows = []
    for track, cls in order:
        original = hazard_curve.get(track)
        if original is None:
            continue
        weight = group_bp.get(mapping[(track, cls)], class_mean.get(cls, 0.0))
        base_curve = curve_index.loc[original]
        for x, y in zip(base_curve["x"], base_curve["y"]):
            curve_rows.append({"curve_id": next_curve, "x": x, "y": y * weight})
        feature_rows.append(
            {"track_id": mapping[(track, cls)], "label": RISK_HAZARD, "curve_id": next_curve}
        )
        next_curve += 1

    new_curves = pd.concat([curves, pd.DataFrame(curve_rows)], ignore_index=True)
    new_features = pd.concat([explode(features), pd.DataFrame(feature_rows)], ignore_index=True)

    if args.out.exists():
        shutil.rmtree(args.out)
    args.out.mkdir(parents=True)
    for name in COPY:
        shutil.copy2(args.dataset / name, args.out / name)
    new_fragments.to_parquet(args.out / "fragments.parquet", index=False)
    new_blocks.to_parquet(args.out / "blocks.parquet", index=False)
    new_tracks.to_parquet(args.out / "tracks.parquet", index=False)
    explode(strata).to_parquet(args.out / "strata.parquet", index=False)
    new_features.to_parquet(args.out / "features.parquet", index=False)
    explode(products).to_parquet(args.out / "products.parquet", index=False)
    new_treatments.to_parquet(args.out / "treatments.parquet", index=False)
    new_curves.to_parquet(args.out / "curves.parquet", index=False)

    print(
        f"tracks {len(tracks):,} -> {len(new_tracks):,} ({args.classes} burn-probability classes)"
    )
    print(
        f"features {len(features):,} -> {len(new_features):,} | curves {len(curves):,} -> {len(new_curves):,}"
    )
    print(
        f"products {len(products):,} -> {len(explode(products)):,} | treatments {len(treatments):,} -> {len(new_treatments):,}"
    )
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
