"""Checks that pipeline objects are released between runs."""

from __future__ import annotations

import gc
import weakref

from graph import ensure_path
from models import Network
from pathfinder import plan_fleet
from reservations import Route
from simulation import Turn, simulate
from tests.support import load_map


def _run() -> tuple[Network, list[Route], list[Turn]]:
    """Run the pipeline once and return every produced object."""
    network = load_map("hard", "02_capacity_hell.txt")
    ensure_path(network)
    routes = plan_fleet(network)
    turns = simulate(network, routes)
    return network, routes, turns


def test_pipeline_objects_are_collectable() -> None:
    """No pipeline object survives after the caller drops references."""
    network, routes, turns = _run()
    network_ref = weakref.ref(network)
    route_refs = [weakref.ref(route) for route in routes]
    turn_refs = [weakref.ref(turn) for turn in turns]
    del network, routes, turns
    gc.collect()
    assert network_ref() is None
    assert all(ref() is None for ref in route_refs)
    assert all(ref() is None for ref in turn_refs)


def _tracked_counts() -> dict[str, int]:
    """Count live Fly-In objects after a collection pass."""
    gc.collect()
    objects = gc.get_objects()
    tracked = (Network, Route, Turn)
    return {
        cls.__name__: sum(
            1 for obj in objects if isinstance(obj, cls)
        )
        for cls in tracked
    }


def test_repeated_runs_do_not_accumulate() -> None:
    """Repeated pipeline runs do not leave Fly-In objects behind."""
    for _ in range(3):
        _run()
    baseline = _tracked_counts()
    for _ in range(10):
        _run()
    after = _tracked_counts()
    assert after == baseline
