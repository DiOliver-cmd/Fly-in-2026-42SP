"""Parsing and validation of map files."""

from __future__ import annotations

import re
from collections.abc import Iterable

from models import Connection, Network, Zone, ZoneType

_META_RE = re.compile(r"^(?P<body>.*?)\s+\[(?P<meta>[^\]]*)\]\s*$")
_ZONE_KEYS = {"zone", "color", "max_drones"}
_CONNECTION_KEYS = {"max_link_capacity"}


class ParseError(Exception):
    """Error raised when a map file is malformed."""

    def __init__(self, line_no: int, message: str) -> None:
        """Store the line number and message of the error."""
        self.line_no = line_no
        self.message = message
        super().__init__(f"line {line_no}: {message}")


def parse_map(path: str) -> Network:
    """Parse a map file from disk into a network."""
    with open(path, encoding="utf-8") as handle:
        return parse_lines(handle)


def _split_metadata(line_no: int, text: str) -> tuple[str, str]:
    """Split a line into its body and optional metadata block."""
    if "[" in text or "]" in text:
        match = _META_RE.match(text)
        if match is None:
            raise ParseError(line_no, "malformed metadata block")
        return match.group("body").strip(), match.group("meta")
    return text, ""


def _parse_metadata(line_no: int, meta: str) -> dict[str, str]:
    """Parse metadata tokens into a key/value dictionary."""
    result: dict[str, str] = {}
    for token in meta.split():
        if "=" not in token:
            raise ParseError(line_no, f"invalid metadata token '{token}'")
        key, value = token.split("=", 1)
        if not key or not value:
            raise ParseError(line_no, f"invalid metadata token '{token}'")
        if key in result:
            raise ParseError(line_no, f"duplicate metadata key '{key}'")
        result[key] = value
    return result


def _parse_positive_int(line_no: int, value: str, what: str) -> int:
    """Parse a strictly positive integer or raise a parse error."""
    try:
        number = int(value)
    except ValueError:
        raise ParseError(line_no, f"invalid {what} '{value}'") from None
    if number <= 0:
        raise ParseError(line_no, f"invalid {what} '{value}'")
    return number


def _parse_zone(
    line_no: int,
    kind: str,
    body: str,
    meta: dict[str, str],
) -> Zone:
    """Build a zone from its body tokens and metadata."""
    tokens = body.split()
    if len(tokens) != 3:
        raise ParseError(line_no, f"{kind} format")
    name, raw_x, raw_y = tokens
    if not name or "-" in name:
        raise ParseError(line_no, f"invalid zone name '{name}'")
    try:
        x = int(raw_x)
        y = int(raw_y)
    except ValueError:
        raise ParseError(line_no, f"{kind} format") from None

    zone_type = ZoneType.NORMAL
    color: str | None = None
    max_drones = 1
    for key, value in meta.items():
        if key not in _ZONE_KEYS:
            raise ParseError(line_no, f"unknown zone metadata '{key}'")
        if key == "zone":
            try:
                zone_type = ZoneType(value)
            except ValueError:
                raise ParseError(
                    line_no, f"invalid zone type '{value}'"
                ) from None
        elif key == "color":
            color = value
        else:
            max_drones = _parse_positive_int(line_no, value, "max_drones")

    is_special = kind in ("start_hub", "end_hub")
    return Zone(
        name=name,
        x=x,
        y=y,
        zone_type=zone_type,
        color=color,
        max_drones=max_drones,
        is_special=is_special,
    )


def _parse_connection(
    line_no: int,
    body: str,
    meta: dict[str, str],
) -> Connection:
    """Build a connection from its body token and metadata."""
    tokens = body.split()
    if len(tokens) != 1:
        raise ParseError(line_no, "connection format")
    parts = tokens[0].split("-")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ParseError(line_no, "connection format")
    a, b = parts
    if a == b:
        raise ParseError(line_no, "self-connection")
    capacity = 1
    for key, value in meta.items():
        if key not in _CONNECTION_KEYS:
            raise ParseError(
                line_no, f"unknown connection metadata '{key}'"
            )
        capacity = _parse_positive_int(
            line_no, value, "max_link_capacity"
        )
    return Connection(a=a, b=b, max_link_capacity=capacity)


def parse_lines(lines: Iterable[str]) -> Network:
    """Parse an iterable of map lines into a validated network."""
    network = Network()
    coordinates: dict[tuple[int, int], str] = {}
    seen_nb_drones = False
    seen_start = False
    seen_end = False
    seen_significant = False

    for line_no, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        if not seen_significant:
            seen_significant = True
            if not line.startswith("nb_drones:"):
                raise ParseError(
                    line_no, "first directive must be nb_drones"
                )

        if ":" not in line:
            raise ParseError(line_no, "missing ':' separator")
        left, right = line.split(":", 1)
        kind = left.strip()
        rest = right.strip()

        if kind == "nb_drones":
            if seen_nb_drones:
                raise ParseError(line_no, "duplicate nb_drones")
            tokens = rest.split()
            if len(tokens) != 1:
                raise ParseError(line_no, "nb_drones format")
            network.nb_drones = _parse_positive_int(
                line_no, tokens[0], "nb_drones"
            )
            seen_nb_drones = True
            continue

        if kind in ("start_hub", "end_hub", "hub"):
            body, meta_text = _split_metadata(line_no, rest)
            meta = _parse_metadata(line_no, meta_text)
            zone = _parse_zone(line_no, kind, body, meta)
            if zone.name in network.zones:
                raise ParseError(
                    line_no, f"duplicate zone name '{zone.name}'"
                )
            coord = (zone.x, zone.y)
            if coord in coordinates:
                raise ParseError(
                    line_no, f"duplicate coordinate '{zone.name}'"
                )
            network.add_zone(zone)
            coordinates[coord] = zone.name
            if kind == "start_hub":
                if seen_start:
                    raise ParseError(line_no, "duplicate start_hub")
                seen_start = True
                network.start = zone.name
            elif kind == "end_hub":
                if seen_end:
                    raise ParseError(line_no, "duplicate end_hub")
                seen_end = True
                network.end = zone.name
            continue

        if kind == "connection":
            body, meta_text = _split_metadata(line_no, rest)
            meta = _parse_metadata(line_no, meta_text)
            connection = _parse_connection(line_no, body, meta)
            if connection.a not in network.zones:
                raise ParseError(
                    line_no, f"unknown zone '{connection.a}'"
                )
            if connection.b not in network.zones:
                raise ParseError(
                    line_no, f"unknown zone '{connection.b}'"
                )
            if connection.key in network.connections:
                raise ParseError(line_no, "duplicate connection")
            network.add_connection(connection)
            continue

        raise ParseError(line_no, f"unknown directive '{kind}'")

    if not seen_nb_drones:
        raise ParseError(1, "missing nb_drones")
    if not seen_start:
        raise ParseError(0, "missing start_hub")
    if not seen_end:
        raise ParseError(0, "missing end_hub")
    return network
