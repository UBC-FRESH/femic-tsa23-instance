"""Guard the harvest band as a hard constraint in the every-year objectives.

An earlier version of these configs carried ``max_weight: 1.0`` on the harvest floor, one
objective unit per cubic metre, while the fire bounds carried 1e5. The search then traded a
few cubic metres for a few dollars and reported schedules that were tens or hundreds of cubic
metres short of the published AAC. That is a weight mistake, not a granularity limit, and this
test makes it impossible to reintroduce silently.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

CONFIGS = (
    Path(__file__).resolve().parents[1] / "config/hfi_cost_with_harvest_all_years.yaml",
    Path(__file__).resolve().parents[1] / "config/hfi_cost_with_harvest_hfi_baseline.yaml",
)
YIELD = "product.Yield.managed.Total"
COSTS = (
    "product.FuelBreakCost",
    "product.FuelTreatmentCost",
    "product.SurfaceFuelCost",
)


def targets(path: Path) -> list[dict[str, Any]]:
    """Return the objective's target list."""
    return yaml.safe_load(path.read_text())["targets"]


@pytest.mark.parametrize("config", CONFIGS, ids=lambda p: p.name)
def test_harvest_band_is_hard(config: Path) -> None:
    """Both sides must be hard, and the floor needs ``min_weight`` to be hard at all.

    WS4 prices a floor violation with ``min_weight`` and a ceiling violation with
    ``max_weight``; both default to 1.0. Setting only ``max_weight`` leaves the floor soft, which
    is how the AAC came to be traded for dollars.
    """
    band = [t for t in targets(config) if t["account"] == YIELD]
    assert len(band) == 2, "expected a floor and a ceiling"
    floor = next(t for t in band if t.get("minimum") is not None)
    ceiling = next(t for t in band if t.get("maximum") is not None)
    assert floor["min_weight"] >= 1e5, "floor traded against dollars"
    assert ceiling["max_weight"] >= 1e5, "ceiling traded against dollars"


@pytest.mark.parametrize("config", CONFIGS, ids=lambda p: p.name)
def test_harvest_band_limits(config: Path) -> None:
    """The band is the published AAC for the decade, with the stated 1% headroom."""
    band = [t for t in targets(config) if t["account"] == YIELD]
    floor = next(t["minimum"] for t in band if t.get("minimum") is not None)
    ceiling = next(t["maximum"] for t in band if t.get("maximum") is not None)
    assert floor == pytest.approx(10_000_000.0)
    assert ceiling == pytest.approx(10_100_000.0)


@pytest.mark.parametrize("config", CONFIGS, ids=lambda p: p.name)
def test_cost_still_minimised(config: Path) -> None:
    """Hardening the band must not harden the cost accounts out of the objective."""
    listed = {t["account"]: t for t in targets(config)}
    for account in COSTS:
        assert account in listed, f"{account} would be free"
        assert listed[account]["max_weight"] == pytest.approx(1.0)
