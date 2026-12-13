"""Package the runtime evidence the documents cite into a portable, verifiable bundle.

``runtime/`` is gitignored, so every figure in ``HANDOFF.md`` and the planning documents points at
a run directory that exists on one machine. This script curates that evidence — the datasets the
runs need, the runs themselves reduced to their final chunk, and the small measured artefacts —
writes a manifest that maps each documented claim to its files, and produces a checksummed
archive that anyone can extract into a clean clone.

Curation, not dumping: intermediate chunks and per-iteration telemetry are dropped. A run's final
chunk keeps its schedule, both report tables, the summary, the constraint report and the
simulation outputs, which is what a reviewer needs to check a number.

Usage::

    python scripts/package_evidence.py --runtime runtime/ws4 --out /tmp/evidence.tar.gz
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tarfile
from pathlib import Path

# (label, path under the runtime root, final chunk, what it evidences)
RUNS = [
    (
        "cost_all_years_minw",
        "cost_all_years_minw",
        "chunk-5",
        "headline least-cost plan, $124,969,268",
    ),
    ("cost_hfi_baseline_minw", "cost_hfi_baseline_minw", "chunk-5", "HFI-slack test"),
    ("cost_all_years_softfloor_ab", "cost_all_years_softfloor_ab", "chunk-8", "floor-weight A/B"),
    ("headroom_0p005", "headroom_0p005_b", "chunk-5", "hazard ladder +0.5%"),
    ("headroom_0p01", "headroom_0p01_b", "chunk-5", "hazard ladder +1%"),
    ("headroom_0p02", "headroom_0p02_d", "chunk-12", "hazard ladder +2% (ceiling)"),
    ("headroom_0p04", "headroom_0p04", "chunk-12", "hazard ladder +4% (slack)"),
    ("wui_only", "wui_only_c", "chunk-8", "WUI-only programme, $6,881,326"),
    ("cost_harvest", "cost_harvest", "chunk-10", "first-pass least-cost stage behind the $23.25M figure"),
    ("conv_maxmit", "conv_maxmit", "chunk-4", "early convergence demo cited by the reproduce section"),
]
DATASETS = [
    ("compiled_hfi_v4", "compiled_hfi_v4", "dataset every figure is measured on"),
    ("compiled_hfi_wui", "compiled_hfi_wui", "WUI sub-model"),
    ("hfi_v3_baseline", "hfi_v3_baseline", "untreated baseline accounts"),
    ("topology_tsa23_touching", "topology_tsa23_touching.csv", "touching adjacency"),
    ("wui_buffers", "wui_buffers.geojson", "WUI human-interface buffers"),
    (
        "block_landscape_attributes",
        "block_landscape_attributes.csv",
        "LU, CCLUP, pine and mortality attributes",
    ),
]
ARTIFACTS = [
    ("hazard_response", "hazard_response.csv", "hazard response curve"),
    ("decomposition_by_year", "decomposition_by_year_final.csv", "per-year decomposition"),
    ("treatment_effect", "treatment_effect.csv", "treatment economics"),
    ("wui_audit", "wui_audit.csv", "WUI spend audit"),
    ("wui_matched", "wui_matched.csv", "matched-pair test"),
    ("interface_check", "interface_check.csv", "interface hazard under the plan"),
    ("wui_matched_strata", "wui_matched_strata.csv", "matched-pair strata"),
    ("topology_full", "topology_tsa23.csv", "full topology, proximal edges included"),
]
RUN_LEVEL = ("trace.jsonl", "result.json", "summary.json", "schedule.csv", "report_targets.csv")
CHUNK_KEEP = (
    "schedule.csv",
    "report_targets.csv",
    "report_accounts.csv",
    "summary.json",
    "constraint_report.json",
    "run_manifest.json",
    "report_provenance.json",
    "account_values.csv",
    "product_values.csv",
    "ending_inventory.csv",
    "data_quality.json",
    "dataset.json",
    "simulate",
    "simulate_harvest_only",
)


def sha256(path: Path) -> str:
    """Return a file's SHA-256."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def copy_tree(src: Path, dst: Path) -> list[Path]:
    """Copy a directory, returning the files written."""
    written: list[Path] = []
    for item in sorted(src.rglob("*")):
        target = dst / item.relative_to(src)
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            written.append(target)
    return written


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=Path("runtime/ws4"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stage", type=Path, default=None)
    args = parser.parse_args()

    stage = args.stage or args.out.with_suffix("")
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)

    manifest: list[dict[str, object]] = []
    for label, relative, purpose in DATASETS + ARTIFACTS:
        source = args.runtime / relative
        if not source.exists():
            manifest.append({"label": label, "missing": str(relative), "purpose": purpose})
            continue
        target = stage / label
        if source.is_dir():
            files = copy_tree(source, target)
        else:
            target.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target / source.name)
            files = [target / source.name]
        manifest.append(
            {
                "label": label,
                "kind": "dataset" if (args.runtime / relative).is_dir() else "artifact",
                "source": str(relative),
                "purpose": purpose,
                "files": [
                    {
                        "path": str(f.relative_to(stage)),
                        "bytes": f.stat().st_size,
                        "sha256": sha256(f),
                    }
                    for f in files
                ],
            }
        )

    for label, relative, chunk, purpose in RUNS:
        run = args.runtime / relative
        if not run.exists():
            manifest.append({"label": label, "missing": str(relative), "purpose": purpose})
            continue
        target = stage / label
        target.mkdir(parents=True, exist_ok=True)
        files: list[Path] = []
        for name in RUN_LEVEL:
            if (run / name).is_file():
                shutil.copy2(run / name, target / name)
                files.append(target / name)
        final = run / chunk
        if final.is_dir():
            for name in CHUNK_KEEP:
                source = final / name
                if not source.exists():
                    continue
                if source.is_dir():
                    files.extend(copy_tree(source, target / chunk / name))
                else:
                    (target / chunk).mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target / chunk / name)
                    files.append(target / chunk / name)
        manifest.append(
            {
                "label": label,
                "kind": "run",
                "source": str(relative),
                "final_chunk": chunk,
                "purpose": purpose,
                "files": [
                    {
                        "path": str(f.relative_to(stage)),
                        "bytes": f.stat().st_size,
                        "sha256": sha256(f),
                    }
                    for f in files
                ],
            }
        )

    (stage / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    lines = [
        "# TSA 23 fuel-mitigation evidence bundle",
        "",
        "Extract into a clone's `runtime/` so the archive root becomes `runtime/ws4/`:",
        "",
        "```bash",
        "tar -xzf evidence-<date>.tar.gz -C runtime/",
        "```",
        "",
        "Then the commands in `HANDOFF.md` run unchanged. Every file's SHA-256 is in",
        "`manifest.json`.",
        "",
        "| item | kind | evidences |",
        "| --- | --- | --- |",
    ]
    for item in manifest:
        kind = item.get("kind", "missing")
        lines.append(f"| `{item['label']}` | {kind} | {item['purpose']} |")
    (stage / "EVIDENCE.md").write_text("\n".join(lines) + "\n")
    missing = [item for item in manifest if "missing" in item]
    total = sum(f["bytes"] for item in manifest for f in item.get("files", []))
    print(f"staged {stage} | items {len(manifest)} | missing {len(missing)} | bytes {total:,}")
    for item in missing:
        print(f"  MISSING: {item['label']} ({item['missing']})")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    # The archive root is `ws4` so extraction into `runtime/` reproduces the layout the
    # scripts expect; a differently named root would silently break every documented command.
    with tarfile.open(args.out, "w:gz") as archive:
        archive.add(stage, arcname="ws4")
    print(f"archive {args.out} | {args.out.stat().st_size:,} bytes | sha256 {sha256(args.out)}")


if __name__ == "__main__":
    main()
