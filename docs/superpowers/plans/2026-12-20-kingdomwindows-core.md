# KingdomWindows Core (Plan 1 of 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a runnable tray app that discovers game windows, arranges them into a profile's layout (borderless), swaps a client into the main slot with Ctrl+F1…F12 or the cycle hotkeys, focuses in place on hover, and shows a click-through overlay. Profiles are JSON files edited by hand.

**Architecture:** One Python process, all logic on the Qt main thread. A Qt-free engine (`model/`, `engine/`, `input/`, `runtime.py`) talks to Windows only through a `WinAPI` Protocol. The real implementation (`win32/`) uses ctypes; tests use an in-memory `FakeWin32`. The Qt layer (`ui/`, `app.py`) drives the engine with timers and draws the tray and overlay.

**Tech Stack:** Python 3.13 (64-bit), PySide6, ctypes, pytest, pytest-qt.

**Spec:** `docs/superpowers/specs/2026-12-20-kingdomwindows-design.md`

**Not in this plan (Plan 2):** the settings window (Profiles, Clients, Layout, Hotkeys and Options tabs), the visual layout editor, the click-to-assign UI, hotkey capture, and PyInstaller packaging. Until then, profiles are edited as JSON and reloaded from the tray.

## Global Constraints

- Windows 10/11 only; **64-bit** Python 3.13.
- Runtime dependency: `PySide6>=6.8`. Dev dependencies: `pytest>=8`, `pytest-qt>=4.4`.
- **Spec deviation (deliberate):** all Win32 access uses `ctypes` only, so there are no `pywin32` or `psutil` dependencies.
- **Spec deviation (deliberate):** the renamed title format is `"<Profile name> - <Client name>"`, with an ASCII hyphen.
- **Spec deviation (deliberate):** the single-instance guard uses `QLocalServer`/`QLocalSocket` instead of a named mutex. It is equivalent and can also signal the running instance.
- Only `kingdomwindows/win32/` calls Win32 APIs. `model/`, `engine/`, `input/` and `runtime.py` never import PySide6.
- Only `engine/` changes window state; only `FocusController` changes focus.
- Config folder: `%APPDATA%\KingdomWindows\`, with `settings.json`, `profiles\<name>.json` and `logs\kingdomwindows.log` (rotating, 5 × 1 MB).
- Default hotkeys: Ctrl+F1…Ctrl+F12 (clients 1–12), Ctrl+Alt+Right (cycle next), Ctrl+Alt+Left (cycle previous), Ctrl+Alt+H (toggle hover). Re-apply has no default.
- Hover: poll every 30 ms, default delay 150 ms, cooldown ends after the cursor moves ≥ 4 px. Discovery: every 1000 ms.
- No input broadcasting of any kind.
- Test command (PowerShell, repo root): `.venv\Scripts\python -m pytest`. Integration tests: `.venv\Scripts\python -m pytest -m integration`.

## File Map

```
pyproject.toml                       package + deps + pytest config
README.md                            how to run, where profiles live
kingdomwindows/__init__.py
kingdomwindows/__main__.py           python -m kingdomwindows
kingdomwindows/app.py                AppController, main(), logging, single instance, admin restart
kingdomwindows/runtime.py            Runtime: composes engine for the active profile; SlotView
kingdomwindows/storage.py            Store: JSON load/save/quarantine, default profiles on first run
kingdomwindows/model/__init__.py
kingdomwindows/model/geometry.py     Rect, MonitorInfo, monitor_id, split
kingdomwindows/model/layout.py       Slot, Layout, Resolved, resolve_slots
kingdomwindows/model/presets.py      main_plus_strip, grid, main_plus_grid, grid_across_all
kingdomwindows/model/hotkey.py       Hotkey, parse_hotkey, MOD_* constants
kingdomwindows/model/profile.py      Profile + parts, validate, to/from dict, default_profiles
kingdomwindows/model/settings.py     Settings + to/from dict
kingdomwindows/engine/__init__.py
kingdomwindows/engine/ports.py       WindowInfo, WinAPI Protocol
kingdomwindows/engine/events.py      EventBus + event names
kingdomwindows/engine/session.py     ClientState, Session (runtime slot assignment)
kingdomwindows/engine/arranger.py    Arranger, borderless_style, client_title
kingdomwindows/engine/focus.py       FocusController
kingdomwindows/engine/tracker.py     ClientTracker
kingdomwindows/engine/hover.py       HoverInput, HoverLogic, HoverWatcher
kingdomwindows/engine/actions.py     Actions: activate, cycle, toggle_hover, reapply
kingdomwindows/input/__init__.py
kingdomwindows/input/hotkey_service.py  HotkeyService, HotkeyRegistrar Protocol
kingdomwindows/win32/__init__.py
kingdomwindows/win32/api.py          RealWinAPI (ctypes)
kingdomwindows/win32/dpi.py          set_dpi_awareness
kingdomwindows/win32/process.py      launch(LaunchSpec) -> pid, restart_as_admin
kingdomwindows/win32/hotkeys.py      Win32HotkeyRegistrar, WM_HOTKEY
kingdomwindows/ui/__init__.py
kingdomwindows/ui/hotkey_sink.py     hidden QWidget receiving WM_HOTKEY
kingdomwindows/ui/overlay.py         to_local, assign_views, MonitorOverlay, OverlayManager
kingdomwindows/ui/tray.py            Tray icon + menu
tests/support.py                     monitors, make_profile, Recorder, build_engine
tests/fakes.py                       FakeWin32, FakeRegistrar
tests/test_*.py                      unit tests
tests/integration/conftest.py        DPI awareness for integration tests
tests/integration/test_*.py          real-window tests (marker: integration)
docs/manual-test-checklist.md        manual checks with real games
```

---

### Task 1: Project scaffold + geometry and layout model

**Files:**
- Create: `pyproject.toml`, `kingdomwindows/__init__.py`, `kingdomwindows/model/__init__.py`, `kingdomwindows/model/geometry.py`, `kingdomwindows/model/layout.py`, `tests/support.py`
- Test: `tests/test_layout.py`

**Interfaces:**
- Produces: `Rect(x, y, w, h)` (frozen; `.right`, `.bottom`, `.contains(px, py)`, `.offset(dx, dy)`, `.center`), `MonitorInfo(device, rect, work, primary=False)` with `.id`, `monitor_id(device, w, h) -> str`, `split(total, n) -> list[tuple[int, int]]`, `Slot(monitor_id, rect, is_main=False)`, `Layout(slots)` with `.validate()` and `.main_index`, `Resolved(rects, missing_monitors)`, `resolve_slots(layout, monitors) -> Resolved`. In tests/support.py: `M1`, `M2`.

- [ ] **Step 1: Create the project files and virtual environment**

`pyproject.toml`:
```toml
[build-system]
requires = ["setuptools>=69"]
build-backend = "setuptools.build_meta"

[project]
name = "kingdomwindows"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = ["PySide6>=6.8"]

[project.optional-dependencies]
dev = ["pytest>=8", "pytest-qt>=4.4"]

[tool.setuptools.packages.find]
include = ["kingdomwindows*"]

[tool.pytest.ini_options]
testpaths = ["tests"]
markers = ["integration: uses real Win32 windows/hotkeys"]
addopts = "-m \"not integration\""
```

`kingdomwindows/__init__.py`:
```python
"""KingdomWindows: multiboxing window manager."""
__version__ = "0.1.0"
```

`kingdomwindows/model/__init__.py`: empty file.

Run (PowerShell, repo root):
```
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
```
Expected: ends with `Successfully installed ... kingdomwindows-0.1.0 ... PySide6 ... pytest ...`.

- [ ] **Step 2: Write the failing tests**

`tests/support.py`:
```python
"""Shared test fixtures and helpers (imported by tests as `support`)."""
from kingdomwindows.model.geometry import MonitorInfo, Rect

M1 = MonitorInfo(r"\\.\DISPLAY1", Rect(0, 0, 2560, 1440), Rect(0, 0, 2560, 1400), primary=True)
M2 = MonitorInfo(r"\\.\DISPLAY2", Rect(2560, 0, 1920, 1080), Rect(2560, 0, 1920, 1040))
```

`tests/test_layout.py`:
```python
import pytest

from kingdomwindows.model.geometry import MonitorInfo, Rect, monitor_id, split
from kingdomwindows.model.layout import Layout, Slot, resolve_slots
from support import M1, M2


def test_rect_helpers():
    r = Rect(10, 20, 100, 50)
    assert (r.right, r.bottom) == (110, 70)
    assert r.contains(10, 20) and r.contains(109, 69)
    assert not r.contains(110, 20) and not r.contains(10, 70)
    assert r.offset(5, -5) == Rect(15, 15, 100, 50)
    assert r.center == (60, 45)


def test_monitor_id():
    assert monitor_id(r"\\.\DISPLAY1", 2560, 1440) == r"\\.\DISPLAY1@2560x1440"
    assert M2.id == r"\\.\DISPLAY2@1920x1080"


def test_split_gives_remainder_to_last_part():
    assert split(100, 3) == [(0, 33), (33, 33), (66, 34)]
    assert split(10, 1) == [(0, 10)]
    with pytest.raises(ValueError):
        split(10, 0)


def test_validate_requires_exactly_one_main():
    Layout([Slot(M1.id, Rect(0, 0, 10, 10), True)]).validate()
    with pytest.raises(ValueError, match="at least one slot"):
        Layout([]).validate()
    with pytest.raises(ValueError, match="exactly one main"):
        Layout([Slot(M1.id, Rect(0, 0, 10, 10))]).validate()
    with pytest.raises(ValueError, match="exactly one main"):
        Layout([Slot(M1.id, Rect(0, 0, 10, 10), True), Slot(M1.id, Rect(0, 0, 10, 10), True)]).validate()
    with pytest.raises(ValueError, match="non-positive"):
        Layout([Slot(M1.id, Rect(0, 0, 0, 10), True)]).validate()


def test_main_index():
    layout = Layout([Slot(M1.id, Rect(0, 0, 10, 10)), Slot(M1.id, Rect(0, 0, 10, 10), True)])
    assert layout.main_index == 1


def test_resolve_slots_offsets_by_monitor_position():
    layout = Layout([Slot(M1.id, Rect(0, 0, 100, 100), True), Slot(M2.id, Rect(10, 20, 100, 50))])
    res = resolve_slots(layout, [M1, M2])
    assert res.rects == [Rect(0, 0, 100, 100), Rect(2570, 20, 100, 50)]
    assert res.missing_monitors == []


def test_resolve_slots_falls_back_to_grid_on_primary():
    gone = r"\\.\DISPLAY9@800x600"
    layout = Layout([Slot(gone, Rect(0, 0, 1, 1), True), Slot(gone, Rect(0, 0, 1, 1)), Slot(gone, Rect(0, 0, 1, 1))])
    res = resolve_slots(layout, [M2, M1])  # primary is not first in the list
    assert res.rects == [Rect(0, 0, 1280, 720), Rect(1280, 0, 1280, 720), Rect(0, 720, 1280, 720)]
    assert res.missing_monitors == [gone]
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_layout.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.model.geometry'`

- [ ] **Step 4: Implement**

`kingdomwindows/model/geometry.py`:
```python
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
```

`kingdomwindows/model/layout.py`:
```python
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
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_layout.py -v`
Expected: 7 passed

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml kingdomwindows tests
git commit -m "feat: project scaffold, geometry and layout model"
```

---

### Task 2: Layout presets

**Files:**
- Create: `kingdomwindows/model/presets.py`
- Test: `tests/test_presets.py`

**Interfaces:**
- Consumes: `Rect`, `MonitorInfo`, `split`, `Slot`, `Layout` (Task 1).
- Produces: `main_plus_strip(monitor, side="bottom", n=4, strip_fraction=0.25) -> Layout`, `grid(monitor, cols, rows) -> Layout`, `main_plus_grid(main_monitor, grid_monitor, cols, rows) -> Layout`, `grid_across_all(monitors, cols_per_monitor, rows) -> Layout`, `SIDES`.

- [ ] **Step 1: Write the failing tests**

`tests/test_presets.py`:
```python
import pytest

from kingdomwindows.model import presets
from kingdomwindows.model.geometry import Rect
from support import M1, M2


def rects(layout):
    return [s.rect for s in layout.slots]


def test_strip_bottom():
    lay = presets.main_plus_strip(M1, "bottom", 4, 0.25)
    lay.validate()
    assert lay.main_index == 0
    assert rects(lay) == [
        Rect(0, 0, 2560, 1080),
        Rect(0, 1080, 640, 360), Rect(640, 1080, 640, 360),
        Rect(1280, 1080, 640, 360), Rect(1920, 1080, 640, 360),
    ]
    assert all(s.monitor_id == M1.id for s in lay.slots)


def test_strip_top():
    lay = presets.main_plus_strip(M1, "top", 2, 0.25)
    assert rects(lay) == [Rect(0, 360, 2560, 1080), Rect(0, 0, 1280, 360), Rect(1280, 0, 1280, 360)]


def test_strip_right():
    lay = presets.main_plus_strip(M1, "right", 3, 0.25)
    assert rects(lay) == [
        Rect(0, 0, 1920, 1440),
        Rect(1920, 0, 640, 480), Rect(1920, 480, 640, 480), Rect(1920, 960, 640, 480),
    ]


def test_strip_left():
    lay = presets.main_plus_strip(M1, "left", 1, 0.25)
    assert rects(lay) == [Rect(640, 0, 1920, 1440), Rect(0, 0, 640, 1440)]


def test_strip_rejects_bad_args():
    with pytest.raises(ValueError):
        presets.main_plus_strip(M1, "diagonal", 2)
    with pytest.raises(ValueError):
        presets.main_plus_strip(M1, "bottom", 0)
    with pytest.raises(ValueError):
        presets.main_plus_strip(M1, "bottom", 2, 1.0)


def test_grid():
    lay = presets.grid(M2, 3, 2)
    lay.validate()
    assert len(lay.slots) == 6
    assert lay.main_index == 0
    assert lay.slots[0].rect == Rect(0, 0, 640, 540)
    assert lay.slots[5].rect == Rect(1280, 540, 640, 540)
    assert all(s.monitor_id == M2.id for s in lay.slots)


def test_main_plus_grid():
    lay = presets.main_plus_grid(M1, M2, 2, 2)
    lay.validate()
    assert len(lay.slots) == 5
    assert lay.slots[0].is_main and lay.slots[0].monitor_id == M1.id
    assert lay.slots[0].rect == Rect(0, 0, 2560, 1440)
    assert all(s.monitor_id == M2.id and not s.is_main for s in lay.slots[1:])


def test_grid_across_all():
    lay = presets.grid_across_all([M1, M2], 2, 1)
    lay.validate()
    assert len(lay.slots) == 4
    assert lay.slots[0].is_main and lay.slots[0].monitor_id == M1.id
    assert lay.slots[2].monitor_id == M2.id
    with pytest.raises(ValueError):
        presets.grid_across_all([], 2, 1)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_presets.py -v`
Expected: FAIL with `ImportError: cannot import name 'presets'`

- [ ] **Step 3: Implement**

`kingdomwindows/model/presets.py`:
```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_presets.py -v`
Expected: 8 passed

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/model/presets.py tests/test_presets.py
git commit -m "feat: layout presets"
```

---

### Task 3: Hotkey parsing

**Files:**
- Create: `kingdomwindows/model/hotkey.py`
- Test: `tests/test_hotkey.py`

**Interfaces:**
- Produces: `MOD_ALT=0x1`, `MOD_CONTROL=0x2`, `MOD_SHIFT=0x4`, `MOD_WIN=0x8`, `MOD_NOREPEAT=0x4000`, `Hotkey(mods: int, vk: int)` (frozen), `parse_hotkey(text: str) -> Hotkey` (raises `ValueError`).

- [ ] **Step 1: Write the failing tests**

`tests/test_hotkey.py`:
```python
import pytest

from kingdomwindows.model.hotkey import (MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, Hotkey,
                                         parse_hotkey)


def test_function_keys():
    assert parse_hotkey("Ctrl+F1") == Hotkey(MOD_CONTROL, 0x70)
    assert parse_hotkey("Ctrl+F12") == Hotkey(MOD_CONTROL, 0x7B)


def test_case_and_spaces_are_ignored():
    assert parse_hotkey(" ctrl + alt + right ") == Hotkey(MOD_CONTROL | MOD_ALT, 0x27)


def test_letters_digits_and_named_keys():
    assert parse_hotkey("Ctrl+Alt+H") == Hotkey(MOD_CONTROL | MOD_ALT, ord("H"))
    assert parse_hotkey("Shift+Win+5") == Hotkey(MOD_SHIFT | MOD_WIN, ord("5"))
    assert parse_hotkey("Alt+Backtick") == Hotkey(MOD_ALT, 0xC0)
    assert parse_hotkey("Ctrl+Num3") == Hotkey(MOD_CONTROL, 0x63)
    assert parse_hotkey("Ctrl+PageDown") == Hotkey(MOD_CONTROL, 0x22)


@pytest.mark.parametrize("text", ["", "F1", "Ctrl+Foo", "Hyper+F1", "Ctrl++", "Ctrl+"])
def test_invalid(text):
    with pytest.raises(ValueError):
        parse_hotkey(text)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_hotkey.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.model.hotkey'`

- [ ] **Step 3: Implement**

`kingdomwindows/model/hotkey.py`:
```python
"""Parse hotkey strings like "Ctrl+Alt+Right" into Win32 modifier flags + virtual-key code."""
from __future__ import annotations

from dataclasses import dataclass

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

_MODS = {"ctrl": MOD_CONTROL, "control": MOD_CONTROL, "alt": MOD_ALT,
         "shift": MOD_SHIFT, "win": MOD_WIN}

_NAMED = {
    "LEFT": 0x25, "UP": 0x26, "RIGHT": 0x27, "DOWN": 0x28, "TAB": 0x09, "PAUSE": 0x13,
    "HOME": 0x24, "END": 0x23, "PAGEUP": 0x21, "PAGEDOWN": 0x22, "INSERT": 0x2D,
    "DELETE": 0x2E, "SPACE": 0x20, "BACKTICK": 0xC0, "ESC": 0x1B,
}
_NAMED.update({f"F{i}": 0x6F + i for i in range(1, 25)})
_NAMED.update({f"NUM{i}": 0x60 + i for i in range(10)})


@dataclass(frozen=True)
class Hotkey:
    mods: int
    vk: int


def parse_hotkey(text: str) -> Hotkey:
    parts = [p.strip() for p in text.split("+")]
    if not text.strip() or any(not p for p in parts):
        raise ValueError(f"invalid hotkey: {text!r}")
    *mod_parts, key = parts
    mods = 0
    for p in mod_parts:
        flag = _MODS.get(p.lower())
        if flag is None:
            raise ValueError(f"unknown modifier {p!r} in {text!r}")
        mods |= flag
    if mods == 0:
        raise ValueError(f"hotkey {text!r} needs at least one modifier")
    k = key.upper()
    if k in _NAMED:
        vk = _NAMED[k]
    elif len(k) == 1 and k.isascii() and k.isalnum():
        vk = ord(k)
    else:
        raise ValueError(f"unknown key {key!r} in {text!r}")
    return Hotkey(mods, vk)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_hotkey.py -v`
