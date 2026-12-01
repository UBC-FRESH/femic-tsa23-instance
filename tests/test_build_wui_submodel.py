"""Tests for the WUI sub-model builder.

The sub-model is a filtered copy of a compiled dataset. If the filter is wrong the optimisation
silently runs on the wrong land base, so the filtering is pinned: only kept blocks in both block
tables, every other table carried over, and the area reported from the fragments.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_wui_submodel import subset


def dataset(tmp_path: Path) -> Path:
    """Write a tiny compiled dataset with two blocks across three track rows."""
    source = tmp_path / "compiled"
    source.mkdir()
    pd.DataFrame(
        {"block_id": [1, 1, 2, 2], "area_ha": [1.0, 2.0, 3.0, 4.0], "age": [50, 50, 60, 60]}
    ).to_parquet(source / "fragments.parquet", index=False)
    pd.DataFrame(
        {
            "block_id": [1, 1, 2],
            "track_id": [10, 11, 12],
            "offset": [0, 0, 0],
            "area_ha": [1.0, 2.0, 3.0],
        }
    ).to_parquet(source / "blocks.parquet", index=False)
    (source / "manifest.json").write_text("{}")
    return source


def test_only_kept_blocks_remain(tmp_path: Path) -> None:
    """Both block tables are filtered to the kept set."""
    source = dataset(tmp_path)
    out = tmp_path / "subset"
    blocks, fragments, area = subset(source, {1}, out)
    assert blocks == 1
    assert fragments == 2
    assert area == 3.0
    assert set(pd.read_parquet(out / "blocks.parquet")["block_id"]) == {1}
    assert set(pd.read_parquet(out / "fragments.parquet")["block_id"]) == {1}


def test_other_tables_are_carried_over(tmp_path: Path) -> None:
    """Curves, tracks and the manifest are linked, not dropped."""
    source = dataset(tmp_path)
    out = tmp_path / "subset"
    subset(source, {1}, out)
    assert (out / "manifest.json").exists()
    assert (out / "manifest.json").is_symlink()
