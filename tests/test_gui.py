"""Tests for the optional graphical viewer and its CLI flag."""

from __future__ import annotations

import pytest

import fly_in
import gui
from graph import ensure_path
from models import Network
from output import format_turns
from pathfinder import plan_fleet
from simulation import Turn, simulate
from tests.support import ROOT, load_map

MAP_PATH = str(ROOT / "maps" / "easy" / "01_linear_path.txt")


def _pipeline() -> tuple[Network, list[Turn]]:
    """Load the easy map and return its network and simulated turns."""
    network = load_map("easy", "01_linear_path.txt")
    ensure_path(network)
    turns = simulate(network, plan_fleet(network))
    return network, turns


def test_main_gui_calls_runner(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """--gui runs the viewer once after the normal movement output."""
    calls: list[tuple[Network, list[Turn]]] = []

    def fake_runner(network: Network, turns: list[Turn]) -> None:
        calls.append((network, turns))

    monkeypatch.setattr(gui, "run_gui", fake_runner)
    expected_network, expected_turns = _pipeline()
    code = fly_in.main([MAP_PATH, "--gui"])
    out, err = capsys.readouterr()
    assert code == 0
    assert out == format_turns(expected_turns) + "\n"
    assert err == ""
    assert len(calls) == 1
    network, turns = calls[0]
    assert network == expected_network
    assert turns == expected_turns


def test_main_gui_error_returns_1(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A GUI failure is reported on stderr without a traceback."""

    def boom(network: Network, turns: list[Turn]) -> None:
        raise gui.GuiError("boom")

    monkeypatch.setattr(gui, "run_gui", boom)
    code = fly_in.main([MAP_PATH, "--gui"])
    out, err = capsys.readouterr()
    assert code == 1
    assert "Error: boom" in err
    assert out == format_turns(_pipeline()[1]) + "\n"


def test_parse_args_gui_flag() -> None:
    """The GUI flag parses once and rejects duplicates and unknowns."""
    assert fly_in._parse_args([MAP_PATH, "--gui"]) == (
        MAP_PATH,
        False,
        True,
    )
    assert fly_in._parse_args([MAP_PATH, "--gui", "--gui"]) is None
    assert fly_in._parse_args([MAP_PATH, "--bogus"]) is None


def _label_rects(
    positions: list[tuple[float, float]],
    sizes: list[tuple[float, float]],
) -> list[tuple[float, float, float, float]]:
    """Return the rectangles covered by the given label centres."""
    rects: list[tuple[float, float, float, float]] = []
    for (cx, cy), (width, height) in zip(positions, sizes):
        rects.append(
            (
                cx - width / 2.0,
                cy - height / 2.0,
                cx + width / 2.0,
                cy + height / 2.0,
            )
        )
    return rects


def _intersects(
    first: tuple[float, float, float, float],
    second: tuple[float, float, float, float],
) -> bool:
    """Return whether two rectangles share any area."""
    return not (
        first[2] <= second[0]
        or second[2] <= first[0]
        or first[3] <= second[1]
        or second[3] <= first[1]
    )


def test_place_labels_avoids_overlap() -> None:
    """Labels for very close zones never overlap each other."""
    anchors = [(500.0 + index * 8.0, 300.0) for index in range(8)]
    sizes = [(54.0, 13.0) for _ in anchors]
    positions = gui.place_labels(
        anchors, sizes, (0.0, 0.0, 1000.0, 700.0)
    )
    rects = _label_rects(positions, sizes)
    for first in range(len(rects)):
        for second in range(first + 1, len(rects)):
            assert not _intersects(rects[first], rects[second])


def test_place_labels_stay_inside_bounds() -> None:
    """Every label rectangle stays within the requested canvas area."""
    bounds = (0.0, 0.0, 1000.0, 700.0)
    anchors = [
        (10.0, 10.0),
        (990.0, 10.0),
        (10.0, 690.0),
        (990.0, 690.0),
        (500.0, 5.0),
        (500.0, 500.0),
    ]
    sizes = [(64.0, 13.0) for _ in anchors]
    positions = gui.place_labels(anchors, sizes, bounds)
    for rect in _label_rects(positions, sizes):
        assert rect[0] >= bounds[0]
        assert rect[1] >= bounds[1]
        assert rect[2] <= bounds[2]
        assert rect[3] <= bounds[3]


def test_place_labels_deterministic() -> None:
    """The same input always produces the same label positions."""
    anchors = [(120.0, 200.0), (124.0, 202.0), (300.0, 400.0)]
    sizes = [(48.0, 13.0), (60.0, 13.0), (42.0, 13.0)]
    bounds = (0.0, 0.0, 1000.0, 700.0)
    first = gui.place_labels(anchors, sizes, bounds)
    second = gui.place_labels(anchors, sizes, bounds)
    assert first == second
