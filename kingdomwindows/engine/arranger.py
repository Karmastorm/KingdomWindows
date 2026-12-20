"""Arranger: the only code that moves, resizes, restyles or renames game windows."""
from __future__ import annotations

import os

from ..model.geometry import Rect
from ..model.layout import Resolved, resolve_slots
from .events import CLIENT_ADDED, CLIENT_REMOVED, LAYOUT_APPLIED, WARNING, EventBus
from .ports import WinAPI, WindowInfo
from .session import ClientState, Session

WS_CAPTION = 0x00C00000
WS_THICKFRAME = 0x00040000
WS_SYSMENU = 0x00080000
WS_MINIMIZEBOX = 0x00020000
WS_MAXIMIZEBOX = 0x00010000
WS_EX_DLGMODALFRAME = 0x00000001
WS_EX_WINDOWEDGE = 0x00000100
WS_EX_CLIENTEDGE = 0x00000200
WS_EX_STATICEDGE = 0x00020000

WS_OVERLAPPEDWINDOW = 0x00CF0000
STYLE_STRIP = WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX
EXSTYLE_STRIP = WS_EX_DLGMODALFRAME | WS_EX_WINDOWEDGE | WS_EX_CLIENTEDGE | WS_EX_STATICEDGE


def borderless_style(style: int, exstyle: int) -> tuple[int, int]:
    return style & ~STYLE_STRIP, exstyle & ~EXSTYLE_STRIP


def client_title(profile_name: str, client_name: str) -> str:
    return f"{profile_name} - {client_name}"


class Arranger:
    def __init__(self, api: WinAPI, session: Session, bus: EventBus):
        self.api = api
        self.session = session
        self.bus = bus

    @property
    def _opts(self):
        return self.session.profile.options

    def _resolved(self) -> Resolved:
        return resolve_slots(self.session.profile.layout, self.api.monitors())

    def screen_rects(self) -> list[Rect]:
        return self._resolved().rects

    def _prepare(self, cs: ClientState) -> None:
        """Restore if minimized or maximized; strip borders if the profile wants borderless."""
        if self.api.is_minimized(cs.hwnd) or self.api.is_maximized(cs.hwnd):
            self.api.restore(cs.hwnd)
        if self._opts.borderless:
            style, ex = self.api.get_style(cs.hwnd)
            new = borderless_style(style, ex)
            if new != (style, ex):
                self.api.set_style(cs.hwnd, *new)

    def adopt(self, cs: ClientState, w: WindowInfo) -> None:
        cs.hwnd, cs.pid = w.hwnd, w.pid
        style, ex = self.api.get_style(w.hwnd)
        cs.orig_style = (style, ex)
        cs.orig_title = w.title
        if self._opts.borderless and not style & STYLE_STRIP:
            # Already stripped (e.g. this app was killed earlier): record a sensible original.
            cs.orig_style = (style | WS_OVERLAPPEDWINDOW, ex)
        if self._is_own_title(w.title):
            cs.orig_title = self._guess_original_title(w)
        if self._opts.rename_titles:
            self.api.set_title(w.hwnd, client_title(self.session.profile.name, cs.name))
        cs.slot = self.session.choose_slot(cs)
        if cs.slot is not None:
            self._prepare(cs)
            self.api.move_many([(cs.hwnd, self.screen_rects()[cs.slot])])
        self.bus.emit(CLIENT_ADDED, client=cs)

    def _is_own_title(self, title: str) -> bool:
        p = self.session.profile
        return any(title == client_title(p.name, c.name) for c in p.clients)

    def _guess_original_title(self, w: WindowInfo) -> str:
        """Best guess at a window's title before this app renamed it: the exe base name."""
        base = os.path.splitext(w.exe)[0]
        if not base:
            return self.session.profile.name
        for name in self.session.profile.match.process_names:
            if os.path.splitext(name)[0].lower() == base.lower():
                return os.path.splitext(name)[0]
        return base

    def forget(self, cs: ClientState) -> None:
        """The client's window is gone: keep its slot empty, remember where it was."""
        cs.last_slot = cs.slot if cs.slot is not None else cs.last_slot
        cs.slot = None
        cs.hwnd = cs.pid = None
        cs.orig_style = cs.orig_title = None
        self.bus.emit(CLIENT_REMOVED, client=cs)

    def apply_layout(self) -> None:
        res = self._resolved()
        moves = []
        for cs in self.session.running():
            if cs.slot is not None:
                self._prepare(cs)
                moves.append((cs.hwnd, res.rects[cs.slot]))
        if moves:
            self.api.move_many(moves)
        if res.missing_monitors:
            self.bus.emit(WARNING, text=(
                f"Monitor(s) not connected: {', '.join(res.missing_monitors)}. "
                "Their slots were placed on the primary monitor."))
        self.bus.emit(LAYOUT_APPLIED)

    def swap_to_main(self, cs: ClientState) -> None:
        main = self.session.main_slot
        if cs.slot == main:
            return
        res = self._resolved()
        old = self.session.main_client()
        self._prepare(cs)   # restore first: a minimized window's rect is off-screen
        old_target = res.rects[cs.slot] if cs.slot is not None else self.api.get_rect(cs.hwnd)
        moves: list[tuple[int, Rect]] = []
        if old is not None:
            self._prepare(old)
            old.slot = cs.slot
            moves.append((old.hwnd, old_target))
        cs.slot = main
        moves.append((cs.hwnd, res.rects[main]))
        self.api.move_many(moves)
        self.bus.emit(LAYOUT_APPLIED)

    def release(self, cs: ClientState) -> None:
        """Give one window back its original borders and title (its position is left alone)."""
        if cs.hwnd is None or not self.api.is_window(cs.hwnd):
            return
        if cs.orig_style is not None and self.api.get_style(cs.hwnd) != cs.orig_style:
            self.api.set_style(cs.hwnd, *cs.orig_style)
        if self._opts.rename_titles and cs.orig_title is not None:
            self.api.set_title(cs.hwnd, cs.orig_title)

    def release_all(self) -> None:
        for cs in self.session.running():
            self.release(cs)

    def swap_identities(self, a: ClientState, b: ClientState) -> None:
        """Two clients trade windows (the user said 'that window is client N'); nothing moves."""
        for attr in ("hwnd", "pid", "slot", "orig_style", "orig_title"):
            value_a, value_b = getattr(a, attr), getattr(b, attr)
            setattr(a, attr, value_b)
            setattr(b, attr, value_a)
        if self._opts.rename_titles:
            for cs in (a, b):
                if cs.hwnd is not None:
                    self.api.set_title(cs.hwnd, client_title(self.session.profile.name, cs.name))
        self.bus.emit(LAYOUT_APPLIED)
