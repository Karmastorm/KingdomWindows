"""Runtime state for the active profile: which window is which client, and in which slot."""
from __future__ import annotations

from dataclasses import dataclass

from ..model.profile import Profile
from .ports import WindowInfo


@dataclass(eq=False)
class ClientState:
    number: int                 # 1-based; hotkey Ctrl+F<number>
    name: str
    character: str = ""
    hwnd: int | None = None
    pid: int | None = None
    slot: int | None = None     # index into profile.layout.slots; None = not placed
    last_slot: int | None = None
    orig_style: tuple[int, int] | None = None
    orig_title: str | None = None

    @property
    def running(self) -> bool:
        return self.hwnd is not None


class Session:
    def __init__(self, profile: Profile):
        self.profile = profile
        self.clients = [ClientState(i + 1, c.name, c.character) for i, c in enumerate(profile.clients)]
        self.unplaced: dict[int, WindowInfo] = {}   # matching windows with no free client
        self.launched_pids: dict[int, int] = {}     # pid -> client number
        self.pending_launch: list[int] = []         # client numbers, in launch order

    def client(self, number: int) -> ClientState | None:
        return self.clients[number - 1] if 1 <= number <= len(self.clients) else None

    def by_hwnd(self, hwnd: int) -> ClientState | None:
        return next((c for c in self.clients if c.hwnd == hwnd and hwnd), None)

    def is_client_hwnd(self, hwnd: int) -> bool:
        return self.by_hwnd(hwnd) is not None

    def running(self) -> list[ClientState]:
        return [c for c in self.clients if c.running]

    @property
    def main_slot(self) -> int:
        return self.profile.layout.main_index

    def occupant(self, slot: int) -> ClientState | None:
        return next((c for c in self.clients if c.running and c.slot == slot), None)

    def main_client(self) -> ClientState | None:
        return self.occupant(self.main_slot)

    def choose_slot(self, cs: ClientState) -> int | None:
        n_slots = len(self.profile.layout.slots)
        main = self.main_slot
        if cs.last_slot is not None and cs.last_slot < n_slots and self.occupant(cs.last_slot) is None:
            return cs.last_slot
        lower_running = any(o is not cs and o.running and o.number < cs.number for o in self.clients)
        if self.occupant(main) is None and not lower_running:
            return main
        for i in range(n_slots):
            if i != main and self.occupant(i) is None:
                return i
        if self.occupant(main) is None:
            return main
        return None
