"""Check that every runtime path the documents cite is either bundled or explicitly excluded.

The evidence bundle's completeness has to be *derived*, not remembered: an exclusion list written
from memory missed runs the convergence record still cites. This walks the documents, extracts
every ``runtime/ws4/...`` reference, classifies it as a run, a dataset or an artefact, and
compares it with what ``package_evidence.py`` bundles and what ``HANDOFF.md`` declares out of
scope. Anything in neither is a gap, and the check exits non-zero.

Usage::

    python scripts/check_bundle_coverage.py --runtime runtime/ws4
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from package_evidence import ARTIFACTS, DATASETS, RUNS

DOCS = ["HANDOFF.md", *sorted(str(p) for p in Path("planning").glob("*.md"))]
PATTERN = re.compile(r"runtime/ws4/([A-Za-z0-9_.-]+)")
EXCLUSION_HEADING = "Not in the bundle, and why"


def cited(runtime: Path) -> dict[str, set[str]]:
    """Return each cited runtime entry mapped to the documents that cite it."""
    found: dict[str, set[str]] = {}
    for doc in DOCS:
        path = Path(doc)
        if not path.is_file():
            continue
        for name in PATTERN.findall(path.read_text()):
            found.setdefault(name, set()).add(doc)
    return found


def kind(runtime: Path, name: str) -> str:
    """Classify a cited entry by what exists on disk."""
    path = runtime / name
    if path.is_file():
        return "artifact"
    if not path.is_dir():
        return "missing"
    if (path / "trace.jsonl").is_file() or any(path.glob("chunk-*")):
        return "run"
    return "dataset"


def declared_exclusions() -> set[str]:
    """Return the names HANDOFF.md declares out of scope."""
    text = Path("HANDOFF.md").read_text()
    if EXCLUSION_HEADING not in text:
        return set()
    block = text.split(EXCLUSION_HEADING, 1)[1].split("\n## ", 1)[0]
    block = block.split("\n**Verified in a clean clone", 1)[0]
    return set(re.findall(r"`([A-Za-z0-9_.-]+)`", block))


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=Path("runtime/ws4"))
    args = parser.parse_args()

    bundled_runs = {source for _, source, _, _ in RUNS}
    bundled_data = {source for _, source, _ in DATASETS}
    bundled_artifacts = {source for _, source, _ in ARTIFACTS}
    excluded = declared_exclusions()

    gaps: list[tuple[str, str, str]] = []
    rows: list[tuple[str, str, str, str]] = []
    for name, docs in sorted(cited(args.runtime).items()):
        what = kind(args.runtime, name)
        if what == "run":
            status = (
                "bundled" if name in bundled_runs else "excluded" if name in excluded else "GAP"
            )
        elif what == "dataset":
            status = (
                "bundled" if name in bundled_data else "excluded" if name in excluded else "GAP"
            )
        elif what == "artifact":
            status = (
                "bundled"
                if name in bundled_artifacts
                else "excluded"
                if name in excluded
                else "GAP"
            )
        else:
            status = "not on disk"
        rows.append((name, what, status, ", ".join(sorted(docs))[:70]))
        if status == "GAP":
            gaps.append((name, what, ", ".join(sorted(docs))))

    width = max(len(row[0]) for row in rows)
    for name, what, status, docs in rows:
        print(f"{name:<{width}}  {what:<9} {status:<9} {docs}")
    print()
    print(f"cited entries {len(rows)} | gaps {len(gaps)}")
    if gaps:
        for name, what, docs in gaps:
            print(f"  GAP: {name} ({what}) cited by {docs}")
        sys.exit(1)


if __name__ == "__main__":
    main()
