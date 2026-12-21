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
