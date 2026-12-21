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
