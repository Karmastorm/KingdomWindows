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
from .engine.ports import WinAPI, WindowInfo
from .engine.session import Session
from .engine.tracker import ClientTracker
from .input.hotkey_service import HotkeyRegistrar, HotkeyService
from .model.geometry import Rect
from .model.layout import Layout
from .model.profile import LaunchSpec, Profile


@dataclass(frozen=True)
class SlotView:
    rect: Rect      # screen rect, physical pixels
    number: int
    name: str
    active: bool    # this client has keyboard focus


@dataclass(frozen=True)
class ClientStatus:
    number: int
    name: str
    running: bool
    slot: int | None
    is_main: bool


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
        self._hotkeys_suspended = False
        bus.subscribe(FOCUS_CHANGED, self._on_focus_changed)

    def _on_focus_changed(self, hwnd: int) -> None:
        self._last_fg = hwnd

    def load(self, profile: Profile) -> list[str]:
        self._hotkeys_suspended = False
        self.shutdown_profile()
        try:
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
        except Exception:
            self.shutdown_profile()   # never leave a half-built profile behind
            raise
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

    def client_status(self) -> list[ClientStatus]:
        if not self.session:
            return []
        main = self.session.main_slot
        return [ClientStatus(cs.number, cs.name, cs.running, cs.slot, cs.running and cs.slot == main)
                for cs in self.session.clients]

    def unplaced_windows(self) -> list[WindowInfo]:
        return list(self.session.unplaced.values()) if self.session else []

    def assign(self, number: int, hwnd: int) -> str | None:
        if not self.tracker:
            return "No profile is active."
        return self.tracker.assign(number, hwnd)

    def update_layout(self, layout: Layout) -> None:
        """Swap in a new layout for the active profile, keeping which client is where when possible."""
        if not self.session or not self.arranger or not self.profile:
            return
        layout.validate()
        self.profile.layout = layout          # the session shares this Profile object
        n = len(layout.slots)
        for cs in self.session.clients:
            if cs.last_slot is not None and cs.last_slot >= n:
                cs.last_slot = None
        homeless = [cs for cs in self.session.running() if cs.slot is None or cs.slot >= n]
        for cs in homeless:
            cs.slot = None
        for cs in homeless:
            cs.slot = self.session.choose_slot(cs)
        self.arranger.apply_layout()

    def hotkey_failures(self) -> dict[str, str]:
        return dict(self.hotkeys.failed) if self.hotkeys else {}

    def suspend_hotkeys(self) -> None:
        """Release our global hotkeys (e.g. while the user types a new one in Settings)."""
        if self.hotkeys:
            self.hotkeys.clear()
        self._hotkeys_suspended = True

    def resume_hotkeys(self) -> list[str]:
        if not self._hotkeys_suspended:
            return []
        self._hotkeys_suspended = False
        if self.hotkeys and self.profile and self.actions:
            return self.hotkeys.bind(self.profile.hotkeys, self.actions, len(self.profile.clients))
        return []
