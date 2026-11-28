"""Copy a compiled dataset keeping only selected treatment labels.

The optimizer cannot price `product.*` targets reliably (`UBC-FRESH/ws4#1440`), and a
violated budget target drives its reported scalar to ~0. Scoping the treatment set keeps a
run inside the budgets the search *does* respect, and makes the scope explicit in the
dataset rather than implicit in a config comment.

Usage::

    python scripts/restrict_treatments.py \
        --dataset runtime/ws4/compiled_hfi_v3 \
        --keep CC FB --out runtime/ws4/compiled_hfi_fb
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import pandas as pd

COPY = (
    "fragments",
    "blocks",
    "tracks",
    "strata",
    "products",
    "protoaccounts",
    "accounts",
    "groups",
    "messages",
    "features",
    "curves",
)


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--keep", nargs="+", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    if args.out.exists():
        shutil.rmtree(args.out)
    args.out.mkdir(parents=True)

    treatments = pd.read_parquet(args.dataset / "treatments.parquet")
    before = len(treatments)
    keep = set(args.keep)
    filtered = treatments[treatments["treatment"].isin(keep)].reset_index(drop=True)
    if filtered.empty:
        raise SystemExit(f"no treatments left after keeping {sorted(keep)}")
    filtered.to_parquet(args.out / "treatments.parquet", index=False)

    for name in COPY:
        source = args.dataset / f"{name}.parquet"
        if source.exists():
            frame = pd.read_parquet(source)
            if name == "products":
                frame = frame[frame["treatment"].isin(keep) | frame["treatment"].eq("")]
            frame.to_parquet(args.out / f"{name}.parquet", index=False)

    for name in ("manifest.json", "dataset.json"):
        source = args.dataset / name
        if source.exists():
            shutil.copy2(source, args.out / name)

    counts = filtered["treatment"].value_counts().to_dict()
    print(f"kept {len(filtered)} of {before} treatments: {counts}")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
