"""Entry point for the Fly-In simulator."""

from __future__ import annotations

import sys

from graph import NoPathError, ensure_path
from output import format_turns
from parser import ParseError, parse_map
from pathfinder import PlanningError, plan_fleet
from simulation import SimulationError, simulate


def main(argv: list[str]) -> int:
    """Run the simulator for a single map path and return an exit code."""
    if len(argv) != 1:
        print("usage: fly_in.py <map>", file=sys.stderr)
        return 1
    path = argv[0]
    try:
        network = parse_map(path)
        ensure_path(network)
        routes = plan_fleet(network)
        turns = simulate(network, routes)
        print(format_turns(turns))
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
    ) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
