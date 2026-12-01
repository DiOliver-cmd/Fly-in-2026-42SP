"""Tests for the map parser."""

import textwrap
from pathlib import Path

import pytest

from models import ZoneType
from parser import ParseError, parse_map

OFFICIAL = """\
nb_drones: 5
start_hub: start 0 0 [color=green]
hub: roof1 3 4 [zone=restricted color=red]
hub: corridorA 5 2 [zone=priority max_drones=2]
hub: obstacleX 6 6 [zone=blocked]
hub: tunnelB 8 1 [color=blue]
end_hub: goal 10 0 [color=yellow]
connection: start-roof1
connection: start-corridorA
connection: roof1-corridorA
connection: corridorA-tunnelB [max_link_capacity=2]
connection: tunnelB-goal
connection: obstacleX-goal
"""


def write_map(tmp_path: Path, text: str) -> Path:
    """Write dedented UTF-8 map text to a temporary file."""
    path = tmp_path / "map.txt"
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return path


def test_official_example(tmp_path: Path) -> None:
    """The official subject example parses into the expected network."""
    network = parse_map(str(write_map(tmp_path, OFFICIAL)))
    assert network.nb_drones == 5
    assert network.start == "start"
    assert network.end == "goal"
    assert network.zones["roof1"].zone_type is ZoneType.RESTRICTED
    corridor = network.zones["corridorA"]
    assert corridor.zone_type is ZoneType.PRIORITY
    assert corridor.max_drones == 2
    assert network.zones["obstacleX"].zone_type is ZoneType.BLOCKED
    link = network.connections[("corridorA", "tunnelB")]
    assert link.max_link_capacity == 2
    assert "roof1" in network.neighbors("start")
    assert "corridorA" in network.neighbors("start")
    assert "goal" in network.neighbors("tunnelB")


def test_comments_and_blank_lines(tmp_path: Path) -> None:
    """Blank lines and full-line comments are ignored."""
    text = """

# a comment
nb_drones: 1

start_hub: a 0 0
# another comment
end_hub: b 1 0

connection: a-b
"""
    network = parse_map(str(write_map(tmp_path, text)))
    assert network.nb_drones == 1
    assert set(network.zones) == {"a", "b"}


def test_missing_nb_drones(tmp_path: Path) -> None:
    """A map without nb_drones reports the generic line 1 error."""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, "\n# only a comment\n")))
    assert excinfo.value.line_no == 1
    assert excinfo.value.message == "missing nb_drones"


def test_nb_drones_not_first(tmp_path: Path) -> None:
    """The first significant line must be nb_drones."""
    text = """\
hub: a 1 2
nb_drones: 2
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 1
    assert excinfo.value.message == "first directive must be nb_drones"


def test_duplicate_nb_drones(tmp_path: Path) -> None:
    """A second nb_drones directive is rejected on its line."""
    text = """\
nb_drones: 1
nb_drones: 2
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 2


@pytest.mark.parametrize("value", ["0", "-3", "abc", "1 2"])
def test_invalid_nb_drones(tmp_path: Path, value: str) -> None:
    """nb_drones must be a single positive integer."""
    text = f"nb_drones: {value}\n"
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 1


def test_duplicate_zone_name(tmp_path: Path) -> None:
    """Zone names must be unique."""
    text = """\
nb_drones: 1
start_hub: a 0 0
hub: a 1 1
end_hub: b 2 2
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 3


def test_duplicate_coordinates(tmp_path: Path) -> None:
    """Two zones cannot share the same coordinates."""
    text = """\
nb_drones: 1
start_hub: a 0 0
hub: b 0 0
end_hub: c 2 2
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 3


def test_zone_name_with_dash(tmp_path: Path) -> None:
    """Zone names cannot contain a dash."""
    text = """\
nb_drones: 1
start_hub: a 0 0
hub: bad-name 1 1
end_hub: b 2 2
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 3


def test_zone_wrong_token_count(tmp_path: Path) -> None:
    """A hub body must contain exactly name x y."""
    text = """\
nb_drones: 1
start_hub: a 0 0
hub: b 1
end_hub: c 2 2
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 3
    assert excinfo.value.message == "hub format"


def test_invalid_zone_type(tmp_path: Path) -> None:
    """An unknown zone type is rejected."""
    text = """\
nb_drones: 1
start_hub: a 0 0
hub: b 1 1 [zone=weird]
end_hub: c 2 2
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 3
    assert excinfo.value.message == "invalid zone type 'weird'"


def test_unknown_zone_metadata(tmp_path: Path) -> None:
    """Unknown zone metadata keys are rejected."""
    text = """\