Expected: 9 passed

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/model/hotkey.py tests/test_hotkey.py
git commit -m "feat: hotkey string parsing"
```

---

### Task 4: Profile and settings model (validation, JSON dicts, defaults)

**Files:**
- Create: `kingdomwindows/model/profile.py`, `kingdomwindows/model/settings.py`
- Modify: `tests/support.py` (add `make_profile`)
- Test: `tests/test_profile.py`

**Interfaces:**
- Consumes: `Rect`, `MonitorInfo`, `Layout`, `Slot`, `presets`, `parse_hotkey`.
- Produces: `SCHEMA_VERSION = 1`, `LaunchSpec(exe_path, args="", working_dir="")`, `ClientDef(name, character="", launch=None)`, `MatchRule(process_names, title_regex=None)`, `HotkeyMap(clients, cycle_next, cycle_prev, toggle_hover, reapply_layout)`, `OverlayStyle(enabled, dim_color, active_color, border_px, active_border_px, show_labels)`, `ProfileOptions(borderless, hover_enabled, hover_delay_ms, hover_only_when_game_foreground, launch_delay_s, rename_titles, overlay)`, `Profile(name, match, clients, layout, hotkeys, options)` with `.validate()`, `profile_to_dict(p) -> dict`, `profile_from_dict(d) -> Profile` (raises `ValueError`), `default_profiles(monitors) -> list[Profile]`. Settings: `Settings(last_profile="", log_level="INFO")`, `settings_to_dict`, `settings_from_dict`. Support: `make_profile(n_clients=3, layout=None, **options) -> Profile` (profile name `"Test"`, process `Wow.exe`; default layout `main_plus_strip(M1, "bottom", 2, 0.25)`).

- [ ] **Step 1: Write the failing tests**

Append to `tests/support.py`:
```python
from kingdomwindows.model import presets
from kingdomwindows.model.profile import ClientDef, MatchRule, Profile, ProfileOptions


def make_profile(n_clients=3, layout=None, **options) -> Profile:
    """Profile "Test" matching Wow.exe. Default layout slots on M1:
    0 main Rect(0,0,2560,1080), 1 Rect(0,1080,1280,360), 2 Rect(1280,1080,1280,360)."""
    return Profile(
        name="Test",
        match=MatchRule(["Wow.exe"]),
        clients=[ClientDef(f"Client {i}") for i in range(1, n_clients + 1)],
        layout=layout or presets.main_plus_strip(M1, "bottom", 2, 0.25),
        options=ProfileOptions(**options),
    )
```

`tests/test_profile.py`:
```python
import json

import pytest

from kingdomwindows.model.geometry import Rect
from kingdomwindows.model.layout import Layout, Slot
from kingdomwindows.model.profile import (SCHEMA_VERSION, ClientDef, LaunchSpec, default_profiles,
                                          profile_from_dict, profile_to_dict)
from kingdomwindows.model.settings import Settings, settings_from_dict, settings_to_dict
from support import M1, M2, make_profile


def test_defaults():
    p = make_profile()
    assert p.hotkeys.clients[0] == "Ctrl+F1" and p.hotkeys.clients[11] == "Ctrl+F12"
    assert (p.hotkeys.cycle_next, p.hotkeys.cycle_prev) == ("Ctrl+Alt+Right", "Ctrl+Alt+Left")
    assert p.hotkeys.toggle_hover == "Ctrl+Alt+H" and p.hotkeys.reapply_layout == ""
    assert p.options.hover_delay_ms == 150 and p.options.borderless
    assert p.options.hover_only_when_game_foreground and p.options.launch_delay_s == 3.0
    p.validate()


def test_round_trip_through_json():
    p = make_profile()
    p.clients[0] = ClientDef("Tank", character="Bob", launch=LaunchSpec(r"C:\Games\Wow.exe", "-console"))
    d = json.loads(json.dumps(profile_to_dict(p)))
    assert d["schema_version"] == SCHEMA_VERSION
    assert d["layout"]["slots"][0]["rect"] == {"x": 0, "y": 0, "w": 2560, "h": 1080}
    assert profile_from_dict(d) == p


def test_default_profiles_round_trip_and_validate():
    for monitors in ([M1], [M1, M2]):
        profiles = default_profiles(monitors)
        assert [p.name for p in profiles] == ["World of Warcraft", "EverQuest", "EVE Online"]
        for p in profiles:
            p.validate()
            assert profile_from_dict(profile_to_dict(p)) == p
    eve_two = default_profiles([M1, M2])[2]
    assert eve_two.match.title_regex == r"^EVE - "
    assert {s.monitor_id for s in eve_two.layout.slots} == {M1.id, M2.id}


def _dict(**changes):
    d = profile_to_dict(make_profile())
    for path, value in changes.items():
        target = d
        keys = path.split(".")
        for k in keys[:-1]:
            target = target[k]
        target[keys[-1]] = value
    return d


@pytest.mark.parametrize("changes, message", [
    ({"schema_version": 99}, "schema_version"),
    ({"name": "  "}, "name"),
    ({"match.process_names": []}, "process_names"),
    ({"match.title_regex": "(unclosed"}, "title_regex"),
    ({"clients": []}, "at least one client"),
    ({"hotkeys.cycle_next": "Ctrl+Nope"}, "unknown key"),
    ({"options.hover_delay_ms": -1}, "hover_delay_ms"),
    ({"options.bogus": True}, "malformed"),
])
def test_invalid_profiles_raise_value_error(changes, message):
    with pytest.raises(ValueError, match=message):
        profile_from_dict(_dict(**changes))


def test_layout_without_main_is_rejected():
    d = _dict()
    for s in d["layout"]["slots"]:
        s["is_main"] = False
    with pytest.raises(ValueError, match="exactly one main"):
        profile_from_dict(d)


def test_settings_round_trip():
    s = Settings(last_profile="EVE Online", log_level="DEBUG")
    assert settings_from_dict(json.loads(json.dumps(settings_to_dict(s)))) == s
    with pytest.raises(ValueError):
        settings_from_dict({"schema_version": 1, "nope": 1})
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_profile.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.model.profile'` (raised while importing support)

- [ ] **Step 3: Implement**

`kingdomwindows/model/profile.py`:
```python
"""Profile = one game setup: match rule, clients, layout, hotkeys, options."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from . import presets
from .geometry import MonitorInfo, Rect
from .hotkey import parse_hotkey
from .layout import Layout, Slot

SCHEMA_VERSION = 1


@dataclass
class LaunchSpec:
    exe_path: str
    args: str = ""
    working_dir: str = ""


@dataclass
class ClientDef:
    name: str
    character: str = ""
    launch: LaunchSpec | None = None


@dataclass
class MatchRule:
    process_names: list[str]
    title_regex: str | None = None


def _default_client_keys() -> list[str]:
    return [f"Ctrl+F{i}" for i in range(1, 13)]


@dataclass
class HotkeyMap:
    clients: list[str] = field(default_factory=_default_client_keys)
    cycle_next: str = "Ctrl+Alt+Right"
    cycle_prev: str = "Ctrl+Alt+Left"
    toggle_hover: str = "Ctrl+Alt+H"
    reapply_layout: str = ""


@dataclass
class OverlayStyle:
    enabled: bool = True
    dim_color: str = "#80FFFFFF"     # #AARRGGBB
    active_color: str = "#FFFFC107"
    border_px: int = 2
    active_border_px: int = 4
    show_labels: bool = True


@dataclass
class ProfileOptions:
    borderless: bool = True
    hover_enabled: bool = True
    hover_delay_ms: int = 150
    hover_only_when_game_foreground: bool = True
    launch_delay_s: float = 3.0
    rename_titles: bool = True
    overlay: OverlayStyle = field(default_factory=OverlayStyle)


@dataclass
class Profile:
    name: str
    match: MatchRule
    clients: list[ClientDef]
    layout: Layout
    hotkeys: HotkeyMap = field(default_factory=HotkeyMap)
    options: ProfileOptions = field(default_factory=ProfileOptions)

    def validate(self) -> None:
        if not self.name.strip():
            raise ValueError("profile name is empty")
        if not self.match.process_names:
            raise ValueError("match.process_names is empty")
        if self.match.title_regex:
            try:
                re.compile(self.match.title_regex)
            except re.error as e:
                raise ValueError(f"bad title_regex: {e}") from e
        if not self.clients:
            raise ValueError("profile needs at least one client")
        self.layout.validate()
        hk = self.hotkeys
        for text in [*hk.clients, hk.cycle_next, hk.cycle_prev, hk.toggle_hover, hk.reapply_layout]:
            if text:
                parse_hotkey(text)
        if self.options.hover_delay_ms < 0:
            raise ValueError("options.hover_delay_ms must be >= 0")
        if self.options.launch_delay_s < 0:
            raise ValueError("options.launch_delay_s must be >= 0")


def profile_to_dict(p: Profile) -> dict:
    d = asdict(p)
    d["schema_version"] = SCHEMA_VERSION
    return d


def _rect(d: dict) -> Rect:
    return Rect(int(d["x"]), int(d["y"]), int(d["w"]), int(d["h"]))


def profile_from_dict(d: dict) -> Profile:
    if d.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"unsupported schema_version {d.get('schema_version')!r}")
    try:
        clients = []
        for c in d["clients"]:
            launch = c.get("launch")
            clients.append(ClientDef(name=str(c["name"]), character=str(c.get("character", "")),
                                     launch=LaunchSpec(**launch) if launch else None))
        slots = [Slot(str(s["monitor_id"]), _rect(s["rect"]), bool(s.get("is_main", False)))
                 for s in d["layout"]["slots"]]
        opts = dict(d.get("options", {}))
        overlay = OverlayStyle(**opts.pop("overlay", {}))
        p = Profile(
            name=str(d["name"]),
            match=MatchRule(list(d["match"]["process_names"]), d["match"].get("title_regex")),
            clients=clients,
            layout=Layout(slots),
            hotkeys=HotkeyMap(**d.get("hotkeys", {})),
            options=ProfileOptions(**opts, overlay=overlay),
        )
    except (KeyError, TypeError) as e:
        raise ValueError(f"malformed profile: {e!r}") from e
    p.validate()
    return p


def _clients(n: int) -> list[ClientDef]:
    return [ClientDef(f"Client {i}") for i in range(1, n + 1)]


def default_profiles(monitors: list[MonitorInfo]) -> list[Profile]:
    primary = next((m for m in monitors if m.primary), monitors[0])
    second = next((m for m in monitors if m is not primary), None)
    wow = Profile("World of Warcraft", MatchRule(["Wow.exe"]), _clients(5),
                  presets.main_plus_strip(primary, "bottom", 4, 0.25))
    eq = Profile("EverQuest", MatchRule(["eqgame.exe"]), _clients(6),
                 presets.main_plus_strip(primary, "right", 5, 0.25))
    eve_layout = (presets.main_plus_grid(primary, second, 3, 3) if second
                  else presets.main_plus_strip(primary, "bottom", 8, 0.25))
    eve = Profile("EVE Online", MatchRule(["exefile.exe"], r"^EVE - "), _clients(9), eve_layout)
    return [wow, eq, eve]
```

`kingdomwindows/model/settings.py`:
```python
"""Global (non-profile) settings."""
from __future__ import annotations

from dataclasses import asdict, dataclass

SETTINGS_SCHEMA_VERSION = 1


@dataclass
class Settings:
    last_profile: str = ""
    log_level: str = "INFO"


def settings_to_dict(s: Settings) -> dict:
    d = asdict(s)
    d["schema_version"] = SETTINGS_SCHEMA_VERSION
    return d


def settings_from_dict(d: dict) -> Settings:
    d = dict(d)
    if d.pop("schema_version", None) != SETTINGS_SCHEMA_VERSION:
        raise ValueError("unsupported settings schema_version")
    try:
        return Settings(**d)
    except TypeError as e:
        raise ValueError(f"malformed settings: {e!r}") from e
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_profile.py -v`
Expected: 13 passed

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/model/profile.py kingdomwindows/model/settings.py tests/support.py tests/test_profile.py
git commit -m "feat: profile and settings model with validation and defaults"
```

---

### Task 5: Storage (JSON files, quarantine, first-run defaults)

**Files:**
- Create: `kingdomwindows/storage.py`
- Test: `tests/test_storage.py`

**Interfaces:**
- Consumes: `Profile`, `profile_to_dict`, `profile_from_dict`, `default_profiles`, `Settings`, `settings_to_dict`, `settings_from_dict`, `MonitorInfo`.
- Produces: `Store(root: Path)` with `.root`, `.profiles_dir`, `.logs_dir`, `Store.default_root() -> Path`, `.ensure()`, `.profile_path(name) -> Path`, `.save_profile(p)`, `.load_profiles() -> tuple[list[Profile], list[str]]`, `.load_or_create_profiles(monitors) -> tuple[list[Profile], list[str]]`, `.load_settings() -> tuple[Settings, list[str]]`, `.save_settings(s)`. The `list[str]` values are user-facing warnings.

- [ ] **Step 1: Write the failing tests**

`tests/test_storage.py`:
```python
import json

from kingdomwindows.model.settings import Settings
from kingdomwindows.storage import Store
from support import M1, make_profile


def test_profile_path_sanitizes_name(tmp_path):
    store = Store(tmp_path)
    assert store.profile_path("WoW: 5/box").name == "WoW_ 5_box.json"


def test_save_and_load_profiles(tmp_path):
    store = Store(tmp_path)
    store.ensure()
    p = make_profile()
    store.save_profile(p)
    profiles, warnings = store.load_profiles()
    assert profiles == [p] and warnings == []


def test_bad_profile_is_quarantined(tmp_path):
    store = Store(tmp_path)
    store.ensure()
    store.save_profile(make_profile())
    bad = store.profiles_dir / "Broken.json"
    bad.write_text("{ not json", encoding="utf-8")
    profiles, warnings = store.load_profiles()
    assert [p.name for p in profiles] == ["Test"]
    assert len(warnings) == 1 and "Broken.json" in warnings[0]
    assert not bad.exists()
    assert (store.profiles_dir / "Broken.json.bad").exists()


def test_quarantine_does_not_overwrite_existing_bad_file(tmp_path):
    store = Store(tmp_path)
    store.ensure()
    (store.profiles_dir / "X.json.bad").write_text("old", encoding="utf-8")
    (store.profiles_dir / "X.json").write_text("{", encoding="utf-8")
    store.load_profiles()
    assert (store.profiles_dir / "X.json.bad").read_text(encoding="utf-8") == "old"
    assert (store.profiles_dir / "X.json.1.bad").exists()


def test_first_run_creates_default_profiles(tmp_path):
    store = Store(tmp_path)
    store.ensure()
    profiles, warnings = store.load_or_create_profiles([M1])
    assert [p.name for p in profiles] == ["World of Warcraft", "EverQuest", "EVE Online"]
    assert sorted(f.name for f in store.profiles_dir.glob("*.json")) == [
        "EVE Online.json", "EverQuest.json", "World of Warcraft.json"]
    assert warnings == []


def test_settings_missing_bad_and_saved(tmp_path):
    store = Store(tmp_path)
    store.ensure()
    assert store.load_settings() == (Settings(), [])
    (tmp_path / "settings.json").write_text(json.dumps({"schema_version": 1, "wat": 1}), encoding="utf-8")
    settings, warnings = store.load_settings()
    assert settings == Settings() and len(warnings) == 1
    assert (tmp_path / "settings.json.bad").exists()
    store.save_settings(Settings(last_profile="EverQuest"))
    assert store.load_settings() == (Settings(last_profile="EverQuest"), [])
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_storage.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.storage'`

- [ ] **Step 3: Implement**

`kingdomwindows/storage.py`:
```python
"""JSON persistence under %APPDATA%\\KingdomWindows."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .model.geometry import MonitorInfo
from .model.profile import Profile, default_profiles, profile_from_dict, profile_to_dict
from .model.settings import Settings, settings_from_dict, settings_to_dict


class Store:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.profiles_dir = self.root / "profiles"
        self.logs_dir = self.root / "logs"
        self.settings_path = self.root / "settings.json"

    @staticmethod
    def default_root() -> Path:
        return Path(os.environ["APPDATA"]) / "KingdomWindows"

    def ensure(self) -> None:
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    def profile_path(self, name: str) -> Path:
        safe = re.sub(r"[^\w\- ]", "_", name).strip() or "profile"
        return self.profiles_dir / f"{safe}.json"

    # ---- writing -------------------------------------------------------
    @staticmethod
    def _write_json(path: Path, data: dict) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(path)

    def save_profile(self, p: Profile) -> None:
        p.validate()
        self._write_json(self.profile_path(p.name), profile_to_dict(p))

    def save_settings(self, s: Settings) -> None:
        self._write_json(self.settings_path, settings_to_dict(s))

    # ---- reading -------------------------------------------------------
    @staticmethod
    def _quarantine(path: Path) -> Path:
        bad = path.with_name(path.name + ".bad")
        n = 1
        while bad.exists():
            bad = path.with_name(f"{path.name}.{n}.bad")
            n += 1
        path.replace(bad)
        return bad

    def load_profiles(self) -> tuple[list[Profile], list[str]]:
        profiles: list[Profile] = []
        warnings: list[str] = []
        for path in sorted(self.profiles_dir.glob("*.json")):
            try:
                profiles.append(profile_from_dict(json.loads(path.read_text(encoding="utf-8"))))
            except (ValueError, OSError) as e:   # JSONDecodeError and UnicodeDecodeError are ValueErrors
                bad = self._quarantine(path)
                warnings.append(f"Profile {path.name} is invalid ({e}); moved to {bad.name}")
        return profiles, warnings

    def load_or_create_profiles(self, monitors: list[MonitorInfo]) -> tuple[list[Profile], list[str]]:
        profiles, warnings = self.load_profiles()
        if not profiles:
            profiles = default_profiles(monitors)
            for p in profiles:
                self.save_profile(p)
        return profiles, warnings

    def load_settings(self) -> tuple[Settings, list[str]]:
        if not self.settings_path.exists():
            return Settings(), []
        try:
            return settings_from_dict(json.loads(self.settings_path.read_text(encoding="utf-8"))), []
        except (ValueError, OSError) as e:
            bad = self._quarantine(self.settings_path)
            return Settings(), [f"settings.json is invalid ({e}); moved to {bad.name}, using defaults"]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_storage.py -v`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/storage.py tests/test_storage.py
