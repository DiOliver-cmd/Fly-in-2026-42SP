"""Tests for the space-time pathfinder."""

from __future__ import annotations

from pathlib import Path

import pytest

from parser import parse_map
from pathfinder import PlanningError, find_route
from reservations import ReservationTable, Step
from tests.support import load_map, write_map


def test_easy_linear_route() -> None:
    """A single drone on the linear map follows the only path."""
    network = load_map("easy", "01_linear_path.txt")
    table = ReservationTable(network)
    route = find_route(network, 1, table, 100)
    assert route.drone_id == 1
    assert route.arrival_turn == 3
    assert route.steps == (
        Step(0, zone="start"),
        Step(1, zone="waypoint1"),
        Step(2, zone="waypoint2"),
        Step(3, zone="goal"),
    )


def test_restricted_transit_step(tmp_path: Path) -> None:
    """A restricted arrival costs two turns and emits a transit step."""
    text = """\
    nb_drones: 1
    start_hub: s 0 0
    end_hub: r 1 0 [zone=restricted]
    connection: s-r
    """
    network = parse_map(str(write_map(tmp_path, text)))
    table = ReservationTable(network)
    route = find_route(network, 1, table, 10)
    assert route.arrival_turn == 2
    assert route.steps == (
        Step(0, zone="s"),
        Step(1, link=("r", "s")),
        Step(2, zone="r"),
    )


def test_priority_tie_break(tmp_path: Path) -> None:
    """Of two equal-length paths, the priority one is chosen."""
    text = """\
    nb_drones: 1
    start_hub: s 0 0
    hub: p 1 0 [zone=priority]
    hub: n 1 1
    end_hub: e 2 0
    connection: s-p
    connection: p-e
    connection: s-n
    connection: n-e
    """
    network = parse_map(str(write_map(tmp_path, text)))
    table = ReservationTable(network)
    route = find_route(network, 1, table, 10)
    zones = [step.zone for step in route.steps if step.zone is not None]
    assert "p" in zones
    assert "n" not in zones
    assert route.arrival_turn == 2


def test_blocked_zone_avoidance(tmp_path: Path) -> None:
    """A blocked zone is never traversed when an open path exists."""
    text = """\
    nb_drones: 1
    start_hub: s 0 0
    hub: wall 1 0 [zone=blocked]
    hub: safe 1 1
    end_hub: e 2 0
    connection: s-wall
    connection: wall-e
    connection: s-safe
    connection: safe-e
    """
    network = parse_map(str(write_map(tmp_path, text)))
    table = ReservationTable(network)
    route = find_route(network, 1, table, 10)
    zones = [step.zone for step in route.steps if step.zone is not None]
    assert "wall" not in zones
    assert "safe" in zones


def test_horizon_too_small() -> None:
    """Too short a horizon makes planning impossible."""
    network = load_map("easy", "01_linear_path.txt")
    table = ReservationTable(network)
    with pytest.raises(PlanningError):
        find_route(network, 1, table, 2)
