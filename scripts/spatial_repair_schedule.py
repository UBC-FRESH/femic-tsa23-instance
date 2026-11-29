"""Repair a schedule's spatial violations by re-timing, disturbing no more area early.

The least-cost plan meets the harvest floor and both fire bounds, but breaks green-up and the
opening cap. Re-timing the whole schedule is too blunt: it changes how much area is young at
the target year, which moves hazard. This script keeps the schedule's *early* cuts early and
pushes everything else late, so the target-year state changes as little as possible.

The construction:

* blocks the schedule disturbed by year ``--early-through`` form the early set ``E``;
* the rest form the late set ``R``;
* ``E`` is two-coloured (colour 0 -> year 0, colour 1 -> year 3), and ``R`` is two-coloured
  (colour 0 -> year 6, colour 1 -> year 9);
* any two blocks across ``E`` and ``R`` are then at least three years apart whatever their
  colours, so only the two sets' internal colourings matter;
* blocks in components that are not bipartite are dropped and reported, because a two-colour
  split is what keeps an odd cycle from forcing a third early cohort.

Every opening becomes a single block, since no two touching blocks share a year.

Usage::

    python scripts/spatial_repair_schedule.py \
        --schedule runtime/ws4/cost_harvest2/chunk-12/schedule.csv \
        --topology runtime/ws4/topology_tsa23_touching.csv \
        --fragments runtime/ws4/compiled_hfi_v4/fragments.parquet \
        --early-through 3 --out runtime/ws4/repair_schedule.csv
"""

from __future__ import annotations

import argparse
from collections import deque
from pathlib import Path

import pandas as pd

EARLY_YEARS = (0, 3)
LATE_YEARS = (6, 9)


def load_graph(schedule: pd.DataFrame, topology: Path) -> dict[int, set[int]]:
    """Return the touching-block adjacency of every block, scheduled or not.

    Candidates for the volume and fuel-break top-ups are not in the schedule when the graph is
    built, so the graph must cover the whole topology or two top-ups can be placed next to each
    other and create exactly the violation they were meant to avoid.
    """
    frame = pd.read_csv(topology)
    adjacency: dict[int, set[int]] = {
        int(block): set() for block in set(schedule["block_id"].astype(int))
    }
    for source, target in zip(frame["src_block"], frame["dst_block"]):
        source, target = int(source), int(target)
        adjacency.setdefault(source, set()).add(target)
        adjacency.setdefault(target, set()).add(source)
    return adjacency


