"""Output formatting required by the subject."""

from __future__ import annotations

from simulation import Move, Turn


def _format_move(move: Move) -> str:
    """Format one move as a drone token."""
    if move.zone is not None:
        return f"D{move.drone_id}-{move.zone}"
    if move.link is not None:
        first, second = move.link
        return f"D{move.drone_id}-{first}-{second}"
    return f"D{move.drone_id}"


def format_turns(turns: list[Turn]) -> str:
    """Format turns as movement lines without a trailing newline."""
    lines: list[str] = []
    for turn in turns:
        tokens = [_format_move(move) for move in turn.moves]
        lines.append(" ".join(tokens))
    return "\n".join(lines)
