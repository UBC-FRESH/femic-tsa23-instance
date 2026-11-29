"""Construct a spatially feasible re-timing of an existing schedule.

A local search that cannot close the spatial rules says nothing about whether they can be
satisfied. This script tests feasibility constructively: it keeps the block set and the
treatments of a schedule, and only changes *when* each block is disturbed, so that

* no two touching blocks are disturbed within ``--min-green-up-years`` (a proper colouring of
  the touching-block graph, with colour ``c`` mapped to year ``c * gap``), and
* every opening in a year is small, because touching blocks are never in the same year.

Green-up therefore becomes a graph-colouring problem. With a 10-year horizon and a 3-year
interval, four colours map onto years 0, 3, 6 and 9, which is why the witness fits inside the
horizon as long as four colours suffice.

A block that is individually larger than the opening cap cannot be made compliant by
re-timing at all, so those blocks are reported separately and can be dropped with
``--drop-oversized``.

Usage::

    python scripts/spatial_witness.py \
        --schedule runtime/ws4/cost_harvest2/chunk-12/schedule.csv \
        --topology runtime/ws4/topology_tsa23_touching.csv \
        --fragments runtime/ws4/compiled_hfi_v4/fragments.parquet \
        --max-opening-ha 40 --min-green-up-years 3 --seed 42 \
        --out runtime/ws4/witness_schedule.csv
"""

from __future__ import annotations

import argparse
import random
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd


def build_graph(schedule: pd.DataFrame, topology: Path) -> tuple[dict[int, set[int]], int]:
    """Return the adjacency of the scheduled blocks and the number of dropped edges."""
    blocks = {int(block) for block in schedule["block_id"]}
    frame = pd.read_csv(topology)
    # Blocks with no touching neighbour must still be coloured, so seed every block.
    adjacency: dict[int, set[int]] = defaultdict(set, {block: set() for block in blocks})
    kept = 0
    for source, target in zip(frame["src_block"], frame["dst_block"]):
        source, target = int(source), int(target)
        if source in blocks and target in blocks:
            adjacency[source].add(target)
            adjacency[target].add(source)
            kept += 1
    return adjacency, kept


def colour(
    adjacency: dict[int, set[int]],
    colours: int,
    seed: int,
    restarts: int = 200,
    weight: dict[int, float] | None = None,
) -> dict[int, int] | None:
    """Greedily colour the graph, retrying with different tie-break orders.

    When ``weight`` is given, the lightest available colour under an equal-area quota is
    preferred, which spreads the disturbance across the horizon instead of piling almost all
    of it into the first colour. Without it, greedy colouring puts nearly every block in
    colour 0, which is legal but front-loads the harvest.

    Returns the colouring, or ``None`` when no attempt fits in ``colours`` classes. Greedy
    failure is not proof of infeasibility; it only means this heuristic did not find one.
    """
    nodes = sorted(adjacency)
    rng = random.Random(seed)
    best: dict[int, int] | None = None
    for _ in range(restarts):
        order = sorted(nodes, key=lambda node: (-len(adjacency[node]), rng.random()))
        assignment: dict[int, int] = {}
        quota = (sum(weight.values()) / colours) if weight else None
        load = [0.0] * colours
        for node in order:
            used = {assignment[n] for n in adjacency[node] if n in assignment}
            available = [c for c in range(colours) if c not in used]
            if not available:
                break
            if quota is None:
                choice = available[0]
            else:
                # Prefer the lightest class that is still under its share of the area.
                under = [c for c in available if load[c] < quota]
                choice = min(under or available, key=lambda c: load[c])
                load[choice] += weight.get(node, 0.0)
            assignment[node] = choice
        if len(assignment) == len(nodes):
            best = assignment
            break
    return best


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schedule", type=Path, required=True)
    parser.add_argument("--topology", type=Path, required=True)
    parser.add_argument("--fragments", type=Path, required=True)
    parser.add_argument("--max-opening-ha", type=float, default=40.0)
    parser.add_argument("--min-green-up-years", type=int, default=3)
    parser.add_argument("--years", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--balance",
        action="store_true",
        help="Spread the cohorts evenly by area instead of filling the first colour.",
    )
    parser.add_argument(
        "--drop-oversized",
        action="store_true",
        help="Drop blocks whose own area exceeds the opening cap, since re-timing cannot fix them.",
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    frame = pd.read_csv(args.schedule)
    fragments = pd.read_parquet(args.fragments)
    area = fragments.groupby("block_id")["area_ha"].sum()
    area = {int(block): float(value) for block, value in area.items()}

    oversized = {
        int(block) for block in frame["block_id"] if area.get(int(block), 0.0) > args.max_opening_ha
    }
    if args.drop_oversized and oversized:
        frame = frame[~frame["block_id"].astype(int).isin(oversized)].copy()

    adjacency, edges = build_graph(frame, args.topology)
    # A colour maps to a year; the interval is the gap that keeps touching blocks apart.
    colours = args.years // args.min_green_up_years + 1
    weights = {int(b): float(a) for b, a in area.items()}
    assignment = colour(adjacency, colours, args.seed, weight=weights if args.balance else None)
    if assignment is None:
        raise SystemExit(f"no colouring found with {colours} colours; feasibility not established")
    used = len(set(assignment.values()))

    frame["offset"] = [
        assignment[int(block)] * args.min_green_up_years for block in frame["block_id"]
    ]
    if int(frame["offset"].max()) >= args.years:
        raise SystemExit("colouring overflows the horizon")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    frame[["block_id", "treatment", "offset"]].to_csv(args.out, index=False)

    sizes = Counter(assignment.values())
    print(f"blocks {len(assignment):,} | touching edges among them {edges:,}")
    print(f"colours used {used} of {colours} | cohort sizes {sorted(sizes.items())}")
    print(
        f"dropped oversized blocks {len(oversized) if args.drop_oversized else 0} of {len(oversized)}"
    )
    print(f"blocks disturbed by year 4: {sum(size for c, size in sizes.items() if 3 * c <= 3):,}")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
