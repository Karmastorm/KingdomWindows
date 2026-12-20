"""Tiny synchronous event bus (everything runs on the Qt main thread)."""
from __future__ import annotations

import logging
from collections import defaultdict
from typing import Callable

log = logging.getLogger(__name__)

CLIENT_ADDED = "client_added"        # client=ClientState
CLIENT_REMOVED = "client_removed"    # client=ClientState
FOCUS_CHANGED = "focus_changed"      # hwnd=int
LAYOUT_APPLIED = "layout_applied"    # (no payload)
WARNING = "warning"                  # text=str
NOTE = "note"                        # text=str
HOVER_STATE = "hover_state"          # paused=bool, enabled=bool
ELEVATION = "elevation"              # (no payload) a game runs elevated, we do not
PROFILE_LOADED = "profile_loaded"    # profile=Profile
PROFILES_CHANGED = "profiles_changed"  # names=list[str], active=str (profile list or active profile changed)


class EventBus:
    def __init__(self) -> None:
        self._subs: dict[str, list[Callable[..., None]]] = defaultdict(list)

    def subscribe(self, name: str, fn: Callable[..., None]) -> None:
        self._subs[name].append(fn)

    def unsubscribe(self, name: str, fn: Callable[..., None]) -> None:
        try:
            self._subs[name].remove(fn)
        except ValueError:
            pass

    def emit(self, name: str, **payload) -> None:
        for fn in list(self._subs[name]):
            try:
                fn(**payload)
            except Exception:
                log.exception("event handler failed for %s", name)
