"""Shared helpers for the test suite."""

from __future__ import annotations

import textwrap
from pathlib import Path

from models import Network
from parser import parse_map

ROOT = Path(__file__).resolve().parents[1]
MAPS = ROOT / "maps"


def write_map(tmp_path: Path, text: str) -> Path:
    """Write dedented UTF-8 map text to a temporary file."""
    path = tmp_path / "map.txt"
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return path


def load_map(*parts: str) -> Network:
    """Parse a map file located under the repository maps directory."""
    return parse_map(str(MAPS.joinpath(*parts)))
