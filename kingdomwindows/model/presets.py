"""Layout presets. All rects are relative to their monitor's top-left."""
from __future__ import annotations

from .geometry import MonitorInfo, Rect, split
from .layout import Layout, Slot

SIDES = ("bottom", "top", "left", "right")


def main_plus_strip(monitor: MonitorInfo, side: str = "bottom", n: int = 4,
                    strip_fraction: float = 0.25) -> Layout:
    if side not in SIDES:
        raise ValueError(f"side must be one of {SIDES}")
    if n < 1:
        raise ValueError("n must be >= 1")
    if not 0 < strip_fraction < 1:
        raise ValueError("strip_fraction must be between 0 and 1")
    W, H, mid = monitor.rect.w, monitor.rect.h, monitor.id
    if side in ("bottom", "top"):
        sh = round(H * strip_fraction)
        main_y = 0 if side == "bottom" else sh
        strip_y = H - sh if side == "bottom" else 0
        main = Slot(mid, Rect(0, main_y, W, H - sh), True)
        smalls = [Slot(mid, Rect(x, strip_y, w, sh)) for x, w in split(W, n)]
    else:
        sw = round(W * strip_fraction)
        main_x = 0 if side == "right" else sw
        strip_x = W - sw if side == "right" else 0
        main = Slot(mid, Rect(main_x, 0, W - sw, H), True)
        smalls = [Slot(mid, Rect(strip_x, y, sw, h)) for y, h in split(H, n)]
    return Layout([main, *smalls])


def _grid_slots(monitor: MonitorInfo, cols: int, rows: int) -> list[Slot]:
    if cols < 1 or rows < 1:
        raise ValueError("cols and rows must be >= 1")
    return [
        Slot(monitor.id, Rect(x, y, w, h))
        for y, h in split(monitor.rect.h, rows)
        for x, w in split(monitor.rect.w, cols)
    ]


def grid(monitor: MonitorInfo, cols: int, rows: int) -> Layout:
    slots = _grid_slots(monitor, cols, rows)
    slots[0].is_main = True
    return Layout(slots)


def main_plus_grid(main_monitor: MonitorInfo, grid_monitor: MonitorInfo, cols: int, rows: int) -> Layout:
    main = Slot(main_monitor.id, Rect(0, 0, main_monitor.rect.w, main_monitor.rect.h), True)
    return Layout([main, *_grid_slots(grid_monitor, cols, rows)])


def grid_across_all(monitors: list[MonitorInfo], cols_per_monitor: int, rows: int) -> Layout:
    if not monitors:
        raise ValueError("need at least one monitor")
    slots = [s for m in monitors for s in _grid_slots(m, cols_per_monitor, rows)]
    slots[0].is_main = True
    return Layout(slots)


PRESETS = {
    "main_plus_strip": "Main + strip of small slots",
    "grid": "Grid (first cell is main)",
    "main_plus_grid": "Main on one monitor + grid on another",
    "grid_across_all": "Grid across all monitors",
}


def build_preset(kind: str, monitors: list[MonitorInfo], *, monitor: int = 0, second_monitor: int = 1,
                 side: str = "bottom", n: int = 4, strip_fraction: float = 0.25,
                 cols: int = 2, rows: int = 2) -> Layout:
    """Build a preset from UI parameters (monitor arguments are indexes into `monitors`)."""
    if not monitors:
        raise ValueError("No monitors found.")

    def pick(i: int) -> MonitorInfo:
        if not 0 <= i < len(monitors):
            raise ValueError(f"Monitor {i + 1} is not connected.")
        return monitors[i]

    if kind == "main_plus_strip":
        return main_plus_strip(pick(monitor), side, n, strip_fraction)
    if kind == "grid":
        return grid(pick(monitor), cols, rows)
    if kind == "main_plus_grid":
        if monitor == second_monitor:
            raise ValueError("Choose two different monitors.")
        return main_plus_grid(pick(monitor), pick(second_monitor), cols, rows)
    if kind == "grid_across_all":
        return grid_across_all(monitors, cols, rows)
    raise ValueError(f"Unknown preset {kind!r}.")