git commit -m "feat: JSON storage with quarantine and first-run defaults"
```

---

### Task 6: Engine ports, event bus and FakeWin32

**Files:**
- Create: `kingdomwindows/engine/__init__.py` (empty), `kingdomwindows/engine/ports.py`, `kingdomwindows/engine/events.py`, `tests/fakes.py`
- Modify: `tests/support.py` (add `Recorder`)
- Test: `tests/test_events.py`, `tests/test_fakes.py`

**Interfaces:**
- Consumes: `Rect`, `MonitorInfo`.
- Produces:
  - `WindowInfo(hwnd: int, pid: int, title: str, exe: str)` (frozen; `exe` is a lowercase base name, `""` if unknown).
  - `WinAPI` Protocol with exactly these methods: `list_windows() -> list[WindowInfo]`, `is_window(hwnd) -> bool`, `get_rect(hwnd) -> Rect`, `move_many(moves: list[tuple[int, Rect]]) -> None`, `is_minimized(hwnd) -> bool`, `restore(hwnd) -> None`, `get_style(hwnd) -> tuple[int, int]`, `set_style(hwnd, style, exstyle) -> None`, `get_title(hwnd) -> str`, `set_title(hwnd, title) -> None`, `foreground() -> int`, `set_foreground(hwnd) -> None`, `press_alt() -> None`, `set_foreground_attached(hwnd) -> None`, `window_at(x, y) -> int`, `cursor_pos() -> tuple[int, int]`, `mouse_buttons_down() -> bool`, `monitors() -> list[MonitorInfo]`, `process_elevated(pid) -> bool`, `self_elevated() -> bool`.
  - Event names: `CLIENT_ADDED` (payload `client`), `CLIENT_REMOVED` (`client`), `FOCUS_CHANGED` (`hwnd`), `LAYOUT_APPLIED` (none), `WARNING` (`text`), `NOTE` (`text`), `HOVER_STATE` (`paused`, `enabled`), `ELEVATION` (none), `PROFILE_LOADED` (`profile`).
  - `EventBus` with `.subscribe(name, fn)` and `.emit(name, **payload)`. A handler that raises is logged and does not stop other handlers.
  - `FakeWin32(monitors=None)` with `.add(hwnd, pid=None, title="World of Warcraft", exe="wow.exe", rect=Rect(50, 50, 800, 600), **kw) -> FakeWindow`, `.close(hwnd)`, `.info(hwnd) -> WindowInfo`, public attributes `windows`, `fg`, `cursor`, `buttons`, `calls`, `focus_refusals`, `elevated_self`. `FakeWindow` fields: `hwnd, pid, title, exe, rect, style=0x10CF0000, exstyle=0x100, minimized=False, elevated=False`.
  - support: `Recorder(bus, *names)` with `.events: list[tuple[str, dict]]` and `.names() -> list[str]`.

- [ ] **Step 1: Write the failing tests**

Append to `tests/support.py`:
```python
class Recorder:
    """Records bus events as (name, payload) tuples."""

    def __init__(self, bus, *names):
        self.events: list[tuple[str, dict]] = []
        for name in names:
            bus.subscribe(name, lambda _name=name, **payload: self.events.append((_name, payload)))

    def names(self) -> list[str]:
        return [n for n, _ in self.events]
```

`tests/test_events.py`:
```python
from kingdomwindows.engine.events import NOTE, WARNING, EventBus
from support import Recorder


def test_emit_delivers_payload_to_subscribers():
    bus = EventBus()
    rec = Recorder(bus, NOTE)
    bus.emit(NOTE, text="hi")
    bus.emit(WARNING, text="ignored")
    assert rec.events == [(NOTE, {"text": "hi"})]


def test_failing_handler_does_not_block_others():
    bus = EventBus()
    seen = []

    def boom(**_):
        raise RuntimeError("x")

    bus.subscribe(NOTE, boom)
    bus.subscribe(NOTE, lambda **kw: seen.append(kw["text"]))
    bus.emit(NOTE, text="still delivered")
    assert seen == ["still delivered"]
```

`tests/test_fakes.py`:
```python
from fakes import FakeWin32
from kingdomwindows.engine.ports import WindowInfo
from kingdomwindows.model.geometry import Rect


def test_fake_basics():
    fake = FakeWin32()
    fake.add(1, rect=Rect(0, 0, 100, 100))
    fake.add(2, pid=77, title="EVE - Bob", exe="exefile.exe", rect=Rect(100, 0, 100, 100))
    assert fake.info(2) == WindowInfo(2, 77, "EVE - Bob", "exefile.exe")
    assert fake.window_at(150, 50) == 2 and fake.window_at(500, 500) == 0
    fake.move_many([(1, Rect(5, 5, 10, 10))])
    assert fake.get_rect(1) == Rect(5, 5, 10, 10)
    fake.focus_refusals = 1
    fake.set_foreground(1)
    assert fake.foreground() == 0
    fake.set_foreground(1)
    assert fake.foreground() == 1
    fake.close(1)
    assert not fake.is_window(1)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_events.py tests/test_fakes.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.engine'`

- [ ] **Step 3: Implement**

`kingdomwindows/engine/__init__.py`: empty file.

`kingdomwindows/engine/ports.py`:
```python
"""The engine's only view of Windows. Real impl: win32/api.py; tests: tests/fakes.py."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..model.geometry import MonitorInfo, Rect


@dataclass(frozen=True)
class WindowInfo:
    hwnd: int
    pid: int
    title: str
    exe: str   # lowercase base name, e.g. "wow.exe"; "" if unknown


class WinAPI(Protocol):
    def list_windows(self) -> list[WindowInfo]: ...
    def is_window(self, hwnd: int) -> bool: ...
    def get_rect(self, hwnd: int) -> Rect: ...
    def move_many(self, moves: list[tuple[int, Rect]]) -> None: ...
    def is_minimized(self, hwnd: int) -> bool: ...
    def restore(self, hwnd: int) -> None: ...
    def get_style(self, hwnd: int) -> tuple[int, int]: ...
    def set_style(self, hwnd: int, style: int, exstyle: int) -> None: ...
    def get_title(self, hwnd: int) -> str: ...
    def set_title(self, hwnd: int, title: str) -> None: ...
    def foreground(self) -> int: ...
    def set_foreground(self, hwnd: int) -> None: ...
    def press_alt(self) -> None: ...
    def set_foreground_attached(self, hwnd: int) -> None: ...
    def window_at(self, x: int, y: int) -> int: ...
    def cursor_pos(self) -> tuple[int, int]: ...
    def mouse_buttons_down(self) -> bool: ...
    def monitors(self) -> list[MonitorInfo]: ...
    def process_elevated(self, pid: int) -> bool: ...
    def self_elevated(self) -> bool: ...
```

`kingdomwindows/engine/events.py`:
```python
"""Tiny synchronous event bus (everything runs on the Qt main thread)."""
from __future__ import annotations

import logging
from collections import defaultdict
from typing import Callable

log = logging.getLogger(__name__)

CLIENT_ADDED = "client_added"        # client=ClientState
CLIENT_REMOVED = "client_removed"    # client=ClientState
FOCUS_CHANGED = "focus_changed"      # hwnd=int
LAYOUT_APPLIED = "layout_applied"    # (no payload)
WARNING = "warning"                  # text=str
NOTE = "note"                        # text=str
HOVER_STATE = "hover_state"          # paused=bool, enabled=bool
ELEVATION = "elevation"              # (no payload) a game runs elevated, we do not
PROFILE_LOADED = "profile_loaded"    # profile=Profile


class EventBus:
    def __init__(self) -> None:
        self._subs: dict[str, list[Callable[..., None]]] = defaultdict(list)

    def subscribe(self, name: str, fn: Callable[..., None]) -> None:
        self._subs[name].append(fn)

    def emit(self, name: str, **payload) -> None:
        for fn in list(self._subs[name]):
            try:
                fn(**payload)
            except Exception:
                log.exception("event handler failed for %s", name)
```

`tests/fakes.py`:
```python
"""In-memory stand-ins for Win32 used by unit tests."""
from __future__ import annotations

from dataclasses import dataclass

from kingdomwindows.engine.ports import WindowInfo
from kingdomwindows.model.geometry import Rect
from support import M1


@dataclass
class FakeWindow:
    hwnd: int
    pid: int
    title: str
    exe: str
    rect: Rect
    style: int = 0x10CF0000     # WS_VISIBLE | WS_OVERLAPPEDWINDOW
    exstyle: int = 0x100        # WS_EX_WINDOWEDGE
    minimized: bool = False
    elevated: bool = False


class FakeWin32:
    def __init__(self, monitors=None):
        self.windows: dict[int, FakeWindow] = {}
        self.mons = monitors or [M1]
        self.fg = 0
        self.cursor = (0, 0)
        self.buttons = False
        self.calls: list[tuple] = []
        self.focus_refusals = 0
        self.elevated_self = False

    # ---- test helpers ----
    def add(self, hwnd, pid=None, title="World of Warcraft", exe="wow.exe",
            rect=Rect(50, 50, 800, 600), **kw) -> FakeWindow:
        w = FakeWindow(hwnd, pid if pid is not None else hwnd * 10, title, exe, rect, **kw)
        self.windows[hwnd] = w
        return w

    def close(self, hwnd):
        del self.windows[hwnd]

    def info(self, hwnd) -> WindowInfo:
        w = self.windows[hwnd]
        return WindowInfo(w.hwnd, w.pid, w.title, w.exe)

    # ---- WinAPI ----
    def list_windows(self):
        return [self.info(h) for h in self.windows]

    def is_window(self, hwnd):
        return hwnd in self.windows

    def get_rect(self, hwnd):
        return self.windows[hwnd].rect

    def move_many(self, moves):
        self.calls.append(("move_many", list(moves)))
        for hwnd, rect in moves:
            self.windows[hwnd].rect = rect

    def is_minimized(self, hwnd):
        return self.windows[hwnd].minimized

    def restore(self, hwnd):
        self.calls.append(("restore", hwnd))
        self.windows[hwnd].minimized = False

    def get_style(self, hwnd):
        w = self.windows[hwnd]
        return (w.style, w.exstyle)

    def set_style(self, hwnd, style, exstyle):
        self.calls.append(("set_style", hwnd, style, exstyle))
        w = self.windows[hwnd]
        w.style, w.exstyle = style, exstyle

    def get_title(self, hwnd):
        return self.windows[hwnd].title

    def set_title(self, hwnd, title):
        self.calls.append(("set_title", hwnd, title))
        self.windows[hwnd].title = title

    def foreground(self):
        return self.fg

    def _try_focus(self, hwnd, how):
        self.calls.append((how, hwnd))
        if self.focus_refusals > 0:
            self.focus_refusals -= 1
            return
        if hwnd in self.windows:
            self.fg = hwnd

    def set_foreground(self, hwnd):
        self._try_focus(hwnd, "set_foreground")

    def press_alt(self):
        self.calls.append(("press_alt",))

    def set_foreground_attached(self, hwnd):
        self._try_focus(hwnd, "attached")

    def window_at(self, x, y):
        for w in reversed(list(self.windows.values())):
            if not w.minimized and w.rect.contains(x, y):
                return w.hwnd
        return 0

    def cursor_pos(self):
        return self.cursor

    def mouse_buttons_down(self):
        return self.buttons

    def monitors(self):
        return list(self.mons)

    def process_elevated(self, pid):
        return any(w.pid == pid and w.elevated for w in self.windows.values())

    def self_elevated(self):
        return self.elevated_self
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_events.py tests/test_fakes.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/engine tests/fakes.py tests/support.py tests/test_events.py tests/test_fakes.py
git commit -m "feat: WinAPI port, event bus and FakeWin32 test double"
```

---

### Task 7: Session and Arranger (adopt, apply layout, swap, release)

**Files:**
- Create: `kingdomwindows/engine/session.py`, `kingdomwindows/engine/arranger.py`
- Test: `tests/test_session.py`, `tests/test_arranger.py`

**Interfaces:**
- Consumes: `Profile`, `resolve_slots`, `Resolved`, `Rect`, `WinAPI`, `WindowInfo`, `EventBus`, `CLIENT_ADDED`, `CLIENT_REMOVED`, `LAYOUT_APPLIED`, `WARNING`.
- Produces:
  - `ClientState(number, name, character="", hwnd=None, pid=None, slot=None, last_slot=None, orig_style=None, orig_title=None)` with `.running`.
  - `Session(profile)` with attributes `profile`, `clients: list[ClientState]`, `unplaced: dict[int, WindowInfo]`, `launched_pids: dict[int, int]`, `pending_launch: list[int]`, and methods `.client(number) -> ClientState | None`, `.by_hwnd(hwnd) -> ClientState | None`, `.is_client_hwnd(hwnd) -> bool`, `.running() -> list[ClientState]`, `.main_slot -> int` (property), `.occupant(slot) -> ClientState | None`, `.main_client() -> ClientState | None`, `.choose_slot(cs) -> int | None`.
  - `borderless_style(style, exstyle) -> tuple[int, int]`, `client_title(profile_name, client_name) -> str`.
  - `Arranger(api, session, bus)` with `.adopt(cs, w: WindowInfo)`, `.forget(cs)`, `.apply_layout()`, `.swap_to_main(cs)`, `.release_all()`, `.screen_rects() -> list[Rect]`.

**Slot-choice rule (`choose_slot`):**
1. The client's `last_slot`, if it is still free.
2. Otherwise the main slot, if it's empty and no lower-numbered client is running.
3. Otherwise the first empty non-main slot.
4. Otherwise the main slot, if it's empty.
5. Otherwise `None`: the client is running but unplaced and is not moved.

- [ ] **Step 1: Write the failing tests**

`tests/test_session.py`:
```python
from kingdomwindows.engine.session import Session
from support import make_profile


def run(session, number, hwnd, slot=None):
    cs = session.client(number)
    cs.hwnd, cs.slot = hwnd, slot
    return cs


def test_lookup_helpers():
    s = Session(make_profile(3))
    assert [c.number for c in s.clients] == [1, 2, 3]
    assert s.client(0) is None and s.client(4) is None
    run(s, 2, 102, 0)
    assert s.by_hwnd(102) is s.client(2) and s.is_client_hwnd(102) and not s.is_client_hwnd(5)
    assert s.running() == [s.client(2)]
    assert s.main_slot == 0 and s.main_client() is s.client(2) and s.occupant(1) is None


def test_choose_slot_first_client_gets_main():
    s = Session(make_profile(3))
    cs = run(s, 1, 101)
    assert s.choose_slot(cs) == 0


def test_choose_slot_higher_client_alone_gets_main():
    s = Session(make_profile(3))
    assert s.choose_slot(run(s, 2, 102)) == 0


def test_choose_slot_skips_main_when_lower_client_runs():
    s = Session(make_profile(3))
    run(s, 1, 101, slot=1)          # client 1 running, sitting in slot 1; main empty
    assert s.choose_slot(run(s, 2, 102)) == 2


def test_choose_slot_prefers_last_slot():
    s = Session(make_profile(3))
    cs = run(s, 3, 103)
    cs.last_slot = 2
    assert s.choose_slot(cs) == 2


def test_choose_slot_full_layout_returns_none():
    s = Session(make_profile(4))
    for n, slot in [(1, 0), (2, 1), (3, 2)]:
        run(s, n, 100 + n, slot)
    assert s.choose_slot(run(s, 4, 104)) is None
```

`tests/test_arranger.py`:
```python
from fakes import FakeWin32
from kingdomwindows.engine.arranger import (WS_CAPTION, WS_THICKFRAME, Arranger, borderless_style,
                                            client_title)
from kingdomwindows.engine.events import (CLIENT_ADDED, CLIENT_REMOVED, LAYOUT_APPLIED, WARNING,
                                          EventBus)
from kingdomwindows.engine.session import Session
from kingdomwindows.model import presets
from kingdomwindows.model.geometry import Rect
from support import M2, Recorder, make_profile

MAIN = Rect(0, 0, 2560, 1080)
S1 = Rect(0, 1080, 1280, 360)
S2 = Rect(1280, 1080, 1280, 360)


def setup(n_clients=3, n_windows=3, **opts):
    fake, bus = FakeWin32(), EventBus()
    session = Session(make_profile(n_clients, **opts))
    arr = Arranger(fake, session, bus)
    rec = Recorder(bus, CLIENT_ADDED, CLIENT_REMOVED, LAYOUT_APPLIED, WARNING)
    for i in range(n_windows):
        fake.add(101 + i)
        arr.adopt(session.clients[i], fake.info(101 + i))
    return fake, session, arr, rec


def test_borderless_style_and_title():
    style, ex = borderless_style(0x10CF0000, 0x100)
    assert style & (WS_CAPTION | WS_THICKFRAME) == 0 and style & 0x10000000
    assert ex == 0
    assert client_title("Test", "Tank") == "Test - Tank"


def test_adopt_places_renames_and_strips_borders():
    fake, session, arr, rec = setup(n_windows=1)
    cs = session.client(1)
    assert (cs.hwnd, cs.slot, cs.orig_title) == (101, 0, "World of Warcraft")
    assert cs.orig_style == (0x10CF0000, 0x100)
    w = fake.windows[101]
    assert w.rect == MAIN and w.title == "Test - Client 1" and w.style & WS_CAPTION == 0
    assert rec.names() == [CLIENT_ADDED]


def test_adopt_respects_options():
    fake, session, arr, rec = setup(n_windows=1, borderless=False, rename_titles=False)
    w = fake.windows[101]
    assert w.title == "World of Warcraft" and w.style == 0x10CF0000


def test_adopt_fills_slots_then_leaves_extras_unplaced():
    fake, session, arr, rec = setup(n_clients=4, n_windows=4)
    assert [c.slot for c in session.clients] == [0, 1, 2, None]
    assert fake.windows[103].rect == S2
    assert fake.windows[104].rect == Rect(50, 50, 800, 600)


def test_swap_to_main_exchanges_slots_in_one_batch():
    fake, session, arr, rec = setup()
    fake.calls.clear()
    arr.swap_to_main(session.client(3))
    assert session.client(3).slot == 0 and session.client(1).slot == 2
    assert fake.windows[103].rect == MAIN and fake.windows[101].rect == S2
    assert [c[0] for c in fake.calls].count("move_many") == 1
    assert rec.names()[-1] == LAYOUT_APPLIED


def test_swap_when_already_main_does_nothing():
    fake, session, arr, rec = setup()
    fake.calls.clear()
    arr.swap_to_main(session.client(1))
    assert fake.calls == []


def test_swap_into_empty_main():
    fake, session, arr, rec = setup()
    fake.close(101)
    arr.forget(session.client(1))
    arr.swap_to_main(session.client(2))
    assert session.client(2).slot == 0 and fake.windows[102].rect == MAIN
    assert session.occupant(1) is None


def test_swap_unplaced_client_trades_rects_with_main():
    fake, session, arr, rec = setup(n_clients=4, n_windows=4)
    arr.swap_to_main(session.client(4))
    assert session.client(4).slot == 0 and session.client(1).slot is None
    assert fake.windows[104].rect == MAIN and fake.windows[101].rect == Rect(50, 50, 800, 600)


def test_swap_restores_minimized_windows():
    fake, session, arr, rec = setup()
    fake.windows[102].minimized = True
    arr.swap_to_main(session.client(2))
    assert ("restore", 102) in fake.calls and not fake.windows[102].minimized


def test_forget_keeps_slot_empty_and_remembers_it():
    fake, session, arr, rec = setup()
    cs = session.client(2)
    arr.forget(cs)
    assert (cs.hwnd, cs.slot, cs.last_slot) == (None, None, 1)
    assert session.occupant(1) is None and rec.names()[-1] == CLIENT_REMOVED


def test_apply_layout_moves_everything_back():
    fake, session, arr, rec = setup()
    fake.windows[102].rect = Rect(1, 1, 1, 1)
    arr.apply_layout()
    assert fake.windows[102].rect == S1 and rec.names()[-1] == LAYOUT_APPLIED


def test_apply_layout_warns_about_missing_monitor():
    fake, bus = FakeWin32(), EventBus()   # fake only has M1
    session = Session(make_profile(2, layout=presets.grid(M2, 2, 1)))
    arr = Arranger(fake, session, bus)
    rec = Recorder(bus, WARNING)
    for i in range(2):
        fake.add(101 + i)
        arr.adopt(session.clients[i], fake.info(101 + i))
    arr.apply_layout()
    assert fake.windows[101].rect == Rect(0, 0, 1280, 1440)
    assert fake.windows[102].rect == Rect(1280, 0, 1280, 1440)
    assert rec.names() == [WARNING] and "DISPLAY2" in rec.events[0][1]["text"]


def test_release_all_restores_style_and_title():
    fake, session, arr, rec = setup(n_windows=2)
    arr.release_all()
    for h in (101, 102):
        assert fake.windows[h].style == 0x10CF0000 and fake.windows[h].exstyle == 0x100
        assert fake.windows[h].title == "World of Warcraft"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_session.py tests/test_arranger.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.engine.session'`

