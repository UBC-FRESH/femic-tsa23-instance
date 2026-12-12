"""Check a schedule against TSA 23's green-up requirement as the TSR modelled it.

BC's green-up condition is a **height**, not an interval: a harvested area is greened-up when
the stand reaches 3 metres (700 stems/ha). For TSA 23 the 2001 timber supply analysis put the
time to reach 3 metres at **about 17 years on average, 14-20 by landscape unit**, and modelled
the adjacency guideline as an **area cap**: no more than **35%** of the multiple-use zone may
be below green-up at any time (scenic areas 10%). Sources, verbatim:

* 2001 TSA 23 Analysis Report p.21: harvesting is contingent on adjacent stands reaching
  green-up "(three metres in height for multiple use areas)"; "These guidelines were modelled
  by limiting the area within the multiple use zones that does not meet green-up conditions to
  a maximum of 35%."
* 2001 TSA 23 Analysis Report s.5.3: "no more than 35% of the timber harvesting land base
  within each landscape unit (LU) could be less than 3 metres in height"; "achieving a green-up
  height of 3 metres requires approximately 17 years on average (varies from 14 to 20 years
  depending on the LU)"; the multiple-use zone is 56% of the timber harvesting land base.
* 2006 AAC Rationale: "For the general IRM zone, a 3-metre green-up was modelled except for MPB
  impacted stands projected to be 50 percent or greater dead by volume where the green-up
  constraint was not in effect."

This script therefore measures the constraint the way the TSR did — area below green-up age,
as a share of the land base, by year — instead of pretending that "3 years between adjacent
cuts" is the rule. Two honest limitations are reported rather than hidden: the CCLUP zone
mapping (multiple-use vs scenic vs outside) is not in the dataset, so the share is computed on
the whole timber harvesting land base; and the MPB exemption needs a mortality attribute that
the dataset does not carry, so no stand is exempted here — which makes the check conservative.

Usage::

    python scripts/greenup_area_check.py \\
        --fragments runtime/ws4/compiled_hfi_v4/fragments.parquet \\
        --schedule runtime/ws4/cost_harvest2/chunk-12/schedule.csv \\
        --green-up-age 17 --cap 0.35
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def zone_area_below(
    fragments: pd.DataFrame,
    harvest_years: dict[int, int],
    green_up_age: int,
    years: int,
    attributes: pd.DataFrame,
    zone_column: str,
    exempt_column: str | None,
    group_column: str | None,
) -> list[dict[str, object]]:
    """Return the share below green-up inside a zone, optionally per group and exempt set.

    The denominator is the zone's own area, because the cap is a share of the zone, not of the
    whole land base.
    """
    merged = fragments.merge(attributes, on="block_id", how="inner", suffixes=("", "_attr"))
    merged = merged[merged[zone_column].fillna(False).astype(bool)]
    if exempt_column is not None:
        merged = merged[~merged[exempt_column].fillna(False).astype(bool)]
    groups = [(None, merged)] if group_column is None else list(merged.groupby(group_column))
    rows: list[dict[str, object]] = []
    for name, part in groups:
        total = float(part["area_ha"].sum())
        if total <= 0:
            continue
        local = {block: year for block, year in harvest_years.items()}
        for year in range(years):
            age = part["age"].to_numpy(dtype=float) + year
            block = part["block_id"].to_numpy()
            for index, harvested in local.items():
                if harvested <= year:
                    mask = block == index
                    age[mask] = year - harvested
            below = float(part.loc[age < green_up_age, "area_ha"].sum())
            rows.append(
                {
                    "group": name,
                    "year": year,
                    "area_ha": round(below, 1),
                    "zone_ha": round(total, 1),
                    "share": round(below / total, 4),
                }
            )
    return rows


def area_below_green_up(
    fragments: pd.DataFrame,
    harvest_years: dict[int, int],
    green_up_age: int,
    years: int,
) -> list[dict[str, float]]:
    """Return the area below the green-up age in each year of the horizon.

    A harvested block restarts at age 0 in its harvest year; everything else ages by one year
    per year. Pre-existing young stands count as below green-up too, which is what the TSR's
    percentage limitation is about.
    """
    rows: list[dict[str, float]] = []
    total = float(fragments["area_ha"].sum())
    for year in range(years):
        age = fragments["age"].to_numpy(dtype=float) + year
        block = fragments["block_id"].to_numpy()
        for index, harvested in harvest_years.items():
            if harvested <= year:
                mask = block == index
                age[mask] = year - harvested
        below = float(fragments.loc[age < green_up_age, "area_ha"].sum())
        rows.append(
            {
                "year": year,
                "area_ha": round(below, 1),
                "share": round(below / total, 4),
                "total_ha": round(total, 1),
            }
        )
    return rows


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fragments", type=Path, required=True)
    parser.add_argument("--schedule", type=Path, default=None)
    parser.add_argument("--green-up-age", type=int, default=17)
    parser.add_argument("--cap", type=float, default=0.35)
    parser.add_argument("--years", type=int, default=20)
    parser.add_argument(
        "--attributes",
        type=Path,
        default=None,
        help="Block attribute table from build_landscape_attributes.py; enables the zone check.",
    )
    parser.add_argument("--zone-column", default="multiple_use")
    parser.add_argument("--exempt-column", default="mpb_exempt")
    parser.add_argument("--group-column", default="landscape_unit")
    parser.add_argument(
        "--min-coverage",
        type=float,
        default=0.0,
        help="Drop groups whose model coverage (attribute column lu_coverage) is below this. "
        "A landscape unit the model covers 2%% of cannot support a share test.",
    )
    args = parser.parse_args()

    fragments = pd.read_parquet(args.fragments)
    harvest_years: dict[int, int] = {}
    if args.schedule is not None:
        schedule = pd.read_csv(args.schedule)
        for block, offset in zip(schedule["block_id"], schedule["offset"]):
            block, offset = int(block), int(offset)
            # A block disturbed more than once restarts at the latest disturbance.
            harvest_years[block] = max(offset, harvest_years.get(block, offset))

    if args.attributes is not None:
        attributes = pd.read_csv(args.attributes)
        if args.exempt_column == "none":
            exempt = None
        else:
            exempt = args.exempt_column
        if args.min_coverage > 0 and "lu_coverage" in attributes.columns:
            coverage = attributes.groupby(args.group_column)["lu_coverage"].max()
            keep = coverage[coverage >= args.min_coverage].index
            dropped = len(coverage) - len(keep)
            attributes = attributes[attributes[args.group_column].isin(keep)]
            print(f"excluded {dropped} groups below {args.min_coverage:.0%} model coverage")

        rows = zone_area_below(
            fragments,
            harvest_years,
            args.green_up_age,
            args.years,
            attributes=attributes,
            zone_column=args.zone_column,
            exempt_column=exempt,
            group_column=args.group_column or None,
        )
        frame = pd.DataFrame(rows)
        worst = frame.loc[frame.groupby("group")["share"].idxmax()]
        worst = worst.sort_values("share", ascending=False)
        print(worst.head(15).to_string(index=False, float_format=lambda v: f"{v:,.4f}"))
        over = int((worst["share"] > args.cap).sum())
        print()
        print(
            f"groups {len(worst)} | cap {args.cap:.0%} | over cap {over} | "
            f"worst {worst['share'].max():.2%} ({worst.iloc[0]['group']}, year {int(worst.iloc[0]['year'])})"
            if len(worst)
            else "no groups"
        )
        return

    rows = area_below_green_up(fragments, harvest_years, args.green_up_age, args.years)
    table = pd.DataFrame(rows)
    print(table.to_string(index=False, float_format=lambda v: f"{v:,.3f}"))
    peak = max(rows, key=lambda row: row["share"])
    print()
    print(
        f"green-up age {args.green_up_age} yr | cap {args.cap:.0%} of the land base | "
        f"peak {peak['share']:.2%} in year {int(peak['year'])} "
        f"({'WITHIN' if peak['share'] <= args.cap else 'OVER'} the cap)"
    )


if __name__ == "__main__":
    main()
