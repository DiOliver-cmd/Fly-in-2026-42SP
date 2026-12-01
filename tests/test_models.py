"""Tests for the domain models."""

from models import Connection, Drone, Network, Zone, ZoneType


def test_zone_type_costs() -> None:
    """Every zone type exposes the expected traversal cost."""
    assert ZoneType.NORMAL.cost == 1
    assert ZoneType.PRIORITY.cost == 1
    assert ZoneType.RESTRICTED.cost == 2
    assert ZoneType.BLOCKED.cost is None


def test_zone_default_capacity() -> None:
    """A regular zone uses max_drones as its capacity."""
    zone = Zone("a", 0, 0)
    assert zone.capacity == 1
    assert Zone("b", 1, 1, max_drones=4).capacity == 4


def test_zone_special_capacity() -> None:
    """A special zone has unlimited (None) capacity."""
    zone = Zone("start", 0, 0, max_drones=3, is_special=True)
    assert zone.capacity is None


def test_zone_cost_delegates() -> None:
    """Zone.cost delegates to its zone type."""
    assert Zone("a", 0, 0).cost == 1
    zone = Zone("a", 0, 0, zone_type=ZoneType.RESTRICTED)
    assert zone.cost == 2


def test_connection_key_symmetry() -> None:
    """Connection keys are canonical regardless of endpoint order."""
    assert Connection("a", "b").key == ("a", "b")
    assert Connection("b", "a").key == ("a", "b")
    assert Connection("b", "a").key == Connection("a", "b").key


def test_network_adjacency() -> None:
    """Adding zones and connections updates adjacency without duplicates."""
    network = Network()
    network.add_zone(Zone("a", 0, 0))
    network.add_zone(Zone("b", 1, 0))
    network.add_connection(Connection("a", "b"))
    network.add_connection(Connection("b", "a"))
    assert network.neighbors("a") == ["b"]
    assert network.neighbors("b") == ["a"]
    assert network.neighbors("missing") == []
    assert network.connections[("a", "b")].a == "b"


def test_neighbors_returns_copy() -> None:
    """Mutating the returned list does not affect the network."""
    network = Network()
    network.add_zone(Zone("a", 0, 0))
    network.add_zone(Zone("b", 1, 0))
    network.add_connection(Connection("a", "b"))
    neighbors = network.neighbors("a")
    neighbors.append("x")
    assert network.neighbors("a") == ["b"]


def test_drones_have_independent_routes() -> None:
    """Two drones never share the same route list."""
    first = Drone(1, "a")
    second = Drone(2, "a")
    first.route.append("b")
    assert first.route == ["b"]
    assert second.route == []
    assert first.route is not second.route
