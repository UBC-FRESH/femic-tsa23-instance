"""Add head-fire-intensity accounts to a compiled WS4 dataset.

Treatments in WS4 are state-transition triggers: a treatment moves a fragment from
one (state-variable, age) combination to another. Age is a state dimension with a
configurable adjustment:

- **relative** (``adjust="R"``, offset 0) preserves age — FT and SF use this, so a
  thinned 40-year-old stand continues at age 40 on the treated curve;
- **absolute** (offset 0) resets age to 0 — CC and FB use this, so the fragment
  restarts on the clearcut / fuel-break curve.

That distinction decides which accounts are meaningful:

- ``feature.HeadFireIntensity`` — always compiled. The state's HFI at the track's
  age; treated tracks carry the treated curve instead of the baseline one.

A ``feature.HFIReduction`` account (baseline minus state at the same age) is the
obvious companion, but it is **not** compiled: it only reconciles when the
treatment preserves the fragment's age, and WS4 resets age to 0 on every compiled
treatment because relative age adjustment is not implemented (`adjust` is never
parsed, `compiler.py` hard-codes `offset: 0`, and `Treatment.reset_offset` is
declared but unused). Measured: the static delta under-reported the FT drop by
2.2e8 kW/m-ha. The account is switched on once WS4 honours relative adjustment.

Track names carry both keys: ``AU(<au_id>) ... SILV_STATE(<state>)``.

Usage::

    python scripts/add_hfi_feature.py \
        --dataset runtime/ws4/compiled_sf \
        --curves runtime/fire/treatment_hfi_curves.csv \
        --scenario p90 --out runtime/ws4/compiled_hfi
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd

STATE_RE = re.compile(r"SILV_STATE\(([^)]*)\)")
AU_RE = re.compile(r"AU\((\d+)\)")
FT_RE = re.compile(r"ft(\d+)$")

COPY_FILES = (
    "fragments",
    "blocks",
    "tracks",
    "strata",
    "treatments",
    "products",
    "protoaccounts",
    "accounts",
    "groups",
    "messages",
)


def map_state(name: str) -> str:
    """Map a WS4 silvicultural state name onto a treatment-curve state key."""
    s = name.strip().lower()
    if s == "baseline":
        return "baseline"
    if s.startswith("fb"):
        return "fb"
    if s in ("cc_pl", "cc"):
        return "cc"
    match = FT_RE.search(s)
    if match:
        key = f"ft{match.group(1)}"
        return f"sf_{key}" if s.startswith("sf_") else key
    raise ValueError(f"unmapped silvicultural state: {name!r}")


def is_age_preserving(state: str) -> bool:
    """Return True when the treatment keeps the fragment's age.

    FT and SF are declared relative with offset 0 in the ForestModel XML, so a stand
    continues at its current age on the treated curve. CC and FB are absolute with
    offset 0, so the fragment restarts at age 0. WS4 applies the mode per treatment
    (see the `relative` column), so a baseline-minus-state account reconciles only for
    the age-preserving states.
    """
    return state == "baseline" or state.startswith(("ft", "sf_ft"))


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("runtime/ws4/compiled_sf"))
    parser.add_argument(
        "--curves", type=Path, default=Path("runtime/fire/treatment_hfi_curves.csv")
    )
    parser.add_argument("--scenario", default="p90")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    curves_csv = pd.read_csv(args.curves)
    sub = curves_csv[curves_csv["scenario"] == args.scenario]
    if sub.empty:
        raise SystemExit(f"no rows for scenario {args.scenario!r} in {args.curves}")

    values: dict[tuple[int, str], dict[str, list[tuple[float, float]]]] = {}
    for (au, state), group in sub.groupby(["au_id", "state"]):
        group = group.sort_values("age")
        ages = group["age"].astype(float).tolist()
        values[(int(au), str(state))] = {
            "feature.HeadFireIntensity": list(zip(ages, group["hfi_step_kw_per_m"].astype(float)))
        }
        if is_age_preserving(str(state)):
            values[(int(au), str(state))]["feature.HFIReduction"] = list(
                zip(ages, group["delta_step_kw_per_m"].astype(float))
            )

    tracks = pd.read_parquet(args.dataset / "tracks.parquet")
    features = pd.read_parquet(args.dataset / "features.parquet")
    tbl_curves = pd.read_parquet(args.dataset / "curves.parquet")

    next_curve = int(tbl_curves["curve_id"].max()) + 1
    curve_id: dict[tuple[int, str, str], int] = {}
    new_points: list[dict[str, float]] = []
    new_rows: list[dict[str, object]] = []
    missing = 0

    for row in tracks.itertuples(index=False):
        name = str(row.name)
        au_match = AU_RE.search(name)
        state_match = STATE_RE.search(name)
        if not au_match or not state_match:
            missing += 1
            continue
        au = int(au_match.group(1))
        try:
            state = map_state(state_match.group(1))
        except ValueError:
            missing += 1
            continue
        key = (au, state)
        if key not in values:
            missing += 1
            continue
        for label, points in values[key].items():
            ckey = (au, state, label)
            if ckey not in curve_id:
                curve_id[ckey] = next_curve
                new_points.extend({"curve_id": next_curve, "x": x, "y": y} for x, y in points)
                next_curve += 1
            new_rows.append(
                {"track_id": int(row.track_id), "label": label, "curve_id": curve_id[ckey]}
            )

    features = pd.concat([features, pd.DataFrame(new_rows)], ignore_index=True)
    tbl_curves = pd.concat([tbl_curves, pd.DataFrame(new_points)], ignore_index=True)

    args.out.mkdir(parents=True, exist_ok=True)
    for name in COPY_FILES:
        source = args.dataset / f"{name}.parquet"
        if source.exists():
            pd.read_parquet(source).to_parquet(args.out / f"{name}.parquet", index=False)
    features.to_parquet(args.out / "features.parquet", index=False)
    tbl_curves.to_parquet(args.out / "curves.parquet", index=False)
    (args.out / "manifest.json").write_text(
        json.dumps(json.loads((args.dataset / "manifest.json").read_text()), indent=1)
    )

    print(f"scenario: {args.scenario}")
    covered = len({row["track_id"] for row in new_rows})
    print(f"tracks with a feature: {covered} of {len(tracks)} (missing {missing})")
    labels = sorted({row["label"] for row in new_rows})
    print(f"labels: {labels}")
    print(f"distinct (au, state) curves: {len({k[:2] for k in curve_id})}")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
