"""Regression tests for every official map."""

from __future__ import annotations

import pytest

from graph import ensure_path
from models import Network
from pathfinder import plan_fleet
from reservations import ReservationTable, Route
from simulation import simulate
from tests.support import load_map

OFFICIAL_MAPS: list[tuple[str, str, int]] = [
    ("challenger", "01_the_impossible_dream.txt", 43),
    ("easy", "01_linear_path.txt", 4),
    ("easy", "02_simple_fork.txt", 4),
    ("easy", "03_basic_capacity.txt", 4),
    ("hard", "01_maze_nightmare.txt", 13),
    ("hard", "02_capacity_hell.txt", 16),
    ("hard", "03_ultimate_challenge.txt", 26),
    ("medium", "01_dead_end_trap.txt", 8),
    ("medium", "02_circular_loop.txt", 10),
    ("medium", "03_priority_puzzle.txt", 6),
]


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
    ("folder", "name", "expected"),
    OFFICIAL_MAPS,
)
def test_official_map_regression(
    folder: str, name: str, expected: int
) -> None:
    """Each official map reaches its optimal makespan deterministically."""
    network = load_map(folder, name)
    ensure_path(network)
    routes = plan_fleet(network)
    again = plan_fleet(network)
    turns = simulate(network, routes)
    assert routes == again
    assert len(turns) == expected
    assert len(routes) == network.nb_drones
    assert all(turn.moves for turn in turns)
    assert_reservations_valid(network, routes)
