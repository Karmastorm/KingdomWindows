"""Maps the profile's hotkeys to actions; registration goes through a HotkeyRegistrar."""
from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import Callable, Protocol

from ..model.hotkey import MOD_NOREPEAT, parse_hotkey
from ..model.profile import HotkeyMap


class HotkeyRegistrar(Protocol):
    def register(self, hotkey_id: int, mods: int, vk: int) -> bool: ...
    def unregister(self, hotkey_id: int) -> None: ...


class ActionTarget(Protocol):
    def activate(self, number: int) -> None: ...
    def cycle(self, step: int) -> None: ...
    def toggle_hover(self) -> None: ...
    def reapply(self) -> None: ...


@dataclass(frozen=True)
class Binding:
    text: str
    label: str
    action: Callable[[], None]


class HotkeyService:
    def __init__(self, registrar: HotkeyRegistrar):
        self.registrar = registrar
        self._bindings: dict[int, Binding] = {}
        self.failures: list[str] = []

    def bind(self, hotkeys: HotkeyMap, actions: ActionTarget, client_count: int) -> list[str]:
        self.clear()
        items: list[tuple[str, str, Callable[[], None]]] = [
            (hotkeys.clients[i], f"Client {i + 1}", partial(actions.activate, i + 1))
            for i in range(min(client_count, len(hotkeys.clients)))
        ]
        items += [
            (hotkeys.cycle_next, "Cycle next", partial(actions.cycle, 1)),
            (hotkeys.cycle_prev, "Cycle previous", partial(actions.cycle, -1)),
            (hotkeys.toggle_hover, "Toggle hover", actions.toggle_hover),
            (hotkeys.reapply_layout, "Re-apply layout", actions.reapply),
        ]
        next_id = 1
        for text, label, fn in items:
            if not text:
                continue
            hk = parse_hotkey(text)
            if self.registrar.register(next_id, hk.mods | MOD_NOREPEAT, hk.vk):
                self._bindings[next_id] = Binding(text, label, fn)
            else:
                self.failures.append(f"{text} ({label}) is already used by another program")
            next_id += 1
        return list(self.failures)

    def clear(self) -> None:
        for hotkey_id in self._bindings:
            self.registrar.unregister(hotkey_id)
        self._bindings.clear()
        self.failures = []

    def handle(self, hotkey_id: int) -> bool:
        binding = self._bindings.get(hotkey_id)
        if binding is None:
            return False
        binding.action()
        return True
