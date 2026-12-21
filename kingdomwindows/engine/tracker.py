"""ClientTracker: finds game windows, decides which client each one is, notices exits."""
from __future__ import annotations

import re
from typing import Callable

from ..model.profile import LaunchSpec
from .arranger import Arranger, client_title
from .events import ELEVATION, NOTE, WARNING, EventBus
from .ports import WinAPI, WindowInfo
from .session import ClientState, Session


class ClientTracker:
    def __init__(self, api: WinAPI, session: Session, arranger: Arranger, bus: EventBus,
                 launcher: Callable[[LaunchSpec], int]):
        self.api = api
        self.session = session
        self.arranger = arranger
        self.bus = bus
        self.launcher = launcher
        rule = session.profile.match
        self._names = {n.lower() for n in rule.process_names}
        self._regex = re.compile(rule.title_regex) if rule.title_regex else None
        self._our_titles = {client_title(session.profile.name, c.name) for c in session.profile.clients}
        self._elevation_warned = False

    def matches(self, w: WindowInfo) -> bool:
        if w.exe not in self._names:
            return False
        return self._regex is None or bool(self._regex.search(w.title)) or w.title in self._our_titles

    def identify(self, w: WindowInfo) -> ClientState | None:
        s = self.session
        free = [c for c in s.clients if not c.running]
        if not free:
            return None
        n = s.launched_pids.get(w.pid)
        if n is not None and (c := s.client(n)) in free:
            return c
        for c in free:
            if c.character and c.character in w.title:
                return c
        for c in free:
            if w.title == client_title(s.profile.name, c.name):
                return c
        for n in s.pending_launch:
            if (c := s.client(n)) in free:
                return c
        no_char = [c for c in free if not c.character]
        return (no_char or free)[0]

    def poll(self) -> None:
        windows = self.api.list_windows()
        present = {w.hwnd for w in windows}
        for cs in self.session.running():
            if cs.hwnd not in present:
                self.arranger.forget(cs)
        for hwnd in list(self.session.unplaced):
            if hwnd not in present:
                del self.session.unplaced[hwnd]
        if self.session.unplaced and any(not c.running for c in self.session.clients):
            self.session.unplaced.clear()   # a client is free again: give unplaced windows another chance
        tracked = {cs.hwnd for cs in self.session.running()} | set(self.session.unplaced)
        for w in windows:
            if w.hwnd in tracked or not self.matches(w):
                continue
            cs = self.identify(w)
            if cs is None:
                self.session.unplaced[w.hwnd] = w
                self.bus.emit(NOTE, text=f"Extra game window '{w.title}' has no free client; left as is.")
                continue
            self._check_elevation(w)
            self.arranger.adopt(cs, w)
            if cs.number in self.session.pending_launch:
                self.session.pending_launch.remove(cs.number)

    def assign(self, number: int, hwnd: int) -> str | None:
        """The user clicked window `hwnd` for client `number`. Returns a message on failure."""
        s = self.session
        cs = s.client(number)
        if cs is None:
            return f"There is no client {number}."
        windows = {w.hwnd: w for w in self.api.list_windows()}
        w = windows.get(hwnd)
        if w is None:
            return "That is not a visible game window."
        if w.exe not in self._names:
            names = ", ".join(s.profile.match.process_names)
            return f"That window belongs to {w.exe or 'an unknown program'}, not {names}."
        if cs.hwnd == hwnd:
            return None
        other = s.by_hwnd(hwnd)
        if other is not None:
            self.arranger.swap_identities(cs, other)
            return None
        s.unplaced.pop(hwnd, None)
        if cs.running:
            old = windows.get(cs.hwnd)
            self.arranger.release(cs)
            self.arranger.forget(cs)          # remembers the slot so the new window takes it
            if old is not None:
                s.unplaced[old.hwnd] = WindowInfo(old.hwnd, old.pid, self.api.get_title(old.hwnd), old.exe)
        s.launched_pids = {pid: n for pid, n in s.launched_pids.items() if n != number}
        if number in s.pending_launch:
            s.pending_launch.remove(number)
        self.arranger.adopt(cs, w)
        return None

    def _check_elevation(self, w: WindowInfo) -> None:
        if self._elevation_warned:
            return
        if self.api.process_elevated(w.pid) and not self.api.self_elevated():
            self._elevation_warned = True
            self.bus.emit(ELEVATION)

    def launchable(self) -> list[int]:
        return [cs.number for cs, cdef in zip(self.session.clients, self.session.profile.clients)
                if cdef.launch is not None and not cs.running]

    def launch_client(self, number: int) -> bool:
        cs = self.session.client(number)
        if cs is None or cs.running:
            return False
        spec = self.session.profile.clients[number - 1].launch
        if spec is None:
            return False
        try:
            pid = self.launcher(spec)
        except OSError as e:
            self.bus.emit(WARNING, text=f"Could not launch {cs.name}: {e}")
            return False
        self.session.launched_pids[pid] = number
        self.session.pending_launch.append(number)
        return True
