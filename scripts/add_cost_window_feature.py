"""Add a period-window cost feature so a budget becomes a priced feature target.

`product.*` targets are not priced reliably by the optimizer (`UBC-FRESH/ws4#1440`), but
feature targets are. A fuel break resets the fragment's age, so a feature curve that equals
the treatment cost per hectare for ages 0..W and zero afterwards sums, at the end of a
W-year window, the cost of every break applied inside that window.

That turns the budget into a feature account the search can price, and gives a genuine
gradient: with `maximum: 0`, any spend adds penalty, so the search minimises cost while the
HFI and hazard bounds hold.

Scope: this works for absolute-age treatments only (CC, FB), because their destination
fragments start at age 0. A relative treatment (FT, SF) keeps the fragment's age, so its
spend cannot be expressed on the age axis this way.

Usage::

    python scripts/add_cost_window_feature.py \
        --dataset runtime/ws4/compiled_hfi_fb \
        --treatment FB --cost-per-ha 5000 --window 10 \
        --out runtime/ws4/compiled_hfi_fb_cost
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

LABEL = "feature.BreakCostWindow"


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--treatment", default="FB")
    parser.add_argument("--cost-per-ha", type=float, default=5000.0)
    parser.add_argument("--window", type=int, default=10)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    treatments = pd.read_parquet(args.dataset / "treatments.parquet")
    destination = sorted(
        {
            int(track)
            for track, treatment in zip(
                treatments["track_id"], treatments["treatment"], strict=True
            )
            if treatment == args.treatment
        }
    )
    treats = treatments[treatments["treatment"] == args.treatment]
    targets = sorted({int(t) for t in treats["new_track"]})
    if not targets:
        raise SystemExit(f"treatment {args.treatment!r} has no destination tracks")

    features = pd.read_parquet(args.dataset / "features.parquet")
    curves = pd.read_parquet(args.dataset / "curves.parquet")
    next_curve = int(curves["curve_id"].max()) + 1

    # One curve per destination track: cost per hectare for ages 0..window-1, zero after.
    points = [
        {"curve_id": next_curve, "x": float(age), "y": args.cost_per_ha}
        for age in range(args.window)
    ]
    points.append({"curve_id": next_curve, "x": float(args.window), "y": 0.0})
    curves = pd.concat([curves, pd.DataFrame(points)], ignore_index=True)
    new_rows = [{"track_id": track, "label": LABEL, "curve_id": next_curve} for track in targets]
    features = pd.concat([features, pd.DataFrame(new_rows)], ignore_index=True)

    args.out.mkdir(parents=True, exist_ok=True)
    for source in args.dataset.iterdir():
        if (
            source.is_file()
            and source.suffix == ".parquet"
            and source.stem
            not in {
                "features",
                "curves",
            }
        ):
            pd.read_parquet(source).to_parquet(args.out / source.name, index=False)
    features.to_parquet(args.out / "features.parquet", index=False)
    curves.to_parquet(args.out / "curves.parquet", index=False)
    for name in ("manifest.json", "dataset.json"):
        source = args.dataset / name
        if source.exists():
            (args.out / name).write_text(source.read_text())

    print(
        f"added {LABEL} to {len(targets)} {args.treatment} destination tracks "
        f"(${args.cost_per_ha:,.0f}/ha for ages 0-{args.window - 1}); "
        f"unused source tracks: {len(destination)}"
    )
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
