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
    maximized: bool = False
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

    def is_maximized(self, hwnd):
        return self.windows[hwnd].maximized

    def restore(self, hwnd):
        self.calls.append(("restore", hwnd))
        self.windows[hwnd].minimized = False
        self.windows[hwnd].maximized = False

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
