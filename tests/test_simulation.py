"""Tests for the traffic simulation."""

from __future__ import annotations

from pathlib import Path

import pytest

from models import Connection, Network, Zone
from output import format_turns
from parser import parse_map
from pathfinder import plan_fleet
from reservations import Route, Step
from simulation import SimulationError, simulate
from tests.support import load_map, write_map

EASY_EXPECTED = (
    "D1-waypoint1\n"
    "D1-waypoint2 D2-waypoint1\n"
    "D1-goal D2-waypoint2\n"
    "D2-goal"
)

RESTRICTED_EXPECTED = (
    "D1-r-s\n"
    "D1-r D2-r-s\n"
    "D1-e D2-r\n"
    "D2-e"
)


def make_line_network(drones: int) -> Network:
    """Build a start-a-end line with a capacity-two middle zone."""
    network = Network(start="s", end="e", nb_drones=drones)
    network.add_zone(Zone("s", 0, 0, is_special=True))
    network.add_zone(Zone("a", 1, 0, max_drones=2))
    network.add_zone(Zone("e", 2, 0, is_special=True))
    network.add_connection(Connection("s", "a"))
    network.add_connection(Connection("a", "e"))
    return network


def test_easy01_exact_turns() -> None:
    """The easy linear map simulates the expected four turns."""
    network = load_map("easy", "01_linear_path.txt")
    routes = plan_fleet(network)
    turns = simulate(network, routes)
    assert [turn.number for turn in turns] == [1, 2, 3, 4]
    assert format_turns(turns) == EASY_EXPECTED


def test_restricted_map_exact_turns(tmp_path: Path) -> None:
    """A restricted transit shows the link on its own turn."""
    text = """\
    nb_drones: 2
    start_hub: s 0 0
    hub: r 1 0 [zone=restricted]
    end_hub: e 2 0
    connection: s-r
    connection: r-e
    """
    network = parse_map(str(write_map(tmp_path, text)))
    routes = plan_fleet(network)
    turns = simulate(network, routes)
    assert format_turns(turns) == RESTRICTED_EXPECTED


def test_link_capacity_overflow() -> None:
    """Two simultaneous normal moves overflow a capacity-one link."""
    network = make_line_network(2)
    step = (Step(0, zone="s"), Step(1, zone="a"), Step(2, zone="e"))
    routes = [Route(1, step), Route(2, step)]
    with pytest.raises(SimulationError, match="capacity"):
        simulate(network, routes)


def test_route_not_ending_at_end() -> None:
    """A route whose last step is not the end zone is rejected."""
    network = make_line_network(1)
    route = Route(1, (Step(0, zone="s"), Step(1, zone="a")))
    with pytest.raises(SimulationError, match="end"):
        simulate(network, [route])


def test_deadlock_detection() -> None:
    """Consecutive empty turns trigger the deadlock guard."""
    network = make_line_network(1)
    route = Route(
        1,
        (
            Step(0, zone="s"),
            Step(1, zone="s"),
            Step(2, zone="s"),
            Step(3, zone="a"),
            Step(4, zone="e"),
        ),
    )
    with pytest.raises(SimulationError, match="deadlock"):
        simulate(network, [route], max_idle_turns=1)


@pytest.mark.parametrize(
    "name",
    [
        "01_linear_path.txt",
        "02_simple_fork.txt",
        "03_basic_capacity.txt",
    ],
)
def test_all_easy_maps_have_four_turns(name: str) -> None:
    """Every easy map simulates to exactly four turns."""
    network = load_map("easy", name)
    routes = plan_fleet(network)
    turns = simulate(network, routes)
    assert len(turns) == 4
