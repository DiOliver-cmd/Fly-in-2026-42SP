"""Terminal visualization of the map and simulation.

The renderer writes a human-friendly, colored timeline to a text stream
(standard error by default). It never touches standard output, so the
machine-readable movement lines stay byte-for-byte clean.

Restricted link transits are shown as ``D1⇢a↔b``: a dashed arrow marks
that the drone is inside a link, and each endpoint keeps its own zone
colour. A plain ``D1→zone`` always means a completed zone arrival.
"""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass
from typing import TextIO

from models import Network, Zone, ZoneType
from simulation import Move, Turn

_RESET = "\x1b[0m"

#: Common colour words mapped to readable 256-colour palette indices.
_NAMED_COLORS: dict[str, int] = {
    "black": 240,
    "gray": 245,
    "grey": 245,
    "darkgray": 240,
    "darkgrey": 240,
    "lightgray": 250,
    "lightgrey": 250,
    "silver": 250,
    "white": 255,
    "red": 203,
    "darkred": 124,
    "crimson": 197,
    "maroon": 131,
    "firebrick": 124,
    "orange": 214,
    "coral": 209,
    "salmon": 209,
    "gold": 220,
    "yellow": 227,
    "khaki": 222,
    "olive": 100,
    "lime": 118,
    "chartreuse": 118,
    "green": 114,
    "darkgreen": 28,
    "forestgreen": 28,
    "seagreen": 71,
    "teal": 37,
    "cyan": 81,
    "aqua": 51,
    "aquamarine": 122,
    "turquoise": 80,
    "blue": 75,
    "darkblue": 18,
    "navy": 25,
    "skyblue": 117,
    "steelblue": 74,
    "royalblue": 63,
    "indigo": 99,
    "purple": 141,
    "violet": 135,
    "magenta": 201,
    "fuchsia": 201,
    "pink": 212,
    "hotpink": 205,
    "deeppink": 198,
    "brown": 137,
    "tan": 180,
    "chocolate": 166,
    "beige": 230,
    "lavender": 183,
    "plum": 176,
    "orchid": 170,
    "rainbow": 213,
}


