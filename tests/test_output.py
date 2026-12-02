"""Tests for output formatting."""

from __future__ import annotations

from pathlib import Path

from output import format_turns
from parser import parse_map
from pathfinder import plan_fleet
from simulation import Turn, simulate
from tests.support import load_map, write_map


def test_easy_formatting() -> None:
    """The easy linear map formats into the expected movement lines."""
    network = load_map("easy", "01_linear_path.txt")
    turns = simulate(network, plan_fleet(network))
    expected = (
        "D1-waypoint1\n"
        "D1-waypoint2 D2-waypoint1\n"
        "D1-goal D2-waypoint2\n"
        "D2-goal"
    )
    assert format_turns(turns) == expected


def test_restricted_formatting(tmp_path: Path) -> None:
    """Restricted links are printed with their canonical endpoints."""
    text = """\
    nb_drones: 2
    start_hub: s 0 0
    hub: r 1 0 [zone=restricted]
    end_hub: e 2 0
    connection: s-r
    connection: r-e
    """
    network = parse_map(str(write_map(tmp_path, text)))
    turns = simulate(network, plan_fleet(network))
    expected = (
        "D1-r-s\n"
        "D1-r D2-r-s\n"
        "D1-e D2-r\n"
        "D2-e"
    )
    assert format_turns(turns) == expected


def test_empty_turn_formatting() -> None:
    """A turn without moves becomes an empty line."""
    assert format_turns([Turn(1, ())]) == ""
