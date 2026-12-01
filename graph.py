"""Custom graph and reachability algorithms (BFS)."""

from __future__ import annotations

from collections import deque

from models import Network, ZoneType


class NoPathError(Exception):
    """Raised when no path exists between the start and end zones."""


def has_path(network: Network) -> bool:
    """Return True when the end zone is reachable from the start zone.

    Blocked zones are ignored during the breadth-first search. When the
    start zone itself is blocked, no traversal is possible.
    """
    start = network.zones.get(network.start)
    if start is None or start.zone_type is ZoneType.BLOCKED:
        return False
    if network.start == network.end:
        return True

    visited: set[str] = {network.start}
    queue: deque[str] = deque([network.start])
    while queue:
        zone = queue.popleft()
        for neighbor in network.neighbors(zone):
            if neighbor in visited:
                continue
            candidate = network.zones.get(neighbor)
            if candidate is None:
                continue
            if candidate.zone_type is ZoneType.BLOCKED:
                continue
            if neighbor == network.end:
                return True
            visited.add(neighbor)
            queue.append(neighbor)
    return False


def ensure_path(network: Network) -> None:
    """Raise NoPathError when the network has no valid start-to-end path."""
    if not has_path(network):
        raise NoPathError(
            f"no path from '{network.start}' to '{network.end}'"
        )
