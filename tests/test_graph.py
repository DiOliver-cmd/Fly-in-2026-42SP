"""Tests for the reachability algorithms."""

from __future__ import annotations

from pathlib import Path

import pytest

from graph import NoPathError, ensure_path, has_path
from parser import parse_map
from tests.support import load_map, write_map


def test_connected_easy_map() -> None:
    """The easy linear map is connected from start to end."""
    network = load_map("easy", "01_linear_path.txt")
    assert has_path(network) is True


def test_disconnected_map(tmp_path: Path) -> None:
    """Two isolated hubs yield no path and a descriptive error."""
    text = """\
    nb_drones: 1
    start_hub: start 0 0
    end_hub: goal 1 0
    """
    network = parse_map(str(write_map(tmp_path, text)))
    assert has_path(network) is False
    with pytest.raises(NoPathError) as excinfo:
        ensure_path(network)
    assert str(excinfo.value) == "no path from 'start' to 'goal'"


def test_only_path_through_blocked(tmp_path: Path) -> None:
    """A route that must cross a blocked zone is not a path."""
    text = """\
    nb_drones: 1
    start_hub: start 0 0
    hub: wall 1 0 [zone=blocked]
    end_hub: goal 2 0
    connection: start-wall
    connection: wall-goal
    """
    network = parse_map(str(write_map(tmp_path, text)))
    assert has_path(network) is False


def test_direct_end(tmp_path: Path) -> None:
    """A single link between start and end is a valid path."""
    text = """\
    nb_drones: 1
    start_hub: start 0 0
    end_hub: goal 1 0
    connection: start-goal
    """
    network = parse_map(str(write_map(tmp_path, text)))
    assert has_path(network) is True
    ensure_path(network)
