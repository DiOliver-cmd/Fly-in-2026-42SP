"""Tests for the terminal renderer."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

from graph import ensure_path
from models import Network
from parser import parse_map
from pathfinder import plan_fleet
from renderer import render_turns
from simulation import Turn, simulate
from tests.support import load_map, write_map


def _pipeline(network: Network) -> list[Turn]:
    """Plan and simulate a network, returning its turns."""
    return simulate(network, plan_fleet(network))


def test_plain_render_has_no_ansi() -> None:
    """Plain rendering emits no escape sequences and shows key data."""
    network = load_map("easy", "01_linear_path.txt")
    turns = _pipeline(network)
    out = io.StringIO()
    render_turns(network, turns, stream=out, use_color=False)
    text = out.getvalue()
    assert "\x1b" not in text
    assert network.start in text
    assert network.end in text
    assert "Makespan:" in text
    assert str(len(turns)) in text


def test_forced_color_adds_ansi() -> None:
    """Forcing colour inserts ANSI escape sequences."""
    network = load_map("easy", "01_linear_path.txt")
    turns = _pipeline(network)
    out = io.StringIO()
    render_turns(network, turns, stream=out, use_color=True)
    assert "\x1b[" in out.getvalue()


def test_default_color_off_for_non_tty() -> None:
    """A non-tty stream disables colour when use_color is None."""
    network = load_map("easy", "01_linear_path.txt")
    turns = _pipeline(network)
    out = io.StringIO()
    render_turns(network, turns, stream=out, use_color=None)
    assert "\x1b" not in out.getvalue()


def test_render_is_deterministic() -> None:
    """The same inputs always produce identical coloured output."""
    network = load_map("easy", "01_linear_path.txt")
    turns = _pipeline(network)
    first = io.StringIO()
    second = io.StringIO()
    render_turns(network, turns, stream=first, use_color=True)
    render_turns(network, turns, stream=second, use_color=True)
    assert first.getvalue() == second.getvalue()


def test_unknown_color_is_deterministic(tmp_path: Path) -> None:
    """An unknown colour word maps stably to the same styled output."""
    text = """\
    nb_drones: 1
    start_hub: start 0 0 [color=zzz]
    hub: middle 1 0 [color=zzz]
    end_hub: goal 2 0 [color=zzz]
    connection: start-middle
    connection: middle-goal
    """
    network = parse_map(str(write_map(tmp_path, text)))
    turns = _pipeline(network)
    first = io.StringIO()
    second = io.StringIO()
    render_turns(network, turns, stream=first, use_color=True)
    render_turns(network, turns, stream=second, use_color=True)
    assert first.getvalue() == second.getvalue()
    assert "\x1b[" in first.getvalue()


def test_restricted_link_token(tmp_path: Path) -> None:
    """Restricted transits render a dashed arrow between both endpoints."""
    text = """\
    nb_drones: 1
    start_hub: alpha 0 0
    hub: bridge 1 0 [zone=restricted]
    end_hub: omega 2 0
    connection: alpha-bridge
    connection: bridge-omega
    """
    network = parse_map(str(write_map(tmp_path, text)))
    ensure_path(network)
    turns = _pipeline(network)
    out = io.StringIO()
    render_turns(network, turns, stream=out, use_color=False)
    rendered = out.getvalue()
    assert "⇢" in rendered
    assert "alpha" in rendered
    assert "bridge" in rendered


def test_render_never_writes_stdout(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Rendering to an explicit stream never touches standard output."""
    network = load_map("easy", "01_linear_path.txt")
    turns = _pipeline(network)
    render_turns(network, turns, stream=io.StringIO(), use_color=False)
    assert capsys.readouterr().out == ""


class _Broken(io.StringIO):
    """A stream whose write always fails like a closed pipe."""

    def write(self, s: str) -> int:
        """Raise a broken pipe error for every write attempt."""
        raise BrokenPipeError


def test_broken_stream_does_not_raise() -> None:
    """I/O errors from the target stream are swallowed."""
    network = load_map("easy", "01_linear_path.txt")
    turns = _pipeline(network)
    render_turns(network, turns, stream=_Broken(), use_color=True)


def test_default_stream_is_stderr(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Without a stream, rendering goes to stderr and never to stdout."""
    network = load_map("easy", "01_linear_path.txt")
    turns = _pipeline(network)
    buf = io.StringIO()
    monkeypatch.setattr(sys, "stderr", buf)
    render_turns(network, turns, use_color=False)
    assert "Makespan:" in buf.getvalue()
    assert capsys.readouterr().out == ""


def test_idle_turn_renders_marker() -> None:
    """A turn with no moves is rendered with an idle marker."""
    network = load_map("easy", "01_linear_path.txt")
    turns = [Turn(number=1, moves=())]
    out = io.StringIO()
    render_turns(network, turns, stream=out, use_color=False)
    assert "idle" in out.getvalue()


def test_empty_turns_makespan_zero() -> None:
    """Rendering no turns reports a makespan of zero without raising."""
    network = load_map("easy", "01_linear_path.txt")
    out = io.StringIO()
    render_turns(network, [], stream=out, use_color=False)
    text = out.getvalue()
    assert "Makespan:" in text
    assert "0" in text


class _NoIsatty(io.StringIO):
    """A stream whose isatty check raises an OSError."""

    def isatty(self) -> bool:
        """Raise an OSError to simulate an unreliable terminal check."""
        raise OSError("boom")


def test_isatty_error_disables_color() -> None:
    """An isatty failure falls back to plain output without raising."""
    network = load_map("easy", "01_linear_path.txt")
    turns = _pipeline(network)
    out = _NoIsatty()
    render_turns(network, turns, stream=out, use_color=None)
    assert "\x1b" not in out.getvalue()
