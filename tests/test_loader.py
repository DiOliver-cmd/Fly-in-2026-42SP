"""Tests for the reusable map loading pipeline."""

from __future__ import annotations

from pathlib import Path

import pytest

from graph import NoPathError, ensure_path
from loader import load_map
from parser import parse_map
from pathfinder import plan_fleet
from simulation import simulate
from tests.support import MAPS, write_map


def test_load_map_matches_direct_pipeline() -> None:
    """load_map returns the same network and turns as the direct pipeline."""
    path = str(MAPS / "easy" / "01_linear_path.txt")
    network, turns = load_map(path)
    expected_network = parse_map(path)
    ensure_path(expected_network)
    routes = plan_fleet(expected_network)
    expected_turns = simulate(expected_network, routes)
    assert network == expected_network
    assert turns == expected_turns


def test_load_map_is_silent(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """load_map writes nothing to stdout or stderr."""
    path = str(MAPS / "easy" / "01_linear_path.txt")
    load_map(path)
    out, err = capsys.readouterr()
    assert out == ""
    assert err == ""


def test_load_map_missing_file(tmp_path: Path) -> None:
    """A nonexistent map raises FileNotFoundError."""
    missing = str(tmp_path / "does_not_exist.txt")
    with pytest.raises(FileNotFoundError):
        load_map(missing)


def test_load_map_disconnected(tmp_path: Path) -> None:
    """A map whose start and end are not connected raises NoPathError."""
    text = """\
    nb_drones: 1
    start_hub: start 0 0
    end_hub: goal 1 0
    """
    path = write_map(tmp_path, text)
    with pytest.raises(NoPathError):
        load_map(str(path))
