"""Memory-leak check for the Fly-In pipeline.

Run the full pipeline repeatedly and verify that Fly-In domain objects
are not retained between iterations. The tracemalloc growth is reported
as extra signal. The process exits with status 1 when the object counts
grow, which indicates a leak.
"""

from __future__ import annotations

import gc
import sys
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from graph import ensure_path  # noqa: E402
from models import Network  # noqa: E402
from parser import parse_map  # noqa: E402
from pathfinder import plan_fleet  # noqa: E402
from reservations import Route, Step  # noqa: E402
from simulation import Move, Turn, simulate  # noqa: E402

_MAP = "maps/hard/02_capacity_hell.txt"
_WARMUP = 3
_ITERATIONS = 30
_TRACKED = (Network, Route, Step, Turn, Move)


def _run_once() -> None:
    """Run the full pipeline once and release every result."""
    network = parse_map(_MAP)
    ensure_path(network)
    routes = plan_fleet(network)
    simulate(network, routes)


def _count_tracked() -> dict[str, int]:
    """Count live instances of the tracked Fly-In classes."""
    gc.collect()
    objects = gc.get_objects()
    counts: dict[str, int] = {}
    for cls in _TRACKED:
        counts[cls.__name__] = sum(
            1 for obj in objects if isinstance(obj, cls)
        )
    return counts


def main() -> int:
    """Run the leak check and return a process exit code."""
    for _ in range(_WARMUP):
        _run_once()
    baseline = _count_tracked()

    tracemalloc.start()
    for _ in range(_ITERATIONS):
        _run_once()
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    after = _count_tracked()

    print(f"baseline: {baseline}")
    print(f"after:    {after}")
    print(
        "tracemalloc: "
        f"current={current / 1024:.1f} KiB, "
        f"peak={peak / 1024:.1f} KiB"
    )

    leaked = [
        name
        for name, count in baseline.items()
        if after.get(name, 0) > count
    ]
    if leaked:
        print(
            "LEAK detectado: contagem cresceu para "
            + ", ".join(leaked),
            file=sys.stderr,
        )
        return 1
    print("OK: nenhum vazamento de objetos detectado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
