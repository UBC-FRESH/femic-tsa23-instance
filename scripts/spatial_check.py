"""Independently check a schedule against the opening-size and green-up rules.

The optimizer reports a spatial penalty, but a penalty is not evidence that a schedule is
spatially feasible: it is the same code that guided the search. This script recomputes the
two rules from the written schedule and the topology with its own union-find, so the two can
disagree and the disagreement can be reported.

Rules, matching ``ws4.patch.constraints``:

* **Opening size** — the blocks disturbed in one year form an opening whose area is the sum
  of their areas over the connected components of the adjacency graph. The penalty is the
  summed area above the limit, in hectares.
* **Green-up** — an adjacency edge violates when both blocks are disturbed less than
  ``--min-green-up-years`` apart; the penalty is the shortfall in years, summed per edge.

Every treatment counts as a disturbance, not only clearcuts, because that is how the
optimizer defines it.

The adjacency file is expected to be ``src_block,dst_block,distance_m``. Blocks that are
merely proximal are not part of the same opening, so ``--max-distance`` defaults to 0 and
only touching pairs are used.

Usage::

    python scripts/spatial_check.py \
        --schedule runtime/ws4/spatial_cost_harvest/chunk-3/schedule.csv \
        --topology runtime/ws4/topology_tsa23_touching.csv \
        --fragments runtime/ws4/compiled_hfi_v4/fragments.parquet \
        --max-opening-ha 40 --min-green-up-years 3
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import pandas as pd


def load_areas(fragments: Path) -> dict[int, float]:
    """Return each block's area in hectares, summed over its fragments."""
    frame = pd.read_parquet(fragments)
    grouped = frame.groupby("block_id")["area_ha"].sum()
    return {int(block): float(area) for block, area in grouped.items()}


def load_edges(topology: Path, max_distance: float) -> list[tuple[int, int]]:
    """Return the adjacency edges no further apart than ``max_distance`` metres."""
    frame = pd.read_csv(topology)
    close = frame[frame["distance_m"] <= max_distance]
    return [(int(a), int(b)) for a, b in zip(close["src_block"], close["dst_block"])]


def opening_sizes(
    nodes: set[int], adjacency: dict[int, list[int]], area: dict[int, float]
) -> list[float]:
    """Return the area of each connected component of ``nodes``, largest first."""
    seen: set[int] = set()
    sizes: list[float] = []
    for start in nodes:
        if start in seen:
            continue
        stack = [start]
        seen.add(start)
        total = 0.0
        while stack:
            block = stack.pop()
            total += area.get(block, 0.0)
            for neighbour in adjacency.get(block, ()):
                # An opening is made of the blocks disturbed this year; a neighbour that
                # was not disturbed this year is in a different opening.
                if neighbour in nodes and neighbour not in seen:
                    seen.add(neighbour)
                    stack.append(neighbour)
        sizes.append(total)
    sizes.sort(reverse=True)
    return sizes


def check(
    schedule: Path,
    topology: Path,
    fragments: Path,
    max_opening_ha: float | None,
    min_green_up_years: int | None,
    max_distance: float,
) -> dict[str, object]:
    """Return the per-year openings and the rule violations for one schedule."""
    frame = pd.read_csv(schedule)
    area = load_areas(fragments)
    edges = load_edges(topology, max_distance)

    adjacency: dict[int, list[int]] = defaultdict(list)
    for source, target in edges:
        adjacency[source].append(target)
        adjacency[target].append(source)

    disturbed: dict[int, set[int]] = defaultdict(set)
    for block, offset in zip(frame["block_id"], frame["offset"]):
        disturbed[int(offset)].add(int(block))

    years: list[dict[str, object]] = []
    for offset in sorted(disturbed):
        nodes = disturbed[offset]
        sizes = opening_sizes(nodes, adjacency, area)
        over = [size for size in sizes if max_opening_ha is not None and size > max_opening_ha]
        years.append(
            {
                "offset": offset,
                "blocks": len(nodes),
                "openings": len(sizes),
                "disturbed_ha": round(sum(sizes), 3),
                "largest_ha": round(sizes[0], 3) if sizes else 0.0,
                "median_ha": round(float(pd.Series(sizes).median()), 3) if sizes else 0.0,
                "openings_over_limit": len(over),
                "area_over_limit_ha": round(sum(over), 3),
                "excess_ha": round(sum(size - max_opening_ha for size in over), 3)
                if max_opening_ha is not None
                else 0.0,
            }
        )

    # A block may be disturbed more than once, and WS4 compares every pair of years, so the
    # years are kept as a list rather than collapsed to the first one.
    disturbance_years: dict[int, list[int]] = defaultdict(list)
    for offset, nodes in disturbed.items():
        for block in nodes:
            disturbance_years[block].append(offset)

    green_up: list[dict[str, object]] = []
    if min_green_up_years is not None:
        for source, target in edges:
            if source not in disturbance_years or target not in disturbance_years:
                continue
            gap = min(
                abs(a - b) for a in disturbance_years[source] for b in disturbance_years[target]
            )
            if gap < min_green_up_years:
                green_up.append(
                    {
                        "src_block": source,
                        "dst_block": target,
                        "years_apart": gap,
                        "shortfall": min_green_up_years - gap,
                    }
                )

    return {
        "schedule": str(schedule),
        "topology": str(topology),
        "max_distance_m": max_distance,
        "max_opening_ha": max_opening_ha,
        "min_green_up_years": min_green_up_years,
        "years": years,
        "opening_excess_ha": round(sum(float(year["excess_ha"]) for year in years), 3),
        "openings_over_limit": sum(int(year["openings_over_limit"]) for year in years),
        "green_up_violations": len(green_up),
        "green_up_shortfall_years": sum(int(row["shortfall"]) for row in green_up),
        "penalty": round(
            sum(float(year["excess_ha"]) for year in years)
            + sum(int(row["shortfall"]) for row in green_up),
            3,
        ),
    }


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schedule", type=Path, required=True)
    parser.add_argument("--topology", type=Path, required=True)
    parser.add_argument("--fragments", type=Path, required=True)
    parser.add_argument("--max-opening-ha", type=float, default=None)
    parser.add_argument("--min-green-up-years", type=int, default=None)
    parser.add_argument(
        "--max-distance",
        type=float,
        default=0.0,
        help="Largest gap in metres for two blocks to count as one opening (default 0: touching).",
    )
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    result = check(
        args.schedule,
        args.topology,
        args.fragments,
        args.max_opening_ha,
        args.min_green_up_years,
        args.max_distance,
    )

    table = pd.DataFrame(result["years"])
    print(table.to_string(index=False, float_format=lambda v: f"{v:,.2f}"))
    print()
    print(
        f"openings over {args.max_opening_ha} ha: {result['openings_over_limit']} "
        f"| excess {result['opening_excess_ha']:,.1f} ha"
    )
    print(
        f"green-up < {args.min_green_up_years} yr: {result['green_up_violations']:,} edges "
        f"| shortfall {result['green_up_shortfall_years']:,} yr"
    )
    print(f"spatial penalty (excess ha + shortfall yr): {result['penalty']:,.1f}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2, sort_keys=True))
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