- [ ] **Step 3: Implement**

`kingdomwindows/engine/session.py`:
```python
"""Runtime state for the active profile: which window is which client, and in which slot."""
from __future__ import annotations

from dataclasses import dataclass

from ..model.profile import Profile
from .ports import WindowInfo


@dataclass(eq=False)
class ClientState:
    number: int                 # 1-based; hotkey Ctrl+F<number>
    name: str
    character: str = ""
    hwnd: int | None = None
    pid: int | None = None
    slot: int | None = None     # index into profile.layout.slots; None = not placed
    last_slot: int | None = None
    orig_style: tuple[int, int] | None = None
    orig_title: str | None = None

    @property
    def running(self) -> bool:
        return self.hwnd is not None


class Session:
    def __init__(self, profile: Profile):
        self.profile = profile
        self.clients = [ClientState(i + 1, c.name, c.character) for i, c in enumerate(profile.clients)]
        self.unplaced: dict[int, WindowInfo] = {}   # matching windows with no free client
        self.launched_pids: dict[int, int] = {}     # pid -> client number
        self.pending_launch: list[int] = []         # client numbers, in launch order

    def client(self, number: int) -> ClientState | None:
        return self.clients[number - 1] if 1 <= number <= len(self.clients) else None

    def by_hwnd(self, hwnd: int) -> ClientState | None:
        return next((c for c in self.clients if c.hwnd == hwnd and hwnd), None)

    def is_client_hwnd(self, hwnd: int) -> bool:
        return self.by_hwnd(hwnd) is not None

    def running(self) -> list[ClientState]:
        return [c for c in self.clients if c.running]

    @property
    def main_slot(self) -> int:
        return self.profile.layout.main_index

    def occupant(self, slot: int) -> ClientState | None:
        return next((c for c in self.clients if c.running and c.slot == slot), None)

    def main_client(self) -> ClientState | None:
        return self.occupant(self.main_slot)

    def choose_slot(self, cs: ClientState) -> int | None:
        n_slots = len(self.profile.layout.slots)
        main = self.main_slot
        if cs.last_slot is not None and cs.last_slot < n_slots and self.occupant(cs.last_slot) is None:
            return cs.last_slot
        lower_running = any(o is not cs and o.running and o.number < cs.number for o in self.clients)
        if self.occupant(main) is None and not lower_running:
            return main
        for i in range(n_slots):
            if i != main and self.occupant(i) is None:
                return i
        if self.occupant(main) is None:
            return main
        return None
```

`kingdomwindows/engine/arranger.py`:
```python
"""Arranger: the only code that moves, resizes, restyles or renames game windows."""
from __future__ import annotations

from ..model.geometry import Rect
from ..model.layout import Resolved, resolve_slots
from .events import CLIENT_ADDED, CLIENT_REMOVED, LAYOUT_APPLIED, WARNING, EventBus
from .ports import WinAPI, WindowInfo
from .session import ClientState, Session

WS_CAPTION = 0x00C00000
WS_THICKFRAME = 0x00040000
WS_SYSMENU = 0x00080000
WS_MINIMIZEBOX = 0x00020000
WS_MAXIMIZEBOX = 0x00010000
WS_EX_DLGMODALFRAME = 0x00000001
WS_EX_WINDOWEDGE = 0x00000100
WS_EX_CLIENTEDGE = 0x00000200
WS_EX_STATICEDGE = 0x00020000

STYLE_STRIP = WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX
EXSTYLE_STRIP = WS_EX_DLGMODALFRAME | WS_EX_WINDOWEDGE | WS_EX_CLIENTEDGE | WS_EX_STATICEDGE


def borderless_style(style: int, exstyle: int) -> tuple[int, int]:
    return style & ~STYLE_STRIP, exstyle & ~EXSTYLE_STRIP


def client_title(profile_name: str, client_name: str) -> str:
    return f"{profile_name} - {client_name}"


class Arranger:
    def __init__(self, api: WinAPI, session: Session, bus: EventBus):
        self.api = api
        self.session = session
        self.bus = bus

    @property
    def _opts(self):
        return self.session.profile.options

    def _resolved(self) -> Resolved:
        return resolve_slots(self.session.profile.layout, self.api.monitors())

    def screen_rects(self) -> list[Rect]:
        return self._resolved().rects

    def _prepare(self, cs: ClientState) -> None:
        """Restore if minimized; strip borders if the profile wants borderless."""
        if self.api.is_minimized(cs.hwnd):
            self.api.restore(cs.hwnd)
        if self._opts.borderless:
            style, ex = self.api.get_style(cs.hwnd)
            new = borderless_style(style, ex)
            if new != (style, ex):
                self.api.set_style(cs.hwnd, *new)

    def adopt(self, cs: ClientState, w: WindowInfo) -> None:
        cs.hwnd, cs.pid = w.hwnd, w.pid
        cs.orig_style = self.api.get_style(w.hwnd)
        cs.orig_title = w.title
        if self._opts.rename_titles:
            self.api.set_title(w.hwnd, client_title(self.session.profile.name, cs.name))
        cs.slot = self.session.choose_slot(cs)
        if cs.slot is not None:
            self._prepare(cs)
            self.api.move_many([(cs.hwnd, self.screen_rects()[cs.slot])])
        self.bus.emit(CLIENT_ADDED, client=cs)

    def forget(self, cs: ClientState) -> None:
        """The client's window is gone: keep its slot empty, remember where it was."""
        cs.last_slot = cs.slot if cs.slot is not None else cs.last_slot
        cs.slot = None
        cs.hwnd = cs.pid = None
        cs.orig_style = cs.orig_title = None
        self.bus.emit(CLIENT_REMOVED, client=cs)

    def apply_layout(self) -> None:
        res = self._resolved()
        moves = []
        for cs in self.session.running():
            if cs.slot is not None:
                self._prepare(cs)
                moves.append((cs.hwnd, res.rects[cs.slot]))
        if moves:
            self.api.move_many(moves)
        if res.missing_monitors:
            self.bus.emit(WARNING, text=(
                f"Monitor(s) not connected: {', '.join(res.missing_monitors)}. "
                "Their slots were placed on the primary monitor."))
        self.bus.emit(LAYOUT_APPLIED)

    def swap_to_main(self, cs: ClientState) -> None:
        main = self.session.main_slot
        if cs.slot == main:
            return
        res = self._resolved()
        old = self.session.main_client()
        old_target = res.rects[cs.slot] if cs.slot is not None else self.api.get_rect(cs.hwnd)
        moves: list[tuple[int, Rect]] = []
        self._prepare(cs)
        if old is not None:
            self._prepare(old)
            old.slot = cs.slot
            moves.append((old.hwnd, old_target))
        cs.slot = main
        moves.append((cs.hwnd, res.rects[main]))
        self.api.move_many(moves)
        self.bus.emit(LAYOUT_APPLIED)

    def release_all(self) -> None:
        for cs in self.session.running():
            if not self.api.is_window(cs.hwnd):
                continue
            if cs.orig_style is not None and self.api.get_style(cs.hwnd) != cs.orig_style:
                self.api.set_style(cs.hwnd, *cs.orig_style)
            if self._opts.rename_titles and cs.orig_title is not None:
                self.api.set_title(cs.hwnd, cs.orig_title)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_session.py tests/test_arranger.py -v`
Expected: 19 passed

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/engine/session.py kingdomwindows/engine/arranger.py tests/test_session.py tests/test_arranger.py
git commit -m "feat: session slot assignment and arranger (adopt, swap, release)"
```

---

### Task 8: FocusController

**Files:**
- Create: `kingdomwindows/engine/focus.py`
- Test: `tests/test_focus.py`

**Interfaces:**
- Consumes: `WinAPI`, `EventBus`, `FOCUS_CHANGED`, `WARNING`.
- Produces: `FocusController(api, bus)` with `.focus(hwnd) -> bool`.

- [ ] **Step 1: Write the failing tests**

`tests/test_focus.py`:
```python
import pytest

from fakes import FakeWin32
from kingdomwindows.engine.events import FOCUS_CHANGED, WARNING, EventBus
from kingdomwindows.engine.focus import FocusController
from support import Recorder


def focus_calls(fake):
    return [c for c in fake.calls if c[0] in ("set_foreground", "press_alt", "attached")]


@pytest.mark.parametrize("refusals, expected", [
    (0, [("set_foreground", 7)]),
    (1, [("set_foreground", 7), ("press_alt",), ("set_foreground", 7)]),
    (2, [("set_foreground", 7), ("press_alt",), ("set_foreground", 7), ("attached", 7)]),
])
def test_fallback_order(refusals, expected):
    fake, bus = FakeWin32(), EventBus()
    fake.add(7)
    fake.focus_refusals = refusals
    rec = Recorder(bus, FOCUS_CHANGED, WARNING)
    assert FocusController(fake, bus).focus(7) is True
    assert focus_calls(fake) == expected
    assert rec.events == [(FOCUS_CHANGED, {"hwnd": 7})]


def test_gives_up_with_warning():
    fake, bus = FakeWin32(), EventBus()
    fake.add(7)
    fake.focus_refusals = 3
    rec = Recorder(bus, FOCUS_CHANGED, WARNING)
    assert FocusController(fake, bus).focus(7) is False
    assert rec.names() == [WARNING]


def test_already_focused_is_a_no_op():
    fake, bus = FakeWin32(), EventBus()
    fake.add(7)
    fake.fg = 7
    assert FocusController(fake, bus).focus(7) is True
    assert focus_calls(fake) == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_focus.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.engine.focus'`

- [ ] **Step 3: Implement**

`kingdomwindows/engine/focus.py`:
```python
"""FocusController: the only place that changes keyboard focus."""
from __future__ import annotations

import logging

from .events import FOCUS_CHANGED, WARNING, EventBus
from .ports import WinAPI

log = logging.getLogger(__name__)


class FocusController:
    def __init__(self, api: WinAPI, bus: EventBus):
        self.api = api
        self.bus = bus

    def _alt_then_set(self, hwnd: int) -> None:
        self.api.press_alt()
        self.api.set_foreground(hwnd)

    def focus(self, hwnd: int) -> bool:
        if self.api.foreground() == hwnd:
            return True
        for attempt in (self.api.set_foreground, self._alt_then_set, self.api.set_foreground_attached):
            attempt(hwnd)
            if self.api.foreground() == hwnd:
                self.bus.emit(FOCUS_CHANGED, hwnd=hwnd)
                return True
        log.warning("could not focus window %s", hwnd)
        self.bus.emit(WARNING, text="Windows refused to switch focus. Try the hotkey again.")
        return False
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_focus.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/engine/focus.py tests/test_focus.py
git commit -m "feat: focus controller with fallback chain"
```

---

### Task 9: ClientTracker (discover, identify, exit/return, launch, elevation)

**Files:**
- Create: `kingdomwindows/engine/tracker.py`
- Test: `tests/test_tracker.py`

**Interfaces:**
- Consumes: `Session`, `ClientState`, `Arranger` (`adopt`, `forget`), `client_title`, `WinAPI`, `WindowInfo`, `EventBus`, `NOTE`, `WARNING`, `ELEVATION`, `LaunchSpec`.
- Produces: `ClientTracker(api, session, arranger, bus, launcher: Callable[[LaunchSpec], int])` with `.matches(w) -> bool`, `.identify(w) -> ClientState | None`, `.poll()`, `.launchable() -> list[int]`, `.launch_client(number) -> bool`.

**Identification order:**
1. The window's process ID is one the app launched → that client.
2. A free client's `character` appears in the title → that client.
3. The title equals a free client's renamed title → that client.
4. Pending launches, in launch order → the first free one.
5. Otherwise the lowest-numbered free client, preferring clients with no `character` set.

"Free" means the client has no window yet.

- [ ] **Step 1: Write the failing tests**

`tests/test_tracker.py`:
```python
from fakes import FakeWin32
from kingdomwindows.engine.arranger import Arranger
from kingdomwindows.engine.events import ELEVATION, NOTE, WARNING, EventBus
from kingdomwindows.engine.session import Session
from kingdomwindows.engine.tracker import ClientTracker
from kingdomwindows.model.profile import ClientDef, LaunchSpec, MatchRule
from support import Recorder, make_profile


def setup(profile=None, launcher=None):
    fake, bus = FakeWin32(), EventBus()
    session = Session(profile or make_profile(3))
    arr = Arranger(fake, session, bus)
    tracker = ClientTracker(fake, session, arr, bus, launcher or (lambda spec: 999))
    rec = Recorder(bus, NOTE, WARNING, ELEVATION)
    return fake, session, tracker, rec


def test_matches_by_exe_case_insensitive_and_regex():
    p = make_profile()
    p.match = MatchRule(["ExeFile.exe"], r"^EVE - ")
    fake, session, tracker, _ = setup(p)
    assert tracker.matches(fake.info(fake.add(1, title="EVE - Bob", exe="exefile.exe").hwnd))
    assert not tracker.matches(fake.info(fake.add(2, title="EVE", exe="exefile.exe").hwnd))
    assert not tracker.matches(fake.info(fake.add(3, title="EVE - Bob", exe="wow.exe").hwnd))
    assert tracker.matches(fake.info(fake.add(4, title="Test - Client 2", exe="exefile.exe").hwnd))


def test_poll_adopts_matching_windows_in_order():
    fake, session, tracker, _ = setup()
    fake.add(101)
    fake.add(500, title="Notepad", exe="notepad.exe")
    fake.add(102)
    tracker.poll()
    assert [c.hwnd for c in session.clients] == [101, 102, None]
    assert [c.slot for c in session.clients] == [0, 1, None]


def test_extra_windows_are_unplaced_with_note():
    fake, session, tracker, rec = setup(make_profile(1))
    fake.add(101)
    fake.add(102)
    tracker.poll()
    tracker.poll()
    assert session.client(1).hwnd == 101 and list(session.unplaced) == [102]
    assert rec.names() == [NOTE]


def test_identify_by_character_and_renamed_title():
    p = make_profile(3)
    p.clients[2] = ClientDef("Scout", character="Alice")
    fake, session, tracker, _ = setup(p)
    assert tracker.identify(fake.info(fake.add(1, title="World of Warcraft - Alice").hwnd)).number == 3
    assert tracker.identify(fake.info(fake.add(2, title="Test - Client 2").hwnd)).number == 2


def test_fallback_prefers_clients_without_character():
    p = make_profile(2)
    p.clients[0] = ClientDef("Main", character="Bob")
    fake, session, tracker, _ = setup(p)
    assert tracker.identify(fake.info(fake.add(1, title="World of Warcraft").hwnd)).number == 2


def test_window_closing_and_returning_reuses_slot():
    fake, session, tracker, _ = setup()
    for h in (101, 102, 103):
        fake.add(h)
    tracker.poll()
    fake.close(102)
    tracker.poll()
    c2 = session.client(2)
    assert (c2.hwnd, c2.slot, c2.last_slot) == (None, None, 1)
    assert session.occupant(1) is None
    fake.add(104)
    tracker.poll()
    assert (c2.hwnd, c2.slot) == (104, 1)


def test_main_stays_empty_when_main_client_exits():
    fake, session, tracker, _ = setup()
    for h in (101, 102):
        fake.add(h)
    tracker.poll()
    fake.close(101)
    tracker.poll()
    assert session.main_client() is None and session.client(2).slot == 1


def test_launch_and_identify_by_pid():
    p = make_profile(2)
    p.clients[1] = ClientDef("Healer", launch=LaunchSpec(r"C:\Games\Wow.exe"))
    launched = []
    fake, session, tracker, _ = setup(p, launcher=lambda spec: launched.append(spec) or 4242)
    assert tracker.launchable() == [2]
    assert tracker.launch_client(2) is True
    assert launched[0].exe_path == r"C:\Games\Wow.exe" and session.launched_pids == {4242: 2}
    fake.add(201, pid=4242)
    tracker.poll()
    assert session.client(2).hwnd == 201 and session.pending_launch == []
    assert tracker.launchable() == []
    assert tracker.launch_client(1) is False   # no launch spec


def test_launcher_error_becomes_warning():
    p = make_profile(1)
    p.clients[0] = ClientDef("A", launch=LaunchSpec(r"C:\nope.exe"))

    def boom(spec):
        raise OSError("file not found")

    fake, session, tracker, rec = setup(p, launcher=boom)
    assert tracker.launch_client(1) is False
    assert rec.names() == [WARNING] and "file not found" in rec.events[0][1]["text"]


def test_elevation_warning_once():
    fake, session, tracker, rec = setup()
    fake.add(101, elevated=True)
    fake.add(102, elevated=True)
    tracker.poll()
    assert rec.names() == [ELEVATION]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_tracker.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.engine.tracker'`

- [ ] **Step 3: Implement**

