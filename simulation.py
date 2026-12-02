"""Traffic simulation and validation of planned routes."""

from __future__ import annotations

from dataclasses import dataclass

from models import Network
from reservations import Route, Step


class SimulationError(Exception):
    """Raised when routes cannot be simulated safely."""


@dataclass(frozen=True)
class Move:
    """A visible move performed by one drone during a turn."""

    drone_id: int
    zone: str | None = None
    link: tuple[str, str] | None = None

    def __post_init__(self) -> None:
        """Ensure exactly one of zone or link is set."""
        if (self.zone is None) == (self.link is None):
            raise ValueError("exactly one of zone or link must be set")


@dataclass(frozen=True)
class Turn:
    """All visible moves that happen during one turn."""

    number: int
    moves: tuple[Move, ...]


def _canonical(link: tuple[str, str]) -> tuple[str, str]:
    """Return the order-independent key of a bidirectional link."""
    first, second = sorted(link)
    return (first, second)


def _other_endpoint(
    link: tuple[str, str], zone: str
) -> str:
    """Return the endpoint of a link opposite to the given zone."""
    first, second = link
    if zone == first:
        return second
    if zone == second:
        return first
    raise SimulationError(
        f"link '{first}-{second}' is not adjacent to '{zone}'"
    )


def _validate_normal_move(
    network: Network, source: str, target: str
) -> None:
    """Check that a one-turn move follows a valid connection."""
    zone = network.zones.get(target)
    if zone is None or zone.cost != 1:
        raise SimulationError(
            f"invalid move from '{source}' to '{target}'"
        )
    if target not in network.neighbors(source):
        raise SimulationError(
            f"'{source}' and '{target}' are not connected"
        )
    if _canonical((source, target)) not in network.connections:
        raise SimulationError(
            f"missing connection '{source}-{target}'"
        )


def _validate_link_departure(
    network: Network, source: str, link: tuple[str, str]
) -> None:
    """Check that a restricted link leaves a zone towards a cost-2 zone."""
    target = _other_endpoint(link, source)
    key = _canonical(link)
    if key not in network.connections:
        raise SimulationError(
            f"missing connection '{key[0]}-{key[1]}'"
        )
    zone = network.zones.get(target)
    if zone is None or zone.cost != 2:
        raise SimulationError(
            f"restricted link '{key[0]}-{key[1]}' must lead to "
            f"a restricted zone"
        )


def _validate_link_arrival(
    network: Network,
    link: tuple[str, str],
    source: str | None,
    target: str,
) -> None:
    """Check that a restricted arrival ends at the opposite endpoint."""
    if source is None:
        raise SimulationError("restricted arrival without a source zone")
    expected = _other_endpoint(link, source)
    if target != expected:
        raise SimulationError(
            f"restricted arrival '{target}' does not match link"
        )
    zone = network.zones.get(target)
    if zone is None or zone.cost != 2:
        raise SimulationError(
            f"restricted arrival '{target}' must be a restricted zone"
        )


def _validate_transition(
    network: Network,
    previous: Step,
    step: Step,
    source_zone: str | None,
) -> None:
    """Validate a single consecutive pair of steps in a route."""
    if previous.link is not None and step.link is not None:
        raise SimulationError("a link step cannot follow another link step")
    if previous.zone is not None and step.zone is not None:
        if step.turn != previous.turn + 1:
            raise SimulationError(
                f"invalid step gap from turn {previous.turn} "
                f"to {step.turn}"
            )
        if step.zone != previous.zone:
            _validate_normal_move(network, previous.zone, step.zone)
        return
    if previous.zone is not None and step.link is not None:
        if step.turn != previous.turn + 1:
            raise SimulationError(
                f"invalid link departure at turn {step.turn}"
            )
        _validate_link_departure(network, previous.zone, step.link)
        return
    if previous.link is not None and step.zone is not None:
        if step.turn != previous.turn + 1:
            raise SimulationError(
                "restricted arrival must be exactly two turns later"
            )
        _validate_link_arrival(
            network, previous.link, source_zone, step.zone
        )


