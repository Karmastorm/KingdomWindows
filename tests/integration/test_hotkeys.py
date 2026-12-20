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
