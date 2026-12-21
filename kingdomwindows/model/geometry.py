"""Plain geometry types. Coordinates are physical pixels."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + self.w // 2, self.y + self.h // 2)

    def contains(self, px: int, py: int) -> bool:
        return self.x <= px < self.right and self.y <= py < self.bottom

    def offset(self, dx: int, dy: int) -> Rect:
        return Rect(self.x + dx, self.y + dy, self.w, self.h)


def monitor_id(device: str, width: int, height: int) -> str:
    return f"{device}@{width}x{height}"


@dataclass(frozen=True)
class MonitorInfo:
    device: str   # e.g. "\\.\DISPLAY1"
    rect: Rect    # virtual-screen coordinates
    work: Rect    # work area (excludes taskbar)
    primary: bool = False

    @property
    def id(self) -> str:
        return monitor_id(self.device, self.rect.w, self.rect.h)


def split(total: int, n: int) -> list[tuple[int, int]]:
    """Split `total` pixels into n (start, size) parts; the last part absorbs the remainder."""
    if n < 1:
        raise ValueError("n must be >= 1")
    size = total // n
    parts = [(i * size, size) for i in range(n)]
    start = parts[-1][0]
    parts[-1] = (start, total - start)
    return parts
