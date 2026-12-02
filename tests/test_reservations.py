"""Tests for the reservation table and route structures."""

from __future__ import annotations

import pytest

from models import Connection, Network, Zone
from reservations import ReservationTable, Route, Step


def make_network() -> Network:
    """Build a small network with varied capacities."""
    network = Network(start="start", end="goal", nb_drones=1)
    network.add_zone(Zone("start", 0, 0, is_special=True))
    network.add_zone(Zone("a", 1, 0, max_drones=1))
    network.add_zone(Zone("b", 2, 0, max_drones=2))
    network.add_zone(Zone("goal", 3, 0, is_special=True))
    network.add_connection(Connection("start", "a"))
    network.add_connection(
        Connection("a", "b", max_link_capacity=2)
    )
    network.add_connection(Connection("b", "goal"))
    return network


def test_step_requires_exactly_one_target() -> None:
    """A step must name either a zone or a link, never both or neither."""
    with pytest.raises(ValueError):
        Step(1)
    with pytest.raises(ValueError):
        Step(1, zone="a", link=("a", "b"))
    Step(1, zone="a")
    Step(1, link=("a", "b"))


def test_route_arrival_turn() -> None:
    """Arrival is the last step turn, or zero for an empty route."""
    assert Route(1, ()).arrival_turn == 0
    route = Route(1, (Step(0, zone="start"), Step(3, zone="goal")))
    assert route.arrival_turn == 3


def test_zone_capacity_one() -> None:
    """A capacity-one zone blocks repeats on the same turn only."""
    table = ReservationTable(make_network())
    assert table.can_use_zone("a", 5) is True
    table.reserve_step(Step(5, zone="a"))
    assert table.can_use_zone("a", 5) is False
    assert table.can_use_zone("a", 6) is True


def test_zone_capacity_two() -> None:
    """A capacity-two zone accepts two drones and rejects a third."""
    table = ReservationTable(make_network())
    table.reserve_step(Step(1, zone="b"))
    assert table.can_use_zone("b", 1) is True
    table.reserve_step(Step(1, zone="b"))
    assert table.can_use_zone("b", 1) is False


def test_start_and_end_always_free() -> None:
    """Special zones are unlimited and never recorded."""
    table = ReservationTable(make_network())
    for _ in range(5):
        table.reserve_step(Step(0, zone="start"))
        table.reserve_step(Step(3, zone="goal"))
    assert table.can_use_zone("start", 0) is True
    assert table.can_use_zone("goal", 3) is True
    assert ("start", 0) not in table.zone_use
    assert ("goal", 3) not in table.zone_use


def test_link_capacity_and_symmetry() -> None:
    """Link reservations are canonical and respect capacity."""
    table = ReservationTable(make_network())
    assert table.can_use_link(("a", "b"), 1) is True
    table.reserve_step(Step(1, link=("b", "a")))
    assert table.can_use_link(("a", "b"), 1) is True
    table.reserve_step(Step(1, link=("a", "b")))
    assert table.can_use_link(("b", "a"), 1) is False
    assert table.can_use_link(("a", "b"), 2) is True
    assert table.link_use[(("a", "b"), 1)] == 2
    assert (("b", "a"), 1) not in table.link_use


def test_link_capacity_one_rejects_second() -> None:
    """A capacity-one link rejects a second use on the same turn."""
    table = ReservationTable(make_network())
    table.reserve_step(Step(1, link=("start", "a")))
    assert table.can_use_link(("a", "start"), 1) is False
    assert table.can_use_link(("start", "a"), 2) is True


def test_unknown_link_is_not_usable() -> None:
    """A link that does not exist can never be used."""
    table = ReservationTable(make_network())
    assert table.can_use_link(("a", "goal"), 1) is False


def test_reserve_route_reserves_every_step() -> None:
    """Reserving a route records all of its zone and link uses."""
    table = ReservationTable(make_network())
    zone_route = Route(
        1,
        (
            Step(0, zone="start"),
            Step(1, zone="a"),
            Step(2, zone="b"),
            Step(3, zone="goal"),
        ),
    )
    link_route = Route(
        2,
        (
            Step(0, zone="start"),
            Step(1, link=("b", "a")),
            Step(2, zone="b"),
        ),
    )
    table.reserve_route(zone_route)
    table.reserve_route(link_route)
    assert table.zone_use[("a", 1)] == 1
    assert table.zone_use[("b", 2)] == 2
    assert table.link_use[(("a", "b"), 1)] == 1
    assert table.link_use[(("a", "start"), 1)] == 1
    assert table.link_use[(("a", "b"), 2)] == 1
    assert table.link_use[(("b", "goal"), 3)] == 1
    assert ("start", 0) not in table.zone_use
    assert ("goal", 3) not in table.zone_use
