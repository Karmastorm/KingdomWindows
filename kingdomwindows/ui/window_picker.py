"""WindowPicker: wait for the user to click a window (used by "Assign window…")."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QTimer, Signal

from ..engine.ports import WinAPI


class WindowPicker(QObject):
    picked = Signal(int)
    cancelled = Signal()
    POLL_MS = 30

    def __init__(self, api: WinAPI, ignore: Callable[[int], bool] = lambda hwnd: False,
                 timeout_ms: int = 15000, parent=None):
        super().__init__(parent)
        self.api = api
        self.ignore = ignore
        self.timeout_ms = timeout_ms
        self._timer = QTimer(self)
        self._timer.setInterval(self.POLL_MS)
        self._timer.timeout.connect(self._tick)
        self._elapsed = 0
        self._armed = False
        self._pressed_on = 0

    @property
    def active(self) -> bool:
        return self._timer.isActive()

    def start(self) -> None:
        self._elapsed = 0
        self._pressed_on = 0
        self._armed = not self.api.mouse_buttons_down()   # the click on "Assign" may still be held
        self._timer.start()

    def cancel(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self.cancelled.emit()

    def _tick(self) -> None:
        self._elapsed += self.POLL_MS
        if self._elapsed > self.timeout_ms:
            self.cancel()
            return
        down = self.api.mouse_buttons_down()
        if not self._armed:
            self._armed = not down
            return
        if down and not self._pressed_on:
            hwnd = self.api.window_at(*self.api.cursor_pos())
            if hwnd and not self.ignore(hwnd):
                self._pressed_on = hwnd
        elif not down and self._pressed_on:
            hwnd, self._pressed_on = self._pressed_on, 0
            self._timer.stop()
            self.picked.emit(hwnd)
