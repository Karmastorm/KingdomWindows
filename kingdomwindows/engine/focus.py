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
