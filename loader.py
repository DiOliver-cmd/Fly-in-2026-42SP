"""Reusable loading pipeline: parse, validate, plan and simulate a map."""

from __future__ import annotations

from graph import ensure_path
from models import Network
from parser import parse_map
from pathfinder import plan_fleet
from simulation import Turn, simulate


def load_map(path: str) -> tuple[Network, list[Turn]]:
    """Parse a map file and return its network and simulated turns."""
    network = parse_map(path)
    ensure_path(network)
    routes = plan_fleet(network)
    turns = simulate(network, routes)
    return network, turns