def _color_code(word: str) -> int:
    """Return a 256-colour palette index for a colour word.

    Known names map to hand-picked indices. Any other word is turned
    into a stable index from the sum of its character codes, so the
    same word always renders the same way across runs and platforms.
    """
    key = word.strip().lower()
    known = _NAMED_COLORS.get(key)
    if known is not None:
        return known
    total = sum(ord(char) for char in key)
    red = 1 + total % 5
    green = 1 + (total // 7) % 5
    blue = 1 + (total // 49) % 5
    return 16 + 36 * red + 6 * green + blue


@dataclass(frozen=True)
class _Painter:
    """Apply optional ANSI styling to text fragments."""

    enabled: bool

    def _wrap(self, text: str, code: str) -> str:
        """Wrap text in an SGR sequence when colour is enabled."""
        if not self.enabled:
            return text
        return f"\x1b[{code}m{text}{_RESET}"

    def bold(self, text: str) -> str:
        """Render text in bold."""
        return self._wrap(text, "1")

    def dim(self, text: str) -> str:
        """Render text dimmed."""
        return self._wrap(text, "2")

    def zone(self, text: str, zone: Zone | None) -> str:
        """Colour text with a zone's colour, or leave it neutral."""
        if not self.enabled or zone is None or zone.color is None:
            return text
        code = _color_code(zone.color)
        return self._wrap(text, f"38;5;{code}")

    def drone(self, drone_id: int, zone: Zone | None) -> str:
        """Render a drone identifier, tinted by its target zone."""
        text = f"D{drone_id}"
        if not self.enabled:
            return text
        if zone is not None and zone.color is not None:
            code = _color_code(zone.color)
            return self._wrap(text, f"1;38;5;{code}")
        return self._wrap(text, "1")


def _header(network: Network, painter: _Painter) -> str:
    """Build the title line with the route and drone count."""
    start = painter.zone(
        network.start, network.zones.get(network.start)
    )
    end = painter.zone(network.end, network.zones.get(network.end))
    dot = painter.dim("·")
    drones = painter.bold(str(network.nb_drones))
    return (
        "  "
        + painter.bold("FLY-IN")
        + f"  {dot}  "
        + start
        + " "
        + painter.dim("→")
        + " "
        + end
        + f"  {dot}  "
        + drones
        + " drones"
    )


def _move_token(
    painter: _Painter, network: Network, move: Move
) -> tuple[str, str]:
    """Return the plain and styled forms of a single move token."""
    if move.zone is not None:
        zone = network.zones.get(move.zone)
        plain = f"D{move.drone_id}→{move.zone}"
        styled = (
            painter.drone(move.drone_id, zone)
            + painter.dim("→")
            + painter.zone(move.zone, zone)
        )
        return plain, styled
    if move.link is not None:
        first, second = move.link
        left = network.zones.get(first)
        right = network.zones.get(second)
        plain = f"D{move.drone_id}⇢{first}↔{second}"
        styled = (
            painter.drone(move.drone_id, left)
            + painter.dim("⇢")
            + painter.zone(first, left)
            + painter.dim("↔")
            + painter.zone(second, right)
        )
        return plain, styled
    plain = f"D{move.drone_id}"
    return plain, painter.drone(move.drone_id, None)


def _turn_prefix(
    painter: _Painter, number: int, pad: int
) -> tuple[str, str, str, str]:
    """Build plain and styled prefixes for a turn and continuation."""
    label = f"T{number:0{pad}d}"
    gutter = "│"
    plain = f"  {label} {gutter} "
    styled = (
        "  " + painter.bold(label) + " " + painter.dim(gutter) + " "
    )
    offset = len(label) + 3
    continuation_plain = " " * offset + f"{gutter} "
    continuation_styled = (
        " " * offset + painter.dim(gutter) + " "
    )
    return plain, styled, continuation_plain, continuation_styled


def _pack_moves(
    plain_prefix: str,
    styled_prefix: str,
    plain_continuation: str,
    styled_continuation: str,
    tokens: list[tuple[str, str]],
    width: int,
) -> list[str]:
    """Pack move tokens into lines that fit the terminal width."""
    lines: list[str] = []
    current = styled_prefix
    current_len = len(plain_prefix)
    has_token = False
    for plain, styled in tokens:
        piece = len(plain)
        extra = (2 if has_token else 0) + piece
        if has_token and current_len + extra > width:
            lines.append(current)
            current = styled_continuation + styled
            current_len = len(plain_continuation) + piece
        else:
            if has_token:
                current += "  " + styled
            else:
                current += styled
            current_len += extra
        has_token = True
    lines.append(current)
    return lines


def _collect_zones(
    network: Network, turns: list[Turn]
) -> tuple[list[tuple[str, list[Zone]]], list[Zone], bool]:
    """Collect used zones grouped by colour, plus transit presence."""
    groups: dict[str, list[Zone]] = {}
    order: list[str] = []
    uncolored: list[Zone] = []
    seen: set[str] = set()
    has_link = False

    def register(name: str) -> None:
        """Record a zone once, bucketed by its colour word."""
        if name in seen:
            return
        seen.add(name)
        zone = network.zones.get(name)
        if zone is None:
            return
        if zone.color is None:
            uncolored.append(zone)
            return
        key = zone.color.strip().lower()
        bucket = groups.get(key)
        if bucket is None:
            groups[key] = [zone]
            order.append(key)
        else:
            bucket.append(zone)

    register(network.start)
    register(network.end)
    for turn in turns:
        for move in turn.moves:
            if move.zone is not None:
                register(move.zone)
            elif move.link is not None:
                has_link = True
                register(move.link[0])
                register(move.link[1])
    colored = [(key, groups[key]) for key in order]
    return colored, uncolored, has_link


def _uniform_note(zones: list[Zone]) -> tuple[str, bool, bool]:
    """Return a shared type/capacity note for a group of zones."""
    types = {zone.zone_type for zone in zones}
    capacities = {zone.capacity for zone in zones}
    parts: list[str] = []
    type_tag = False
    capacity_tag = False
    if len(types) == 1:
        only_type = next(iter(types))
        if only_type is not ZoneType.NORMAL:
            parts.append(only_type.value)
            type_tag = True
    if len(capacities) == 1:
        only_capacity = next(iter(capacities))
        if only_capacity is not None and only_capacity > 1:
            parts.append(f"×{only_capacity}")
            capacity_tag = True
    return ", ".join(parts), type_tag, capacity_tag


def _zone_note(
    zone: Zone, type_tag: bool, capacity_tag: bool
) -> str:
    """Return a per-zone note when a colour group is mixed."""
    parts: list[str] = []
    if not type_tag and zone.zone_type is not ZoneType.NORMAL:
        parts.append(zone.zone_type.value)
    if not capacity_tag:
        capacity = zone.capacity
        if capacity is not None and capacity > 1:
            parts.append(f"×{capacity}")
    return ", ".join(parts)


def _legend_lines(
    network: Network,
    turns: list[Turn],
    painter: _Painter,
) -> list[str]:
    """Build the compact colour legend for zones used in the run."""
    colored, uncolored, has_link = _collect_zones(network, turns)
    groups: list[tuple[str | None, list[Zone]]] = []
    for color_key, color_zones in colored:
        groups.append((color_key, color_zones))
    if colored and uncolored:
        groups.append((None, uncolored))
    if not groups and not has_link:
        return []
    lines: list[str] = ["  " + painter.bold("Legend")]
    labels = [
        "default" if group_key is None else group_key
        for group_key, _ in groups
    ]
    label_width = max((len(label) for label in labels), default=0)
    for group_key, zones in groups:
        label = "default" if group_key is None else group_key
        first = zones[0] if zones else None
        swatch = (
            painter.dim("○")
            if group_key is None
            else painter.zone("●", first)
        )
        note, type_tag, capacity_tag = _uniform_note(zones)
        names: list[str] = []
        for zone in zones[:4]:
            styled = painter.zone(zone.name, zone)
            extra = _zone_note(zone, type_tag, capacity_tag)
            if extra:
                styled += painter.dim(f" ({extra})")
            names.append(styled)
        joined = ", ".join(names)
        if len(zones) > 4:
            joined += painter.dim(f" +{len(zones) - 4} more")
        head = f"    {swatch} {painter.bold(label.ljust(label_width))}"
        if note:
            head += "  " + painter.dim(f"[{note}]")
        lines.append(head + "  " + joined)
    if has_link:
        transit = (
            "    "
            + painter.dim("⇢")
            + " a"
            + painter.dim("↔")
            + "b  "
            + painter.dim("restricted link transit")
        )
        lines.append(transit)
    return lines


def _render(
    network: Network,
    turns: list[Turn],
    stream: TextIO,
    painter: _Painter,
) -> None:
    """Compose and write the full visualization to the stream."""
    columns = shutil.get_terminal_size((80, 24)).columns
    width = max(20, min(columns, 100))
    rule = "  " + painter.dim("─" * max(18, width - 2))
    lines: list[str] = [_header(network, painter), rule, ""]
    pad = len(str(turns[-1].number)) if turns else 1
    for turn in turns:
        plain, styled, cont_plain, cont_styled = _turn_prefix(
            painter, turn.number, pad
        )
        if turn.moves:
            tokens = [
                _move_token(painter, network, move)
                for move in turn.moves
            ]
            lines.extend(
                _pack_moves(
                    plain,
                    styled,
                    cont_plain,
                    cont_styled,
                    tokens,
                    width,
                )
            )
        else:
            lines.append(styled + painter.dim("· idle"))
    legend = _legend_lines(network, turns, painter)
    if legend:
        lines.append("")
        lines.extend(legend)
    lines.append("")
    lines.append(rule)
    makespan = turns[-1].number if turns else 0
    noun = "turn" if makespan == 1 else "turns"
    lines.append(
        "  "
        + painter.bold("Makespan:")
        + " "
        + painter.bold(str(makespan))
        + " "
        + noun
    )
    stream.write("\n".join(lines) + "\n")
    stream.flush()


def render_turns(
    network: Network,
    turns: list[Turn],
    stream: TextIO | None = None,
    use_color: bool | None = None,
) -> None:
    """Render the simulation timeline to a text stream.

    The visual goes to standard error by default and colours are used
    only when that stream is a terminal. Passing ``use_color=True``
    forces colours even for redirected output. Rendering errors are
    ignored so a closed or broken stream never fails a valid run.
    """
    target = sys.stderr if stream is None else stream
    if use_color is None:
        try:
            color = target.isatty()
        except (OSError, ValueError):
            color = False
    else:
        color = use_color
    painter = _Painter(color)
    try:
        _render(network, turns, target, painter)
    except (OSError, ValueError):
        return
