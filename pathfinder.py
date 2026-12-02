"""Space-time pathfinding with per-turn reservations."""

from __future__ import annotations

import heapq

from graph import ensure_path
from models import Network, ZoneType, link_key
from reservations import ReservationTable, Route, Step


class PlanningError(Exception):
    """Raised when no route can be planned within the horizon."""


def _reconstruct(
    network: Network,
    drone_id: int,
    end_turn: int,
    parent: dict[
        tuple[str, int], tuple[str, int, str, tuple[str, str] | None]
    ],
) -> Route:
    """Rebuild a route from parent links recorded during the search."""
    steps: list[Step] = []
    current = (network.end, end_turn)
    while current in parent:
        zone, turn = current
        prev_zone, prev_turn, kind, link = parent[current]
        if kind == "wait":
            steps.append(Step(turn, zone=zone))
        else:
            steps.append(Step(turn, zone=zone))
            if turn - prev_turn == 2 and link is not None:
                steps.append(Step(prev_turn + 1, link=link))
        current = (prev_zone, prev_turn)
    steps.append(Step(0, zone=network.start))
    steps.reverse()
    return Route(drone_id, tuple(steps))


def find_route(
    network: Network,
    drone_id: int,
    reservations: ReservationTable,
    horizon: int,
) -> Route:
    """Find the lowest-cost route for one drone within the horizon."""
    start = (network.start, 0)
    best: dict[tuple[str, int], int] = {start: 0}
    settled: set[tuple[str, int]] = set()
    parent: dict[
        tuple[str, int], tuple[str, int, str, tuple[str, str] | None]
    ] = {}
    heap: list[tuple[int, int, str]] = [(0, 0, network.start)]

    while heap:
        turn, non_priority, zone = heapq.heappop(heap)
        key = (zone, turn)
        if key in settled:
            continue
        if best.get(key) != non_priority:
            continue
        settled.add(key)
        if zone == network.end:
            return _reconstruct(network, drone_id, turn, parent)
        if turn >= horizon:
            continue

        next_turn = turn + 1
        if (
            next_turn <= horizon
            and reservations.can_use_zone(zone, next_turn)
        ):
            wait_key = (zone, next_turn)
            if non_priority < best.get(wait_key, non_priority + 1):
                best[wait_key] = non_priority
                parent[wait_key] = (zone, turn, "wait", None)
                heapq.heappush(
                    heap, (next_turn, non_priority, zone)
                )

        for neighbor in network.neighbors(zone):
            target = network.zones[neighbor]
            if target.cost is None:
                continue
            move_turn = turn + 1
            arrival = turn + target.cost
            if arrival > horizon:
                continue
            first, second = link_key(zone, neighbor)
            link = (first, second)
            if not reservations.can_use_link(link, move_turn):
                continue
            if not reservations.can_use_zone(neighbor, arrival):
                continue
            extra = 0 if target.zone_type is ZoneType.PRIORITY else 1
            cost = non_priority + extra
            move_key = (neighbor, arrival)
            if cost < best.get(move_key, cost + 1):
                best[move_key] = cost
                parent[move_key] = (zone, turn, "move", link)
                heapq.heappush(heap, (arrival, cost, neighbor))

    raise PlanningError(
        f"no route for drone {drone_id} within horizon {horizon}"
    )


def plan_fleet(
    network: Network,
    base_horizon: int | None = None,
    max_horizon: int | None = None,
) -> list[Route]:
    """Plan routes for every drone, reserving resources as they are used."""
    ensure_path(network)
    zone_count = len(network.zones)
    drone_count = network.nb_drones
    base = (
        base_horizon
        if base_horizon is not None
        else max(1, zone_count + 2 * drone_count)
    )
    limit = (
        max_horizon
        if max_horizon is not None
        else max(1000, 20 * zone_count + 20 * drone_count)
    )

    table = ReservationTable(network)
    routes: list[Route] = []
    for drone_id in range(1, drone_count + 1):
        horizon = base
        while True:
            try:
                route = find_route(network, drone_id, table, horizon)
            except PlanningError:
                if horizon >= limit:
                    raise PlanningError(
                        f"no route for drone {drone_id} within "
                        f"horizon {limit}"
                    ) from None
                horizon = min(horizon * 2, limit)
                continue
            table.reserve_route(route)
            routes.append(route)
            break
    return routes
