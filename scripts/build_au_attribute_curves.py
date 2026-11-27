"""Build per-analysis-unit stand attribute curves for TSA23 from the BTC extract.

The instance's ``data/tipsy_curves_tsa23.csv`` carries height and crown closure
only; ``DBHq`` and ``TPH`` are null in every row because the BatchTIPSY run was
made without an indicator bank. BatchTIPSY can emit stems per hectare, mean DBH
(quadratic) and basal area, but only if a bank is requested::

    femic tipsy run-btc data/03_input-tsa23.csv --mode TSR \
        --indicator-bank stand-structure-basic \
        --copy-install \
        --output-csv runtime/tipsy/04_output-tsa23_struct.csv

This script turns that output into one tidy table:

    au_id, source_au, age, height_m, cc_pct, sph, dbh_cm, ba_m2ha,
    merch_m3ha, gross_m3ha

``source_au`` is the managed local AU id (``feature_id`` in the BTC file); the
mapping to the model ``au_id`` comes from ``au_table.csv``.

Usage::

    python scripts/build_au_attribute_curves.py \
        --btc-output runtime/tipsy/04_output-tsa23_struct.csv \
        --au-table data/model_input_bundle/au_table.csv \
        --out runtime/fire/au_attribute_curves.csv
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd

AGE_RE = re.compile(r"_(\d+)$")


def _ages(columns: list[str], prefix: str) -> list[int]:
    """Return the age suffixes present for a column prefix."""
    ages = set()
    for col in columns:
        if not col.startswith(prefix):
            continue
        match = AGE_RE.search(col)
        if match:
            ages.add(int(match.group(1)))
    return sorted(ages)


def build(btc_output: Path, au_table: Path) -> pd.DataFrame:
    """Return the tidy attribute table."""
    raw = pd.read_csv(btc_output)
    table = pd.read_csv(au_table)

    required = ["HTcon", "CC", "SPH000", "DBHg000", "BasalArea000"]
    missing = [p for p in required if not _ages(list(raw.columns), p)]
    if missing:
        raise SystemExit(
            "BTC output lacks the indicator columns "
            f"{missing}. Re-run BatchTIPSY with --indicator-bank stand-structure-basic."
        )

    ages = _ages(list(raw.columns), "HTcon")
    mapping = dict(
        zip(
            table["source_managed_local_au_id"].astype(int),
            table["au_id"].astype(int),
        )
    )
    stratum = dict(
        zip(
            table["source_managed_local_au_id"].astype(int),
            table["stratum_code"].astype(str),
        )
    )

    rows: list[dict[str, object]] = []
    for rec in raw.itertuples(index=False):
        source_au = int(rec.feature_id)
        au_id = mapping.get(source_au)
        if au_id is None:
            continue
        for age in ages:
            rows.append(
                {
                    "au_id": au_id,
                    "source_au": source_au,
                    "stratum_code": stratum.get(source_au, ""),
                    "age": age,
                    "height_m": getattr(rec, f"HTcon_{age}", float("nan")),
                    "cc_pct": getattr(rec, f"CC_{age}", float("nan")),
                    "sph": getattr(rec, f"SPH000_{age}", float("nan")),
                    "dbh_cm": getattr(rec, f"DBHg000_{age}", float("nan")),
                    "ba_m2ha": getattr(rec, f"BasalArea000_{age}", float("nan")),
                    "merch_m3ha": getattr(rec, f"MVcon_{age}", float("nan")),
                    "gross_m3ha": getattr(rec, f"gVol_{age}", float("nan")),
                }
            )
    out = pd.DataFrame(rows)
    if out.empty:
        raise SystemExit("no rows produced: check the au_table mapping")

    # The first age has no established stand; force structural zeros rather than
    # carrying BTC's blanks into the HFI vector.
    zero_cols = ["sph", "ba_m2ha", "dbh_cm"]
    out.loc[out["age"] == 0, zero_cols] = 0.0
    return out.sort_values(["au_id", "age"]).reset_index(drop=True)


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--btc-output", type=Path, default=Path("runtime/tipsy/04_output-tsa23_struct.csv")
    )
    parser.add_argument(
        "--au-table", type=Path, default=Path("data/model_input_bundle/au_table.csv")
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    table = build(args.btc_output, args.au_table)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.out, index=False)
    print(
        f"wrote {args.out} ({len(table)} rows, {table.au_id.nunique()} AUs, "
        f"ages {table.age.min()}-{table.age.max()})"
    )
    missing = {c: int(table[c].isna().sum()) for c in ("sph", "dbh_cm", "ba_m2ha")}
    print(f"nulls after build: {missing}")


if __name__ == "__main__":
    main()
