"""Tests for the command-line entry point."""

from __future__ import annotations

from pathlib import Path

import pytest

import fly_in
from tests.support import ROOT, write_map

EASY_MAP = str(ROOT / "maps" / "easy" / "01_linear_path.txt")

EASY_EXPECTED = (
    "D1-waypoint1\n"
    "D1-waypoint2 D2-waypoint1\n"
    "D1-goal D2-waypoint2\n"
    "D2-goal\n"
)


def test_main_easy_map(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A valid map prints the movement lines and exits with zero."""
    code = fly_in.main([EASY_MAP])
    out, err = capsys.readouterr()
    assert code == 0
    assert out == EASY_EXPECTED
    assert err == ""


def test_main_missing_argument(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """No arguments prints usage to stderr."""
    code = fly_in.main([])
    out, err = capsys.readouterr()
    assert code == 1
    assert out == ""
    assert "usage" in err


def test_main_file_not_found(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A missing map file reports a clear error."""
    code = fly_in.main(["maps/does_not_exist.txt"])
    out, err = capsys.readouterr()
    assert code == 1
    assert out == ""
    assert "not found" in err


def test_main_invalid_map(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A malformed map reports the parser line."""
    path = write_map(tmp_path, "this is not a map\n")
    code = fly_in.main([str(path)])
    out, err = capsys.readouterr()
    assert code == 1
    assert out == ""
    assert "line" in err


def test_main_disconnected_map(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A disconnected map reports the missing path."""
    text = """\
    nb_drones: 1
    start_hub: start 0 0
    end_hub: goal 1 0
    """
    path = write_map(tmp_path, text)
    code = fly_in.main([str(path)])
    out, err = capsys.readouterr()
    assert code == 1
    assert out == ""
    assert "no path" in err


def test_main_keyboard_interrupt(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An interrupt is reported with exit code 130."""

    def interrupt(path: str) -> None:
        """Simulate a keyboard interrupt while loading a map."""
        raise KeyboardInterrupt

    monkeypatch.setattr(fly_in, "load_map", interrupt)
    code = fly_in.main(["anything"])
    out, err = capsys.readouterr()
    assert code == 130
    assert out == ""
    assert "Interrupted" in err
