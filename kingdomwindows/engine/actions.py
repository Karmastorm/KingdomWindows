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
        if not self.hover.enabled:
            self.bus.emit(NOTE, text="Hover is turned off for this profile (Settings → Options).")
            return
        self.hover.paused = not self.hover.paused
        self.bus.emit(HOVER_STATE, paused=self.hover.paused, enabled=self.hover.enabled)

    def reapply(self) -> None:
        self.arranger.apply_layout()