`kingdomwindows/engine/tracker.py`:
```python
"""ClientTracker: finds game windows, decides which client each one is, notices exits."""
from __future__ import annotations

import re
from typing import Callable

from ..model.profile import LaunchSpec
from .arranger import Arranger, client_title
from .events import ELEVATION, NOTE, WARNING, EventBus
from .ports import WinAPI, WindowInfo
from .session import ClientState, Session


class ClientTracker:
    def __init__(self, api: WinAPI, session: Session, arranger: Arranger, bus: EventBus,
                 launcher: Callable[[LaunchSpec], int]):
        self.api = api
        self.session = session
        self.arranger = arranger
        self.bus = bus
        self.launcher = launcher
        rule = session.profile.match
        self._names = {n.lower() for n in rule.process_names}
        self._regex = re.compile(rule.title_regex) if rule.title_regex else None
        self._our_titles = {client_title(session.profile.name, c.name) for c in session.profile.clients}
        self._elevation_warned = False

    def matches(self, w: WindowInfo) -> bool:
        if w.exe not in self._names:
            return False
        return self._regex is None or bool(self._regex.search(w.title)) or w.title in self._our_titles

    def identify(self, w: WindowInfo) -> ClientState | None:
        s = self.session
        free = [c for c in s.clients if not c.running]
        if not free:
            return None
        n = s.launched_pids.get(w.pid)
        if n is not None and (c := s.client(n)) in free:
            return c
        for c in free:
            if c.character and c.character in w.title:
                return c
        for c in free:
            if w.title == client_title(s.profile.name, c.name):
                return c
        for n in s.pending_launch:
            if (c := s.client(n)) in free:
                return c
        no_char = [c for c in free if not c.character]
        return (no_char or free)[0]

    def poll(self) -> None:
        windows = self.api.list_windows()
        present = {w.hwnd for w in windows}
        for cs in self.session.running():
            if cs.hwnd not in present:
                self.arranger.forget(cs)
        for hwnd in list(self.session.unplaced):
            if hwnd not in present:
                del self.session.unplaced[hwnd]
        tracked = {cs.hwnd for cs in self.session.running()} | set(self.session.unplaced)
        for w in windows:
            if w.hwnd in tracked or not self.matches(w):
                continue
            cs = self.identify(w)
            if cs is None:
                self.session.unplaced[w.hwnd] = w
                self.bus.emit(NOTE, text=f"Extra game window '{w.title}' has no free client; left as is.")
                continue
            self._check_elevation(w)
            self.arranger.adopt(cs, w)
            if cs.number in self.session.pending_launch:
                self.session.pending_launch.remove(cs.number)

    def _check_elevation(self, w: WindowInfo) -> None:
        if self._elevation_warned:
            return
        if self.api.process_elevated(w.pid) and not self.api.self_elevated():
            self._elevation_warned = True
            self.bus.emit(ELEVATION)

    def launchable(self) -> list[int]:
        return [cs.number for cs, cdef in zip(self.session.clients, self.session.profile.clients)
                if cdef.launch is not None and not cs.running]

    def launch_client(self, number: int) -> bool:
        cs = self.session.client(number)
        if cs is None or cs.running:
            return False
        spec = self.session.profile.clients[number - 1].launch
        if spec is None:
            return False
        try:
            pid = self.launcher(spec)
        except OSError as e:
            self.bus.emit(WARNING, text=f"Could not launch {cs.name}: {e}")
            return False
        self.session.launched_pids[pid] = number
        self.session.pending_launch.append(number)
        return True
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_tracker.py -v`
Expected: 10 passed

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/engine/tracker.py tests/test_tracker.py
git commit -m "feat: client tracker (identify, exit/return, launch, elevation)"
```

---

### Task 10: Hover logic and watcher

**Files:**
- Create: `kingdomwindows/engine/hover.py`
- Test: `tests/test_hover.py`

**Interfaces:**
- Consumes: `WinAPI`, `Session.is_client_hwnd`, `FocusController.focus`.
- Produces:
  - `COOLDOWN_MOVE_PX = 4`
  - `HoverInput(now_ms, cursor, buttons_down, hwnd_under, foreground)` (frozen)
  - `HoverLogic(delay_ms, only_when_game_foreground, enabled=True)` with attributes `enabled`, `paused`, `delay_ms`, `only_when_game_foreground`, and methods `.start_cooldown(cursor)`, `.cooldown_active -> bool` (property), `.step(inp, is_client) -> int | None` (the hwnd to focus)
  - `HoverWatcher(api, session, focus, logic, clock: Callable[[], float])` with `.tick()`

- [ ] **Step 1: Write the failing tests**

`tests/test_hover.py`:
```python
from fakes import FakeWin32
from kingdomwindows.engine.events import EventBus
from kingdomwindows.engine.focus import FocusController
from kingdomwindows.engine.hover import HoverInput, HoverLogic, HoverWatcher
from kingdomwindows.engine.session import Session
from kingdomwindows.model.geometry import Rect
from support import make_profile

CLIENTS = {1, 2}.__contains__


def inp(t, under=2, fg=1, buttons=False, cursor=(100, 100)):
    return HoverInput(t, cursor, buttons, under, fg)


def test_fires_once_after_delay():
    h = HoverLogic(150, True)
    assert h.step(inp(0), CLIENTS) is None
    assert h.step(inp(100), CLIENTS) is None
    assert h.step(inp(150), CLIENTS) == 2
    assert h.step(inp(200), CLIENTS) is None


def test_zero_delay_fires_immediately():
    assert HoverLogic(0, True).step(inp(0), CLIENTS) == 2


def test_button_held_resets_timer():
    h = HoverLogic(150, True)
    h.step(inp(0), CLIENTS)
    assert h.step(inp(150, buttons=True), CLIENTS) is None
    assert h.step(inp(160), CLIENTS) is None
    assert h.step(inp(309), CLIENTS) is None
    assert h.step(inp(310), CLIENTS) == 2


def test_non_game_foreground_blocks_only_when_option_on():
    on, off = HoverLogic(0, True), HoverLogic(0, False)
    assert on.step(inp(0, fg=99), CLIENTS) is None
    assert off.step(inp(0, fg=99), CLIENTS) == 2


def test_hovering_focused_window_or_non_client_does_nothing():
    h = HoverLogic(0, True)
    assert h.step(inp(0, under=1, fg=1), CLIENTS) is None
    assert h.step(inp(10, under=50, fg=1), CLIENTS) is None


def test_moving_to_another_client_restarts_delay():
    h = HoverLogic(150, False)
    h.step(inp(0, under=2, fg=99), CLIENTS)
    assert h.step(inp(100, under=1, fg=99), CLIENTS) is None
    assert h.step(inp(249, under=1, fg=99), CLIENTS) is None
    assert h.step(inp(250, under=1, fg=99), CLIENTS) == 1


def test_cooldown_until_cursor_moves_4px():
    h = HoverLogic(150, True)
    h.start_cooldown((10, 10))
    assert h.cooldown_active
    assert h.step(inp(0, cursor=(12, 11)), CLIENTS) is None
    assert h.step(inp(1000, cursor=(12, 11)), CLIENTS) is None
    assert h.step(inp(1000, cursor=(14, 10)), CLIENTS) is None   # moved 4px: cooldown over, delay starts
    assert not h.cooldown_active
    assert h.step(inp(1150, cursor=(14, 10)), CLIENTS) == 2


def test_paused_or_disabled():
    h = HoverLogic(0, True)
    h.paused = True
    assert h.step(inp(0), CLIENTS) is None
    h = HoverLogic(0, True, enabled=False)
    assert h.step(inp(0), CLIENTS) is None


def test_watcher_focuses_hovered_client():
    fake, bus = FakeWin32(), EventBus()
    session = Session(make_profile(2))
    fake.add(1, rect=Rect(0, 0, 100, 100))
    fake.add(2, rect=Rect(100, 0, 100, 100))
    session.client(1).hwnd, session.client(2).hwnd = 1, 2
    fake.fg = 1
    fake.cursor = (150, 50)
    times = iter([0.0, 200.0])
    watcher = HoverWatcher(fake, session, FocusController(fake, bus), HoverLogic(150, True), lambda: next(times))
    watcher.tick()
    assert fake.fg == 1
    watcher.tick()
    assert fake.fg == 2
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_hover.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.engine.hover'`

- [ ] **Step 3: Implement**

`kingdomwindows/engine/hover.py`:
```python
"""Hover-to-focus: a pure state machine (HoverLogic) plus a thin Win32 adapter (HoverWatcher)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

from .focus import FocusController
from .ports import WinAPI
from .session import Session

COOLDOWN_MOVE_PX = 4


@dataclass(frozen=True)
class HoverInput:
    now_ms: float
    cursor: tuple[int, int]
    buttons_down: bool
    hwnd_under: int      # top-level window under the cursor (0 if none)
    foreground: int      # current foreground window


class HoverLogic:
    def __init__(self, delay_ms: int, only_when_game_foreground: bool, enabled: bool = True):
        self.delay_ms = delay_ms
        self.only_when_game_foreground = only_when_game_foreground
        self.enabled = enabled
        self.paused = False
        self._candidate = 0
        self._since = 0.0
        self._fired = False
        self._cooldown_origin: tuple[int, int] | None = None

    @property
    def cooldown_active(self) -> bool:
        return self._cooldown_origin is not None

    def start_cooldown(self, cursor: tuple[int, int]) -> None:
        self._cooldown_origin = cursor
        self._reset()

    def _reset(self) -> None:
        self._candidate = 0
        self._fired = False

    def step(self, inp: HoverInput, is_client: Callable[[int], bool]) -> int | None:
        if not self.enabled or self.paused:
            self._reset()
            return None
        if self._cooldown_origin is not None:
            ox, oy = self._cooldown_origin
            if math.hypot(inp.cursor[0] - ox, inp.cursor[1] - oy) < COOLDOWN_MOVE_PX:
                self._reset()
                return None
            self._cooldown_origin = None
        if inp.buttons_down or not is_client(inp.hwnd_under):
            self._reset()
            return None
        if self.only_when_game_foreground and not is_client(inp.foreground):
            self._reset()
            return None
        if inp.hwnd_under != self._candidate:
            self._candidate = inp.hwnd_under
            self._since = inp.now_ms
            self._fired = False
        if self._fired or inp.hwnd_under == inp.foreground:
            return None
        if inp.now_ms - self._since >= self.delay_ms:
            self._fired = True
            return inp.hwnd_under
        return None


class HoverWatcher:
    def __init__(self, api: WinAPI, session: Session, focus: FocusController, logic: HoverLogic,
                 clock: Callable[[], float]):
        self.api = api
        self.session = session
        self.focus = focus
        self.logic = logic
        self.clock = clock

    def tick(self) -> None:
        x, y = self.api.cursor_pos()
        inp = HoverInput(self.clock(), (x, y), self.api.mouse_buttons_down(),
                         self.api.window_at(x, y), self.api.foreground())
        target = self.logic.step(inp, self.session.is_client_hwnd)
        if target:
            self.focus.focus(target)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_hover.py -v`
Expected: 9 passed

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/engine/hover.py tests/test_hover.py
git commit -m "feat: hover focus state machine and watcher"
```

---

### Task 11: Actions (hotkey swap, cycle, toggle hover, re-apply)

**Files:**
- Create: `kingdomwindows/engine/actions.py`
- Modify: `tests/support.py` (add `build_engine`)
- Test: `tests/test_actions.py`

**Interfaces:**
- Consumes: `Session`, `Arranger`, `FocusController`, `HoverLogic`, `WinAPI`, `EventBus`, `NOTE`, `HOVER_STATE`.
- Produces: `Actions(session, arranger, focus, hover, api, bus)` with `.activate(number)`, `.cycle(step: int)`, `.toggle_hover()`, `.reapply()`. Support: `build_engine(n_clients=3, n_windows=3, **options) -> SimpleNamespace(fake, bus, session, arranger, focus, logic, actions)`. Windows have hwnds 101, 102, … and are adopted for clients 1, 2, … in order.

- [ ] **Step 1: Write the failing tests**

Append to `tests/support.py`:
```python
from types import SimpleNamespace


def build_engine(n_clients=3, n_windows=3, **options):
    from fakes import FakeWin32
    from kingdomwindows.engine.actions import Actions
    from kingdomwindows.engine.arranger import Arranger
    from kingdomwindows.engine.events import EventBus
    from kingdomwindows.engine.focus import FocusController
    from kingdomwindows.engine.hover import HoverLogic
    from kingdomwindows.engine.session import Session

    fake, bus = FakeWin32(), EventBus()
    profile = make_profile(n_clients, **options)
    session = Session(profile)
    arranger = Arranger(fake, session, bus)
    focus = FocusController(fake, bus)
    logic = HoverLogic(profile.options.hover_delay_ms, profile.options.hover_only_when_game_foreground)
    actions = Actions(session, arranger, focus, logic, fake, bus)
    for i in range(n_windows):
        fake.add(101 + i)
        arranger.adopt(session.clients[i], fake.info(101 + i))
    return SimpleNamespace(fake=fake, bus=bus, session=session, arranger=arranger,
                           focus=focus, logic=logic, actions=actions)
```

`tests/test_actions.py`:
```python
from kingdomwindows.engine.events import HOVER_STATE, LAYOUT_APPLIED, NOTE
from kingdomwindows.model.geometry import Rect
from support import Recorder, build_engine

MAIN = Rect(0, 0, 2560, 1080)


def main_number(e):
    return e.session.main_client().number


def test_activate_swaps_focuses_and_starts_cooldown():
    e = build_engine()
    e.fake.cursor = (5, 6)
    e.actions.activate(3)
    assert main_number(e) == 3 and e.fake.windows[103].rect == MAIN
    assert e.fake.fg == 103
    assert e.logic.cooldown_active


def test_activate_main_client_only_focuses():
    e = build_engine()
    e.fake.calls.clear()
    e.actions.activate(1)
    assert e.fake.fg == 101
    assert not any(c[0] == "move_many" for c in e.fake.calls)


def test_activate_missing_client_notes():
    e = build_engine(n_clients=3, n_windows=1)
    rec = Recorder(e.bus, NOTE)
    e.actions.activate(2)
    e.actions.activate(9)
    assert [p["text"] for _, p in rec.events] == ["Client 2 not running", "Client 9 not running"]
    assert main_number(e) == 1


def test_cycle_next_and_wrap():
    e = build_engine()
    e.actions.cycle(1)
    assert main_number(e) == 2
    e.actions.cycle(1)
    assert main_number(e) == 3
    e.actions.cycle(1)
    assert main_number(e) == 1


def test_cycle_prev_wraps_backwards():
    e = build_engine()
    e.actions.cycle(-1)
    assert main_number(e) == 3


def test_cycle_skips_clients_not_running():
    e = build_engine(n_clients=4, n_windows=3)
    e.fake.close(102)
    e.arranger.forget(e.session.client(2))
    e.actions.cycle(1)
    assert main_number(e) == 3


def test_cycle_with_empty_main_starts_from_focused_client():
    e = build_engine()
    e.fake.close(101)
    e.arranger.forget(e.session.client(1))
    e.fake.fg = 102
    e.actions.cycle(1)
    assert main_number(e) == 3


def test_cycle_with_nothing_running_notes():
    e = build_engine(n_windows=0)
    rec = Recorder(e.bus, NOTE)
    e.actions.cycle(1)
    assert rec.names() == [NOTE]


def test_toggle_hover_and_reapply():
    e = build_engine()
    rec = Recorder(e.bus, HOVER_STATE, LAYOUT_APPLIED)
    e.actions.toggle_hover()
    assert e.logic.paused
    e.actions.toggle_hover()
    assert not e.logic.paused
    e.actions.reapply()
    assert rec.events == [(HOVER_STATE, {"paused": True, "enabled": True}),
                          (HOVER_STATE, {"paused": False, "enabled": True}),
                          (LAYOUT_APPLIED, {})]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_actions.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.engine.actions'`

- [ ] **Step 3: Implement**

`kingdomwindows/engine/actions.py`:
```python
"""User-triggered actions (hotkeys and tray menu)."""
from __future__ import annotations

from .arranger import Arranger
from .events import HOVER_STATE, NOTE, EventBus
from .focus import FocusController
from .hover import HoverLogic
from .ports import WinAPI
from .session import Session


class Actions:
    def __init__(self, session: Session, arranger: Arranger, focus: FocusController,
                 hover: HoverLogic, api: WinAPI, bus: EventBus):
        self.session = session
        self.arranger = arranger
        self.focus = focus
        self.hover = hover
        self.api = api
        self.bus = bus

    def activate(self, number: int) -> None:
        """Hotkey: swap client `number` into the main slot and focus it."""
        cs = self.session.client(number)
        if cs is None or not cs.running:
            self.bus.emit(NOTE, text=f"Client {number} not running")
            return
        self.arranger.swap_to_main(cs)
        self.focus.focus(cs.hwnd)
        self.hover.start_cooldown(self.api.cursor_pos())

    def cycle(self, step: int) -> None:
        running = self.session.running()
        if not running:
            self.bus.emit(NOTE, text="No clients running")
            return
        base = self.session.main_client() or self.session.by_hwnd(self.api.foreground())
        if base is None:
            target = running[0] if step > 0 else running[-1]
        else:
            total = len(self.session.clients)
            n = base.number
            target = base
            for _ in range(total):
                n = (n - 1 + step) % total + 1
                candidate = self.session.client(n)
                if candidate.running:
                    target = candidate
                    break
        self.activate(target.number)

    def toggle_hover(self) -> None:
        self.hover.paused = not self.hover.paused
        self.bus.emit(HOVER_STATE, paused=self.hover.paused, enabled=self.hover.enabled)

    def reapply(self) -> None:
        self.arranger.apply_layout()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_actions.py -v`
Expected: 9 passed

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/engine/actions.py tests/support.py tests/test_actions.py
git commit -m "feat: actions for hotkey swap, cycle, hover toggle, re-apply"
```

---

### Task 12: HotkeyService

**Files:**
- Create: `kingdomwindows/input/__init__.py` (empty), `kingdomwindows/input/hotkey_service.py`
- Modify: `tests/fakes.py` (add `FakeRegistrar`)
- Test: `tests/test_hotkey_service.py`

**Interfaces:**
- Consumes: `HotkeyMap`, `parse_hotkey`, `MOD_NOREPEAT`, and an object with `activate(n)`, `cycle(step)`, `toggle_hover()`, `reapply()` (the `Actions` class).
- Produces: `HotkeyRegistrar` Protocol (`register(hotkey_id, mods, vk) -> bool`, `unregister(hotkey_id) -> None`); `HotkeyService(registrar)` with `.bind(hotkeys, actions, client_count) -> list[str]` (the failure messages), `.clear()`, `.handle(hotkey_id) -> bool`, `.failures: list[str]`. `FakeRegistrar(deny=())` with `.registered: dict[int, tuple[int, int]]`; `deny` is a set of `(mods_without_norepeat, vk)` combinations that fail to register.

- [ ] **Step 1: Write the failing tests**

Append to `tests/fakes.py`:
```python
from kingdomwindows.model.hotkey import MOD_NOREPEAT


class FakeRegistrar:
    def __init__(self, deny=()):
        self.deny = set(deny)
        self.registered: dict[int, tuple[int, int]] = {}

    def register(self, hotkey_id, mods, vk):
        if (mods & ~MOD_NOREPEAT, vk) in self.deny:
            return False
        self.registered[hotkey_id] = (mods, vk)
        return True

    def unregister(self, hotkey_id):
        self.registered.pop(hotkey_id, None)
```

`tests/test_hotkey_service.py`:
```python
from fakes import FakeRegistrar
from kingdomwindows.input.hotkey_service import HotkeyService
from kingdomwindows.model.hotkey import MOD_ALT, MOD_CONTROL, MOD_NOREPEAT
from kingdomwindows.model.profile import HotkeyMap


class StubActions:
    def __init__(self):
        self.calls = []

    def activate(self, n):
        self.calls.append(("activate", n))

    def cycle(self, step):
        self.calls.append(("cycle", step))

    def toggle_hover(self):
        self.calls.append(("toggle_hover",))

    def reapply(self):
        self.calls.append(("reapply",))


def test_binds_clients_cycle_and_toggle():
    reg, acts = FakeRegistrar(), StubActions()
    svc = HotkeyService(reg)
    assert svc.bind(HotkeyMap(), acts, client_count=3) == []
    assert sorted(reg.registered.values()) == sorted([
        (MOD_CONTROL | MOD_NOREPEAT, 0x70), (MOD_CONTROL | MOD_NOREPEAT, 0x71),
        (MOD_CONTROL | MOD_NOREPEAT, 0x72),
        (MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x27), (MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x25),
        (MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("H")),
    ])
    for hid in sorted(reg.registered):
        assert svc.handle(hid)
    assert acts.calls == [("activate", 1), ("activate", 2), ("activate", 3),
                          ("cycle", 1), ("cycle", -1), ("toggle_hover",)]
    assert svc.handle(999) is False


