"""Layouts: slots positioned relative to a monitor's top-left corner."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .geometry import MonitorInfo, Rect, split


@dataclass
class Slot:
    monitor_id: str
    rect: Rect          # relative to the monitor's top-left, physical pixels
    is_main: bool = False


@dataclass
class Layout:
    slots: list[Slot] = field(default_factory=list)

    def validate(self) -> None:
        if not self.slots:
            raise ValueError("layout needs at least one slot")
        mains = sum(1 for s in self.slots if s.is_main)
        if mains != 1:
            raise ValueError(f"layout needs exactly one main slot, found {mains}")
        for i, s in enumerate(self.slots):
            if s.rect.w <= 0 or s.rect.h <= 0:
                raise ValueError(f"slot {i} has a non-positive size")

    @property
    def main_index(self) -> int:
        for i, s in enumerate(self.slots):
            if s.is_main:
                return i
        raise ValueError("layout has no main slot")


@dataclass(frozen=True)
class Resolved:
    rects: list[Rect]              # screen rect per slot, same order as layout.slots
    missing_monitors: list[str]    # monitor ids that are not connected


def resolve_slots(layout: Layout, monitors: list[MonitorInfo]) -> Resolved:
    """Convert slot rects to screen rects; slots on missing monitors go to a grid on the primary."""
    by_id = {m.id: m for m in monitors}
    primary = next((m for m in monitors if m.primary), monitors[0])
    rects: list[Rect | None] = []
    missing_idx: list[int] = []
    missing_ids: list[str] = []
    for i, slot in enumerate(layout.slots):
        mon = by_id.get(slot.monitor_id)
        if mon is None:
            rects.append(None)
            missing_idx.append(i)
            if slot.monitor_id not in missing_ids:
                missing_ids.append(slot.monitor_id)
        else:
            rects.append(slot.rect.offset(mon.rect.x, mon.rect.y))
    if missing_idx:
        k = len(missing_idx)
        cols = math.ceil(math.sqrt(k))
        rows = math.ceil(k / cols)
        xs = split(primary.rect.w, cols)
        ys = split(primary.rect.h, rows)
        for j, idx in enumerate(missing_idx):
            cx, cw = xs[j % cols]
            cy, ch = ys[j // cols]
            rects[idx] = Rect(primary.rect.x + cx, primary.rect.y + cy, cw, ch)
    return Resolved(rects=rects, missing_monitors=missing_ids)  # type: ignore[arg-type]
