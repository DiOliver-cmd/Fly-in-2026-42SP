"""Entry point for the Fly-In simulator."""

from __future__ import annotations

import sys

import gui
from graph import NoPathError, ensure_path
from output import format_turns
from parser import ParseError, parse_map
from pathfinder import PlanningError, plan_fleet
from renderer import render_turns
from simulation import SimulationError, simulate

_USAGE = "usage: fly_in.py <map> [--render] [--gui]"


def _parse_args(argv: list[str]) -> tuple[str, bool, bool] | None:
    """Parse the map path and optional --render/--gui flags."""
    path: str | None = None
    force_render = False
    use_gui = False
    for arg in argv:
        if arg == "--render":
            if force_render:
                return None
            force_render = True
        elif arg == "--gui":
            if use_gui:
                return None
            use_gui = True
        elif arg.startswith("-"):
            return None
        elif path is None:
            path = arg
        else:
            return None
    if path is None:
        return None
    return path, force_render, use_gui


def _stderr_is_tty() -> bool:
    """Return whether standard error is an interactive terminal."""
    try:
        return sys.stderr.isatty()
    except (OSError, ValueError):
        return False


def main(argv: list[str]) -> int:
    """Run the simulator for a single map path and return an exit code."""
    parsed = _parse_args(argv)
    if parsed is None:
        print(_USAGE, file=sys.stderr)
        return 1
    path, force_render, use_gui = parsed
    try:
        network = parse_map(path)
        ensure_path(network)
        routes = plan_fleet(network)
        turns = simulate(network, routes)
        print(format_turns(turns))
        sys.stdout.flush()
        if use_gui:
            gui.run_gui(network, turns)
        if force_render:
            render_turns(network, turns, use_color=True)
        elif _stderr_is_tty():
            render_turns(network, turns)
    except FileNotFoundError:
        print(f"Error: file not found: {path}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted", file=sys.stderr)
        return 130
    except (
        OSError,
        ParseError,
        NoPathError,
        PlanningError,
        SimulationError,
        gui.GuiError,
    ) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
