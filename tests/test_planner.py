"""Tests for fleet planning."""

from __future__ import annotations

from pathlib import Path

import pytest

from graph import NoPathError
from models import Network
from parser import parse_map
from pathfinder import plan_fleet
from reservations import ReservationTable, Route
from tests.support import load_map, write_map


def makespan(routes: list[Route]) -> int:
    """Return the arrival turn of the last-finishing route."""
    return max((route.arrival_turn for route in routes), default=0)


def assert_reservations_valid(
    network: Network, routes: list[Route]
) -> None:
    """Replay routes and check every reservation respects a capacity."""
    table = ReservationTable(network)
    for route in routes:
        table.reserve_route(route)
    for (zone, _turn), count in table.zone_use.items():
        capacity = network.zones[zone].capacity
        assert capacity is not None
        assert count <= capacity
    for (link, _turn), count in table.link_use.items():
        connection = network.connections[link]
        assert count <= connection.max_link_capacity


@pytest.mark.parametrize(
    ("name", "drones"),
    [
        ("01_linear_path.txt", 2),
        ("02_simple_fork.txt", 4),
        ("03_basic_capacity.txt", 4),
    ],
)
def test_easy_maps_finish_in_four_turns(
    name: str, drones: int
) -> None:
    """Each easy map is fully planned with a makespan of four."""
    network = load_map("easy", name)
    routes = plan_fleet(network)
    assert len(routes) == drones
    assert makespan(routes) == 4
    assert_reservations_valid(network, routes)


def test_disconnected_fleet_raises(tmp_path: Path) -> None:
    """Planning a disconnected network propagates the path error."""
    text = """\
    nb_drones: 1
    start_hub: start 0 0
    end_hub: goal 1 0
    """
    network = parse_map(str(write_map(tmp_path, text)))
    with pytest.raises(NoPathError):
        plan_fleet(network)


def test_planning_is_deterministic() -> None:
    """Repeated planning on the same map yields identical routes."""
    network = load_map("easy", "02_simple_fork.txt")
    first = plan_fleet(network)
    second = plan_fleet(network)
    assert makespan(first) == makespan(second)
    assert first == second


def test_medium03_link_capacity() -> None:
    """Planned routes respect the merge_point-goal link capacity."""
    network = load_map("medium", "03_priority_puzzle.txt")
    routes = plan_fleet(network)
    assert len(routes) == network.nb_drones
    assert_reservations_valid(network, routes)