def two_colour(nodes: set[int], adjacency: dict[int, set[int]]) -> tuple[dict[int, int], list[int]]:
    """Two-colour the induced subgraph, dropping the blocks that close an odd cycle.

    A block is dropped when it is reached from a neighbour of its own colour, which is exactly
    the edge that would need a third colour.
    """
    colour: dict[int, int] = {}
    dropped: list[int] = []
    for start in sorted(nodes):
        if start in colour or start in dropped:
            continue
        colour[start] = 0
        queue = deque([start])
        while queue:
            node = queue.popleft()
            if node not in colour:  # dropped as the closing edge of an odd cycle
                continue
            for neighbour in adjacency[node]:
                if neighbour not in nodes or neighbour in dropped:
                    continue
                if neighbour not in colour:
                    colour[neighbour] = 1 - colour[node]
                    queue.append(neighbour)
                elif colour[neighbour] == colour[node]:
                    # Odd cycle: drop the neighbour rather than invent a third cohort.
                    dropped.append(neighbour)
                    colour.pop(neighbour, None)
    return colour, dropped


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schedule", type=Path, required=True)
    parser.add_argument("--topology", type=Path, required=True)
    parser.add_argument("--fragments", type=Path, required=True)
    parser.add_argument("--early-through", type=int, default=3)
    parser.add_argument(
        "--early-years",
        default="0,3",
        help="Years for the two early colours. '3,0' puts the larger early class at year 3, "
        "which measured better on HFI because the stands are younger at the target year.",
    )
    parser.add_argument(
        "--late-volume-ha",
        type=float,
        default=0.0,
        help="Add unscheduled blocks at the last late year, largest first, until this much "
        "area is added. They fall outside the target year, so they buy volume only.",
    )
    parser.add_argument(
        "--fb-blocks",
        type=int,
        default=0,
        help="Add this many fuel-break blocks in the target year. A fuel break lowers HFI "
        "without leaving a clearcut's slash, which is how the HFI target is met without "
        "breaking the hazard bound.",
    )
    parser.add_argument("--fb-year", type=int, default=3)
    parser.add_argument("--max-opening-ha", type=float, default=40.0)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    frame = pd.read_csv(args.schedule)
    fragments = pd.read_parquet(args.fragments)
    area = fragments.groupby("block_id")["area_ha"].sum()
    area = {int(block): float(value) for block, value in area.items()}

    oversized = {
        int(block) for block in frame["block_id"] if area.get(int(block), 0.0) > args.max_opening_ha
    }
    frame = frame[~frame["block_id"].astype(int).isin(oversized)].copy()

    adjacency = load_graph(frame, args.topology)
    # The graph covers every block so that top-ups can be checked against their neighbours,
    # but only the scheduled blocks are being re-timed.
    scheduled_blocks = {int(b) for b in frame["block_id"]}
    early = {int(b) for b in frame.loc[frame["offset"] <= args.early_through, "block_id"]}
    late = scheduled_blocks - early

    early_years = tuple(int(y) for y in args.early_years.split(","))
    if len(early_years) != 2:
        raise SystemExit("--early-years needs exactly two years")

    early_colour, early_dropped = two_colour(early, adjacency)
    late_colour, late_dropped = two_colour(late, adjacency)
    dropped = set(early_dropped) | set(late_dropped)
    frame = frame[~frame["block_id"].astype(int).isin(dropped)].copy()

    def year_of(block: int) -> int:
        if block in early_colour:
            return early_years[early_colour[block]]
        return LATE_YEARS[late_colour[block]]

    frame["offset"] = [year_of(int(block)) for block in frame["block_id"]]

    def available(year: int, taken: set[int]) -> list[tuple[int, float]]:
        """Return unscheduled blocks that may join ``year`` without touching it."""
        same_year = {int(b) for b in frame.loc[frame["offset"] == year, "block_id"]}
        blocked = set(same_year)
        for block in same_year:
            blocked |= adjacency.get(block, set())
        blocked |= taken
        return [
            (int(block), float(value))
            for block, value in area.items()
            if int(block) not in scheduled
            and int(block) not in blocked
            and 0.0 < float(value) <= args.max_opening_ha
        ]

    scheduled = {int(b) for b in frame["block_id"]}
    additions: list[tuple[int, str, int]] = []
    if args.late_volume_ha > 0:
        target = LATE_YEARS[-1]
        chosen: list[int] = []
        taken: set[int] = set()
        added = 0.0
        for block, value in sorted(available(target, taken), key=lambda row: -row[1]):
            if adjacency.get(block, set()) & taken:
                continue
            taken.add(block)
            chosen.append(block)
            added += value
            if added >= args.late_volume_ha:
                break
        additions.extend((block, "CC", target) for block in chosen)
        print(f"added {len(chosen):,} blocks ({added:,.0f} ha) at year {target} for volume")

    if args.fb_blocks > 0:
        chosen = []
        taken = set()
        for block, _ in sorted(
            available(args.fb_year, taken),
            key=lambda row: -row[1],
        ):
            if adjacency.get(block, set()) & taken:
                continue
            taken.add(block)
            chosen.append(block)
            if len(chosen) >= args.fb_blocks:
                break
        additions.extend((block, "FB", args.fb_year) for block in chosen)
        print(f"added {len(chosen):,} fuel-break blocks at year {args.fb_year}")

    if additions:
        frame = pd.concat(
            [frame, pd.DataFrame(additions, columns=["block_id", "treatment", "offset"])],
            ignore_index=True,
        )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    frame[["block_id", "treatment", "offset"]].to_csv(args.out, index=False)

    early_area = sum(area.get(b, 0.0) for b in early_colour)
    print(f"blocks kept {len(frame):,} of {len(frame) + len(oversized) + len(dropped):,}")
    print(f"dropped oversized {len(oversized):,} | dropped to break odd cycles {len(dropped):,}")
    print(
        f"early cohort blocks {len(early_colour):,} ({early_area:,.0f} ha) at years {EARLY_YEARS}"
    )
    print(f"late cohort blocks {len(late_colour):,} at years {LATE_YEARS}")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