def test_reapply_binding_when_configured():
    reg, acts = FakeRegistrar(), StubActions()
    svc = HotkeyService(reg)
    svc.bind(HotkeyMap(reapply_layout="Ctrl+Alt+R"), acts, client_count=1)
    hid = next(h for h, (m, vk) in reg.registered.items() if vk == ord("R"))
    svc.handle(hid)
    assert acts.calls == [("reapply",)]


def test_conflicts_are_reported_and_others_still_work():
    reg, acts = FakeRegistrar(deny={(MOD_CONTROL, 0x71)}), StubActions()
    svc = HotkeyService(reg)
    failures = svc.bind(HotkeyMap(), acts, client_count=3)
    assert failures == ["Ctrl+F2 (Client 2) is already used by another program"]
    assert len(reg.registered) == 5


def test_rebind_and_clear_unregister_everything():
    reg, acts = FakeRegistrar(), StubActions()
    svc = HotkeyService(reg)
    svc.bind(HotkeyMap(), acts, client_count=12)
    assert len(reg.registered) == 15
    svc.bind(HotkeyMap(), acts, client_count=1)
    assert len(reg.registered) == 4
    svc.clear()
    assert reg.registered == {} and svc.failures == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_hotkey_service.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.input'`

- [ ] **Step 3: Implement**

`kingdomwindows/input/__init__.py`: empty file.

`kingdomwindows/input/hotkey_service.py`:
```python
"""Maps the profile's hotkeys to actions; registration goes through a HotkeyRegistrar."""
from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import Callable, Protocol

from ..model.hotkey import MOD_NOREPEAT, parse_hotkey
from ..model.profile import HotkeyMap


class HotkeyRegistrar(Protocol):
    def register(self, hotkey_id: int, mods: int, vk: int) -> bool: ...
    def unregister(self, hotkey_id: int) -> None: ...


class ActionTarget(Protocol):
    def activate(self, number: int) -> None: ...
    def cycle(self, step: int) -> None: ...
    def toggle_hover(self) -> None: ...
    def reapply(self) -> None: ...


@dataclass(frozen=True)
class Binding:
    text: str
    label: str
    action: Callable[[], None]


class HotkeyService:
    def __init__(self, registrar: HotkeyRegistrar):
        self.registrar = registrar
        self._bindings: dict[int, Binding] = {}
        self.failures: list[str] = []

    def bind(self, hotkeys: HotkeyMap, actions: ActionTarget, client_count: int) -> list[str]:
        self.clear()
        items: list[tuple[str, str, Callable[[], None]]] = [
            (hotkeys.clients[i], f"Client {i + 1}", partial(actions.activate, i + 1))
            for i in range(min(client_count, len(hotkeys.clients)))
        ]
        items += [
            (hotkeys.cycle_next, "Cycle next", partial(actions.cycle, 1)),
            (hotkeys.cycle_prev, "Cycle previous", partial(actions.cycle, -1)),
            (hotkeys.toggle_hover, "Toggle hover", actions.toggle_hover),
            (hotkeys.reapply_layout, "Re-apply layout", actions.reapply),
        ]
        next_id = 1
        for text, label, fn in items:
            if not text:
                continue
            hk = parse_hotkey(text)
            if self.registrar.register(next_id, hk.mods | MOD_NOREPEAT, hk.vk):
                self._bindings[next_id] = Binding(text, label, fn)
            else:
                self.failures.append(f"{text} ({label}) is already used by another program")
            next_id += 1
        return list(self.failures)

    def clear(self) -> None:
        for hotkey_id in self._bindings:
            self.registrar.unregister(hotkey_id)
        self._bindings.clear()
        self.failures = []

    def handle(self, hotkey_id: int) -> bool:
        binding = self._bindings.get(hotkey_id)
        if binding is None:
            return False
        binding.action()
        return True
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_hotkey_service.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/input tests/fakes.py tests/test_hotkey_service.py
git commit -m "feat: hotkey service binding profile hotkeys to actions"
```

---

### Task 13: Runtime (composes the engine for the active profile)

**Files:**
- Create: `kingdomwindows/runtime.py`
- Test: `tests/test_runtime.py`

**Interfaces:**
- Consumes: everything in `engine/`, `HotkeyService`, `HotkeyRegistrar`, `Profile`, `LaunchSpec`.
- Produces:
  - `SlotView(rect: Rect, number: int, name: str, active: bool)` (frozen)
  - `Runtime(api, bus, launcher, registrar=None, clock=None)` with attributes `profile`, `session`, `arranger`, `tracker`, `actions`, `hover_logic`, `hotkeys` (`HotkeyService | None`), and methods `.load(profile) -> list[str]` (hotkey failures), `.poll()`, `.hover_tick()`, `.slot_views() -> list[SlotView]`, `.launch_queue() -> list[int]`, `.launch_client(n) -> bool`, `.shutdown_profile()`.
  - `.load` releases the previous profile, binds hotkeys, polls once and emits `PROFILE_LOADED`.
  - `.hover_tick` runs the hover watcher, then emits `FOCUS_CHANGED` when the foreground window changed by any means.

- [ ] **Step 1: Write the failing tests**

`tests/test_runtime.py`:
```python
from fakes import FakeRegistrar, FakeWin32
from kingdomwindows.engine.events import FOCUS_CHANGED, PROFILE_LOADED, EventBus
from kingdomwindows.model.geometry import Rect
from kingdomwindows.model.profile import ClientDef, LaunchSpec, MatchRule
from kingdomwindows.runtime import Runtime, SlotView
from support import Recorder, make_profile


def setup():
    fake, bus, reg = FakeWin32(), EventBus(), FakeRegistrar()
    launched = []
    rt = Runtime(fake, bus, lambda spec: launched.append(spec) or 777, registrar=reg, clock=lambda: 0.0)
    return fake, bus, reg, rt, launched


def test_load_adopts_windows_and_binds_hotkeys():
    fake, bus, reg, rt, _ = setup()
    rec = Recorder(bus, PROFILE_LOADED)
    fake.add(101)
    fake.add(102)
    assert rt.load(make_profile(3)) == []
    assert [c.hwnd for c in rt.session.clients] == [101, 102, None]
    assert len(reg.registered) == 6
    assert rec.names() == [PROFILE_LOADED]


def test_switching_profile_releases_previous_windows():
    fake, bus, reg, rt, _ = setup()
    fake.add(101)
    rt.load(make_profile(1))
    assert fake.windows[101].title == "Test - Client 1"
    other = make_profile(2)
    other.name, other.match = "EQ", MatchRule(["eqgame.exe"])
    rt.load(other)
    assert fake.windows[101].title == "World of Warcraft"
    assert fake.windows[101].style == 0x10CF0000
    assert len(reg.registered) == 5   # 2 clients + 3 others for the new profile


def test_slot_views_mark_focused_client():
    fake, bus, reg, rt, _ = setup()
    fake.add(101)
    fake.add(102)
    rt.load(make_profile(3))
    fake.fg = 102
    assert rt.slot_views() == [
        SlotView(Rect(0, 0, 2560, 1080), 1, "Client 1", False),
        SlotView(Rect(0, 1080, 1280, 360), 2, "Client 2", True),
    ]


def test_hover_tick_reports_external_focus_changes():
    fake, bus, reg, rt, _ = setup()
    fake.add(101)
    rt.load(make_profile(1))
    rec = Recorder(bus, FOCUS_CHANGED)
    fake.fg = 555       # e.g. the user alt-tabbed somewhere
    rt.hover_tick()
    rt.hover_tick()
    assert rec.events == [(FOCUS_CHANGED, {"hwnd": 555})]


def test_launch_queue_and_launch():
    fake, bus, reg, rt, launched = setup()
    p = make_profile(2)
    p.clients[0] = ClientDef("A", launch=LaunchSpec(r"C:\x.exe"))
    rt.load(p)
    assert rt.launch_queue() == [1]
    assert rt.launch_client(1) and launched[0].exe_path == r"C:\x.exe"


def test_no_profile_is_safe():
    fake, bus, reg, rt, _ = setup()
    rt.poll()
    rt.hover_tick()
    assert rt.slot_views() == [] and rt.launch_queue() == []
    rt.shutdown_profile()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_runtime.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.runtime'`

- [ ] **Step 3: Implement**

`kingdomwindows/runtime.py`:
```python
"""Runtime: builds and owns the engine objects for the active profile. Qt-free."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from .engine.actions import Actions
from .engine.arranger import Arranger
from .engine.events import FOCUS_CHANGED, PROFILE_LOADED, EventBus
from .engine.focus import FocusController
from .engine.hover import HoverLogic, HoverWatcher
from .engine.ports import WinAPI
from .engine.session import Session
from .engine.tracker import ClientTracker
from .input.hotkey_service import HotkeyRegistrar, HotkeyService
from .model.geometry import Rect
from .model.profile import LaunchSpec, Profile


@dataclass(frozen=True)
class SlotView:
    rect: Rect      # screen rect, physical pixels
    number: int
    name: str
    active: bool    # this client has keyboard focus


class Runtime:
    def __init__(self, api: WinAPI, bus: EventBus, launcher: Callable[[LaunchSpec], int],
                 registrar: HotkeyRegistrar | None = None, clock: Callable[[], float] | None = None):
        self.api = api
        self.bus = bus
        self.launcher = launcher
        self.clock = clock or (lambda: time.monotonic() * 1000.0)
        self.hotkeys = HotkeyService(registrar) if registrar is not None else None
        self.profile: Profile | None = None
        self.session: Session | None = None
        self.arranger: Arranger | None = None
        self.tracker: ClientTracker | None = None
        self.actions: Actions | None = None
        self.hover_logic: HoverLogic | None = None
        self._watcher: HoverWatcher | None = None
        self._last_fg = 0
        bus.subscribe(FOCUS_CHANGED, self._on_focus_changed)

    def _on_focus_changed(self, hwnd: int) -> None:
        self._last_fg = hwnd

    def load(self, profile: Profile) -> list[str]:
        self.shutdown_profile()
        self.profile = profile
        self.session = Session(profile)
        self.arranger = Arranger(self.api, self.session, self.bus)
        focus = FocusController(self.api, self.bus)
        opts = profile.options
        self.hover_logic = HoverLogic(opts.hover_delay_ms, opts.hover_only_when_game_foreground,
                                      enabled=opts.hover_enabled)
        self._watcher = HoverWatcher(self.api, self.session, focus, self.hover_logic, self.clock)
        self.tracker = ClientTracker(self.api, self.session, self.arranger, self.bus, self.launcher)
        self.actions = Actions(self.session, self.arranger, focus, self.hover_logic, self.api, self.bus)
        failures = (self.hotkeys.bind(profile.hotkeys, self.actions, len(profile.clients))
                    if self.hotkeys else [])
        self.poll()
        self.bus.emit(PROFILE_LOADED, profile=profile)
        return failures

    def shutdown_profile(self) -> None:
        if self.hotkeys:
            self.hotkeys.clear()
        if self.arranger:
            self.arranger.release_all()
        self.profile = self.session = self.arranger = self.tracker = None
        self.actions = self.hover_logic = self._watcher = None

    def poll(self) -> None:
        if self.tracker:
            self.tracker.poll()

    def hover_tick(self) -> None:
        if self._watcher:
            self._watcher.tick()
        fg = self.api.foreground()
        if fg != self._last_fg:
            self.bus.emit(FOCUS_CHANGED, hwnd=fg)

    def slot_views(self) -> list[SlotView]:
        if not self.session or not self.arranger:
            return []
        rects = self.arranger.screen_rects()
        fg = self.api.foreground()
        return [SlotView(rects[cs.slot], cs.number, cs.name, cs.hwnd == fg)
                for cs in self.session.running() if cs.slot is not None]

    def launch_queue(self) -> list[int]:
        return self.tracker.launchable() if self.tracker else []

    def launch_client(self, number: int) -> bool:
        return self.tracker.launch_client(number) if self.tracker else False
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_runtime.py -v`
Expected: 6 passed

- [ ] **Step 5: Run the whole unit suite and commit**

Run: `.venv\Scripts\python -m pytest`
Expected: all tests pass (about 110), none skipped.

```bash
git add kingdomwindows/runtime.py tests/test_runtime.py
git commit -m "feat: runtime composing the engine for the active profile"
```

---

### Task 14: Real Win32 layer (windows, monitors, focus, process, DPI)

**Files:**
- Create: `kingdomwindows/win32/__init__.py` (empty), `kingdomwindows/win32/api.py`, `kingdomwindows/win32/dpi.py`, `kingdomwindows/win32/process.py`
- Test: `tests/integration/conftest.py`, `tests/integration/test_win32_api.py`

**Interfaces:**
- Consumes: `WindowInfo`, `Rect`, `MonitorInfo`, `LaunchSpec`.
- Produces: `RealWinAPI()`, which implements every `WinAPI` method from Task 6. Also `set_dpi_awareness() -> None`, `launch(spec: LaunchSpec) -> int` (the pid; raises `OSError`), and `restart_as_admin() -> bool` (True if the elevated copy was started).

- [ ] **Step 1: Write the failing integration tests**

`tests/integration/conftest.py`:
```python
import pytest

from kingdomwindows.win32.dpi import set_dpi_awareness

set_dpi_awareness()


@pytest.fixture
def tk_window():
    import tkinter as tk
    root = tk.Tk()
    root.title("KW-IntegrationTest")
    root.geometry("400x300+100+100")
    root.attributes("-topmost", True)
    root.update()
    hwnd = int(root.wm_frame(), 16)
    yield root, hwnd
    root.destroy()
```

`tests/integration/test_win32_api.py`:
```python
import os

import pytest

from kingdomwindows.engine.arranger import WS_CAPTION, borderless_style
from kingdomwindows.model.geometry import Rect
from kingdomwindows.win32.api import RealWinAPI

pytestmark = pytest.mark.integration


def test_list_windows_finds_test_window(tk_window):
    root, hwnd = tk_window
    info = next(w for w in RealWinAPI().list_windows() if w.hwnd == hwnd)
    assert info.title == "KW-IntegrationTest"
    assert info.pid == os.getpid()
    assert info.exe.startswith("python") and info.exe.endswith(".exe")


def test_move_and_get_rect(tk_window):
    root, hwnd = tk_window
    api = RealWinAPI()
    api.move_many([(hwnd, Rect(200, 150, 500, 350))])
    root.update()
    assert api.get_rect(hwnd) == Rect(200, 150, 500, 350)


def test_borderless_round_trip(tk_window):
    root, hwnd = tk_window
    api = RealWinAPI()
    original = api.get_style(hwnd)
    api.set_style(hwnd, *borderless_style(*original))
    root.update()
    assert api.get_style(hwnd)[0] & WS_CAPTION == 0
    api.set_style(hwnd, *original)
    root.update()
    assert api.get_style(hwnd) == original


def test_title_round_trip(tk_window):
    root, hwnd = tk_window
    api = RealWinAPI()
    api.set_title(hwnd, "KW renamed")
    assert api.get_title(hwnd) == "KW renamed"


def test_window_at_returns_top_level(tk_window):
    root, hwnd = tk_window
    api = RealWinAPI()
    r = api.get_rect(hwnd)
    assert api.window_at(r.x + r.w // 2, r.y + r.h // 2) == hwnd


def test_monitors_and_misc():
    api = RealWinAPI()
    mons = api.monitors()
    assert mons and sum(m.primary for m in mons) == 1
    assert all(m.device.startswith("\\\\.\\DISPLAY") for m in mons)
    assert isinstance(api.cursor_pos(), tuple) and isinstance(api.mouse_buttons_down(), bool)
    assert api.process_elevated(os.getpid()) == api.self_elevated()
    assert api.is_window(0) is False
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest -m integration tests/integration -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.win32'`

- [ ] **Step 3: Implement**

`kingdomwindows/win32/__init__.py`: empty file.

`kingdomwindows/win32/dpi.py`:
```python
"""Per-monitor DPI awareness so all coordinates are physical pixels.

In the app, QApplication already sets per-monitor-v2 awareness; call this only in
processes without Qt (integration tests, scripts)."""
import ctypes

DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = ctypes.c_void_p(-4)


def set_dpi_awareness() -> None:
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)
    except AttributeError:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
```

