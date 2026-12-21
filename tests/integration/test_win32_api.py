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


def test_is_maximized_false_for_normal_window(tk_window):
    from kingdomwindows.win32.api import RealWinAPI
    _top, hwnd = tk_window
    assert RealWinAPI().is_maximized(hwnd) is False
