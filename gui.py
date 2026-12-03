"""Optional Tk graphical viewer for the Fly-In simulation.

Importing this module never imports :mod:`tkinter`; the toolkit is only
loaded when :func:`run_gui` actually opens a window. This keeps the
command-line build usable on machines without a graphical toolkit.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import TYPE_CHECKING, Any

import loader
from graph import NoPathError
from models import Network, Zone, ZoneType
from parser import ParseError
from pathfinder import PlanningError
from simulation import Move, SimulationError, Turn

if TYPE_CHECKING:
    import tkinter as tk
    from tkinter import ttk


class GuiError(Exception):
    """Raised when the graphical viewer cannot be started."""


_NEUTRAL = "#9aa0a6"
_INK = "#1f2937"
_MUTED = "#64748b"
_APP_BG = "#e9eef6"
_PANEL_BG = "#ffffff"
_CANVAS_BG = "#fbfcfe"
_GRID = "#e6ebf3"
_EDGE = "#94a3b8"
_ACCENT = "#2563eb"

_SANS = "DejaVu Sans"
_MONO = "DejaVu Sans Mono"

_CANVAS_W = 1000
_CANVAS_H = 700
_MAP_LEFT = 70.0
_MAP_RIGHT = 930.0
_MAP_TOP = 84.0
_MAP_BOTTOM = 540.0
_MAP_PAD = 48.0
_LEGEND_TOP = 590.0
_DRONE_RADIUS = 10.0
_DRONE_SPREAD = 14.0
_FRAME_MS = 700

_LABEL_FONT_SIZE = 9
_LABEL_CHAR_WIDTH = 5.4
_LABEL_HEIGHT = 13.0
_LABEL_REACH = 32.0
_LABEL_GAP = 3.0
_LABEL_ROWS = 24
_LABEL_GRID_STEP = 6.0
_LEADER = "#cbd5e1"

_REPO_ROOT = Path(__file__).resolve().parent

_Rect = tuple[float, float, float, float]
_Point = tuple[float, float]


def _scale(
    value: float, low: float, high: float, start: float, end: float
) -> float:
    """Map one coordinate into the drawing area with a fixed margin."""
    if high == low:
        return (start + end) / 2.0
    inner_start = start + _MAP_PAD
    inner_end = end - _MAP_PAD
    ratio = (value - low) / (high - low)
    return inner_start + ratio * (inner_end - inner_start)


def _label_sizes(names: list[str]) -> list[tuple[float, float]]:
    """Estimate the canvas size of each label without using Tk."""
    return [
        (len(name) * _LABEL_CHAR_WIDTH + 8.0, _LABEL_HEIGHT)
        for name in names
    ]


def _rect(center: _Point, size: tuple[float, float]) -> _Rect:
    """Return the axis-aligned rectangle covered by a centred label."""
    half_w = size[0] / 2.0
    half_h = size[1] / 2.0
    return (
        center[0] - half_w,
        center[1] - half_h,
        center[0] + half_w,
        center[1] + half_h,
    )


def _inside(rect: _Rect, bounds: _Rect) -> bool:
    """Return whether a rectangle is fully contained in the bounds."""
    return (
        rect[0] >= bounds[0]
        and rect[1] >= bounds[1]
        and rect[2] <= bounds[2]
        and rect[3] <= bounds[3]
    )


def _overlaps(first: _Rect, second: _Rect, gap: float) -> bool:
    """Return whether two rectangles overlap once a gap is added."""
    return (
        first[0] < second[2] + gap
        and first[2] > second[0] - gap
        and first[1] < second[3] + gap
        and first[3] > second[1] - gap
    )


def _label_candidates(
    anchor: _Point, size: tuple[float, float]
) -> list[_Point]:
    """Return candidate label centres in order of preference."""
    ax, ay = anchor
    half_w = size[0] / 2.0
    half_h = size[1] / 2.0
    below = ay + _LABEL_REACH + half_h
    above = ay - _LABEL_REACH - half_h
    candidates: list[_Point] = [
        (ax, below),
        (ax, above),
        (ax + _LABEL_REACH + half_w, ay),
        (ax - _LABEL_REACH - half_w, ay),
    ]
    step = size[1] + _LABEL_GAP
    for index in range(1, _LABEL_ROWS + 1):
        candidates.append((ax, below + index * step))
        candidates.append((ax, above - index * step))
    return candidates


def _grid_candidates(
    size: tuple[float, float], bounds: _Rect
) -> list[_Point]:
    """Return a deterministic grid of in-bounds label centres."""
    half_w = size[0] / 2.0
    half_h = size[1] / 2.0
    left, top, right, bottom = bounds
    candidates: list[_Point] = []
    y = top + half_h
    while y <= bottom - half_h:
        x = left + half_w
        while x <= right - half_w:
            candidates.append((x, y))
            x += _LABEL_GRID_STEP
        y += _LABEL_GRID_STEP
    return candidates


def _clamp_center(
    center: _Point, size: tuple[float, float], bounds: _Rect
) -> _Point:
    """Clamp a label centre so its rectangle stays inside the bounds."""
    left, top, right, bottom = bounds
    half_w = size[0] / 2.0
    half_h = size[1] / 2.0
    if size[0] >= right - left:
        x = (left + right) / 2.0
    else:
        x = min(max(center[0], left + half_w), right - half_w)
    if size[1] >= bottom - top:
        y = (top + bottom) / 2.0
    else:
        y = min(max(center[1], top + half_h), bottom - half_h)
    return (x, y)


def place_labels(
    anchors: list[tuple[float, float]],
    sizes: list[tuple[float, float]],
    bounds: tuple[float, float, float, float],
) -> list[tuple[float, float]]:
    """Place one label per anchor without overlaps.

    ``anchors`` holds the zone centres and ``sizes`` the estimated
    ``(width, height)`` of each label. ``bounds`` is the canvas area as
    ``(left, top, right, bottom)``. The returned list holds the centre of
    every label in the same order, keeping all labels inside the bounds
    and separated from each other.

    Placement is deterministic: labels prefer below, above, right and
    left of their anchor, then increasingly distant vertical rows, and
    finally a fixed grid scan as a last resort.
    """
    placed: list[_Rect] = []
    positions: list[_Point] = []
    for anchor, size in zip(anchors, sizes):
        chosen: _Point | None = None
        for candidate in _label_candidates(anchor, size):
            rect = _rect(candidate, size)
            if not _inside(rect, bounds):
                continue
            if any(_overlaps(rect, other, _LABEL_GAP) for other in placed):
                continue
            chosen = candidate
            break
        if chosen is None:
            for candidate in _grid_candidates(size, bounds):
                rect = _rect(candidate, size)
                if any(
                    _overlaps(rect, other, _LABEL_GAP)
                    for other in placed
                ):
                    continue
                chosen = candidate
                break
        if chosen is None:
            chosen = _clamp_center(anchor, size, bounds)
        positions.append(chosen)
        placed.append(_rect(chosen, size))
    return positions


def list_maps(root: Path) -> list[tuple[str, str]]:
    """Return sorted ``(label, path)`` pairs for every map below ``root``.

    The search uses ``root / "maps"`` when that directory exists and
    falls back to ``root`` itself otherwise. Only ``*.txt`` files are
    returned. Labels are POSIX-style paths relative to the map directory,
    without the suffix, so ``easy/01_linear_path`` is easy to read.
    """
    base = root / "maps"
    if not base.is_dir():
        base = root
    entries: list[tuple[str, str]] = []
    for path in base.rglob("*.txt"):
        if not path.is_file():
            continue
        label = path.relative_to(base).with_suffix("").as_posix()
        entries.append((label, str(path.resolve())))
    entries.sort(key=lambda entry: entry[0])
    return entries


def _select_map_label(
    choices: list[tuple[str, str]], path: str | None
) -> str | None:
    """Return the selector label that matches the active map path."""
    if path is None:
        return None
    try:
        target = Path(path).resolve()
    except OSError:
        return None
    for label, candidate in choices:
        try:
            if Path(candidate).resolve() == target:
                return label
        except OSError:
            continue
    return None


def _reload_state(path: str) -> tuple[Network, list[Turn], int]:
    """Load ``path`` and return fresh data reset to the first turn."""
    network, turns = loader.load_map(path)
    return network, turns, 0


def _derived_hex(word: str) -> str:
    """Build a stable colour from the character codes of a word."""
    total = sum(ord(char) for char in word.strip().lower())
    red = 48 + (total * 37) % 180
    green = 48 + (total * 17) % 180
    blue = 48 + (total * 7) % 180
    return f"#{red:02x}{green:02x}{blue:02x}"


class _GuiApp:
    """Canvas, controls and animation state for one simulation."""

    def __init__(
        self,
        tk_module: Any,
        ttk_module: Any,
        root: tk.Tk,
        network: Network,
        turns: list[Turn],
        path: str | None = None,
    ) -> None:
        """Store the data, build the widgets and project the zones."""
        self._tk = tk_module
        self._ttk = ttk_module
        self._root = root
        self._network = network
        self._turns = turns
        self._path = path
        self._index = 0
        self._playing = False
        self._after_id: str | None = None
        self._map_choices = list_maps(_REPO_ROOT)
        self._path_by_label = {
            label: candidate for label, candidate in self._map_choices
        }
        self._current_label = _select_map_label(
            self._map_choices, path
        )
        self._canvas: tk.Canvas
        self._play_button: ttk.Button
        self._turn_var: tk.StringVar
        self._subtitle_var: tk.StringVar
        self._makespan_var: tk.StringVar
        self._selector_var: tk.StringVar
        self._status_var: tk.StringVar
        self._map_selector: ttk.Combobox
        self._status_label: ttk.Label
        self._zone_centers = self._compute_centers()
        self._label_positions: dict[str, _Point] = {}
        self._make_root()
        self._build_widgets()

    def start(self) -> None:
        """Draw the first frame and enter the Tk event loop."""
        self._root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._redraw()
        self._root.mainloop()

    def _compute_centers(self) -> dict[str, tuple[float, float]]:
        """Project every zone coordinate into canvas space."""
        zones = list(self._network.zones.values())
        if not zones:
            return {}
        xs = [zone.x for zone in zones]
        ys = [zone.y for zone in zones]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        centers: dict[str, tuple[float, float]] = {}
        for zone in zones:
            cx = _scale(
                float(zone.x),
                float(min_x),
                float(max_x),
                _MAP_LEFT,
                _MAP_RIGHT,
            )
            cy = _scale(
                float(zone.y),
                float(min_y),
                float(max_y),
                _MAP_TOP,
                _MAP_BOTTOM,
            )
            centers[zone.name] = (cx, cy)
        return centers

    def _make_root(self) -> None:
        """Configure the root window and the ttk theme."""
        self._root.title("Fly-In")
        self._root.configure(background=_APP_BG)
        style = self._ttk.Style(self._root)
        try:
            style.theme_use("clam")
        except self._tk.TclError:
            pass
        style.configure("TFrame", background=_PANEL_BG)
        style.configure(
            "TLabel",
            background=_PANEL_BG,
            foreground=_INK,
            font=(_SANS, 11),
        )
        style.configure(
            "Muted.TLabel",
            background=_PANEL_BG,
            foreground=_MUTED,
            font=(_SANS, 10),
        )
        style.configure(
            "Status.TLabel",
            background=_PANEL_BG,
            foreground=_MUTED,
            font=(_SANS, 10),
        )
        style.configure(
            "Error.TLabel",
            background=_PANEL_BG,
            foreground="#b91c1c",
            font=(_SANS, 10),
        )
        style.configure(
            "Title.TLabel",
            background=_PANEL_BG,
            foreground=_INK,
            font=(_SANS, 20, "bold"),
        )
        style.configure(
            "Turn.TLabel",
            background=_PANEL_BG,
            foreground=_ACCENT,
            font=(_MONO, 13, "bold"),
        )
        style.configure(
            "TButton",
            font=(_SANS, 10, "bold"),
            padding=(14, 7),
        )
        style.configure(
            "Accent.TButton",
            background=_ACCENT,
            foreground="#ffffff",
        )
        style.map(
            "Accent.TButton",
            background=[("active", "#1d4ed8")],
        )

    def _build_widgets(self) -> None:
        """Create the header, map selector, canvas and controls."""
        shell = self._ttk.Frame(
            self._root, padding=(20, 16, 20, 10)
        )
        shell.pack(fill="both", expand=True)
        header = self._ttk.Frame(shell)
        header.pack(fill="x", pady=(0, 8))
        self._ttk.Label(
            header, text="FLY-IN", style="Title.TLabel"
        ).pack(side="left")
        self._subtitle_var = self._tk.StringVar(
            master=self._root, value=self._subtitle_text()
        )
        self._ttk.Label(
            header, textvariable=self._subtitle_var, style="Muted.TLabel"
        ).pack(side="left", padx=(14, 0))
        self._selector_var = self._tk.StringVar(
            master=self._root, value=self._current_label or ""
        )
        selector = self._ttk.Frame(header)
        selector.pack(side="right")
        self._ttk.Label(
            selector, text="Mapa", style="Muted.TLabel"
        ).pack(side="left", padx=(0, 6))
        self._map_selector = self._ttk.Combobox(
            selector,
            textvariable=self._selector_var,
            values=[label for label, _ in self._map_choices],
            state="readonly",
            width=34,
        )
        self._map_selector.pack(side="left")
        self._map_selector.bind(
            "<<ComboboxSelected>>", self._on_map_selected
        )
        self._canvas = self._tk.Canvas(
            shell,
            width=_CANVAS_W,
            height=_CANVAS_H,
            background=_CANVAS_BG,
            highlightthickness=0,
        )
        self._canvas.pack()
        controls = self._ttk.Frame(shell)
        controls.pack(fill="x", pady=(10, 0))
        self._ttk.Button(
            controls, text="\u25c0 Anterior", command=self._on_prev
        ).pack(side="left")
        self._play_button = self._ttk.Button(
            controls,
            text="\u25b6 Play",
            style="Accent.TButton",
            command=self._on_play,
        )
        self._play_button.pack(side="left", padx=8)
        self._ttk.Button(
            controls, text="Pr\u00f3ximo \u25b6", command=self._on_next
        ).pack(side="left")
        self._turn_var = self._tk.StringVar(master=self._root, value="")
        self._ttk.Label(
            controls, textvariable=self._turn_var, style="Turn.TLabel"
        ).pack(side="left", padx=(22, 0))
        self._makespan_var = self._tk.StringVar(
            master=self._root,
            value=f"Makespan: {self._makespan()}",
        )
        self._ttk.Label(
            controls,
            textvariable=self._makespan_var,
            style="Muted.TLabel",
        ).pack(side="right")
        self._status_var = self._tk.StringVar(master=self._root, value="")
        self._status_label = self._ttk.Label(
            shell,
            textvariable=self._status_var,
            style="Status.TLabel",
            anchor="w",
        )
        self._status_label.pack(fill="x", pady=(6, 0))

    def _subtitle_text(self) -> str:
        """Return the header subtitle for the current network."""
        return (
            f"{self._network.start}  \u2192  {self._network.end}"
            f"   \u00b7   {self._network.nb_drones} drones"
        )

    def _on_map_selected(self, event: Any) -> None:
        """Reload the chosen map without discarding the old view on error."""
        label = self._selector_var.get()
        path = self._path_by_label.get(label)
        if path is None:
            return
        self._pause()
        try:
            network, turns, index = _reload_state(path)
        except (
            OSError,
            ParseError,
            NoPathError,
            PlanningError,
            SimulationError,
        ) as exc:
            self._set_status(
                f"Erro ao carregar {label}: {exc}", error=True
            )
            self._selector_var.set(self._current_label or "")
            return
        self._network = network
        self._turns = turns
        self._path = path
        self._index = index
        self._zone_centers = self._compute_centers()
        self._label_positions = {}
        self._current_label = label
        self._selector_var.set(label)
        self._subtitle_var.set(self._subtitle_text())
        self._makespan_var.set(f"Makespan: {self._makespan()}")
        self._set_status(f"Carregado: {label}", error=False)
        self._redraw()

    def _set_status(self, text: str, error: bool) -> None:
        """Show a short status message, in red when it reports an error."""
        self._status_var.set(text)
        style = "Error.TLabel" if error else "Status.TLabel"
        self._status_label.configure(style=style)

    def _redraw(self) -> None:
        """Repaint the whole canvas for the current turn."""
        self._canvas.delete("all")
        self._draw_background()
        self._draw_connections()
        self._layout_labels()
        self._draw_leaders()
        self._draw_zones()
        self._draw_legend()
        if self._turns:
            self._draw_drones()
        self._update_labels()

    def _layout_labels(self) -> None:
        """Compute collision-free label positions for every zone."""
        zones = [
            zone
            for zone in self._network.zones.values()
            if zone.name in self._zone_centers
        ]
        anchors = [self._zone_centers[zone.name] for zone in zones]
        sizes = _label_sizes([zone.name for zone in zones])
        bounds = (_MAP_LEFT, _MAP_TOP, _MAP_RIGHT, _MAP_BOTTOM)
        positions = place_labels(anchors, sizes, bounds)
        self._label_positions = {
            zone.name: position
            for zone, position in zip(zones, positions)
        }

    def _draw_leaders(self) -> None:
        """Draw thin guide lines linking moved labels to their zones."""
        for zone in self._network.zones.values():
            center = self._zone_centers.get(zone.name)
            label = self._label_positions.get(zone.name)
            if center is None or label is None:
                continue
            size = _label_sizes([zone.name])[0]
            below = (
                center[0],
                center[1] + _LABEL_REACH + size[1] / 2.0,
            )
            if math.hypot(label[0] - below[0], label[1] - below[1]) < 1.0:
                continue
            radius = self._zone_radius(zone)
            start = self._ray_point(center, label, radius)
            end = self._label_edge(label, size, center)
            self._canvas.create_line(
                start[0],
                start[1],
                end[0],
                end[1],
                fill=_LEADER,
                width=1,
            )

    def _ray_point(
        self, start: _Point, target: _Point, distance: float
    ) -> _Point:
        """Return the point ``distance`` from ``start`` toward ``target``."""
        dx = target[0] - start[0]
        dy = target[1] - start[1]
        length = math.hypot(dx, dy)
        if length == 0.0:
            return start
        return (
            start[0] + dx / length * distance,
            start[1] + dy / length * distance,
        )

    def _label_edge(
        self, label: _Point, size: tuple[float, float], target: _Point
    ) -> _Point:
        """Return where the line from a label centre meets its edge."""
        dx = target[0] - label[0]
        dy = target[1] - label[1]
        half_w = size[0] / 2.0
        half_h = size[1] / 2.0
        scale = math.inf
        if dx != 0.0:
            scale = min(scale, half_w / abs(dx))
        if dy != 0.0:
            scale = min(scale, half_h / abs(dy))
        if math.isinf(scale):
            return label
        return (label[0] + dx * scale, label[1] + dy * scale)

    def _zone_radius(self, zone: Zone) -> float:
        """Return the drawing radius of a zone marker."""
        return 26.0 if zone.is_special else 22.0

    def _draw_background(self) -> None:
        """Paint a faint dot grid behind the map."""
        y = _MAP_TOP
        while y <= _MAP_BOTTOM:
            x = _MAP_LEFT
            while x <= _MAP_RIGHT:
                self._canvas.create_oval(
                    x - 1,
                    y - 1,
                    x + 1,
                    y + 1,
                    fill=_GRID,
                    outline="",
                )
                x += 28.0
            y += 28.0

    def _draw_connections(self) -> None:
        """Draw every connection as a soft line between zone centres."""
        for connection in self._network.connections.values():
            first = self._zone_centers.get(connection.a)
            second = self._zone_centers.get(connection.b)
            if first is None or second is None:
                continue
            self._canvas.create_line(
                first[0],
                first[1],
                second[0],
                second[1],
                fill=_EDGE,
                width=2,
                capstyle="round",
            )

    def _draw_zones(self) -> None:
        """Draw every zone with its colour, name and type cues."""
        for zone in self._network.zones.values():
            center = self._zone_centers.get(zone.name)
            if center is not None:
                self._draw_zone(zone, center)

    def _draw_zone(
        self, zone: Zone, center: tuple[float, float]
    ) -> None:
        """Draw a single zone, its label and its status markers."""
        cx, cy = center
        radius = self._zone_radius(zone)
        fill = self._resolve_color(zone)
        outline, width, dash = self._zone_style(zone)
        left = cx - radius
        top = cy - radius
        right = cx + radius
        bottom = cy + radius
        if dash is None:
            self._canvas.create_oval(
                left,
                top,
                right,
                bottom,
                fill=fill,
                outline=outline,
                width=width,
            )
        else:
            self._canvas.create_oval(
                left,
                top,
                right,
                bottom,
                fill=fill,
                outline=outline,
                width=width,
                dash=dash,
            )
        if zone.is_special:
            accent = self._special_accent(zone)
            self._canvas.create_oval(
                left - 5,
                top - 5,
                right + 5,
                bottom + 5,
                outline=accent,
                width=2,
            )
            caption = (
                "START"
                if zone.name == self._network.start
                else "END"
            )
            self._canvas.create_text(
                cx,
                top - 16,
                text=caption,
                fill=accent,
                font=(_MONO, 8, "bold"),
            )
        if zone.zone_type is ZoneType.PRIORITY:
            self._canvas.create_text(
                right - 4,
                top + 2,
                text="\u2605",
                fill="#f59e0b",
                font=(_SANS, 12, "bold"),
            )
        elif zone.zone_type is ZoneType.BLOCKED:
            spread = radius * 0.55
            self._canvas.create_line(
                cx - spread,
                cy - spread,
                cx + spread,
                cy + spread,
                fill="#ef4444",
                width=3,
            )
            self._canvas.create_line(
                cx - spread,
                cy + spread,
                cx + spread,
                cy - spread,
                fill="#ef4444",
                width=3,
            )
        label = self._label_positions.get(
            zone.name, (cx, bottom + 12.0)
        )
        self._canvas.create_text(
            label[0],
            label[1],
            text=zone.name,
            fill=_INK,
            font=(_MONO, _LABEL_FONT_SIZE, "bold"),
        )

    def _zone_style(
        self, zone: Zone
    ) -> tuple[str, int, tuple[int, int] | None]:
        """Return outline colour, width and dash pattern for a zone."""
        outline = "#334155"
        width = 2
        dash: tuple[int, int] | None = None
        if zone.zone_type is ZoneType.PRIORITY:
            outline = "#f59e0b"
            width = 3
        elif zone.zone_type is ZoneType.RESTRICTED:
            outline = "#8b5cf6"
            width = 3
            dash = (5, 3)
        elif zone.zone_type is ZoneType.BLOCKED:
            outline = "#ef4444"
            width = 3
        if zone.name == self._network.start:
            outline = "#10b981"
            width = 3
        elif zone.name == self._network.end:
            outline = "#ef4444"
            width = 3
        return outline, width, dash

    def _special_accent(self, zone: Zone) -> str:
        """Return the ring colour used for start and end zones."""
        if zone.name == self._network.end:
            return "#dc2626"
        return "#059669"

    def _resolve_color(self, zone: Zone) -> str:
        """Return a usable Tk colour for a zone."""
        word = zone.color
        if word is None:
            return _NEUTRAL
        try:
            self._root.winfo_rgb(word)
        except self._tk.TclError:
            return _derived_hex(word)
        return word

    def _draw_legend(self) -> None:
        """Draw a compact colour-to-zones legend below the map."""
        groups: dict[str | None, list[Zone]] = {}
        for zone in self._network.zones.values():
            key = zone.color.strip().lower() if zone.color else None
            groups.setdefault(key, []).append(zone)
        self._canvas.create_text(
            30,
            _LEGEND_TOP,
            text="LEGEND",
            anchor="w",
            fill=_MUTED,
            font=(_MONO, 9, "bold"),
        )
        x = 30.0
        y = _LEGEND_TOP + 24.0
        for key, zones in groups.items():
            label = "neutral" if key is None else key
            names = ", ".join(
                self._legend_name(zone) for zone in zones
            )
            text = f"{label}: {names}"
            width = 24.0 + len(text) * 6.3
            if x + width > _CANVAS_W - 24:
                x = 30.0
                y += 19.0
            if y > _CANVAS_H - 12:
                break
            self._canvas.create_oval(
                x,
                y - 6,
                x + 12,
                y + 6,
                fill=self._resolve_color(zones[0]),
                outline="#334155",
            )
            self._canvas.create_text(
                x + 18,
                y,
                text=text,
                anchor="w",
                fill=_INK,
                font=(_SANS, 9),
            )
            x += width + 22.0

    def _legend_name(self, zone: Zone) -> str:
        """Return a short legend label for a zone."""
        if zone.zone_type is ZoneType.NORMAL:
            return zone.name
        return f"{zone.name} ({zone.zone_type.value})"

    def _draw_drones(self) -> None:
        """Draw every drone at its latest known position."""
        positions = self._positions(self._index)
        groups: dict[tuple[int, int], list[int]] = {}
        for drone_id, point in positions.items():
            key = (round(point[0]), round(point[1]))
            groups.setdefault(key, []).append(drone_id)
        for (anchor_x, anchor_y), drone_ids in groups.items():
            drone_ids.sort()
            count = len(drone_ids)
            for slot, drone_id in enumerate(drone_ids):
                if count == 1:
                    x = float(anchor_x)
                    y = float(anchor_y)
                else:
                    angle = 2.0 * math.pi * slot / count
                    x = anchor_x + _DRONE_SPREAD * math.cos(angle)
                    y = anchor_y + _DRONE_SPREAD * math.sin(angle)
                self._canvas.create_oval(
                    x - _DRONE_RADIUS,
                    y - _DRONE_RADIUS,
                    x + _DRONE_RADIUS,
                    y + _DRONE_RADIUS,
                    fill="#0f172a",
                    outline="#fbbf24",
                    width=2,
                )
                self._canvas.create_text(
                    x,
                    y,
                    text=str(drone_id),
                    fill="#fbbf24",
                    font=(_MONO, 9, "bold"),
                )

    def _positions(
        self, index: int
    ) -> dict[int, tuple[float, float]]:
        """Return every drone's canvas point after the given turn."""
        start = self._zone_centers.get(
            self._network.start, (0.0, 0.0)
        )
        positions: dict[int, tuple[float, float]] = {
            drone_id: start
            for drone_id in range(1, self._network.nb_drones + 1)
        }
        for turn in self._turns[: index + 1]:
            for move in turn.moves:
                point = self._move_point(move)
                if point is not None:
                    positions[move.drone_id] = point
        return positions

    def _move_point(
        self, move: Move
    ) -> tuple[float, float] | None:
        """Return the canvas point described by a move, if any."""
        if move.zone is not None:
            return self._zone_centers.get(move.zone)
        if move.link is not None:
            first = self._zone_centers.get(move.link[0])
            second = self._zone_centers.get(move.link[1])
            if first is None or second is None:
                return None
            return (
                (first[0] + second[0]) / 2.0,
                (first[1] + second[1]) / 2.0,
            )
        return None

    def _makespan(self) -> int:
        """Return the number of the final turn, or zero."""
        if not self._turns:
            return 0
        return self._turns[-1].number

    def _update_labels(self) -> None:
        """Refresh the turn counter label."""
        current = 0
        if self._turns:
            current = self._turns[self._index].number
        self._turn_var.set(f"T {current}/{self._makespan()}")

    def _on_prev(self) -> None:
        """Move one turn back and repaint."""
        self._pause()
        if self._index > 0:
            self._index -= 1
            self._redraw()

    def _on_next(self) -> None:
        """Move one turn forward and repaint."""
        self._pause()
        if self._index < len(self._turns) - 1:
            self._index += 1
            self._redraw()

    def _on_play(self) -> None:
        """Toggle automatic playback."""
        if self._playing:
            self._pause()
            return
        if not self._turns:
            return
        if self._index >= len(self._turns) - 1:
            self._index = 0
            self._redraw()
        self._playing = True
        self._play_button.configure(text="\u23f8 Pause")
        self._schedule()

    def _pause(self) -> None:
        """Stop playback and cancel any pending timer."""
        self._playing = False
        if self._after_id is not None:
            self._root.after_cancel(self._after_id)
            self._after_id = None
        self._play_button.configure(text="\u25b6 Play")

    def _schedule(self) -> None:
        """Queue the next animation frame."""
        self._after_id = self._root.after(_FRAME_MS, self._tick)

    def _tick(self) -> None:
        """Advance one frame while playback is active."""
        self._after_id = None
        if not self._playing:
            return
        if self._index >= len(self._turns) - 1:
            self._pause()
            return
        self._index += 1
        self._redraw()
        self._schedule()

    def _on_close(self) -> None:
        """Cancel playback and close the window."""
        self._pause()
        self._root.destroy()


def run_gui(
    network: Network,
    turns: list[Turn],
    path: str | None = None,
) -> None:
    """Display the network and simulated drones in a Tk window.

    ``path`` is the map currently shown; it is preselected in the map
    selector. The toolkit is imported lazily so importing this module
    works on systems without Tk. A missing toolkit or a missing display
    is reported as :class:`GuiError` instead of leaking a traceback.
    """
    try:
        import tkinter as tk
        from tkinter import ttk
    except ImportError:
        raise GuiError(
            "GUI requires tkinter (install python3-tk)"
        ) from None
    try:
        root = tk.Tk()
    except tk.TclError:
        raise GuiError("cannot open window (no display)") from None
    app = _GuiApp(tk, ttk, root, network, turns, path)
    app.start()
