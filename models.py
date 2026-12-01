"""Domain models: zones, connections, drones and network."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ZoneType(Enum):
    """Type of a zone, describing its traversal cost."""

    NORMAL = "normal"
    PRIORITY = "priority"
    RESTRICTED = "restricted"
    BLOCKED = "blocked"

    @property
    def cost(self) -> int | None:
        """Return the traversal cost, or None when the zone is blocked."""
        if self is ZoneType.RESTRICTED:
            return 2
        if self is ZoneType.BLOCKED:
            return None
        return 1


@dataclass
class Zone:
    """A map zone with coordinates and capacity metadata."""

    name: str
    x: int
    y: int
    zone_type: ZoneType = ZoneType.NORMAL
    color: str | None = None
    max_drones: int = 1
    is_special: bool = False

    @property
    def cost(self) -> int | None:
        """Return the traversal cost of this zone."""
        return self.zone_type.cost

    @property
    def capacity(self) -> int | None:
        """Return the drone capacity, or None for special zones."""
        if self.is_special:
            return None
        return self.max_drones


@dataclass(frozen=True)
class Connection:
    """A bidirectional link between two zones."""

    a: str
    b: str
    max_link_capacity: int = 1

    @property
    def key(self) -> tuple[str, str]:
        """Return the canonical, order-independent key of the link."""
        a, b = sorted((self.a, self.b))
        return (a, b)


@dataclass
class Drone:
    """A drone moving through the network."""

    id: int
    zone: str
    in_transit: bool = False
    route: list[str] = field(default_factory=list)
    step: int = 0


@dataclass
class Network:
    """The full network: zones, connections and adjacency."""

    zones: dict[str, Zone] = field(default_factory=dict)
    connections: dict[tuple[str, str], Connection] = field(
        default_factory=dict
    )
    adjacency: dict[str, list[str]] = field(default_factory=dict)
    start: str = ""
    end: str = ""
    nb_drones: int = 0

    def add_zone(self, zone: Zone) -> None:
        """Register a zone and make sure it has an adjacency entry."""
        self.zones[zone.name] = zone
        self.adjacency.setdefault(zone.name, [])

    def add_connection(self, connection: Connection) -> None:
        """Register a connection and update adjacency both ways."""
        self.connections[connection.key] = connection
        if connection.b not in self.adjacency.setdefault(connection.a, []):
            self.adjacency[connection.a].append(connection.b)
        if connection.a not in self.adjacency.setdefault(connection.b, []):
            self.adjacency[connection.b].append(connection.a)

    def neighbors(self, zone: str) -> list[str]:
        """Return a copy of the neighbors of a zone."""
        return list(self.adjacency.get(zone, []))
