"""KingdomService: the Qt-free application logic behind the tray menu and the Settings window."""
from __future__ import annotations

import copy

from .engine.events import PROFILES_CHANGED, EventBus
from .engine.ports import WindowInfo
from .model.profile import Profile, profile_to_dict
from .model.settings import Settings
from .profiles import ProfileLibrary
from .runtime import ClientStatus, Runtime
from .storage import Store


def _same_except_layout(a: Profile, b: Profile) -> bool:
    da, db = profile_to_dict(a), profile_to_dict(b)
    da.pop("layout")
    db.pop("layout")
    return da == db


class KingdomService:
    def __init__(self, store: Store, library: ProfileLibrary, runtime: Runtime,
                 settings: Settings, bus: EventBus):
        self.store = store
        self.library = library
        self.runtime = runtime
        self.settings = settings
        self.bus = bus

    # ---- queries ------------------------------------------------------------
    @property
    def active_name(self) -> str:
        return self.runtime.profile.name if self.runtime.profile else ""

    def names(self) -> list[str]:
        return self.library.names()

    def get(self, name: str) -> Profile:
        return self.library.get(name)

    # ---- activation ---------------------------------------------------------
    def start(self) -> tuple[list[str], list[str]]:
        warnings = self.library.load()
        return warnings, self.switch(self.settings.last_profile)

    def reload(self) -> tuple[list[str], list[str]]:
        warnings = self.library.load()
        return warnings, self.switch(self.active_name or self.settings.last_profile)

    def switch(self, name: str) -> list[str]:
        names = self.library.names()
        target = next((n for n in names if n.casefold() == name.casefold()), names[0])
        try:
            failures = self.runtime.load(self.library.get(target))
            self.settings.last_profile = target
            self.store.save_settings(self.settings)
        finally:
            self._changed()
        return failures

    # ---- profile management -------------------------------------------------
    def create(self) -> str:
        name = self.library.create()
        self._changed()
        return name

    def duplicate(self, name: str) -> str:
        new = self.library.duplicate(name)
        self._changed()
        return new

    def delete(self, name: str) -> list[str]:
        was_active = bool(name) and name.casefold() == self.active_name.casefold()
        self.library.delete(name)
        if was_active:
            return self.switch(self.library.names()[0])
        self._changed()
        return []

    def save(self, draft: Profile, original_name: str) -> list[str]:
        """Save a profile edited in Settings. If it is the active profile, the change takes effect
        now: a layout-only change re-arranges in place, anything else reloads the profile."""
        was_active = bool(original_name) and original_name.casefold() == self.active_name.casefold()
        before = self.library.get(original_name) if self.library.has(original_name) else None
        self.library.save(draft, original_name)
        if not was_active:
            self._changed()
            return []
        if before is not None and _same_except_layout(before, draft):
            self.runtime.update_layout(copy.deepcopy(draft.layout))
            self._changed()
            return []
        return self.switch(draft.name)

    def apply(self, draft: Profile, original_name: str) -> list[str]:
        failures = self.save(draft, original_name)
        if self.active_name != draft.name:
            failures = self.switch(draft.name)
        return failures

    # ---- live state for the Settings window ---------------------------------
    def client_status(self) -> list[ClientStatus]:
        return self.runtime.client_status()

    def unplaced_windows(self) -> list[WindowInfo]:
        return self.runtime.unplaced_windows()

    def assign(self, number: int, hwnd: int) -> str | None:
        return self.runtime.assign(number, hwnd)

    def hotkey_failures(self) -> dict[str, str]:
        return self.runtime.hotkey_failures()

    def suspend_hotkeys(self) -> None:
        self.runtime.suspend_hotkeys()

    def resume_hotkeys(self) -> list[str]:
        return self.runtime.resume_hotkeys()

    def _changed(self) -> None:
        self.bus.emit(PROFILES_CHANGED, names=self.library.names(), active=self.active_name)