nb_drones: 1
start_hub: a 0 0
hub: b 1 1 [foo=bar]
end_hub: c 2 2
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 3


def test_duplicate_metadata_key(tmp_path: Path) -> None:
    """Duplicate metadata keys are rejected."""
    text = """\
nb_drones: 1
start_hub: a 0 0
hub: b 1 1 [color=red color=blue]
end_hub: c 2 2
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 3


def test_metadata_token_without_equals(tmp_path: Path) -> None:
    """Every metadata token must be key=value."""
    text = """\
nb_drones: 1
start_hub: a 0 0
hub: b 1 1 [color]
end_hub: c 2 2
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 3


def test_malformed_metadata_block(tmp_path: Path) -> None:
    """An unclosed metadata block is rejected."""
    text = """\
nb_drones: 1
start_hub: a 0 0
hub: b 1 1 [color=red
end_hub: c 2 2
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 3
    assert excinfo.value.message == "malformed metadata block"


@pytest.mark.parametrize("value", ["0", "-1"])
def test_max_drones_non_positive(tmp_path: Path, value: str) -> None:
    """max_drones must be a positive integer."""
    text = f"""\
nb_drones: 1
start_hub: a 0 0
hub: b 1 1 [max_drones={value}]
end_hub: c 2 2
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 3


@pytest.mark.parametrize("value", ["0", "-1"])
def test_max_link_capacity_non_positive(
    tmp_path: Path, value: str
) -> None:
    """max_link_capacity must be a positive integer."""
    text = f"""\
nb_drones: 1
start_hub: a 0 0
end_hub: b 1 0
connection: a-b [max_link_capacity={value}]
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 4


def test_unknown_connection_metadata(tmp_path: Path) -> None:
    """Unknown connection metadata keys are rejected."""
    text = """\
nb_drones: 1
start_hub: a 0 0
end_hub: b 1 0
connection: a-b [foo=1]
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 4


def test_connection_unknown_zone(tmp_path: Path) -> None:
    """A connection endpoint must reference an existing zone."""
    text = """\
nb_drones: 1
start_hub: a 0 0
end_hub: b 1 0
connection: a-x
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 4
    assert excinfo.value.message == "unknown zone 'x'"


def test_duplicate_connection_reversed(tmp_path: Path) -> None:
    """a-b and b-a refer to the same connection."""
    text = """\
nb_drones: 1
start_hub: a 0 0
end_hub: b 1 0
connection: a-b
connection: b-a
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 5


def test_self_connection(tmp_path: Path) -> None:
    """A zone cannot connect to itself."""
    text = """\
nb_drones: 1
start_hub: a 0 0
end_hub: b 1 0
connection: a-a
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 4
    assert excinfo.value.message == "self-connection"


@pytest.mark.parametrize("body", ["a", "a-b-c"])
def test_connection_format(tmp_path: Path, body: str) -> None:
    """A connection body must be exactly one a-b token."""
    text = f"""\
nb_drones: 1
start_hub: a 0 0
end_hub: b 1 0
connection: {body}
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 4
    assert excinfo.value.message == "connection format"


def test_missing_start_hub(tmp_path: Path) -> None:
    """A map without a start_hub is rejected at line 0."""
    text = """\
nb_drones: 1
end_hub: b 1 0
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 0
    assert excinfo.value.message == "missing start_hub"


def test_missing_end_hub(tmp_path: Path) -> None:
    """A map without an end_hub is rejected at line 0."""
    text = """\
nb_drones: 1
start_hub: a 0 0
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 0
    assert excinfo.value.message == "missing end_hub"


def test_duplicate_start_hub(tmp_path: Path) -> None:
    """Only one start_hub is allowed."""
    text = """\
nb_drones: 1
start_hub: a 0 0
start_hub: c 1 0
end_hub: b 2 0
"""
    with pytest.raises(ParseError) as excinfo:
        parse_map(str(write_map(tmp_path, text)))
    assert excinfo.value.line_no == 3


def test_start_hub_max_drones_ignored(tmp_path: Path) -> None:
    """max_drones on a start hub is validated but ignored."""
    text = """\
nb_drones: 1
start_hub: a 0 0 [max_drones=3]
end_hub: b 1 0
connection: a-b
"""
    network = parse_map(str(write_map(tmp_path, text)))
    start = network.zones["a"]
    assert start.max_drones == 3
    assert start.capacity is None


def test_parse_error_string() -> None:
    """ParseError exposes its attributes and a formatted message."""
    error = ParseError(3, "bad")
    assert str(error) == "line 3: bad"
    assert error.line_no == 3
    assert error.message == "bad"