`kingdomwindows/win32/api.py`:
```python
"""RealWinAPI: ctypes implementation of engine.ports.WinAPI. The only module that touches user32."""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

from ..engine.ports import WindowInfo
from ..model.geometry import MonitorInfo, Rect

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)

LONG_PTR = ctypes.c_ssize_t
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
MONITORENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                     ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32)]


def _sig(fn, restype, *argtypes):
    fn.restype = restype
    fn.argtypes = list(argtypes)
    return fn


H, B, I, U, D = wintypes.HWND, wintypes.BOOL, ctypes.c_int, wintypes.UINT, wintypes.DWORD
EnumWindows = _sig(user32.EnumWindows, B, WNDENUMPROC, wintypes.LPARAM)
IsWindowVisible = _sig(user32.IsWindowVisible, B, H)
IsWindow = _sig(user32.IsWindow, B, H)
IsIconic = _sig(user32.IsIconic, B, H)
GetWindowTextLengthW = _sig(user32.GetWindowTextLengthW, I, H)
GetWindowTextW = _sig(user32.GetWindowTextW, I, H, wintypes.LPWSTR, I)
SendMessageTimeoutW = _sig(user32.SendMessageTimeoutW, LONG_PTR, H, U, wintypes.WPARAM,
                           wintypes.LPARAM, U, U, ctypes.POINTER(ctypes.c_size_t))
GetWindowThreadProcessId = _sig(user32.GetWindowThreadProcessId, D, H, ctypes.POINTER(D))
GetWindowRect = _sig(user32.GetWindowRect, B, H, ctypes.POINTER(wintypes.RECT))
ShowWindow = _sig(user32.ShowWindow, B, H, I)
GetWindowLongPtrW = _sig(user32.GetWindowLongPtrW, LONG_PTR, H, I)
SetWindowLongPtrW = _sig(user32.SetWindowLongPtrW, LONG_PTR, H, I, LONG_PTR)
SetWindowPos = _sig(user32.SetWindowPos, B, H, H, I, I, I, I, U)
BeginDeferWindowPos = _sig(user32.BeginDeferWindowPos, wintypes.HANDLE, I)
DeferWindowPos = _sig(user32.DeferWindowPos, wintypes.HANDLE, wintypes.HANDLE, H, H, I, I, I, I, U)
EndDeferWindowPos = _sig(user32.EndDeferWindowPos, B, wintypes.HANDLE)
GetForegroundWindow = _sig(user32.GetForegroundWindow, H)
SetForegroundWindow = _sig(user32.SetForegroundWindow, B, H)
BringWindowToTop = _sig(user32.BringWindowToTop, B, H)
AttachThreadInput = _sig(user32.AttachThreadInput, B, D, D, B)
GetCurrentThreadId = _sig(kernel32.GetCurrentThreadId, D)
keybd_event = _sig(user32.keybd_event, None, wintypes.BYTE, wintypes.BYTE, D, ctypes.c_size_t)
WindowFromPoint = _sig(user32.WindowFromPoint, H, wintypes.POINT)
GetAncestor = _sig(user32.GetAncestor, H, H, U)
GetCursorPos = _sig(user32.GetCursorPos, B, ctypes.POINTER(wintypes.POINT))
GetAsyncKeyState = _sig(user32.GetAsyncKeyState, ctypes.c_short, I)
EnumDisplayMonitors = _sig(user32.EnumDisplayMonitors, B, wintypes.HDC, ctypes.c_void_p,
                           MONITORENUMPROC, wintypes.LPARAM)
GetMonitorInfoW = _sig(user32.GetMonitorInfoW, B, wintypes.HMONITOR, ctypes.POINTER(MONITORINFOEXW))
OpenProcess = _sig(kernel32.OpenProcess, wintypes.HANDLE, D, B, D)
CloseHandle = _sig(kernel32.CloseHandle, B, wintypes.HANDLE)
GetCurrentProcess = _sig(kernel32.GetCurrentProcess, wintypes.HANDLE)
QueryFullProcessImageNameW = _sig(kernel32.QueryFullProcessImageNameW, B, wintypes.HANDLE, D,
                                  wintypes.LPWSTR, ctypes.POINTER(D))
OpenProcessToken = _sig(advapi32.OpenProcessToken, B, wintypes.HANDLE, D,
                        ctypes.POINTER(wintypes.HANDLE))
GetTokenInformation = _sig(advapi32.GetTokenInformation, B, wintypes.HANDLE, I, ctypes.c_void_p, D,
                           ctypes.POINTER(D))

GWL_STYLE, GWL_EXSTYLE = -16, -20
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x1, 0x2, 0x4, 0x10
SWP_FRAMECHANGED, SWP_NOOWNERZORDER = 0x20, 0x200
SW_RESTORE = 9
GA_ROOT = 2
WM_SETTEXT = 0x000C
SMTO_ABORTIFHUNG = 0x2
VK_MENU = 0x12
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP = 0x1, 0x2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x8
TOKEN_ELEVATION_CLASS = 20
MOUSE_VKS = (0x01, 0x02, 0x04, 0x05, 0x06)   # left, right, middle, X1, X2


def _rect(r: wintypes.RECT) -> Rect:
    return Rect(r.left, r.top, r.right - r.left, r.bottom - r.top)


def _token_elevated(process_handle, default: bool) -> bool:
    token = wintypes.HANDLE()
    if not OpenProcessToken(process_handle, TOKEN_QUERY, ctypes.byref(token)):
        return default
    try:
        elevation, size = wintypes.DWORD(), wintypes.DWORD()
        if not GetTokenInformation(token, TOKEN_ELEVATION_CLASS, ctypes.byref(elevation),
                                   ctypes.sizeof(elevation), ctypes.byref(size)):
            return default
        return bool(elevation.value)
    finally:
        CloseHandle(token)


class RealWinAPI:
    def __init__(self) -> None:
        self._exe_cache: dict[int, str] = {}

    # ---- discovery ----
    def list_windows(self) -> list[WindowInfo]:
        out: list[WindowInfo] = []

        def callback(hwnd, _lparam):
            if IsWindowVisible(hwnd):
                title = self.get_title(hwnd)
                if title:
                    pid = self._pid(hwnd)
                    out.append(WindowInfo(int(hwnd), pid, title, self._exe(pid)))
            return True

        EnumWindows(WNDENUMPROC(callback), 0)
        live = {w.pid for w in out}
        self._exe_cache = {pid: exe for pid, exe in self._exe_cache.items() if pid in live}
        return out

    def _pid(self, hwnd) -> int:
        pid = wintypes.DWORD()
        GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value

    def _exe(self, pid: int) -> str:
        if pid in self._exe_cache:
            return self._exe_cache[pid]
        name = ""
        handle = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if handle:
            try:
                buf = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(1024)
                if QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                    name = os.path.basename(buf.value).lower()
            finally:
                CloseHandle(handle)
        self._exe_cache[pid] = name
        return name

    def is_window(self, hwnd: int) -> bool:
        return bool(hwnd) and bool(IsWindow(hwnd))

    # ---- geometry / style / title ----
    def get_rect(self, hwnd: int) -> Rect:
        r = wintypes.RECT()
        GetWindowRect(hwnd, ctypes.byref(r))
        return _rect(r)

    def move_many(self, moves: list[tuple[int, Rect]]) -> None:
        if not moves:
            return
        flags = SWP_NOZORDER | SWP_NOACTIVATE | SWP_NOOWNERZORDER
        hdwp = BeginDeferWindowPos(len(moves))
        for hwnd, r in moves:
            if hdwp:
                hdwp = DeferWindowPos(hdwp, hwnd, None, r.x, r.y, r.w, r.h, flags)
        if hdwp and EndDeferWindowPos(hdwp):
            return
        for hwnd, r in moves:   # fallback: one at a time
            SetWindowPos(hwnd, None, r.x, r.y, r.w, r.h, flags)

    def is_minimized(self, hwnd: int) -> bool:
        return bool(IsIconic(hwnd))

    def restore(self, hwnd: int) -> None:
        ShowWindow(hwnd, SW_RESTORE)

    def get_style(self, hwnd: int) -> tuple[int, int]:
        return (GetWindowLongPtrW(hwnd, GWL_STYLE) & 0xFFFFFFFF,
                GetWindowLongPtrW(hwnd, GWL_EXSTYLE) & 0xFFFFFFFF)

    def set_style(self, hwnd: int, style: int, exstyle: int) -> None:
        SetWindowLongPtrW(hwnd, GWL_STYLE, style)
        SetWindowLongPtrW(hwnd, GWL_EXSTYLE, exstyle)
        SetWindowPos(hwnd, None, 0, 0, 0, 0,
                     SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED)

    def get_title(self, hwnd: int) -> str:
        n = GetWindowTextLengthW(hwnd)
        if n <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(n + 1)
        GetWindowTextW(hwnd, buf, n + 1)
        return buf.value

    def set_title(self, hwnd: int, title: str) -> None:
        buf = ctypes.create_unicode_buffer(title)
        result = ctypes.c_size_t()
        SendMessageTimeoutW(hwnd, WM_SETTEXT, 0, ctypes.addressof(buf), SMTO_ABORTIFHUNG, 500,
                            ctypes.byref(result))

    # ---- focus ----
    def foreground(self) -> int:
        return int(GetForegroundWindow() or 0)

    def set_foreground(self, hwnd: int) -> None:
        SetForegroundWindow(hwnd)

    def press_alt(self) -> None:
        keybd_event(VK_MENU, 0, KEYEVENTF_EXTENDEDKEY, 0)
        keybd_event(VK_MENU, 0, KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP, 0)

    def set_foreground_attached(self, hwnd: int) -> None:
        fg = GetForegroundWindow()
        me = GetCurrentThreadId()
        other = GetWindowThreadProcessId(fg, None) if fg else 0
        attached = bool(other and other != me and AttachThreadInput(me, other, True))
        try:
            BringWindowToTop(hwnd)
            SetForegroundWindow(hwnd)
        finally:
            if attached:
                AttachThreadInput(me, other, False)

    # ---- mouse ----
    def window_at(self, x: int, y: int) -> int:
        h = WindowFromPoint(wintypes.POINT(x, y))
        if not h:
            return 0
        return int(GetAncestor(h, GA_ROOT) or 0)

    def cursor_pos(self) -> tuple[int, int]:
        p = wintypes.POINT()
        GetCursorPos(ctypes.byref(p))
        return (p.x, p.y)

    def mouse_buttons_down(self) -> bool:
        return any(GetAsyncKeyState(vk) & 0x8000 for vk in MOUSE_VKS)

    # ---- monitors ----
    def monitors(self) -> list[MonitorInfo]:
        out: list[MonitorInfo] = []

        def callback(hmon, _hdc, _lprc, _lparam):
            info = MONITORINFOEXW()
            info.cbSize = ctypes.sizeof(MONITORINFOEXW)
            if GetMonitorInfoW(hmon, ctypes.byref(info)):
                out.append(MonitorInfo(info.szDevice, _rect(info.rcMonitor), _rect(info.rcWork),
                                       bool(info.dwFlags & 1)))
            return True

        EnumDisplayMonitors(None, None, MONITORENUMPROC(callback), 0)
        return out

    # ---- elevation ----
    def process_elevated(self, pid: int) -> bool:
        handle = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return True     # cannot even query it: treat as elevated
        try:
            return _token_elevated(handle, default=True)
        finally:
            CloseHandle(handle)

    def self_elevated(self) -> bool:
        return _token_elevated(GetCurrentProcess(), default=False)
```

`kingdomwindows/win32/process.py`:
```python
"""Launching game clients and relaunching ourselves elevated."""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys

from ..model.profile import LaunchSpec


def launch(spec: LaunchSpec) -> int:
    """Start a client; returns its pid. Raises OSError (e.g. missing file, needs elevation)."""
    cmd = f'"{spec.exe_path}" {spec.args}'.strip()
    cwd = spec.working_dir or os.path.dirname(spec.exe_path) or None
    return subprocess.Popen(cmd, cwd=cwd).pid


def restart_as_admin() -> bool:
    """Start an elevated copy of this app. True if the UAC prompt was accepted."""
    if getattr(sys, "frozen", False):
        exe, params = sys.executable, subprocess.list2cmdline(sys.argv[1:])
    else:
        exe, params = sys.executable, subprocess.list2cmdline(["-m", "kingdomwindows", *sys.argv[1:]])
    result = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
    return result > 32
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest -m integration tests/integration -v`
Expected: 6 passed. A test window flashes briefly; don't touch the mouse while it runs.

Then run: `.venv\Scripts\python -m pytest`
Expected: the unit suite still passes, and the integration tests are deselected.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/win32 tests/integration
git commit -m "feat: ctypes Win32 layer, DPI awareness, launcher"
```

---

### Task 15: Win32 hotkey registrar + Qt hotkey sink

**Files:**
- Create: `kingdomwindows/win32/hotkeys.py`, `kingdomwindows/ui/__init__.py` (empty), `kingdomwindows/ui/hotkey_sink.py`
- Test: `tests/integration/test_hotkeys.py`

**Interfaces:**
- Consumes: `HotkeyRegistrar` Protocol (Task 12), `MOD_*` constants.
- Produces: `WM_HOTKEY = 0x0312`; `Win32HotkeyRegistrar(hwnd: int)`, which implements `register` and `unregister`; `HotkeySink(on_hotkey: Callable[[int], None])`, a `QWidget` that is never shown, with a `.hwnd: int` attribute. It calls `on_hotkey(hotkey_id)` for each `WM_HOTKEY` it receives.

- [ ] **Step 1: Write the failing integration tests**

`tests/integration/test_hotkeys.py`:
```python
import ctypes
from ctypes import wintypes

import pytest

from kingdomwindows.model.hotkey import MOD_ALT, MOD_CONTROL, MOD_NOREPEAT, MOD_SHIFT
from kingdomwindows.ui.hotkey_sink import HotkeySink
from kingdomwindows.win32.hotkeys import WM_HOTKEY, Win32HotkeyRegistrar

pytestmark = pytest.mark.integration

user32 = ctypes.WinDLL("user32")
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
COMBO = MOD_CONTROL | MOD_ALT | MOD_SHIFT | MOD_NOREPEAT
VK_F12 = 0x7B


def test_sink_receives_wm_hotkey(qtbot):
    got = []
    sink = HotkeySink(got.append)
    assert sink.hwnd
    user32.PostMessageW(sink.hwnd, WM_HOTKEY, 7, 0)
    qtbot.waitUntil(lambda: got == [7], timeout=2000)


def test_register_conflict_and_unregister(qtbot):
    sink = HotkeySink(lambda _id: None)
    reg = Win32HotkeyRegistrar(sink.hwnd)
    assert reg.register(901, COMBO, VK_F12) is True
    try:
        assert reg.register(902, COMBO, VK_F12) is False   # same combo twice -> conflict
    finally:
        reg.unregister(901)
    assert reg.register(903, COMBO, VK_F12) is True
    reg.unregister(903)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest -m integration tests/integration/test_hotkeys.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.ui'`

- [ ] **Step 3: Implement**

`kingdomwindows/win32/hotkeys.py`:
```python
"""System-wide hotkeys via RegisterHotKey, delivered as WM_HOTKEY to a window we own."""
from __future__ import annotations

import ctypes
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
RegisterHotKey = user32.RegisterHotKey
RegisterHotKey.restype = wintypes.BOOL
RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
UnregisterHotKey = user32.UnregisterHotKey
UnregisterHotKey.restype = wintypes.BOOL
UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]

WM_HOTKEY = 0x0312


class Win32HotkeyRegistrar:
    def __init__(self, hwnd: int):
        self.hwnd = hwnd

    def register(self, hotkey_id: int, mods: int, vk: int) -> bool:
        return bool(RegisterHotKey(self.hwnd, hotkey_id, mods, vk))

    def unregister(self, hotkey_id: int) -> None:
        UnregisterHotKey(self.hwnd, hotkey_id)
```

`kingdomwindows/ui/__init__.py`: empty file.

`kingdomwindows/ui/hotkey_sink.py`:
```python
"""A never-shown native QWidget whose HWND receives WM_HOTKEY messages."""
from __future__ import annotations

from ctypes import wintypes
from typing import Callable

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtWidgets import QWidget

from ..win32.hotkeys import WM_HOTKEY


def _as_bytes(event_type) -> bytes:
    if isinstance(event_type, QByteArray):
        return bytes(event_type.data())
    return bytes(event_type)


class HotkeySink(QWidget):
    def __init__(self, on_hotkey: Callable[[int], None]):
        super().__init__()
        self._on_hotkey = on_hotkey
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.hwnd = int(self.winId())

    def nativeEvent(self, eventType, message):
        if _as_bytes(eventType) == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY:
                self._on_hotkey(int(msg.wParam))
                return True, 0
        return super().nativeEvent(eventType, message)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest -m integration tests/integration/test_hotkeys.py -v`
Expected: 2 passed.

If `int(message)` raises `TypeError` on the installed PySide6 version, change that one line in `nativeEvent` to:

```python
import shiboken6
msg = wintypes.MSG.from_address(int(shiboken6.VoidPtr(message)))
```

Re-run the test. `test_sink_receives_wm_hotkey` is what decides between the two forms; keep the one it passes with.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/win32/hotkeys.py kingdomwindows/ui tests/integration/test_hotkeys.py
git commit -m "feat: Win32 hotkey registrar and Qt WM_HOTKEY sink"
```

---

### Task 16: Overlay

**Files:**
- Create: `kingdomwindows/ui/overlay.py`
- Test: `tests/test_overlay_geometry.py`

**Interfaces:**
- Consumes: `SlotView`, `Runtime` (`profile`, `slot_views()`, `hover_logic`), `RealWinAPI.monitors()` (through a `WinAPI`), `EventBus` events (`FOCUS_CHANGED`, `LAYOUT_APPLIED`, `CLIENT_ADDED`, `CLIENT_REMOVED`, `HOVER_STATE`, `PROFILE_LOADED`, `NOTE`, `WARNING`), `OverlayStyle`.
- Produces:
  - `to_local(rect, monitor, dpr) -> tuple[float, float, float, float]`
  - `assign_views(views, monitors) -> dict[str, list[SlotView]]`, keyed by monitor device and based on the view's center point
  - `MonitorOverlay(QWidget)`
  - `OverlayManager(runtime, bus, api)` with `.rebuild()`, `.refresh()`, `.flash(text, warning=False)`, `.close_all()`

- [ ] **Step 1: Write the failing tests**

`tests/test_overlay_geometry.py`:
```python
from kingdomwindows.model.geometry import Rect
from kingdomwindows.runtime import SlotView
from kingdomwindows.ui.overlay import assign_views, to_local
from support import M1, M2


def test_to_local_subtracts_monitor_origin_and_scales():
    assert to_local(Rect(2570, 20, 150, 60), M2, 1.5) == (10 / 1.5, 20 / 1.5, 100.0, 40.0)
    assert to_local(Rect(0, 0, 100, 100), M1, 1.0) == (0.0, 0.0, 100.0, 100.0)


def test_assign_views_by_center():
    a = SlotView(Rect(0, 0, 100, 100), 1, "A", True)
    b = SlotView(Rect(2600, 0, 100, 100), 2, "B", False)
    straddle = SlotView(Rect(2400, 0, 400, 100), 3, "C", False)   # center x=2600 -> M2
    off = SlotView(Rect(-5000, 0, 10, 10), 4, "D", False)
    got = assign_views([a, b, straddle, off], [M1, M2])
    assert got == {M1.device: [a], M2.device: [b, straddle]}
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_overlay_geometry.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.ui.overlay'`

- [ ] **Step 3: Implement**

