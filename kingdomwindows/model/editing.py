"""Pure geometry for the layout editor.

"Scene" rects are in virtual-screen physical pixels (the editor's canvas uses the same units);
slot rects (Slot.rect) are relative to their monitor's top-left corner.
"""
from __future__ import annotations

from .geometry import MonitorInfo, Rect
from .layout import Layout, Slot

SNAP_PX = 8
MIN_SIZE = 50


def _edges(rects: list[Rect]) -> tuple[list[int], list[int]]:
    xs = sorted({r.x for r in rects} | {r.right for r in rects})
    ys = sorted({r.y for r in rects} | {r.bottom for r in rects})
    return xs, ys


def _snap_delta(values: list[int], targets: list[int], threshold: int) -> int:
    best: int | None = None
    for v in values:
        for t in targets:
            d = t - v
            if abs(d) <= threshold and (best is None or abs(d) < abs(best)):
                best = d
    return best or 0


def snap_move(rect: Rect, targets: list[Rect], threshold: int = SNAP_PX) -> Rect:
    """Shift `rect` so its nearest edge lines up with a target edge, if one is within `threshold`."""
    xs, ys = _edges(targets)
    dx = _snap_delta([rect.x, rect.right], xs, threshold)
    dy = _snap_delta([rect.y, rect.bottom], ys, threshold)
    return rect.offset(dx, dy)


def snap_resize(rect: Rect, targets: list[Rect], threshold: int = SNAP_PX) -> Rect:
    """Snap the right and bottom edges (the ones a bottom-right resize handle moves)."""
    xs, ys = _edges(targets)
    dx = _snap_delta([rect.right], xs, threshold)
    dy = _snap_delta([rect.bottom], ys, threshold)
    return Rect(rect.x, rect.y, rect.w + dx, rect.h + dy)


def clamp_into(rect: Rect, bounds: Rect) -> Rect:
    """Keep `rect` inside `bounds`: shrink it if needed (not below MIN_SIZE), then move it in."""
    w = min(max(rect.w, MIN_SIZE), bounds.w)
    h = min(max(rect.h, MIN_SIZE), bounds.h)
    x = min(max(rect.x, bounds.x), bounds.right - w)
    y = min(max(rect.y, bounds.y), bounds.bottom - h)
    return Rect(x, y, w, h)


def with_aspect(rect: Rect, ratio: float) -> Rect:
    """Same width, height set from `ratio` (= width / height)."""
    return Rect(rect.x, rect.y, rect.w, max(1, round(rect.w / ratio)))


def monitor_at(rect: Rect, monitors: list[MonitorInfo]) -> MonitorInfo | None:
    cx, cy = rect.center
    return next((m for m in monitors if m.rect.contains(cx, cy)), None)


def move_slot(start: Rect, dx: int, dy: int, monitors: list[MonitorInfo],
              others: list[Rect]) -> tuple[MonitorInfo, Rect]:
    """Drag a slot by (dx, dy): snap to other slots and monitor edges, pick the monitor under its
    center (or stay on the old one), and keep it inside that monitor."""
    moved = snap_move(start.offset(dx, dy), others + [m.rect for m in monitors])
    mon = monitor_at(moved, monitors) or monitor_at(start, monitors) or monitors[0]
    return mon, clamp_into(moved, mon.rect)


def resize_slot(start: Rect, dx: int, dy: int, monitor: MonitorInfo, others: list[Rect],
                aspect: float | None = None) -> Rect:
    """Drag the bottom-right handle by (dx, dy). The top-left corner never moves."""
    rect = Rect(start.x, start.y, max(MIN_SIZE, start.w + dx), max(MIN_SIZE, start.h + dy))
    rect = snap_resize(rect, others + [monitor.rect])
    max_w, max_h = monitor.rect.right - start.x, monitor.rect.bottom - start.y
    w, h = min(rect.w, max_w), min(rect.h, max_h)
    if aspect:
        h = max(1, round(w / aspect))
        if h > max_h:
            h = max_h
            w = round(h * aspect)
    return clamp_into(Rect(start.x, start.y, w, h), monitor.rect)


def slot_scene_rect(slot: Slot, monitors: list[MonitorInfo]) -> Rect | None:
    """The slot in virtual-screen coordinates, or None if its monitor is not connected."""
    mon = next((m for m in monitors if m.id == slot.monitor_id), None)
    return slot.rect.offset(mon.rect.x, mon.rect.y) if mon else None


def place_slot(slot: Slot, monitor: MonitorInfo, scene: Rect) -> None:
    slot.monitor_id = monitor.id
    slot.rect = scene.offset(-monitor.rect.x, -monitor.rect.y)


def add_slot(layout: Layout, monitor: MonitorInfo) -> int:
    """Append a quarter-size slot near the monitor's top-left (cascading); returns its index."""
    w, h = max(MIN_SIZE, monitor.rect.w // 4), max(MIN_SIZE, monitor.rect.h // 4)
    k = sum(1 for s in layout.slots if s.monitor_id == monitor.id)
    off = (k * 40) % max(1, min(monitor.rect.w - w, monitor.rect.h - h) + 1)
    layout.slots.append(Slot(monitor.id, Rect(off, off, w, h), is_main=not layout.slots))
    return len(layout.slots) - 1


def set_main(layout: Layout, index: int) -> None:
    for i, slot in enumerate(layout.slots):
        slot.is_main = i == index


def delete_slot(layout: Layout, index: int) -> None:
    if len(layout.slots) <= 1:
        raise ValueError("A layout needs at least one slot.")
    was_main = layout.slots[index].is_main
    del layout.slots[index]
    if was_main:
        layout.slots[0].is_main = True
