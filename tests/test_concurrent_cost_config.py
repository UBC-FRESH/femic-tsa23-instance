"""Guard the concurrent least-cost objective against the free-clearcut hole.

Clearcuts carry no cost account in this model and reset stand age, so a schedule with a
harvest *floor* only can meet an HFI bound by clearcutting without limit. The concurrent
cost config therefore bands harvest on both sides. This test keeps that band in place: it
fails if the ceiling disappears, if the ceiling drifts far enough above the floor that free
clearcutting could substitute for paid mitigation, or if the cost accounts stop being
minimised.

The threshold below is the measured one: the decomposition priced clearcutting at 0.0375 pp
of HFI reduction per million cubic metres, so a 2% band can contribute at most ~0.0075 pp,
about 1% of a 0.66 pp target.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

CONFIG = Path(__file__).resolve().parents[1] / "config/hfi_cost_with_harvest.yaml"
YIELD = "product.Yield.managed.Total"
COSTS = (
    "product.FuelBreakCost",
    "product.FuelTreatmentCost",
    "product.SurfaceFuelCost",
)


def load_targets(path: Path = CONFIG) -> list[dict[str, Any]]:
    """Load the objective's target list."""
    document = yaml.safe_load(path.read_text())
    return document["targets"]


def yield_targets(targets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return the targets that constrain harvested volume."""
    return [target for target in targets if target["account"] == YIELD]


def test_harvest_is_banded_not_floored() -> None:
    """Harvest must have both a floor and a ceiling."""
    targets = yield_targets(load_targets())
    floors = [t for t in targets if t.get("minimum") is not None]
    ceilings = [t for t in targets if t.get("maximum") is not None]
    assert len(floors) == 1, "expected exactly one harvest floor"
    assert len(ceilings) == 1, "expected exactly one harvest ceiling"
    assert floors[0]["minimum"] == pytest.approx(10_000_000.0)


def test_ceiling_cannot_substitute_for_mitigation() -> None:
    """The headroom above the floor must stay too small to buy the target for free."""
    targets = yield_targets(load_targets())
    floor = next(t["minimum"] for t in targets if t.get("minimum") is not None)
    ceiling = next(t["maximum"] for t in targets if t.get("maximum") is not None)
    assert ceiling > floor
    headroom = (ceiling - floor) / floor
    # 0.0375 pp per million m3 at the 10M floor -> headroom worth ~0.0075 pp at 2%.
    assert headroom <= 0.02, f"harvest headroom {headroom:.3%} is too large"


def test_both_bands_are_near_hard() -> None:
    """A band that can be traded away for spend is not a band."""
    for target in yield_targets(load_targets()):
        assert target["max_weight"] >= 1e5


def test_spend_is_minimised_at_unit_weight() -> None:
    """Every cost account must appear with weight 1, so a dollar costs one unit."""
    targets = load_targets()
    for account in COSTS:
        matching = [t for t in targets if t["account"] == account]
        assert matching, f"{account} is not in the objective, so it would be free"
        assert matching[0]["maximum"] == pytest.approx(0.0)
        assert matching[0]["max_weight"] == pytest.approx(1.0)


def test_fire_bounds_are_present_and_near_hard() -> None:
    """The two fire obligations must survive any edit to this file."""
    targets = {t["account"]: t for t in load_targets()}
    for account in ("feature.HeadFireIntensity", "feature.FuelHazard"):
        assert account in targets, f"{account} missing"
        assert targets[account]["maximum"] is not None
        assert targets[account]["max_weight"] >= 1e5