def _validate_routes(network: Network, routes: list[Route]) -> None:
    """Validate route count, identifiers and step sequences."""
    if len(routes) != network.nb_drones:
        raise SimulationError(
            f"expected {network.nb_drones} routes, got {len(routes)}"
        )
    seen: set[int] = set()
    for route in routes:
        if route.drone_id in seen:
            raise SimulationError(
                f"duplicate route for drone {route.drone_id}"
            )
        seen.add(route.drone_id)
        if not route.steps:
            raise SimulationError(
                f"route for drone {route.drone_id} is empty"
            )
        first = route.steps[0]
        if first.turn != 0 or first.zone != network.start:
            raise SimulationError(
                f"route for drone {route.drone_id} must start at "
                f"'{network.start}' on turn 0"
            )
        last = route.steps[-1]
        if last.zone != network.end:
            raise SimulationError(
                f"route for drone {route.drone_id} does not end at "
                f"'{network.end}'"
            )
        previous: Step | None = None
        source_zone: str | None = None
        for step in route.steps:
            if previous is not None:
                if step.turn <= previous.turn:
                    raise SimulationError(
                        f"route for drone {route.drone_id} has "
                        f"non-increasing turns"
                    )
                _validate_transition(
                    network, previous, step, source_zone
                )
            if step.zone is not None:
                source_zone = step.zone
            previous = step


def _bump_zone(
    network: Network,
    zone_use: dict[tuple[str, int], int],
    zone: str,
    turn: int,
) -> None:
    """Record a zone use and enforce its capacity."""
    if zone == network.start or zone == network.end:
        return
    key = (zone, turn)
    count = zone_use.get(key, 0) + 1
    zone_use[key] = count
    capacity = network.zones[zone].capacity
    if capacity is not None and count > capacity:
        raise SimulationError(
            f"capacity exceeded for zone '{zone}' at turn {turn}"
        )


def _bump_link(
    network: Network,
    link_use: dict[tuple[tuple[str, str], int], int],
    link: tuple[str, str],
    turn: int,
) -> None:
    """Record a link use and enforce its capacity."""
    key = _canonical(link)
    entry = (key, turn)
    count = link_use.get(entry, 0) + 1
    link_use[entry] = count
    connection = network.connections.get(key)
    if connection is None:
        raise SimulationError(
            f"unknown link '{key[0]}-{key[1]}'"
        )
    if count > connection.max_link_capacity:
        raise SimulationError(
            f"capacity exceeded for link '{key[0]}-{key[1]}' "
            f"at turn {turn}"
        )


def _check_capacity(network: Network, routes: list[Route]) -> None:
    """Check zone and link capacities for all routes together."""
    zone_use: dict[tuple[str, int], int] = {}
    link_use: dict[tuple[tuple[str, str], int], int] = {}
    for route in routes:
        for step in route.steps:
            if step.zone is not None:
                _bump_zone(network, zone_use, step.zone, step.turn)
            elif step.link is not None:
                _bump_link(network, link_use, step.link, step.turn)
        previous: Step | None = None
        for step in route.steps:
            if (
                previous is not None
                and previous.zone is not None
                and step.zone is not None
                and step.turn == previous.turn + 1
                and step.zone != previous.zone
            ):
                _bump_link(
                    network,
                    link_use,
                    (previous.zone, step.zone),
                    step.turn,
                )
            previous = step


def _build_turns(
    routes: list[Route], total: int, max_idle_turns: int
) -> list[Turn]:
    """Build visible turns, including empty turns, and detect deadlocks."""
    by_turn: dict[int, dict[int, Move]] = {}
    for route in routes:
        last_zone: str | None = None
        for step in route.steps:
            if step.link is not None:
                key = _canonical(step.link)
                by_turn.setdefault(step.turn, {})[route.drone_id] = Move(
                    route.drone_id, link=key
                )
            elif step.zone is not None:
                if last_zone is not None and step.zone != last_zone:
                    by_turn.setdefault(
                        step.turn, {}
                    )[route.drone_id] = Move(
                        route.drone_id, zone=step.zone
                    )
                last_zone = step.zone

    turns: list[Turn] = []
    idle = 0
    for number in range(1, total + 1):
        moves_by_id = by_turn.get(number, {})
        moves = tuple(
            moves_by_id[drone_id]
            for drone_id in sorted(moves_by_id)
        )
        if moves:
            idle = 0
        else:
            idle += 1
            if idle >= max_idle_turns:
                raise SimulationError(
                    f"deadlock: no movement for {idle} turns"
                )
        turns.append(Turn(number, moves))
    return turns


def simulate(
    network: Network,
    routes: list[Route],
    max_idle_turns: int = 1000,
) -> list[Turn]:
    """Validate routes and produce the per-turn movement timeline."""
    _validate_routes(network, routes)
    _check_capacity(network, routes)
    total = max(
        (route.arrival_turn for route in routes),
        default=0,
    )
    return _build_turns(routes, total, max_idle_turns)
