"""Maps the profile's hotkeys to actions; registration goes through a HotkeyRegistrar."""
from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import Callable, Protocol

from ..model.hotkey import MOD_NOREPEAT, Hotkey, parse_hotkey
from ..model.profile import HotkeyMap, hotkey_fields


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
        self.failed: dict[str, str] = {}     # field id -> reason

    @staticmethod
    def _action(field: str, actions: ActionTarget) -> Callable[[], None]:
        if field.startswith("client:"):
            return partial(actions.activate, int(field.split(":", 1)[1]))
        return {"cycle_next": partial(actions.cycle, 1), "cycle_prev": partial(actions.cycle, -1),
                "toggle_hover": actions.toggle_hover, "reapply_layout": actions.reapply}[field]

    def bind(self, hotkeys: HotkeyMap, actions: ActionTarget, client_count: int) -> list[str]:
        self.clear()
        seen: dict[Hotkey, str] = {}
        for hotkey_id, (field, label, text) in enumerate(hotkey_fields(hotkeys, client_count), start=1):
            if not text:
                continue
            hk = parse_hotkey(text)
            if hk in seen:
                reason = f"same keys as {seen[hk]}"
            elif self.registrar.register(hotkey_id, hk.mods | MOD_NOREPEAT, hk.vk):
                seen[hk] = label
                self._bindings[hotkey_id] = Binding(text, label, self._action(field, actions))
                continue
            else:
                reason = "already used by another program"
            self.failed[field] = reason
            self.failures.append(f"{text} ({label}): {reason}")
        return list(self.failures)

    def clear(self) -> None:
        for hotkey_id in self._bindings:
            self.registrar.unregister(hotkey_id)
        self._bindings.clear()
        self.failures = []
        self.failed = {}

    def handle(self, hotkey_id: int) -> bool:
        binding = self._bindings.get(hotkey_id)
        if binding is None:
            return False
        binding.action()
        return True
