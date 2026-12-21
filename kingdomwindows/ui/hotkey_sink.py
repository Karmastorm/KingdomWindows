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
