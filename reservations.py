"""Per-turn zone and link reservations for planned routes."""

from __future__ import annotations

from dataclasses import dataclass, field

from models import Network, link_key


@dataclass(frozen=True)
class Step:
    """A single timed event: occupying a zone or traversing a link."""

    turn: int
    zone: str | None = None
    link: tuple[str, str] | None = None

    def __post_init__(self) -> None:
        """Ensure exactly one of zone or link is set."""
        if (self.zone is None) == (self.link is None):
            raise ValueError("exactly one of zone or link must be set")


@dataclass(frozen=True)
class Route:
    """The ordered steps taken by one drone."""

    drone_id: int
    steps: tuple[Step, ...]

    @property
    def arrival_turn(self) -> int:
        """Return the turn of the last step, or 0 for an empty route."""
        if not self.steps:
            return 0
        return self.steps[-1].turn


@dataclass
class ReservationTable:
    """Tracks occupied zones and links for every turn."""

    network: Network
    zone_use: dict[tuple[str, int], int] = field(default_factory=dict)
    link_use: dict[tuple[tuple[str, str], int], int] = field(
        default_factory=dict
    )

    def can_use_zone(self, zone: str, turn: int) -> bool:
        """Return True when a zone has free capacity at the given turn."""
        if zone == self.network.start or zone == self.network.end:
            return True
        capacity = self.network.zones[zone].capacity
        if capacity is None:
            return True
        return self.zone_use.get((zone, turn), 0) < capacity

    def can_use_link(self, link: tuple[str, str], turn: int) -> bool:
        """Return True when a link is known and has free capacity."""
        key = link_key(link[0], link[1])
        connection = self.network.connections.get(key)
        if connection is None:
            return False
        return (
            self.link_use.get((key, turn), 0)
            < connection.max_link_capacity
        )

    def reserve_step(self, step: Step) -> None:
        """Record the zone or link used by a single step."""
        if step.zone is not None:
            if step.zone in (self.network.start, self.network.end):
                return
            zone_key = (step.zone, step.turn)
            self.zone_use[zone_key] = (
                self.zone_use.get(zone_key, 0) + 1
            )
            return
        if step.link is not None:
            key = link_key(step.link[0], step.link[1])
            entry = (key, step.turn)
            self.link_use[entry] = (
                self.link_use.get(entry, 0) + 1
            )

    def reserve_route(self, route: Route) -> None:
        """Reserve every step and the links used by normal moves."""
        previous: Step | None = None
        for step in route.steps:
            self.reserve_step(step)
            if (
                previous is not None
                and previous.zone is not None
                and step.zone is not None
                and step.turn == previous.turn + 1
                and step.zone != previous.zone
            ):
                key = link_key(previous.zone, step.zone)
                entry = (key, step.turn)
                self.link_use[entry] = (
                    self.link_use.get(entry, 0) + 1
                )
            previous = step