`kingdomwindows/ui/overlay.py`:
```python
"""Click-through, always-on-top overlays (one per monitor): slot borders, labels, messages."""
from __future__ import annotations

from collections import defaultdict

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..engine.events import (CLIENT_ADDED, CLIENT_REMOVED, FOCUS_CHANGED, HOVER_STATE,
                             LAYOUT_APPLIED, NOTE, PROFILE_LOADED, WARNING, EventBus)
from ..engine.ports import WinAPI
from ..model.geometry import MonitorInfo, Rect
from ..model.profile import OverlayStyle
from ..runtime import Runtime, SlotView

FLASH_MS = 2500


def to_local(rect: Rect, monitor: MonitorInfo, dpr: float) -> tuple[float, float, float, float]:
    """Screen physical rect -> overlay-local logical coords for the overlay covering `monitor`."""
    return ((rect.x - monitor.rect.x) / dpr, (rect.y - monitor.rect.y) / dpr, rect.w / dpr, rect.h / dpr)


def assign_views(views: list[SlotView], monitors: list[MonitorInfo]) -> dict[str, list[SlotView]]:
    out: dict[str, list[SlotView]] = defaultdict(list)
    for v in views:
        cx, cy = v.rect.center
        mon = next((m for m in monitors if m.rect.contains(cx, cy)), None)
        if mon is not None:
            out[mon.device].append(v)
    return dict(out)


def _qcolor(argb: str) -> QColor:
    return QColor.fromString(argb) if hasattr(QColor, "fromString") else QColor(argb)


class MonitorOverlay(QWidget):
    def __init__(self, screen):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                 | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                 | Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.qscreen = screen
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self.items: list[tuple[tuple[float, float, float, float], SlotView]] = []
        self.style_: OverlayStyle = OverlayStyle()
        self.badge = ""
        self.message = ""
        self.message_is_warning = False

    def set_state(self, items, style: OverlayStyle, badge: str, message: str, warning: bool) -> None:
        self.items, self.style_, self.badge = items, style, badge
        self.message, self.message_is_warning = message, warning
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        st = self.style_
        font = QFont()
        font.setPointSize(10)
        font.setBold(True)
        p.setFont(font)
        for (x, y, w, h), v in self.items:
            width = st.active_border_px if v.active else st.border_px
            color = _qcolor(st.active_color if v.active else st.dim_color)
            p.setPen(QPen(color, width))
            p.setBrush(Qt.BrushStyle.NoBrush)
            half = width / 2
            p.drawRect(QRectF(x + half, y + half, w - width, h - width))
            if st.show_labels:
                label = f"{v.number} · {v.name}"
                box = QRectF(x + width + 4, y + width + 4, p.fontMetrics().horizontalAdvance(label) + 12, 22)
                p.fillRect(box, QColor(0, 0, 0, 150))
                p.setPen(color)
                p.drawText(box, Qt.AlignmentFlag.AlignCenter, label)
        for i, (text, warn) in enumerate([(self.badge, False), (self.message, self.message_is_warning)]):
            if not text:
                continue
            tw = p.fontMetrics().horizontalAdvance(text) + 24
            box = QRectF((self.width() - tw) / 2, 12 + i * 32, tw, 26)
            p.fillRect(box, QColor(160, 30, 30, 200) if warn else QColor(0, 0, 0, 180))
            p.setPen(QColor("white"))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
        p.end()


class OverlayManager:
    def __init__(self, runtime: Runtime, bus: EventBus, api: WinAPI):
        self.runtime = runtime
        self.api = api
        self.overlays: dict[str, MonitorOverlay] = {}
        self._message = ""
        self._warning = False
        self._clear_timer = QTimer()
        self._clear_timer.setSingleShot(True)
        self._clear_timer.timeout.connect(self._clear_message)
        for name in (FOCUS_CHANGED, LAYOUT_APPLIED, CLIENT_ADDED, CLIENT_REMOVED, HOVER_STATE, PROFILE_LOADED):
            bus.subscribe(name, lambda **_: self.refresh())
        bus.subscribe(NOTE, lambda text: self.flash(text))
        bus.subscribe(WARNING, lambda text: self.flash(text, warning=True))
        app = QGuiApplication.instance()
        app.screenAdded.connect(lambda _s: self.rebuild())
        app.screenRemoved.connect(lambda _s: self.rebuild())
        self.rebuild()

    def rebuild(self) -> None:
        self.close_all()
        for screen in QGuiApplication.screens():
            ov = MonitorOverlay(screen)
            self.overlays[screen.name()] = ov
            ov.show()
        self.refresh()

    def close_all(self) -> None:
        for ov in self.overlays.values():
            ov.close()
            ov.deleteLater()
        self.overlays.clear()

    def flash(self, text: str, warning: bool = False) -> None:
        self._message, self._warning = text, warning
        self._clear_timer.start(FLASH_MS)
        self.refresh()

    def _clear_message(self) -> None:
        self._message = ""
        self.refresh()

    def refresh(self) -> None:
        profile = self.runtime.profile
        style = profile.options.overlay if profile else OverlayStyle()
        logic = self.runtime.hover_logic
        badge = "Hover paused" if logic is not None and logic.paused else ""
        monitors = {m.device: m for m in self.api.monitors()}
        per_device = assign_views(self.runtime.slot_views(), list(monitors.values())) if style.enabled else {}
        primary = next((m.device for m in monitors.values() if m.primary), None)
        for device, ov in self.overlays.items():
            mon = monitors.get(device)
            dpr = ov.qscreen.devicePixelRatio()
            items = [(to_local(v.rect, mon, dpr), v) for v in per_device.get(device, [])] if mon else []
            is_primary = device == primary
            ov.set_state(items, style, badge if is_primary else "",
                         self._message if is_primary else "", self._warning)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_overlay_geometry.py -v`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/ui/overlay.py tests/test_overlay_geometry.py
git commit -m "feat: click-through per-monitor overlay"
```

---

### Task 17: Tray, app wiring, logging, single instance, admin restart, docs

**Files:**
- Create: `kingdomwindows/ui/tray.py`, `kingdomwindows/app.py`, `kingdomwindows/__main__.py`, `README.md`, `docs/manual-test-checklist.md`
- Test: `tests/integration/test_app_smoke.py`

**Interfaces:**
- Consumes: everything above.
- Produces:
  - `Tray(controller)` with `.notify(title, text, warn=False)`, `.set_profiles(names, active)`, `.set_hover_paused(paused)`, `.show_admin_action(visible)`.
  - `AppController(app, store, api=None)` with `.switch_profile(name)`, `.reload_profiles()`, `.launch_all()`, `.reapply()`, `.toggle_hover()`, `.release_windows()`, `.open_profiles_folder()`, `.restart_as_admin()`, `.shutdown()`, `.handle_exception(exc_type, exc, tb)`.
  - `main() -> int`.

- [ ] **Step 1: Write the failing smoke test**

`tests/integration/test_app_smoke.py`:
```python
import pytest

from kingdomwindows.app import AppController
from kingdomwindows.storage import Store

pytestmark = pytest.mark.integration


def test_controller_starts_with_default_profiles(qtbot, tmp_path, qapp):
    store = Store(tmp_path)
    store.ensure()
    ctl = AppController(qapp, store)
    try:
        assert ctl.runtime.profile.name == "World of Warcraft"
        assert (tmp_path / "settings.json").exists()
        ctl.switch_profile("EverQuest")
        assert ctl.runtime.profile.name == "EverQuest"
        assert store.load_settings()[0].last_profile == "EverQuest"
    finally:
        ctl.shutdown()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `.venv\Scripts\python -m pytest -m integration tests/integration/test_app_smoke.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'kingdomwindows.app'`

- [ ] **Step 3: Implement the tray**

`kingdomwindows/ui/tray.py`:
```python
"""System tray icon and menu."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

if TYPE_CHECKING:
    from ..app import AppController


def make_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(QColor(0, 0, 0, 0))
    p = QPainter(pm)
    p.fillRect(2, 2, 60, 38, QColor("#FFC107"))
    for i in range(3):
        p.fillRect(2 + i * 21, 44, 18, 18, QColor("#3FA9F5"))
    p.end()
    return QIcon(pm)


class Tray:
    def __init__(self, controller: "AppController"):
        self.ctl = controller
        self.icon = QSystemTrayIcon(make_icon())
        self.icon.setToolTip("KingdomWindows")
        self.menu = QMenu()
        self.profile_menu = self.menu.addMenu("Profile")
        self.profile_group = QActionGroup(self.menu)
        self.profile_group.setExclusive(True)
        self.menu.addSeparator()
        self._add("Launch all clients", controller.launch_all)
        self._add("Re-apply layout", controller.reapply)
        self.hover_action = self._add("Pause hover", controller.toggle_hover)
        self.hover_action.setCheckable(True)
        self._add("Release windows", controller.release_windows)
        self.menu.addSeparator()
        self._add("Open profiles folder", controller.open_profiles_folder)
        self._add("Reload profiles", controller.reload_profiles)
        self.admin_action = self._add("Restart as administrator", controller.restart_as_admin)
        self.admin_action.setVisible(False)
        self.menu.addSeparator()
        self._add("Exit", controller.exit)
        self.icon.setContextMenu(self.menu)
        self.icon.show()

    def _add(self, text, slot) -> QAction:
        action = self.menu.addAction(text)
        action.triggered.connect(lambda _checked=False: slot())
        return action

    def set_profiles(self, names: list[str], active: str) -> None:
        self.profile_menu.clear()
        for action in self.profile_group.actions():
            self.profile_group.removeAction(action)
        for name in names:
            action = self.profile_menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(name == active)
            self.profile_group.addAction(action)
            action.triggered.connect(lambda _checked=False, n=name: self.ctl.switch_profile(n))

    def set_hover_paused(self, paused: bool) -> None:
        self.hover_action.setChecked(paused)

    def show_admin_action(self, visible: bool) -> None:
        self.admin_action.setVisible(visible)

    def notify(self, title: str, text: str, warn: bool = False) -> None:
        kind = QSystemTrayIcon.MessageIcon.Warning if warn else QSystemTrayIcon.MessageIcon.Information
        self.icon.showMessage(title, text, kind, 5000)
```

- [ ] **Step 4: Implement the app controller and entry point**

`kingdomwindows/app.py`:
```python
"""Qt application wiring: timers, tray, overlay, hotkeys, logging, single instance."""
from __future__ import annotations

import logging
import os
import sys
import traceback
from functools import partial
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from .engine.events import ELEVATION, HOVER_STATE, WARNING, EventBus
from .runtime import Runtime
from .storage import Store
from .ui.hotkey_sink import HotkeySink
from .ui.overlay import OverlayManager
from .ui.tray import Tray
from .win32 import process
from .win32.api import RealWinAPI
from .win32.hotkeys import Win32HotkeyRegistrar

log = logging.getLogger("kingdomwindows")
POLL_MS = 1000
HOVER_MS = 30
INSTANCE_KEY = "KingdomWindows.SingleInstance"


def setup_logging(store: Store, level: str = "INFO") -> None:
    handler = RotatingFileHandler(store.logs_dir / "kingdomwindows.log", maxBytes=1_000_000,
                                  backupCount=5, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.addHandler(handler)
    root.addHandler(logging.StreamHandler())
    root.setLevel(level)


class AppController:
    def __init__(self, app: QApplication, store: Store, api=None):
        self.app = app
        self.store = store
        self.api = api or RealWinAPI()
        self.bus = EventBus()
        self.sink = HotkeySink(self._on_hotkey)
        self.runtime = Runtime(self.api, self.bus, process.launch,
                               registrar=Win32HotkeyRegistrar(self.sink.hwnd))
        self.settings, warnings = store.load_settings()
        self.profiles, profile_warnings = store.load_or_create_profiles(self.api.monitors())
        self.tray = Tray(self)
        self.overlay = OverlayManager(self.runtime, self.bus, self.api)
        self.bus.subscribe(WARNING, lambda text: self.tray.notify("KingdomWindows", text, warn=True))
        self.bus.subscribe(ELEVATION, self._on_elevation)
        self.bus.subscribe(HOVER_STATE, lambda paused, enabled: self.tray.set_hover_paused(paused))
        for text in warnings + profile_warnings:
            self.tray.notify("KingdomWindows", text, warn=True)
        self.poll_timer = QTimer()
        self.poll_timer.timeout.connect(self.runtime.poll)
        self.poll_timer.start(POLL_MS)
        self.hover_timer = QTimer()
        self.hover_timer.timeout.connect(self.runtime.hover_tick)
        self.hover_timer.start(HOVER_MS)
        self.switch_profile(self.settings.last_profile or self.profiles[0].name)

    # ---- profile management ----
    def switch_profile(self, name: str) -> None:
        profile = next((p for p in self.profiles if p.name == name), self.profiles[0])
        failures = self.runtime.load(profile)
        self.settings.last_profile = profile.name
        self.store.save_settings(self.settings)
        self.tray.set_profiles([p.name for p in self.profiles], profile.name)
        self.tray.set_hover_paused(False)
        if failures:
            self.tray.notify("Some hotkeys could not be registered", "\n".join(failures), warn=True)
        log.info("profile loaded: %s", profile.name)

    def reload_profiles(self) -> None:
        profiles, warnings = self.store.load_or_create_profiles(self.api.monitors())
        self.profiles = profiles
        for text in warnings:
            self.tray.notify("KingdomWindows", text, warn=True)
        self.switch_profile(self.settings.last_profile)

    # ---- tray actions ----
    def launch_all(self) -> None:
        queue = self.runtime.launch_queue()
        if not queue:
            self.tray.notify("KingdomWindows", "No clients to launch. Add \"launch\" settings to the "
                             "profile's clients (Open profiles folder), then Reload profiles.")
            return
        delay_ms = int(self.runtime.profile.options.launch_delay_s * 1000)
        for i, number in enumerate(queue):
            QTimer.singleShot(i * delay_ms, partial(self.runtime.launch_client, number))

    def reapply(self) -> None:
        if self.runtime.actions:
            self.runtime.actions.reapply()

    def toggle_hover(self) -> None:
        if self.runtime.actions:
            self.runtime.actions.toggle_hover()

    def release_windows(self) -> None:
        if self.runtime.arranger:
            self.runtime.arranger.release_all()

    def open_profiles_folder(self) -> None:
        os.startfile(self.store.profiles_dir)

    def restart_as_admin(self) -> None:
        if process.restart_as_admin():
            self.exit()

    def exit(self) -> None:
        self.app.quit()

    def shutdown(self) -> None:
        self.poll_timer.stop()
        self.hover_timer.stop()
        self.runtime.shutdown_profile()
        self.overlay.close_all()
        self.tray.icon.hide()

    # ---- callbacks ----
    def _on_hotkey(self, hotkey_id: int) -> None:
        if self.runtime.hotkeys:
            self.runtime.hotkeys.handle(hotkey_id)

    def _on_elevation(self) -> None:
        self.tray.show_admin_action(True)
        self.tray.notify("Game runs as administrator",
                         "KingdomWindows cannot control it. Use the tray menu: Restart as administrator.",
                         warn=True)

    def handle_exception(self, exc_type, exc, tb) -> None:
        log.error("unhandled exception:\n%s", "".join(traceback.format_exception(exc_type, exc, tb)))
        self.tray.notify("KingdomWindows error", f"{exc_type.__name__}: {exc} (see log)", warn=True)


def _acquire_single_instance() -> QLocalServer | None:
    sock = QLocalSocket()
    sock.connectToServer(INSTANCE_KEY)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        return None
    QLocalServer.removeServer(INSTANCE_KEY)
    server = QLocalServer()
    server.listen(INSTANCE_KEY)
    return server


def main() -> int:
    store = Store(Store.default_root())
    store.ensure()
    settings, _ = store.load_settings()
    setup_logging(store, settings.log_level)
    app = QApplication(sys.argv)
    app.setApplicationName("KingdomWindows")
    app.setQuitOnLastWindowClosed(False)
    server = _acquire_single_instance()
    if server is None:
        log.info("another instance is running; exiting")
        return 0
    ctl = AppController(app, store)
    server.newConnection.connect(lambda: ctl.tray.notify(
        "KingdomWindows", "KingdomWindows is already running (see the tray icon)."))
    sys.excepthook = ctl.handle_exception
    app.aboutToQuit.connect(ctl.shutdown)
    return app.exec()
```

`kingdomwindows/__main__.py`:
```python
from .app import main

raise SystemExit(main())
```

- [ ] **Step 5: Run the smoke test**

Run: `.venv\Scripts\python -m pytest -m integration tests/integration/test_app_smoke.py -v`
Expected: 1 passed. A tray icon appears briefly.

Note: the smoke test registers the real default hotkeys for a moment. If another program already holds Ctrl+F1–F5, the test still passes and a tray warning is shown.

- [ ] **Step 6: Write README and manual checklist**

`README.md`:
```markdown
# KingdomWindows

Multiboxing window manager for Windows: arranges game clients (WoW, EverQuest, EVE, ...) into
a main slot plus smaller slots, swaps clients into the main slot with hotkeys, and focuses the
client under the mouse.

## Run (development)

    python -m venv .venv
    .venv\Scripts\python -m pip install -e ".[dev]"
    .venv\Scripts\python -m kingdomwindows

The app lives in the system tray. Games must run in windowed or borderless-windowed mode.

## Default hotkeys

| Keys | Action |
|---|---|
| Ctrl+F1 … Ctrl+F12 | Swap client 1–12 into the main slot and focus it |
| Ctrl+Alt+Right / Left | Next / previous client into the main slot |
| Ctrl+Alt+H | Pause / resume hover focus |

## Profiles

Profiles are JSON files in `%APPDATA%\KingdomWindows\profiles\` (tray → Open profiles folder).
Edit one, then use tray → Reload profiles. Invalid files are renamed to `*.bad`.
To let the app start a client, give it a `launch` block:

    "launch": {"exe_path": "C:\\Games\\World of Warcraft\\_retail_\\Wow.exe", "args": "", "working_dir": ""}

## Tests

    .venv\Scripts\python -m pytest                    # unit tests
    .venv\Scripts\python -m pytest -m integration     # real-window tests (do not touch the mouse)
```

`docs/manual-test-checklist.md`:
```markdown
# Manual test checklist (real games)

Run with `.venv\Scripts\python -m kingdomwindows`. Start with WoW in windowed mode.

- [ ] Tray icon appears; the Profile submenu lists the three default profiles and the active one is checked.
- [ ] Start 3 WoW clients manually: within ~1 s each becomes borderless and tiles into the layout; titles read "World of Warcraft - Client N".
- [ ] Overlay: each occupied slot has a label; the focused client has the bright border.
- [ ] Ctrl+F2 swaps client 2 into the main slot and focuses it; the old main client moves to client 2's former slot.
- [ ] Ctrl+Alt+Right / Left cycle through clients (wrapping) the same way.
- [ ] Hovering a small client for ~150 ms focuses it without moving anything.
- [ ] Holding the right mouse button (camera turn) and dragging across another client does NOT change focus.
- [ ] Right after a hotkey swap, a client under the still cursor is not focused until the mouse moves.
- [ ] With Discord or a browser focused, hovering over a game window does not take focus.
- [ ] Ctrl+Alt+H shows "Hover paused" on the overlay and stops hover focus; pressing it again resumes.
- [ ] Close client 2: its slot stays empty. Start a new client: it returns to that slot.
- [ ] Tray → Release windows restores borders and titles; Re-apply layout makes them borderless again.
- [ ] Exit from the tray restores borders and titles.
- [ ] Run WoW as administrator (and KingdomWindows not): a warning appears with "Restart as administrator"; after restarting elevated, control works.
- [ ] Second start of KingdomWindows shows "already running" and exits.
- [ ] Repeat swap, hover and cycle with EverQuest and with EVE (multiple monitors if available).
```

- [ ] **Step 7: Run everything and launch the app once**

Run: `.venv\Scripts\python -m pytest`, then `.venv\Scripts\python -m pytest -m integration`
Expected: all pass.

Run: `.venv\Scripts\python -m kingdomwindows`
Expected: the tray icon appears and `%APPDATA%\KingdomWindows\profiles\` holds the three default profiles. Pressing Ctrl+F1 with no game running flashes "Client 1 not running" on the primary monitor. Exit from the tray.

- [ ] **Step 8: Commit**

```bash
git add kingdomwindows/ui/tray.py kingdomwindows/app.py kingdomwindows/__main__.py README.md docs/manual-test-checklist.md tests/integration/test_app_smoke.py
git commit -m "feat: tray app wiring, logging, single instance, docs"
```

---

## Spec coverage (Plan 1)

| Spec section | Covered by |
|---|---|
| §3 architecture rules | File map; Tasks 6, 13 (engine Qt-free, single WinAPI port) |
| §4 data model, defaults, storage | Tasks 1–5 |
| §5 discovery, identification, adoption, launch, exit/return | Tasks 7, 9 |
| §6 swap, cycle, hover, focus | Tasks 7, 8, 10, 11 |
| §7 arranger (borderless, release, re-apply, missing monitor) | Task 7 |
| §8 tray, overlay | Tasks 16, 17 (settings window + editor → Plan 2) |
| §9 error handling | Tasks 5 (bad files), 8 (focus), 9 (elevation, launch errors), 12 (hotkey conflicts), 17 (exception hook, second instance) |
| §10 testing | Unit tests per task, integration Tasks 14, 15, 17, manual checklist Task 17 |
| §11 packaging | Plan 2 |
