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
import itertools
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
    parser.add_argument(
        "--cohort-years",
        default=None,
        help="Comma-separated years to map colours onto, e.g. '0,5,9'. Colours must be at "
        "least the green-up interval apart. Defaults to 0, interval, 2*interval, ...",
    )
    parser.add_argument(
        "--exact",
        action="store_true",
        help="Colour each component exactly with a backtracking DSATUR instead of greedy, "
        "dropping only the components that need more colours than there are cohorts.",
    )
    parser.add_argument(
        "--isolated-year",
        type=int,
        default=None,
        help="Year for blocks with no touching scheduled neighbour. They constrain nothing, so "
        "placing them late removes them from the target-year state without breaking a rule.",
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    if args.cohort_years:
        cohort_years = [int(y) for y in args.cohort_years.split(",")]
        for earlier, later in itertools.pairwise(cohort_years):
            if later - earlier < args.min_green_up_years:
                raise SystemExit("cohort years are closer than the green-up interval")
        if cohort_years[-1] >= args.years:
            raise SystemExit("cohort years overflow the horizon")
    else:
        cohort_years = list(range(0, args.years, args.min_green_up_years))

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
    weights = {int(b): float(a) for b, a in area.items()}
    dropped: list[int] = []
    isolated: set[int] = set()
    if args.isolated_year is not None:
        isolated = {block for block, neighbours in adjacency.items() if not neighbours}
        if args.isolated_year >= args.years:
            raise SystemExit("isolated year is outside the horizon")
        adjacency = {b: n for b, n in adjacency.items() if b not in isolated}
    if args.exact:
        assignment, dropped = assign_exact(adjacency, len(cohort_years))
        if dropped:
            frame = frame[~frame["block_id"].astype(int).isin(dropped)].copy()
    else:
        assignment = colour(
            adjacency, len(cohort_years), args.seed, weight=weights if args.balance else None
        )
        if assignment is None:
            raise SystemExit("no colouring found; feasibility not established")
    used = len(set(assignment.values()))

    def year_of(block: int) -> int:
        if block in isolated:
            return args.isolated_year
        return cohort_years[assignment[block]]

    frame["offset"] = [year_of(int(block)) for block in frame["block_id"]]
    if int(frame["offset"].max()) >= args.years:
        raise SystemExit("colouring overflows the horizon")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    frame[["block_id", "treatment", "offset"]].to_csv(args.out, index=False)

    sizes = Counter(assignment.values())
    if isolated:
        print(f"isolated blocks sent to year {args.isolated_year}: {len(isolated):,}")
    print(f"blocks {len(assignment):,} | touching edges among them {edges:,}")
    print(f"colours used {used} of {len(cohort_years)} | cohort sizes {sorted(sizes.items())}")
    print(
        f"dropped oversized blocks {len(oversized) if args.drop_oversized else 0} of {len(oversized)}"
    )
    before_year_4 = sum(size for c, size in sizes.items() if cohort_years[c] <= 3)
    print(f"cohort years {cohort_years} | blocks disturbed by year 4: {before_year_4:,}")
    if dropped:
        print(f"dropped for want of a colour: {len(dropped):,} blocks")
    print(f"wrote {args.out}")


def components(adjacency: dict[int, set[int]]) -> list[list[int]]:
    """Return the connected components of the block graph, largest first."""
    seen: set[int] = set()
    found: list[list[int]] = []
    for start in adjacency:
        if start in seen:
            continue
        stack = [start]
        seen.add(start)
        block = []
        while stack:
            node = stack.pop()
            block.append(node)
            for neighbour in adjacency[node]:
                if neighbour not in seen:
                    seen.add(neighbour)
                    stack.append(neighbour)
        found.append(block)
    return sorted(found, key=len, reverse=True)


def _solve_component(nodes: list[int], adjacency: dict[int, set[int]], colours: int):
    """Colour one component exactly with at most ``colours`` colours, or return None."""
    inside = set(nodes)
    assignment: dict[int, int] = {}

    def search() -> bool:
        if len(assignment) == len(nodes):
            return True
        # DSATUR: pick the vertex with the most distinctly coloured neighbours.
        pick = None
        best = None
        for node in nodes:
            if node in assignment:
                continue
            used = {assignment[n] for n in adjacency[node] if n in inside and n in assignment}
            key = (len(used), sum(1 for n in adjacency[node] if n in inside))
            if best is None or key > best:
                pick, best = node, key
        used = {assignment[n] for n in adjacency[pick] if n in inside and n in assignment}
        for colour_index in range(colours):
            if colour_index in used:
                continue
            assignment[pick] = colour_index
            if search():
                return True
            del assignment[pick]
        return False

    return dict(assignment) if search() else None


def assign_exact(adjacency: dict[int, set[int]], colours: int) -> tuple[dict[int, int], list[int]]:
    """Colour every component with the fewest colours available, dropping what will not fit.

    Returns the colouring and the blocks that had to be dropped because their component needs
    more colours than the schedule has cohort years.
    """
    assignment: dict[int, int] = {}
    dropped: list[int] = []
    for component in components(adjacency):
        if len(component) == 1:
            assignment[component[0]] = 0
            continue
        for k in range(1, colours + 1):
            solved = _solve_component(component, adjacency, k)
            if solved is not None:
                assignment.update(solved)
                break
        else:
            dropped.extend(component)
    return assignment, dropped


if __name__ == "__main__":
    main()
