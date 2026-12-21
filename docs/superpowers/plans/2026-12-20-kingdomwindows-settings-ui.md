# KingdomWindows Plan 2: Settings UI, Layout Editor, Click-to-Assign, Packaging

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add everything a player needs so they never have to hand-edit JSON:
- a Settings window with Profiles, Clients, Layout, Hotkeys and Options tabs;
- a visual layout editor with presets;
- click-to-assign for game windows;
- hotkey capture;
- a PyInstaller one-folder build zipped as `KingdomWindows-<version>.zip`.

**Architecture:**
- A new Qt-free `KingdomService` owns profile management (through a new `ProfileLibrary`) and activation. It wraps the existing `Runtime`.
- The tray and the new Settings window both talk only to `KingdomService`. The Settings window reads `WinAPI` only for monitors and window picking.
- All geometry and validation logic for the editor and hotkeys lives in pure, unit-tested functions in `model/`. The Qt widgets are thin.
- The engine gains a few operations: assign a window to a client, update the layout in place, structured hotkey failures, and suspend/resume hotkeys.

**Tech Stack:** Python 3.13, PySide6 6.12 (tested with 6.12.1), ctypes (Win32), pytest 9 + pytest-qt 4.5, PyInstaller ≥ 6.10.

**Spec:** `docs/superpowers/specs/2026-12-20-kingdomwindows-design.md`, sections 3, 5, 8, 9, 10 and 11. Plan 1 (`docs/superpowers/plans/2026-12-20-kingdomwindows-core.md`) is implemented on `feature/core-engine` (PR #1). This plan branches from it as `feature/settings-ui`. Deferred Plan 1 items are in `docs/superpowers/plans/2026-12-20-kingdomwindows-core-followups.md`. This plan fixes the ones the new UI depends on:
- unsubscribing from events;
- making `Runtime.load` exception-safe;
- reconsidering unplaced windows;
- reporting duplicate hotkeys;
- the toggle-hover note when hover is disabled;
- the restart-as-admin race;
- profile name/file collisions.

## Global Constraints

- **Platform:** Windows 10/11, Python 3.13, PySide6 ≥ 6.8.
- **Win32 access:**
  - Win32 is reached only through `ctypes`, with no pywin32 or psutil. This is an existing Plan 1 deviation from spec §2 that is kept.
  - Only `kingdomwindows/win32/` calls Win32 APIs.
- **Qt-free code:**
  - `model/`, `engine/`, `input/`, `runtime.py`, `storage.py`, `profiles.py` and `service.py` must not import PySide6 or ctypes.
  - Only `engine/` changes window state. Only `FocusController` changes focus.
- **UI rules:**
  - UI code talks to the engine only through `KingdomService`. It may call `WinAPI` read-only methods (`monitors`, `window_at`, `cursor_pos`, `mouse_buttons_down`) for the editor and window picker.
  - Spec §3 rule 4: the UI can be closed or rebuilt at any time without affecting engine state. Any widget that subscribes to the `EventBus` must unsubscribe when it closes.
- **Settings window:**
  - The tabs are exactly, in order: **Profiles, Clients, Layout, Hotkeys, Options**.
  - Bottom buttons: **Revert, Save, Apply, Close**. Apply = save + activate + re-arrange.
- **Layout editor:**
  - Monitors are drawn to scale in their real arrangement. Scene units = physical pixels in virtual-screen coordinates.
  - Snap threshold is **8 px** (monitor pixels). Minimum slot size is **50 px**.
  - Resizing uses a bottom-right handle. The number fields edit x, y, w, h relative to the slot's monitor.
  - Has a "Keep aspect ratio" checkbox, using the monitor's aspect ratio.
  - Buttons: Set as main, Add slot, Delete slot, Presets….
- **Hotkey strings:**
  - Format: modifiers in the order `Ctrl+Alt+Shift+Win+<Key>`, with at least one modifier. `parse_hotkey(format_hotkey(m, vk))` must round-trip.
  - During capture, all of this app's global hotkeys are suspended and restored afterwards.
- **Click-to-assign:**
  - Press "Assign window…", then click a game window.
  - Times out after **15 s**, with a Cancel button.
  - The window must belong to one of the profile's `process_names`.
- **Error display:** Settings errors appear inline in the window's status line, never as uncaught exceptions. Hotkeys that fail to register or conflict are shown in **red** with the reason (spec §9).
- **Packaging:**
  - PyInstaller **one-folder** build: `dist/KingdomWindows/KingdomWindows.exe`, zipped as `dist/KingdomWindows-<version>.zip` with a top-level `KingdomWindows/` folder.
  - The embedded manifest declares `PerMonitorV2` DPI awareness and `asInvoker`. No installer.
- **Version:** `0.2.0`, in both `pyproject.toml` and `kingdomwindows/__init__.py`.
- **Tests:**
  - Unit tests (default `pytest`) never touch real windows or register real hotkeys. Use `FakeWin32` / `FakeRegistrar`.
  - Qt widget tests use pytest-qt's `qtbot`.
  - Anything using `RealWinAPI` is marked `integration`.
- **Commits:** end each commit message with a `Co-Authored-By:` trailer naming the model that actually wrote the commit.

## File Structure

**New files:**

| File | Responsibility |
|---|---|
| `kingdomwindows/model/editing.py` | Pure layout-editing geometry: snapping, clamping, aspect ratio, moving/resizing in scene coordinates, add/delete/set-main slot |
| `kingdomwindows/profiles.py` | `ProfileLibrary`: in-memory profiles plus file operations (create, duplicate, save/rename, delete) with name and file-collision checks |
| `kingdomwindows/service.py` | `KingdomService`: Qt-free app logic behind the tray and Settings window (start, switch, reload, save, apply, delete, runtime pass-throughs) |
| `kingdomwindows/ui/hotkey_edit.py` | `HotkeyEdit` capture widget and `event_to_hotkey` |
| `kingdomwindows/ui/window_picker.py` | `WindowPicker`: waits for the user to click a window |
| `kingdomwindows/ui/layout_editor.py` | `LayoutEditor` widget (QGraphicsView canvas, slot items, number fields, buttons) |
| `kingdomwindows/ui/preset_dialog.py` | `PresetDialog`: choose a preset and its parameters |
| `kingdomwindows/ui/settings/__init__.py` | Package marker |
| `kingdomwindows/ui/settings/window.py` | `SettingsWindow`: tabs, draft profile, dirty tracking, Revert/Save/Apply/Close |
| `kingdomwindows/ui/settings/profiles_page.py` | Profiles tab |
| `kingdomwindows/ui/settings/clients_page.py` | Clients tab (edit clients, live status, unplaced list, Assign) |
| `kingdomwindows/ui/settings/layout_page.py` | Layout tab (hosts `LayoutEditor`) |
| `kingdomwindows/ui/settings/hotkeys_page.py` | Hotkeys tab |
| `kingdomwindows/ui/settings/options_page.py` | Options tab and `ColorButton` |
| `packaging/KingdomWindows.spec` | PyInstaller spec |
| `packaging/app.manifest` | Windows manifest (PerMonitorV2, asInvoker) |
| `packaging/launch.py` | Frozen entry point |
| `scripts/build.py` | Builds the icon, runs PyInstaller, checks the manifest, zips |

**New tests:**
- `tests/test_editing.py`, `tests/test_profiles.py`, `tests/test_service.py`, `tests/test_process.py`, `tests/test_packaging.py`
- Widget tests: `tests/test_hotkey_edit.py`, `tests/test_window_picker.py`, `tests/test_layout_editor.py`, `tests/test_settings_window.py`

**Modified files:**
- `engine/events.py`, `engine/actions.py`, `engine/tracker.py`, `engine/arranger.py`
- `input/hotkey_service.py`, `runtime.py`
- `model/hotkey.py`, `model/profile.py`, `model/presets.py`
- `storage.py`, `app.py`, `ui/tray.py`, `win32/process.py`
- `kingdomwindows/__init__.py`, `pyproject.toml`
- `tests/support.py`, `README.md`, `docs/manual-test-checklist.md`

---

### Task 1: Engine hardening for a live UI

This task covers:
- event unsubscribe and a `PROFILES_CHANGED` event;
- an exception-safe `Runtime.load`;
- a hover-toggle note when hover is turned off;
- reconsidering unplaced windows.

**Files:**
- Modify: `kingdomwindows/engine/events.py`
- Modify: `kingdomwindows/runtime.py:50-66` (`load`)
- Modify: `kingdomwindows/engine/actions.py:52-54` (`toggle_hover`)
- Modify: `kingdomwindows/engine/tracker.py:53-62` (`poll`)
- Test: `tests/test_events.py`, `tests/test_runtime.py`, `tests/test_actions.py`, `tests/test_tracker.py`

**Interfaces:**
- Consumes: the existing `EventBus`, `Runtime`, `Actions` and `ClientTracker`.
- Produces:
  - `EventBus.unsubscribe(name: str, fn) -> None`, which does nothing if `fn` is not subscribed.
  - `PROFILES_CHANGED = "profiles_changed"`, with payload `names=list[str], active=str`.
  - `Runtime.load` leaves `profile/session/arranger/tracker/actions/hover_logic` all `None` if it raises.
  - `Actions.toggle_hover()` emits `NOTE` and does nothing else when `hover.enabled` is False.
  - `ClientTracker.poll()` reconsiders unplaced windows whenever a client is free.

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_events.py`:
```python
def test_unsubscribe_stops_delivery_and_ignores_unknown():
    from kingdomwindows.engine.events import EventBus
    bus = EventBus()
    got = []
    fn = lambda text: got.append(text)
    bus.subscribe("note", fn)
    bus.emit("note", text="a")
    bus.unsubscribe("note", fn)
    bus.emit("note", text="b")
    bus.unsubscribe("note", fn)          # already gone: no error
    bus.unsubscribe("never", lambda: None)
    assert got == ["a"]
```

Append to `tests/test_runtime.py`:
```python
def test_load_failure_leaves_no_half_loaded_profile():
    import pytest

    class Boom(FakeRegistrar):
        def register(self, hotkey_id, mods, vk):
            raise RuntimeError("boom")

    fake, bus = FakeWin32(), EventBus()
    rt = Runtime(fake, bus, lambda spec: 1, registrar=Boom(), clock=lambda: 0.0)
    fake.add(101)
    with pytest.raises(RuntimeError):
        rt.load(make_profile(1))
    assert (rt.profile, rt.session, rt.arranger, rt.tracker, rt.actions, rt.hover_logic) == (
        None, None, None, None, None, None)
```

Append to `tests/test_actions.py`:
```python
def test_toggle_hover_when_disabled_only_shows_a_note():
    from kingdomwindows.engine.events import HOVER_STATE, NOTE
    e = build_engine()
    e.logic.enabled = False
    rec = Recorder(e.bus, NOTE, HOVER_STATE)
    e.actions.toggle_hover()
    assert e.logic.paused is False
    assert rec.names() == [NOTE]
    assert "turned off" in rec.events[0][1]["text"]
```
(If `Recorder` or `build_engine` is not imported in `tests/test_actions.py` yet, add `from support import Recorder, build_engine` at the top.)

Append to `tests/test_tracker.py`:
```python
def test_unplaced_window_is_adopted_when_a_client_frees_up():
    fake, session, tracker, _ = setup(make_profile(1))
    fake.add(101)
    fake.add(102)
    tracker.poll()
    assert session.clients[0].hwnd == 101 and 102 in session.unplaced
    fake.close(101)
    tracker.poll()
    assert session.clients[0].hwnd == 102
    assert session.unplaced == {}
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_events.py tests/test_runtime.py tests/test_actions.py tests/test_tracker.py -q`

Expected:
- `AttributeError: 'EventBus' object has no attribute 'unsubscribe'`
- the runtime assertion fails because `rt.profile` is not None
- the actions test fails because `paused` is True
- the tracker test fails because `hwnd` is still None

- [ ] **Step 3: Implement**

In `kingdomwindows/engine/events.py`, add the constant below `PROFILE_LOADED`:
```python
PROFILES_CHANGED = "profiles_changed"  # names=list[str], active=str (profile list or active profile changed)
```
Also add this method to `EventBus` after `subscribe`:
```python
    def unsubscribe(self, name: str, fn: Callable[..., None]) -> None:
        try:
            self._subs[name].remove(fn)
        except ValueError:
            pass
```

In `kingdomwindows/runtime.py`, replace `load` with:
```python
    def load(self, profile: Profile) -> list[str]:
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
```

In `kingdomwindows/engine/actions.py`, replace `toggle_hover` with:
```python
    def toggle_hover(self) -> None:
        if not self.hover.enabled:
            self.bus.emit(NOTE, text="Hover is turned off for this profile (Settings → Options).")
            return
        self.hover.paused = not self.hover.paused
        self.bus.emit(HOVER_STATE, paused=self.hover.paused, enabled=self.hover.enabled)
```

In `kingdomwindows/engine/tracker.py` `poll`, insert these lines right after the loop that deletes vanished unplaced windows, before `tracked = ...`:
```python
        if self.session.unplaced and any(not c.running for c in self.session.clients):
            self.session.unplaced.clear()   # a client is free again: give unplaced windows another chance
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python -m pytest -q`
Expected: all pass (the earlier count plus 4 new tests).

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/engine/events.py kingdomwindows/runtime.py kingdomwindows/engine/actions.py kingdomwindows/engine/tracker.py tests/test_events.py tests/test_runtime.py tests/test_actions.py tests/test_tracker.py
git commit -m "feat: event unsubscribe, exception-safe profile load, unplaced windows reconsidered"
```

---

### Task 2: Hotkey model for capture and structured failures

**Files:**
- Modify: `kingdomwindows/model/hotkey.py`
- Modify: `kingdomwindows/model/profile.py` (add `hotkey_fields`, `set_hotkey`, `hotkey_conflicts`)
- Modify: `kingdomwindows/input/hotkey_service.py` (`bind`, `clear`)
- Test: `tests/test_hotkey.py`, `tests/test_profile.py`, `tests/test_hotkey_service.py`

**Interfaces:**
- Consumes: `parse_hotkey`, `Hotkey`, the `MOD_*` constants and `HotkeyMap`.
- Produces:
  - In `model/hotkey.py`:
    - `MODIFIER_VKS: frozenset[int]`
    - `vk_name(vk: int) -> str | None`
    - `format_hotkey(mods: int, vk: int) -> str`, which raises `ValueError` for an unnamed vk
    - a key vocabulary that adds Enter, Backspace, punctuation and numpad operators
  - In `model/profile.py`:
    - `hotkey_fields(hotkeys: HotkeyMap, client_count: int) -> list[tuple[str, str, str]]`, returning (field id, label, text). Field ids are `"client:<n>"`, `"cycle_next"`, `"cycle_prev"`, `"toggle_hover"` and `"reapply_layout"`.
    - `set_hotkey(hotkeys: HotkeyMap, field: str, text: str) -> None`, which grows `hotkeys.clients` as needed.
    - `hotkey_conflicts(hotkeys: HotkeyMap, client_count: int) -> dict[str, str]`, mapping field id to reason, for invalid text or keys used twice.
  - `HotkeyService.failed: dict[str, str]`, mapping field id to reason, filled by `bind` and cleared by `clear`.
    - Failure messages are now `"<text> (<label>): <reason>"`.
    - Reasons are `"already used by another program"` or `"same keys as <label>"`.
    - A duplicate combo is not registered twice.

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_hotkey.py`:
```python
from kingdomwindows.model.hotkey import (MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MODIFIER_VKS,
                                         Hotkey, format_hotkey, parse_hotkey, vk_name)
from kingdomwindows.model import hotkey as hotkey_mod


def test_format_orders_modifiers_and_names_keys():
    assert format_hotkey(MOD_WIN | MOD_SHIFT | MOD_ALT | MOD_CONTROL, 0x70) == "Ctrl+Alt+Shift+Win+F1"
    assert format_hotkey(MOD_CONTROL, ord("A")) == "Ctrl+A"
    assert format_hotkey(MOD_ALT, 0x22) == "Alt+PageDown"
    assert format_hotkey(MOD_CONTROL, 0x65) == "Ctrl+Num5"
    assert format_hotkey(MOD_CONTROL, 0xBD) == "Ctrl+Minus"


def test_every_named_key_round_trips():
    for vk in list(hotkey_mod._VK_NAMES) + [ord(c) for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"]:
        assert parse_hotkey(format_hotkey(MOD_CONTROL, vk)) == Hotkey(MOD_CONTROL, vk)


def test_vk_name_ignores_modifiers_and_unknown_keys():
    assert vk_name(0x11) is None and 0x11 in MODIFIER_VKS
    assert vk_name(0xFF) is None
    assert vk_name(0x0D) == "Enter"
    import pytest
    with pytest.raises(ValueError):
        format_hotkey(MOD_CONTROL, 0xFF)
```

Append to `tests/test_profile.py`:
```python
def test_hotkey_fields_cover_every_client_and_action():
    from kingdomwindows.model.profile import HotkeyMap, hotkey_fields
    fields = hotkey_fields(HotkeyMap(), client_count=13)
    assert fields[0] == ("client:1", "Client 1", "Ctrl+F1")
    assert fields[12] == ("client:13", "Client 13", "")     # no default beyond F12
    assert [f[0] for f in fields[13:]] == ["cycle_next", "cycle_prev", "toggle_hover", "reapply_layout"]


def test_set_hotkey_grows_client_list_and_sets_actions():
    import pytest
    from kingdomwindows.model.profile import HotkeyMap, set_hotkey
    hk = HotkeyMap()
    set_hotkey(hk, "client:14", "Ctrl+Shift+1")
    assert len(hk.clients) == 14 and hk.clients[12] == "" and hk.clients[13] == "Ctrl+Shift+1"
    set_hotkey(hk, "reapply_layout", "Ctrl+Alt+R")
    assert hk.reapply_layout == "Ctrl+Alt+R"
    with pytest.raises(ValueError):
        set_hotkey(hk, "bogus", "Ctrl+A")


def test_hotkey_conflicts_reports_duplicates_and_invalid_text():
    from kingdomwindows.model.profile import HotkeyMap, hotkey_conflicts
    hk = HotkeyMap(cycle_next="ctrl+f2", toggle_hover="Ctrl+Nope")
    problems = hotkey_conflicts(hk, client_count=3)
    assert problems == {"cycle_next": "same keys as Client 2",
                        "toggle_hover": "unknown key 'Nope' in 'Ctrl+Nope'"}
    assert hotkey_conflicts(HotkeyMap(), client_count=3) == {}
```

In `tests/test_hotkey_service.py`, replace `test_conflicts_are_reported_and_others_still_work` and add a duplicate test:
```python
def test_conflicts_are_reported_and_others_still_work():
    reg, acts = FakeRegistrar(deny={(MOD_CONTROL, 0x71)}), StubActions()
    svc = HotkeyService(reg)
    failures = svc.bind(HotkeyMap(), acts, client_count=3)
    assert failures == ["Ctrl+F2 (Client 2): already used by another program"]
    assert svc.failed == {"client:2": "already used by another program"}
    assert len(reg.registered) == 5


def test_duplicate_combo_is_registered_once_and_reported():
    reg, acts = FakeRegistrar(), StubActions()
    svc = HotkeyService(reg)
    failures = svc.bind(HotkeyMap(cycle_next="Ctrl+F1"), acts, client_count=2)
    assert failures == ["Ctrl+F1 (Cycle next): same keys as Client 1"]
    assert svc.failed == {"cycle_next": "same keys as Client 1"}
    assert len(reg.registered) == 4          # F1, F2, cycle prev, toggle hover
    svc.clear()
    assert svc.failed == {}
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_hotkey.py tests/test_profile.py tests/test_hotkey_service.py -q`
Expected: `ImportError: cannot import name 'MODIFIER_VKS'` (and similar for `hotkey_fields`), and the hotkey service tests fail on message text and `failed`.

- [ ] **Step 3: Implement**

In `kingdomwindows/model/hotkey.py`:
- Add the extra keys right after the two existing `_NAMED.update(...)` lines.
- Add the display-name table, `MODIFIER_VKS`, `vk_name` and `format_hotkey` at the end of the file.

```python
_NAMED.update({
    "ENTER": 0x0D, "BACKSPACE": 0x08, "SEMICOLON": 0xBA, "EQUALS": 0xBB, "COMMA": 0xBC,
    "MINUS": 0xBD, "PERIOD": 0xBE, "SLASH": 0xBF, "LBRACKET": 0xDB, "BACKSLASH": 0xDC,
    "RBRACKET": 0xDD, "QUOTE": 0xDE, "NUMMULTIPLY": 0x6A, "NUMADD": 0x6B,
    "NUMSUBTRACT": 0x6D, "NUMDECIMAL": 0x6E, "NUMDIVIDE": 0x6F,
})
```
```python
_DISPLAY_OVERRIDES = {
    "PAGEUP": "PageUp", "PAGEDOWN": "PageDown", "LBRACKET": "LBracket", "RBRACKET": "RBracket",
    "NUMMULTIPLY": "NumMultiply", "NUMADD": "NumAdd", "NUMSUBTRACT": "NumSubtract",
    "NUMDECIMAL": "NumDecimal", "NUMDIVIDE": "NumDivide",
}


def _display(name: str) -> str:
    if name in _DISPLAY_OVERRIDES:
        return _DISPLAY_OVERRIDES[name]
    if name.startswith("NUM") and name[3:].isdigit():
        return "Num" + name[3:]
    if name.startswith("F") and name[1:].isdigit():
        return name
    return name.capitalize()


_VK_NAMES = {vk: _display(name) for name, vk in _NAMED.items()}

# Shift, Ctrl, Alt, left/right Win, and the left/right variants of Shift/Ctrl/Alt.
MODIFIER_VKS = frozenset({0x10, 0x11, 0x12, 0x5B, 0x5C, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5})


def vk_name(vk: int) -> str | None:
    """The hotkey-string name of a virtual key, or None if it can't be used in a hotkey."""
    if vk in _VK_NAMES:
        return _VK_NAMES[vk]
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        return chr(vk)
    return None


def format_hotkey(mods: int, vk: int) -> str:
    """Inverse of parse_hotkey: modifiers in the order Ctrl, Alt, Shift, Win, then the key."""
    name = vk_name(vk)
    if name is None:
        raise ValueError(f"virtual key {vk:#x} can't be used in a hotkey")
    order = ((MOD_CONTROL, "Ctrl"), (MOD_ALT, "Alt"), (MOD_SHIFT, "Shift"), (MOD_WIN, "Win"))
    return "+".join([label for flag, label in order if mods & flag] + [name])
```

In `kingdomwindows/model/profile.py`, add after the `HotkeyMap` class:
```python
_ACTION_FIELDS = (("cycle_next", "Cycle next"), ("cycle_prev", "Cycle previous"),
                  ("toggle_hover", "Toggle hover"), ("reapply_layout", "Re-apply layout"))


def hotkey_fields(hotkeys: HotkeyMap, client_count: int) -> list[tuple[str, str, str]]:
    """(field id, label, hotkey text) for every action that can have a hotkey, in display order."""
    items = [(f"client:{i + 1}", f"Client {i + 1}", hotkeys.clients[i] if i < len(hotkeys.clients) else "")
             for i in range(client_count)]
    items += [(field, label, getattr(hotkeys, field)) for field, label in _ACTION_FIELDS]
    return items


def set_hotkey(hotkeys: HotkeyMap, field: str, text: str) -> None:
    if field.startswith("client:"):
        index = int(field.split(":", 1)[1]) - 1
        if index < 0:
            raise ValueError(f"unknown hotkey field {field!r}")
        while len(hotkeys.clients) <= index:
            hotkeys.clients.append("")
        hotkeys.clients[index] = text
    elif field in dict(_ACTION_FIELDS):
        setattr(hotkeys, field, text)
    else:
        raise ValueError(f"unknown hotkey field {field!r}")


def hotkey_conflicts(hotkeys: HotkeyMap, client_count: int) -> dict[str, str]:
    """Problems to show next to each hotkey before saving: invalid text, or keys used twice."""
    problems: dict[str, str] = {}
    seen: dict = {}
    for field, label, text in hotkey_fields(hotkeys, client_count):
        if not text:
            continue
        try:
            hk = parse_hotkey(text)
        except ValueError as e:
            problems[field] = str(e)
            continue
        if hk in seen:
            problems[field] = f"same keys as {seen[hk]}"
        else:
            seen[hk] = label
    return problems
```

Replace `kingdomwindows/input/hotkey_service.py` from the `HotkeyService` class to the end with:
```python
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
```
Also change the imports at the top of `hotkey_service.py` to:
```python
from ..model.hotkey import MOD_NOREPEAT, Hotkey, parse_hotkey
from ..model.profile import HotkeyMap, hotkey_fields
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python -m pytest -q`
Expected: all pass. `test_binds_clients_cycle_and_toggle` and `test_rebind_and_clear_unregister_everything` are unchanged and still pass.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/model/hotkey.py kingdomwindows/model/profile.py kingdomwindows/input/hotkey_service.py tests/test_hotkey.py tests/test_profile.py tests/test_hotkey_service.py
git commit -m "feat: hotkey formatting, per-field hotkey conflicts and structured registration failures"
```

---

### Task 3: Runtime operations for the Settings window

The new operations are assign, update layout, client status, unplaced windows, hotkey failures and suspend/resume.

**Files:**
- Modify: `kingdomwindows/engine/arranger.py` (add `release`, `swap_identities`; `release_all` uses `release`)
- Modify: `kingdomwindows/engine/tracker.py` (add `assign`)
- Modify: `kingdomwindows/runtime.py` (add `ClientStatus` and the methods below)
- Test: `tests/test_arranger.py`, `tests/test_tracker.py`, `tests/test_runtime.py`

**Interfaces:**
- Consumes: `Session`, `ClientState`, `WindowInfo`, `client_title`, `HotkeyService.failed` (Task 2) and `Layout`.
- Produces:
  - Arranger:
    - `Arranger.release(cs: ClientState) -> None` restores one window's original style and title. It does nothing if the window is gone.
    - `Arranger.swap_identities(a: ClientState, b: ClientState) -> None` makes the two clients trade window, pid, slot and originals. The windows don't move. Titles are rewritten if `rename_titles`, and `LAYOUT_APPLIED` is emitted.
  - `ClientTracker.assign(number: int, hwnd: int) -> str | None` returns None on success or a message for the user.
  - `ClientStatus(number: int, name: str, running: bool, slot: int | None, is_main: bool)`, a frozen dataclass in `runtime.py`.
  - Runtime:
    - `client_status() -> list[ClientStatus]`
    - `unplaced_windows() -> list[WindowInfo]`
    - `assign(number, hwnd) -> str | None`
    - `update_layout(layout: Layout) -> None`
    - `hotkey_failures() -> dict[str, str]`
    - `suspend_hotkeys() -> None`
    - `resume_hotkeys() -> list[str]`

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_arranger.py`:
```python
def test_release_one_restores_only_that_window():
    e = build_engine()
    e.arranger.release(e.session.clients[0])
    assert e.fake.windows[101].title == "World of Warcraft"
    assert e.fake.windows[101].style == 0x10CF0000
    assert e.fake.windows[102].title == "Test - Client 2"


def test_swap_identities_trades_windows_without_moving_them():
    from kingdomwindows.engine.events import LAYOUT_APPLIED
    e = build_engine()
    rec = Recorder(e.bus, LAYOUT_APPLIED)
    a, b = e.session.clients[0], e.session.clients[1]
    rect_a, rect_b = e.fake.windows[101].rect, e.fake.windows[102].rect
    slot_a, slot_b = a.slot, b.slot
    e.arranger.swap_identities(a, b)
    assert (a.hwnd, b.hwnd) == (102, 101)
    assert (a.slot, b.slot) == (slot_b, slot_a)
    assert e.fake.windows[101].rect == rect_a and e.fake.windows[102].rect == rect_b
    assert e.fake.windows[102].title == "Test - Client 1"
    assert e.fake.windows[101].title == "Test - Client 2"
    assert rec.names() == [LAYOUT_APPLIED]
```
(If `Recorder` is not imported in `tests/test_arranger.py`, extend its `from support import ...` line.)

Append to `tests/test_tracker.py`:
```python
def test_assign_unplaced_window_replaces_clients_window():
    fake, session, tracker, _ = setup(make_profile(1))
    fake.add(101)
    fake.add(102, title="Other WoW")
    tracker.poll()
    assert session.clients[0].hwnd == 101 and 102 in session.unplaced
    assert tracker.assign(1, 102) is None
    cs = session.clients[0]
    assert cs.hwnd == 102 and cs.slot == 0
    assert fake.windows[102].title == "Test - Client 1"
    assert fake.windows[101].title == "World of Warcraft"      # released
    assert fake.windows[101].style == 0x10CF0000
    assert list(session.unplaced) == [101]


def test_assign_window_of_other_client_swaps_identities():
    fake, session, tracker, _ = setup()
    fake.add(101)
    fake.add(102)
    tracker.poll()
    assert tracker.assign(1, 102) is None
    assert session.clients[0].hwnd == 102 and session.clients[1].hwnd == 101


def test_assign_rejects_missing_and_foreign_windows():
    fake, session, tracker, _ = setup()
    fake.add(101)
    fake.add(500, title="Notepad", exe="notepad.exe")
    tracker.poll()
    assert "no client 9" in tracker.assign(9, 101)
    assert "not a visible" in tracker.assign(1, 4242)
    assert "notepad.exe" in tracker.assign(2, 500)
    assert tracker.assign(1, 101) is None            # already that client: nothing to do
```

Append to `tests/test_runtime.py`:
```python
def test_client_status_and_unplaced_windows():
    fake, bus, reg, rt, _ = setup()
    assert rt.client_status() == [] and rt.unplaced_windows() == []
    fake.add(101)
    rt.load(make_profile(2))
    st = rt.client_status()
    assert [(s.number, s.running, s.slot, s.is_main) for s in st] == [(1, True, 0, True), (2, False, None, False)]


def test_update_layout_keeps_assignments_and_rehomes_displaced_clients():
    from kingdomwindows.model import presets
    from support import M1
    fake, bus, reg, rt, _ = setup()
    for h in (101, 102, 103):
        fake.add(h)
    rt.load(make_profile(3))                       # slots: main, small 1, small 2
    assert [c.slot for c in rt.session.clients] == [0, 1, 2]
    rt.update_layout(presets.grid(M1, 2, 1))      # only 2 slots now
    assert [c.slot for c in rt.session.clients] == [0, 1, None]
    assert fake.windows[101].rect == Rect(0, 0, 1280, 1440)
    assert rt.profile.layout.slots[1].rect == Rect(1280, 0, 1280, 1440)


def test_suspend_and_resume_hotkeys():
    fake, bus, reg, rt, _ = setup()
    rt.load(make_profile(2))
    assert len(reg.registered) == 5
    rt.suspend_hotkeys()
    assert reg.registered == {}
    assert rt.resume_hotkeys() == []
    assert len(reg.registered) == 5
    assert rt.resume_hotkeys() == []               # not suspended: no-op
    assert len(reg.registered) == 5


def test_hotkey_failures_and_assign_passthrough():
    from kingdomwindows.model.hotkey import MOD_CONTROL
    fake, bus = FakeWin32(), EventBus()
    rt = Runtime(fake, bus, lambda spec: 1, registrar=FakeRegistrar(deny={(MOD_CONTROL, 0x70)}),
                 clock=lambda: 0.0)
    assert rt.assign(1, 101) == "No profile is active."
    rt.load(make_profile(1))
    assert rt.hotkey_failures() == {"client:1": "already used by another program"}
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_arranger.py tests/test_tracker.py tests/test_runtime.py -q`
Expected: `AttributeError` for `release`, `swap_identities`, `assign`, `client_status`, `update_layout`, `suspend_hotkeys` and `hotkey_failures`.

- [ ] **Step 3: Implement**

In `kingdomwindows/engine/arranger.py`, replace `release_all` with:
```python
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
```

In `kingdomwindows/engine/tracker.py`, add this method to `ClientTracker` after `poll`:
```python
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
```

In `kingdomwindows/runtime.py`:
- Add `from .engine.ports import WinAPI, WindowInfo` (replacing the `WinAPI`-only import) and `from .model.layout import Layout`.
- Add `ClientStatus` below `SlotView`.
- Add `self._hotkeys_suspended = False` in `__init__` (after `self._last_fg = 0`) and as the first line of `load` (before `self.shutdown_profile()`).
- Add the methods at the end of the class.

```python
@dataclass(frozen=True)
class ClientStatus:
    number: int
    name: str
    running: bool
    slot: int | None
    is_main: bool
```
```python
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
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python -m pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/engine/arranger.py kingdomwindows/engine/tracker.py kingdomwindows/runtime.py tests/test_arranger.py tests/test_tracker.py tests/test_runtime.py
git commit -m "feat: assign windows to clients, update layout in place, client status, hotkey suspend/resume"
```

---

### Task 4: Pure layout-editing geometry and preset dispatch

**Files:**
- Create: `kingdomwindows/model/editing.py`
- Modify: `kingdomwindows/model/presets.py` (add `PRESETS`, `build_preset`)
- Test: `tests/test_editing.py`

**Interfaces:**
- Consumes: `Rect`, `MonitorInfo`, `Layout`, `Slot` and the existing preset functions.
- Produces:
  - In `model/editing.py`:
    - constants `SNAP_PX = 8` and `MIN_SIZE = 50`
    - `snap_move(rect, targets, threshold=SNAP_PX) -> Rect`
    - `snap_resize(rect, targets, threshold=SNAP_PX) -> Rect` (right and bottom edges only)
    - `clamp_into(rect, bounds) -> Rect`
    - `with_aspect(rect, ratio) -> Rect`
    - `monitor_at(rect, monitors) -> MonitorInfo | None` (by center)
    - `move_slot(start, dx, dy, monitors, others) -> tuple[MonitorInfo, Rect]`
    - `resize_slot(start, dx, dy, monitor, others, aspect=None) -> Rect` (keeps x/y, caps size at the monitor's edge)
    - `slot_scene_rect(slot, monitors) -> Rect | None`
    - `place_slot(slot, monitor, scene_rect) -> None`
    - `add_slot(layout, monitor) -> int`
    - `set_main(layout, index) -> None`
    - `delete_slot(layout, index) -> None` (raises `ValueError` when only one slot is left)
  - In `model/presets.py`:
    - `PRESETS: dict[str, str]`, mapping kind to a human label, for `main_plus_strip`, `grid`, `main_plus_grid` and `grid_across_all`
    - `build_preset(kind, monitors, *, monitor=0, second_monitor=1, side="bottom", n=4, strip_fraction=0.25, cols=2, rows=2) -> Layout`, which raises `ValueError` with a user-facing message

- [ ] **Step 1: Write the failing tests**

`tests/test_editing.py`:
```python
import pytest

from kingdomwindows.model.editing import (MIN_SIZE, SNAP_PX, add_slot, clamp_into, delete_slot,
                                          monitor_at, move_slot, place_slot, resize_slot, set_main,
                                          slot_scene_rect, snap_move, snap_resize, with_aspect)
from kingdomwindows.model.geometry import Rect
from kingdomwindows.model.layout import Layout, Slot
from kingdomwindows.model.presets import PRESETS, build_preset
from support import M1, M2


def test_constants():
    assert (SNAP_PX, MIN_SIZE) == (8, 50)


def test_snap_move_aligns_nearest_edge_within_threshold():
    others = [Rect(0, 0, 1000, 500)]
    assert snap_move(Rect(1005, 503, 200, 100), others) == Rect(1000, 500, 200, 100)
    assert snap_move(Rect(1009, 0, 200, 100), others) == Rect(1009, 0, 200, 100)   # 9 px is too far
    assert snap_move(Rect(795, 600, 200, 100), others) == Rect(800, 600, 200, 100)  # right edge snaps


def test_snap_resize_moves_only_right_and_bottom_edges():
    assert snap_resize(Rect(0, 0, 995, 497), [Rect(0, 0, 1000, 500)]) == Rect(0, 0, 1000, 500)
    assert snap_resize(Rect(3, 3, 300, 300), [Rect(0, 0, 1000, 500)]) == Rect(3, 3, 300, 300)


def test_clamp_into_and_with_aspect():
    assert clamp_into(Rect(-10, 1400, 3000, 30), M1.rect) == Rect(0, 1390, 2560, 50)
    assert with_aspect(Rect(0, 0, 1600, 100), 16 / 9) == Rect(0, 0, 1600, 900)


def test_monitor_at_uses_center():
    assert monitor_at(Rect(2600, 10, 100, 100), [M1, M2]) == M2
    assert monitor_at(Rect(-500, 0, 100, 100), [M1, M2]) is None


def test_move_slot_snaps_changes_monitor_and_clamps():
    start = Rect(100, 100, 400, 300)
    assert move_slot(start, 2560, 0, [M1, M2], []) == (M2, Rect(2660, 100, 400, 300))
    assert move_slot(start, -95, 0, [M1, M2], []) == (M1, Rect(0, 100, 400, 300))      # snaps to edge
    assert move_slot(start, -5000, 0, [M1, M2], []) == (M1, Rect(0, 100, 400, 300))    # off-screen: stays


def test_resize_slot_min_size_aspect_and_monitor_cap():
    start = Rect(100, 100, 400, 300)
    assert resize_slot(start, -1000, 0, M1, []) == Rect(100, 100, MIN_SIZE, 300)
    assert resize_slot(start, 200, 0, M1, [], aspect=2.0) == Rect(100, 100, 600, 300)
    assert resize_slot(Rect(2000, 1000, 400, 300), 1000, 1000, M1, []) == Rect(2000, 1000, 560, 440)
    # aspect lock hitting the bottom edge: height capped, width follows the ratio
    assert resize_slot(Rect(1280, 1080, 1280, 360), -280, 0, M1, [], aspect=2560 / 1440) == \
        Rect(1280, 1080, 640, 360)


def test_scene_rect_and_place_slot():
    slot = Slot(M2.id, Rect(10, 20, 100, 100))
    assert slot_scene_rect(slot, [M1, M2]) == Rect(2570, 20, 100, 100)
    assert slot_scene_rect(slot, [M1]) is None
    place_slot(slot, M1, Rect(5, 6, 100, 100))
    assert (slot.monitor_id, slot.rect) == (M1.id, Rect(5, 6, 100, 100))
    place_slot(slot, M2, Rect(2570, 20, 100, 100))
    assert (slot.monitor_id, slot.rect) == (M2.id, Rect(10, 20, 100, 100))


def test_add_set_main_delete():
    lay = Layout([Slot(M1.id, Rect(0, 0, 100, 100), True)])
    assert add_slot(lay, M1) == 1
    assert lay.slots[1] == Slot(M1.id, Rect(40, 40, 640, 360), False)
    set_main(lay, 1)
    assert [s.is_main for s in lay.slots] == [False, True]
    delete_slot(lay, 1)                       # deleting the main slot: the first slot becomes main
    assert [s.is_main for s in lay.slots] == [True]
    with pytest.raises(ValueError, match="at least one slot"):
        delete_slot(lay, 0)
    empty = Layout([])
    assert add_slot(empty, M1) == 0 and empty.slots[0].is_main


def test_build_preset_dispatches_and_validates():
    assert set(PRESETS) == {"main_plus_strip", "grid", "main_plus_grid", "grid_across_all"}
    assert len(build_preset("grid", [M1, M2], monitor=1, cols=3, rows=2).slots) == 6
    lay = build_preset("main_plus_grid", [M1, M2], monitor=0, second_monitor=1, cols=2, rows=2)
    assert lay.slots[0].monitor_id == M1.id and lay.slots[1].monitor_id == M2.id
    assert len(build_preset("main_plus_strip", [M1], side="right", n=3, strip_fraction=0.2).slots) == 4
    assert len(build_preset("grid_across_all", [M1, M2], cols=2, rows=1).slots) == 4
    bad = [dict(kind="main_plus_grid", monitor=0, second_monitor=0), dict(kind="grid", monitor=5),
           dict(kind="nope")]
    for kwargs in bad:
        with pytest.raises(ValueError):
            build_preset(monitors=[M1, M2], **kwargs)
    with pytest.raises(ValueError):
        build_preset("grid", [])
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_editing.py -q`
Expected: `ModuleNotFoundError: No module named 'kingdomwindows.model.editing'`

- [ ] **Step 3: Implement**

`kingdomwindows/model/editing.py`:
```python
"""Pure geometry for the layout editor.

"Scene" rects are in virtual-screen physical pixels (the editor's canvas uses the same units);
slot rects (Slot.rect) are relative to their monitor's top-left corner.
"""
from __future__ import annotations

from .geometry import MonitorInfo, Rect
from .layout import Layout, Slot

SNAP_PX = 8
MIN_SIZE = 50


def _edges(rects: list[Rect]) -> tuple[list[int], list[int]]:
    xs = sorted({r.x for r in rects} | {r.right for r in rects})
    ys = sorted({r.y for r in rects} | {r.bottom for r in rects})
    return xs, ys


def _snap_delta(values: list[int], targets: list[int], threshold: int) -> int:
    best: int | None = None
    for v in values:
        for t in targets:
            d = t - v
            if abs(d) <= threshold and (best is None or abs(d) < abs(best)):
                best = d
    return best or 0


def snap_move(rect: Rect, targets: list[Rect], threshold: int = SNAP_PX) -> Rect:
    """Shift `rect` so its nearest edge lines up with a target edge, if one is within `threshold`."""
    xs, ys = _edges(targets)
    dx = _snap_delta([rect.x, rect.right], xs, threshold)
    dy = _snap_delta([rect.y, rect.bottom], ys, threshold)
    return rect.offset(dx, dy)


def snap_resize(rect: Rect, targets: list[Rect], threshold: int = SNAP_PX) -> Rect:
    """Snap the right and bottom edges (the ones a bottom-right resize handle moves)."""
    xs, ys = _edges(targets)
    dx = _snap_delta([rect.right], xs, threshold)
    dy = _snap_delta([rect.bottom], ys, threshold)
    return Rect(rect.x, rect.y, rect.w + dx, rect.h + dy)


def clamp_into(rect: Rect, bounds: Rect) -> Rect:
    """Keep `rect` inside `bounds`: shrink it if needed (not below MIN_SIZE), then move it in."""
    w = min(max(rect.w, MIN_SIZE), bounds.w)
    h = min(max(rect.h, MIN_SIZE), bounds.h)
    x = min(max(rect.x, bounds.x), bounds.right - w)
    y = min(max(rect.y, bounds.y), bounds.bottom - h)
    return Rect(x, y, w, h)


def with_aspect(rect: Rect, ratio: float) -> Rect:
    """Same width, height set from `ratio` (= width / height)."""
    return Rect(rect.x, rect.y, rect.w, max(1, round(rect.w / ratio)))


def monitor_at(rect: Rect, monitors: list[MonitorInfo]) -> MonitorInfo | None:
    cx, cy = rect.center
    return next((m for m in monitors if m.rect.contains(cx, cy)), None)


def move_slot(start: Rect, dx: int, dy: int, monitors: list[MonitorInfo],
              others: list[Rect]) -> tuple[MonitorInfo, Rect]:
    """Drag a slot by (dx, dy): snap to other slots and monitor edges, pick the monitor under its
    center (or stay on the old one), and keep it inside that monitor."""
    moved = snap_move(start.offset(dx, dy), others + [m.rect for m in monitors])
    mon = monitor_at(moved, monitors) or monitor_at(start, monitors) or monitors[0]
    return mon, clamp_into(moved, mon.rect)


def resize_slot(start: Rect, dx: int, dy: int, monitor: MonitorInfo, others: list[Rect],
                aspect: float | None = None) -> Rect:
    """Drag the bottom-right handle by (dx, dy). The top-left corner never moves."""
    rect = Rect(start.x, start.y, max(MIN_SIZE, start.w + dx), max(MIN_SIZE, start.h + dy))
    rect = snap_resize(rect, others + [monitor.rect])
    w, h = rect.w, rect.h
    if aspect:
        h = max(1, round(w / aspect))
    max_w, max_h = monitor.rect.right - start.x, monitor.rect.bottom - start.y
    if aspect and h > max_h:
        h = max_h
        w = round(h * aspect)
    return clamp_into(Rect(start.x, start.y, min(w, max_w), min(h, max_h)), monitor.rect)


def slot_scene_rect(slot: Slot, monitors: list[MonitorInfo]) -> Rect | None:
    """The slot in virtual-screen coordinates, or None if its monitor is not connected."""
    mon = next((m for m in monitors if m.id == slot.monitor_id), None)
    return slot.rect.offset(mon.rect.x, mon.rect.y) if mon else None


def place_slot(slot: Slot, monitor: MonitorInfo, scene: Rect) -> None:
    slot.monitor_id = monitor.id
    slot.rect = scene.offset(-monitor.rect.x, -monitor.rect.y)


def add_slot(layout: Layout, monitor: MonitorInfo) -> int:
    """Append a quarter-size slot near the monitor's top-left (cascading); returns its index."""
    w, h = max(MIN_SIZE, monitor.rect.w // 4), max(MIN_SIZE, monitor.rect.h // 4)
    k = sum(1 for s in layout.slots if s.monitor_id == monitor.id)
    off = (k * 40) % max(1, min(monitor.rect.w - w, monitor.rect.h - h) + 1)
    layout.slots.append(Slot(monitor.id, Rect(off, off, w, h), is_main=not layout.slots))
    return len(layout.slots) - 1


def set_main(layout: Layout, index: int) -> None:
    for i, slot in enumerate(layout.slots):
        slot.is_main = i == index


def delete_slot(layout: Layout, index: int) -> None:
    if len(layout.slots) <= 1:
        raise ValueError("A layout needs at least one slot.")
    was_main = layout.slots[index].is_main
    del layout.slots[index]
    if was_main:
        layout.slots[0].is_main = True
```

Append to `kingdomwindows/model/presets.py`:
```python
PRESETS = {
    "main_plus_strip": "Main + strip of small slots",
    "grid": "Grid (first cell is main)",
    "main_plus_grid": "Main on one monitor + grid on another",
    "grid_across_all": "Grid across all monitors",
}


def build_preset(kind: str, monitors: list[MonitorInfo], *, monitor: int = 0, second_monitor: int = 1,
                 side: str = "bottom", n: int = 4, strip_fraction: float = 0.25,
                 cols: int = 2, rows: int = 2) -> Layout:
    """Build a preset from UI parameters (monitor arguments are indexes into `monitors`)."""
    if not monitors:
        raise ValueError("No monitors found.")

    def pick(i: int) -> MonitorInfo:
        if not 0 <= i < len(monitors):
            raise ValueError(f"Monitor {i + 1} is not connected.")
        return monitors[i]

    if kind == "main_plus_strip":
        return main_plus_strip(pick(monitor), side, n, strip_fraction)
    if kind == "grid":
        return grid(pick(monitor), cols, rows)
    if kind == "main_plus_grid":
        if monitor == second_monitor:
            raise ValueError("Choose two different monitors.")
        return main_plus_grid(pick(monitor), pick(second_monitor), cols, rows)
    if kind == "grid_across_all":
        return grid_across_all(monitors, cols, rows)
    raise ValueError(f"Unknown preset {kind!r}.")
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_editing.py -q`
Expected: 10 passed. Then run `.venv\Scripts\python -m pytest -q`: all pass.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/model/editing.py kingdomwindows/model/presets.py tests/test_editing.py
git commit -m "feat: pure layout-editing geometry (snap, clamp, aspect, move/resize) and preset dispatch"
```

---

### Task 5: ProfileLibrary (profile file management)

**Files:**
- Create: `kingdomwindows/profiles.py`
- Modify: `kingdomwindows/storage.py` (add `delete_profile`)
- Modify: `kingdomwindows/model/profile.py` (add `new_profile`)
- Test: `tests/test_profiles.py`

**Interfaces:**
- Consumes: `Store` (`load_or_create_profiles`, `save_profile`, `profile_path`), `Profile` and `MonitorInfo`.
- Produces:
  - `Store.delete_profile(name: str) -> None`, which does nothing if the file is missing.
  - `new_profile(name: str, monitors: list[MonitorInfo]) -> Profile`: matches `game.exe`, has 4 clients, and uses a main + 3-slot bottom strip on the primary monitor.
  - `ProfileLibrary(store, monitors: Callable[[], list[MonitorInfo]])` with:
    - `load() -> list[str]`: warnings; duplicate names across files keep only the first
    - `names() -> list[str]`
    - `has(name) -> bool` (case-insensitive)
    - `get(name) -> Profile`: a deep copy; raises `ValueError` if unknown
    - `name_problem(name, ignore=None) -> str | None`
    - `unique_name(base) -> str`
    - `save(profile, original_name=None) -> None`: validates, writes, renames (deletes the old file) or appends; raises `ValueError`
    - `create() -> str`
    - `duplicate(name) -> str`
    - `delete(name) -> None`: raises `ValueError` for the last profile

- [ ] **Step 1: Write the failing tests**

`tests/test_profiles.py`:
```python
import json

import pytest

from kingdomwindows.profiles import ProfileLibrary
from kingdomwindows.storage import Store
from support import M1


def make_library(tmp_path):
    store = Store(tmp_path)
    store.ensure()
    lib = ProfileLibrary(store, lambda: [M1])
    assert lib.load() == []
    return store, lib


def test_first_run_creates_defaults_then_loads_in_file_order(tmp_path):
    store, lib = make_library(tmp_path)
    assert lib.names() == ["World of Warcraft", "EverQuest", "EVE Online"]
    again = ProfileLibrary(store, lambda: [M1])
    assert again.load() == []
    assert again.names() == ["EVE Online", "EverQuest", "World of Warcraft"]


def test_get_returns_an_independent_copy(tmp_path):
    _, lib = make_library(tmp_path)
    p = lib.get("everquest")                      # case-insensitive lookup
    p.clients.clear()
    assert len(lib.get("EverQuest").clients) == 6
    with pytest.raises(ValueError):
        lib.get("Nope")


def test_create_and_duplicate_pick_unique_names(tmp_path):
    store, lib = make_library(tmp_path)
    assert lib.create() == "New profile"
    assert lib.create() == "New profile 2"
    new = lib.get("New profile")
    assert new.match.process_names == ["game.exe"] and len(new.clients) == 4
    assert lib.duplicate("EverQuest") == "EverQuest copy"
    assert len(lib.get("EverQuest copy").clients) == 6
    assert (tmp_path / "profiles" / "EverQuest copy.json").exists()


def test_save_renames_file_in_place(tmp_path):
    _, lib = make_library(tmp_path)
    p = lib.get("EverQuest")
    p.name = "EQ box"
    lib.save(p, "EverQuest")
    assert lib.names() == ["World of Warcraft", "EQ box", "EVE Online"]
    assert not (tmp_path / "profiles" / "EverQuest.json").exists()
    data = json.loads((tmp_path / "profiles" / "EQ box.json").read_text(encoding="utf-8"))
    assert data["name"] == "EQ box"


def test_name_problems(tmp_path):
    _, lib = make_library(tmp_path)
    p = lib.get("EverQuest")
    p.name = "world of warcraft"
    with pytest.raises(ValueError, match="already exists"):
        lib.save(p, "EverQuest")
    p.name = "A_B"
    lib.save(p)                                   # saved as a new profile
    q = lib.get("EverQuest")
    q.name = "A/B"                                # same file name as "A_B"
    with pytest.raises(ValueError, match="same file"):
        lib.save(q, "EverQuest")
    assert lib.name_problem("  ") == "The profile name is empty."
    assert lib.name_problem(" padded") == "The profile name can't start or end with a space."
    assert lib.name_problem("EverQuest", ignore="EverQuest") is None


def test_save_rejects_invalid_profile(tmp_path):
    _, lib = make_library(tmp_path)
    p = lib.get("EverQuest")
    p.clients = []
    with pytest.raises(ValueError, match="at least one client"):
        lib.save(p, "EverQuest")


def test_delete_removes_file_but_never_the_last_profile(tmp_path):
    _, lib = make_library(tmp_path)
    lib.delete("EverQuest")
    assert not (tmp_path / "profiles" / "EverQuest.json").exists()
    lib.delete("EVE Online")
    with pytest.raises(ValueError, match="last profile"):
        lib.delete("World of Warcraft")


def test_duplicate_names_across_files_keep_the_first(tmp_path):
    store, lib = make_library(tmp_path)
    src = tmp_path / "profiles" / "World of Warcraft.json"
    (tmp_path / "profiles" / "Zz copy.json").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    again = ProfileLibrary(store, lambda: [M1])
    warnings = again.load()
    assert again.names().count("World of Warcraft") == 1
    assert len(warnings) == 1 and "more than one file" in warnings[0]
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_profiles.py -q`
Expected: `ModuleNotFoundError: No module named 'kingdomwindows.profiles'`

- [ ] **Step 3: Implement**

Add to `kingdomwindows/storage.py`, in `Store`, after `save_settings`:
```python
    def delete_profile(self, name: str) -> None:
        self.profile_path(name).unlink(missing_ok=True)
```

Add to `kingdomwindows/model/profile.py`, after `_clients`:
```python
def new_profile(name: str, monitors: list[MonitorInfo]) -> Profile:
    """Starting point for a profile made in Settings: edit the match rule and clients from here."""
    primary = next((m for m in monitors if m.primary), monitors[0])
    return Profile(name, MatchRule(["game.exe"]), _clients(4),
                   presets.main_plus_strip(primary, "bottom", 3, 0.25))
```

`kingdomwindows/profiles.py`:
```python
"""ProfileLibrary: the profiles in memory plus their JSON files (create, rename, delete...)."""
from __future__ import annotations

import copy
from typing import Callable

from .model.geometry import MonitorInfo
from .model.profile import Profile, new_profile
from .storage import Store


class ProfileLibrary:
    def __init__(self, store: Store, monitors: Callable[[], list[MonitorInfo]]):
        self.store = store
        self._monitors = monitors
        self._profiles: list[Profile] = []

    # ---- reading ----------------------------------------------------------
    def load(self) -> list[str]:
        profiles, warnings = self.store.load_or_create_profiles(self._monitors())
        self._profiles = []
        for p in profiles:
            if self._index(p.name) >= 0:
                warnings.append(f"Profile name {p.name!r} is used by more than one file; "
                                "only the first one was loaded.")
            else:
                self._profiles.append(p)
        return warnings

    def names(self) -> list[str]:
        return [p.name for p in self._profiles]

    def _index(self, name: str) -> int:
        key = name.casefold()
        return next((i for i, p in enumerate(self._profiles) if p.name.casefold() == key), -1)

    def has(self, name: str) -> bool:
        return self._index(name) >= 0

    def get(self, name: str) -> Profile:
        i = self._index(name)
        if i < 0:
            raise ValueError(f"There is no profile named {name!r}.")
        return copy.deepcopy(self._profiles[i])

    # ---- naming -----------------------------------------------------------
    def name_problem(self, name: str, ignore: str | None = None) -> str | None:
        """Why `name` can't be used (None if it can). `ignore` is the profile being renamed."""
        if not name.strip():
            return "The profile name is empty."
        if name != name.strip():
            return "The profile name can't start or end with a space."
        file_key = self.store.profile_path(name).name.casefold()
        for p in self._profiles:
            if ignore is not None and p.name == ignore:
                continue
            if p.name.casefold() == name.casefold():
                return f"A profile named {p.name!r} already exists."
            if self.store.profile_path(p.name).name.casefold() == file_key:
                return f"{name!r} would be saved to the same file as {p.name!r}."
        return None

    def unique_name(self, base: str) -> str:
        name, n = base, 2
        while self.name_problem(name) is not None:
            name = f"{base} {n}"
            n += 1
        return name

    # ---- writing ----------------------------------------------------------
    def save(self, profile: Profile, original_name: str | None = None) -> None:
        """Validate and write `profile`. If `original_name` names an existing profile, that one is
        replaced (renamed if the name changed); otherwise `profile` is added."""
        profile.validate()
        i = self._index(original_name if original_name is not None else profile.name)
        problem = self.name_problem(profile.name, ignore=self._profiles[i].name if i >= 0 else None)
        if problem:
            raise ValueError(problem)
        stored = copy.deepcopy(profile)
        self.store.save_profile(stored)
        if i < 0:
            self._profiles.append(stored)
            return
        old_name = self._profiles[i].name
        if self.store.profile_path(old_name) != self.store.profile_path(stored.name):
            self.store.delete_profile(old_name)
        self._profiles[i] = stored

    def create(self) -> str:
        p = new_profile(self.unique_name("New profile"), self._monitors())
        self.save(p)
        return p.name

    def duplicate(self, name: str) -> str:
        p = self.get(name)
        p.name = self.unique_name(f"{p.name} copy")
        self.save(p)
        return p.name

    def delete(self, name: str) -> None:
        i = self._index(name)
        if i < 0:
            raise ValueError(f"There is no profile named {name!r}.")
        if len(self._profiles) == 1:
            raise ValueError("The last profile can't be deleted.")
        self.store.delete_profile(self._profiles[i].name)
        del self._profiles[i]
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_profiles.py -q`
Expected: 8 passed. Then run `.venv\Scripts\python -m pytest -q`: all pass.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/profiles.py kingdomwindows/storage.py kingdomwindows/model/profile.py tests/test_profiles.py
git commit -m "feat: ProfileLibrary with create/duplicate/rename/delete and name/file collision checks"
```

---

### Task 6: KingdomService (Qt-free app logic)

**Files:**
- Create: `kingdomwindows/service.py`
- Modify: `tests/support.py` (add `build_service`)
- Test: `tests/test_service.py`

**Interfaces:**
- Consumes:
  - `ProfileLibrary` (Task 5)
  - `Runtime`: `load`, `update_layout`, `client_status`, `unplaced_windows`, `assign`, `hotkey_failures`, `suspend_hotkeys` and `resume_hotkeys` (Task 3)
  - `Store.save_settings`, `Settings`, `EventBus` and `PROFILES_CHANGED` (Task 1)
- Produces: `KingdomService(store, library, runtime, settings, bus)` with:
  - `active_name: str` (a property; `""` if none is active)
  - `names()` and `get(name)` (a copy)
  - `start() -> tuple[list[str], list[str]]` and `reload() -> tuple[list[str], list[str]]`, each returning (load warnings, hotkey failures)
  - `switch(name) -> list[str]`: case-insensitive; an unknown name means the first profile; saves `settings.last_profile`
  - `create() -> str`, `duplicate(name) -> str` and `delete(name) -> list[str]`
  - `save(draft, original_name) -> list[str]`: for the active profile, a layout-only change is applied in place (same session); anything else reloads it
  - `apply(draft, original_name) -> list[str]`: save, then make the profile active
  - pass-throughs: `client_status()`, `unplaced_windows()`, `assign(number, hwnd)`, `hotkey_failures()`, `suspend_hotkeys()` and `resume_hotkeys()`
  - every change of the list or the active profile emits `PROFILES_CHANGED(names=..., active=...)`
- Also produces the test helper `support.build_service(tmp_path, monitors=None, deny=())`, which returns a `SimpleNamespace` with `fake, bus, reg, store, library, runtime, settings, service`. Later UI tasks use it.

- [ ] **Step 1: Write the failing tests**

Append to `tests/support.py`:
```python
def build_service(tmp_path, monitors=None, deny=()):
    """A real KingdomService on a temp Store, with FakeWin32 + FakeRegistrar (not started)."""
    from fakes import FakeRegistrar, FakeWin32
    from kingdomwindows.engine.events import EventBus
    from kingdomwindows.model.settings import Settings
    from kingdomwindows.profiles import ProfileLibrary
    from kingdomwindows.runtime import Runtime
    from kingdomwindows.service import KingdomService
    from kingdomwindows.storage import Store

    fake, bus, reg = FakeWin32(monitors), EventBus(), FakeRegistrar(deny)
    store = Store(tmp_path)
    store.ensure()
    library = ProfileLibrary(store, fake.monitors)
    runtime = Runtime(fake, bus, lambda spec: 4242, registrar=reg, clock=lambda: 0.0)
    settings = Settings()
    service = KingdomService(store, library, runtime, settings, bus)
    return SimpleNamespace(fake=fake, bus=bus, reg=reg, store=store, library=library,
                           runtime=runtime, settings=settings, service=service)
```

`tests/test_service.py`:
```python
from kingdomwindows.engine.events import PROFILES_CHANGED
from kingdomwindows.model import presets
from kingdomwindows.model.geometry import Rect
from kingdomwindows.model.hotkey import MOD_CONTROL
from support import M1, Recorder, build_service


def started(tmp_path, **kw):
    s = build_service(tmp_path, **kw)
    s.fake.add(101)
    s.rec = Recorder(s.bus, PROFILES_CHANGED)
    assert s.service.start() == ([], [])
    return s


def test_start_activates_first_profile_and_remembers_it(tmp_path):
    s = started(tmp_path)
    assert s.service.active_name == "World of Warcraft"
    assert s.store.load_settings()[0].last_profile == "World of Warcraft"
    assert s.rec.events[-1] == (PROFILES_CHANGED, {
        "names": ["World of Warcraft", "EverQuest", "EVE Online"], "active": "World of Warcraft"})
    assert s.runtime.session.clients[0].hwnd == 101


def test_switch_is_case_insensitive_and_falls_back_to_first(tmp_path):
    s = started(tmp_path)
    s.service.switch("everquest")
    assert s.service.active_name == "EverQuest"
    s.service.switch("no such profile")
    assert s.service.active_name == "World of Warcraft"


def test_save_inactive_profile_does_not_touch_runtime(tmp_path):
    s = started(tmp_path)
    session = s.runtime.session
    draft = s.service.get("EverQuest")
    draft.clients[0].name = "Tank"
    assert s.service.save(draft, "EverQuest") == []
    assert s.runtime.session is session
    assert s.library.get("EverQuest").clients[0].name == "Tank"


def test_save_active_layout_only_updates_in_place(tmp_path):
    s = started(tmp_path)
    session = s.runtime.session
    draft = s.service.get("World of Warcraft")
    draft.layout = presets.grid(M1, 2, 1)
    assert s.service.save(draft, "World of Warcraft") == []
    assert s.runtime.session is session
    assert s.fake.windows[101].rect == Rect(0, 0, 1280, 1440)
    assert s.library.get("World of Warcraft").layout == draft.layout


def test_save_active_other_change_reloads_profile(tmp_path):
    s = started(tmp_path)
    session = s.runtime.session
    draft = s.service.get("World of Warcraft")
    draft.clients[0].name = "Tank"
    s.service.save(draft, "World of Warcraft")
    assert s.runtime.session is not session
    assert s.fake.windows[101].title == "World of Warcraft - Tank"


def test_renaming_active_profile_keeps_it_active(tmp_path):
    s = started(tmp_path)
    draft = s.service.get("World of Warcraft")
    draft.name = "WoW 5-box"
    s.service.save(draft, "World of Warcraft")
    assert s.service.active_name == "WoW 5-box"
    assert s.settings.last_profile == "WoW 5-box"
    assert s.fake.windows[101].title == "WoW 5-box - Client 1"


def test_apply_makes_profile_active(tmp_path):
    s = started(tmp_path)
    draft = s.service.get("EverQuest")
    s.service.apply(draft, "EverQuest")
    assert s.service.active_name == "EverQuest"


def test_create_duplicate_delete(tmp_path):
    s = started(tmp_path)
    assert s.service.create() == "New profile"
    assert s.service.duplicate("EverQuest") == "EverQuest copy"
    assert s.rec.events[-1][1]["names"][-1] == "EverQuest copy"
    s.service.delete("EverQuest")                      # inactive: active profile unchanged
    assert s.service.active_name == "World of Warcraft"
    s.service.delete("World of Warcraft")              # active: switch to the first remaining
    assert s.service.active_name == s.service.names()[0] == "EVE Online"


def test_runtime_passthroughs(tmp_path):
    s = started(tmp_path, deny={(MOD_CONTROL, 0x71)})
    assert [st.running for st in s.service.client_status()][:2] == [True, False]
    assert s.service.unplaced_windows() == []
    assert s.service.hotkey_failures() == {"client:2": "already used by another program"}
    assert s.service.assign(1, 101) is None
    s.service.suspend_hotkeys()
    assert s.reg.registered == {}
    s.service.resume_hotkeys()
    assert len(s.reg.registered) == 7                  # 5 clients + 3 actions - 1 denied
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_service.py -q`
Expected: `ModuleNotFoundError: No module named 'kingdomwindows.service'`

- [ ] **Step 3: Implement**

`kingdomwindows/service.py`:
```python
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
        failures = self.runtime.load(self.library.get(target))
        self.settings.last_profile = target
        self.store.save_settings(self.settings)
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
        was_active = name == self.active_name
        self.library.delete(name)
        if was_active:
            return self.switch(self.library.names()[0])
        self._changed()
        return []

    def save(self, draft: Profile, original_name: str) -> list[str]:
        """Save a profile edited in Settings. If it is the active profile, the change takes effect
        now: a layout-only change re-arranges in place, anything else reloads the profile."""
        was_active = bool(original_name) and original_name == self.active_name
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
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_service.py -q`
Expected: 9 passed. Then run `.venv\Scripts\python -m pytest -q`: all pass.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/service.py tests/support.py tests/test_service.py
git commit -m "feat: KingdomService for profile management and activation"
```

---

### Task 7: HotkeyEdit (hotkey capture widget)

**Files:**
- Create: `kingdomwindows/ui/hotkey_edit.py`
- Test: `tests/test_hotkey_edit.py`

**Interfaces:**
- Consumes: `vk_name`, `format_hotkey`, `MODIFIER_VKS` and the `MOD_*` constants (Task 2).
- Produces:
  - `event_to_hotkey(key: int, modifiers, native_vk: int) -> tuple[int, int] | None`, returning (mods, vk). It prefers the native virtual key, which is layout-independent, and falls back to mapping the Qt key code.
  - `HotkeyEdit(QLineEdit)` with:
    - signals `hotkeyChanged(str)`, `captureStarted()` and `captureEnded()` (the last two on focus in/out)
    - `hotkey() -> str` and `set_hotkey(text)` (`set_hotkey` does not emit)
    - Backspace/Delete without modifiers clears the hotkey (emits `""`)
    - Escape leaves the box
    - a key press with no modifier is ignored
    - Tab is captured, not used for focus navigation

- [ ] **Step 1: Write the failing tests**

`tests/test_hotkey_edit.py`:
```python
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFocusEvent, QKeyEvent
from PySide6.QtWidgets import QApplication

from kingdomwindows.model.hotkey import MOD_ALT, MOD_CONTROL
from kingdomwindows.ui.hotkey_edit import HotkeyEdit, event_to_hotkey

K, M = Qt.Key, Qt.KeyboardModifier


def press(widget, key, mods=M.NoModifier, vk=0):
    QApplication.sendEvent(widget, QKeyEvent(QEvent.Type.KeyPress, key, mods, 0, vk, 0))


def test_event_to_hotkey_prefers_native_virtual_key():
    assert event_to_hotkey(K.Key_F1.value, M.ControlModifier, 0x70) == (MOD_CONTROL, 0x70)
    assert event_to_hotkey(K.Key_A.value, M.ControlModifier | M.AltModifier, 0) == \
        (MOD_CONTROL | MOD_ALT, 0x41)
    assert event_to_hotkey(K.Key_5.value, M.ControlModifier | M.KeypadModifier, 0) == (MOD_CONTROL, 0x65)
    assert event_to_hotkey(K.Key_Control.value, M.ControlModifier, 0x11) is None
    assert event_to_hotkey(K.Key_Less.value, M.ControlModifier, 0xE2) is None


def test_capture_sets_text_and_emits(qtbot):
    edit = HotkeyEdit("Ctrl+F1")
    qtbot.addWidget(edit)
    got = []
    edit.hotkeyChanged.connect(got.append)
    press(edit, K.Key_F5, M.ControlModifier | M.ShiftModifier, 0x74)
    assert edit.hotkey() == "Ctrl+Shift+F5" and got == ["Ctrl+Shift+F5"]
    press(edit, K.Key_Tab, M.ControlModifier, 0x09)       # Tab is captured, not focus navigation
    assert edit.hotkey() == "Ctrl+Tab"


def test_ignores_lone_modifiers_and_unmodified_keys(qtbot):
    edit = HotkeyEdit("Ctrl+F1")
    qtbot.addWidget(edit)
    press(edit, K.Key_Control, M.ControlModifier, 0x11)
    press(edit, K.Key_A, M.NoModifier, 0x41)
    assert edit.hotkey() == "Ctrl+F1"


def test_backspace_clears_and_escape_keeps(qtbot):
    edit = HotkeyEdit("Ctrl+F1")
    qtbot.addWidget(edit)
    got = []
    edit.hotkeyChanged.connect(got.append)
    press(edit, K.Key_Backspace)
    assert edit.hotkey() == "" and got == [""]
    edit.set_hotkey("Ctrl+F2")
    press(edit, K.Key_Escape)
    assert edit.hotkey() == "Ctrl+F2" and got == [""]


def test_focus_in_and_out_signal_capture(qtbot):
    edit = HotkeyEdit()
    qtbot.addWidget(edit)
    events = []
    edit.captureStarted.connect(lambda: events.append("start"))
    edit.captureEnded.connect(lambda: events.append("end"))
    QApplication.sendEvent(edit, QFocusEvent(QEvent.Type.FocusIn))
    QApplication.sendEvent(edit, QFocusEvent(QEvent.Type.FocusOut))
    assert events == ["start", "end"]
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_hotkey_edit.py -q`
Expected: `ModuleNotFoundError: No module named 'kingdomwindows.ui.hotkey_edit'`

- [ ] **Step 3: Implement**

`kingdomwindows/ui/hotkey_edit.py`:
```python
"""HotkeyEdit: a read-only line edit that captures a key combination as a hotkey string."""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import QLineEdit

from ..model.hotkey import MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MODIFIER_VKS, format_hotkey, vk_name

_KM = Qt.KeyboardModifier
_ANY_MOD = _KM.ControlModifier | _KM.AltModifier | _KM.ShiftModifier | _KM.MetaModifier
_QT_MODS = ((_KM.ControlModifier, MOD_CONTROL), (_KM.AltModifier, MOD_ALT),
            (_KM.ShiftModifier, MOD_SHIFT), (_KM.MetaModifier, MOD_WIN))
_K = Qt.Key
_QT_KEYS = {k.value: vk for k, vk in (
    (_K.Key_Left, 0x25), (_K.Key_Up, 0x26), (_K.Key_Right, 0x27), (_K.Key_Down, 0x28),
    (_K.Key_Tab, 0x09), (_K.Key_Pause, 0x13), (_K.Key_Home, 0x24), (_K.Key_End, 0x23),
    (_K.Key_PageUp, 0x21), (_K.Key_PageDown, 0x22), (_K.Key_Insert, 0x2D), (_K.Key_Delete, 0x2E),
    (_K.Key_Space, 0x20), (_K.Key_QuoteLeft, 0xC0), (_K.Key_Escape, 0x1B), (_K.Key_Return, 0x0D),
    (_K.Key_Enter, 0x0D), (_K.Key_Backspace, 0x08),
)}


def _qt_to_vk(key: int, modifiers) -> int | None:
    if key in _QT_KEYS:
        return _QT_KEYS[key]
    f1 = _K.Key_F1.value
    if f1 <= key < f1 + 24:
        return 0x70 + (key - f1)
    if _K.Key_0.value <= key <= _K.Key_9.value:
        digit = key - _K.Key_0.value
        return 0x60 + digit if modifiers & _KM.KeypadModifier else 0x30 + digit
    if _K.Key_A.value <= key <= _K.Key_Z.value:
        return key
    return None


def event_to_hotkey(key: int, modifiers, native_vk: int) -> tuple[int, int] | None:
    """(Win32 modifier flags, virtual key) for a key press; None for a lone modifier or unknown key."""
    vk = native_vk if native_vk and vk_name(native_vk) is not None else _qt_to_vk(key, modifiers)
    if vk is None or vk in MODIFIER_VKS or vk_name(vk) is None:
        return None   # lone modifier, or a key a hotkey string cannot name
    mods = 0
    for qt_mod, flag in _QT_MODS:
        if modifiers & qt_mod:
            mods |= flag
    return mods, vk


class HotkeyEdit(QLineEdit):
    hotkeyChanged = Signal(str)
    captureStarted = Signal()
    captureEnded = Signal()

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setPlaceholderText("Click, then press keys")
        self.setText(text)

    def hotkey(self) -> str:
        return self.text()

    def set_hotkey(self, text: str) -> None:
        self.setText(text)

    def event(self, e) -> bool:
        if e.type() == QEvent.Type.ShortcutOverride:
            e.accept()                 # keep application shortcuts from eating the combination
            return True
        if e.type() == QEvent.Type.KeyPress:
            self.keyPressEvent(e)      # includes Tab: no focus change while capturing
            return True
        return super().event(e)

    def keyPressEvent(self, e) -> None:
        mods = e.modifiers()
        plain = not (mods & _ANY_MOD)
        if plain and e.key() == _K.Key_Escape:
            self.clearFocus()
            return
        if plain and e.key() in (_K.Key_Backspace, _K.Key_Delete):
            self._set("")
            return
        got = event_to_hotkey(e.key(), mods, e.nativeVirtualKey())
        if got is None or got[0] == 0:
            return                     # a hotkey needs at least one modifier
        self._set(format_hotkey(*got))

    def _set(self, text: str) -> None:
        if text != self.text():
            self.setText(text)
            self.hotkeyChanged.emit(text)

    def focusInEvent(self, e) -> None:
        super().focusInEvent(e)
        self.captureStarted.emit()

    def focusOutEvent(self, e) -> None:
        super().focusOutEvent(e)
        self.captureEnded.emit()
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_hotkey_edit.py -q`
Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/ui/hotkey_edit.py tests/test_hotkey_edit.py
git commit -m "feat: HotkeyEdit captures key combinations as hotkey strings"
```

---

### Task 8: WindowPicker (click a window to assign it)

**Files:**
- Create: `kingdomwindows/ui/window_picker.py`
- Test: `tests/test_window_picker.py`

**Interfaces:**
- Consumes: the `WinAPI` read-only methods `mouse_buttons_down()`, `cursor_pos()` and `window_at(x, y)`, which returns a top-level hwnd.
- Produces: `WindowPicker(api, ignore=lambda hwnd: False, timeout_ms=15000, parent=None)`, a `QObject`, with:
  - signals `picked(int)` and `cancelled()`
  - `start()`, `cancel()` and `active: bool`
  - behavior:
    - if a mouse button is already held at `start()` (the click on the Assign button), it waits for that button to be released first
    - the window under the cursor at button press is reported at button release
    - windows for which `ignore(hwnd)` is true, such as our own Settings window, are never picked
    - it cancels itself after `timeout_ms`

- [ ] **Step 1: Write the failing tests**

`tests/test_window_picker.py`:
```python
from fakes import FakeWin32
from kingdomwindows.model.geometry import Rect
from kingdomwindows.ui.window_picker import WindowPicker


def make(**kw):
    fake = FakeWin32()
    fake.add(101, rect=Rect(0, 0, 500, 500))
    fake.add(202, rect=Rect(600, 0, 500, 500))
    return fake, WindowPicker(fake, **kw)


def click(qtbot, fake, x, y):
    fake.cursor = (x, y)
    fake.buttons = True
    qtbot.wait(100)
    fake.buttons = False


def test_picks_window_under_click(qtbot):
    fake, picker = make()
    picker.start()
    assert picker.active
    with qtbot.waitSignal(picker.picked, timeout=2000) as blocker:
        click(qtbot, fake, 700, 100)
    assert blocker.args == [202] and not picker.active


def test_waits_for_the_assign_click_to_be_released_first(qtbot):
    fake, picker = make()
    fake.cursor, fake.buttons = (100, 100), True       # still holding the click on "Assign"
    picker.start()
    qtbot.wait(100)
    fake.buttons = False
    qtbot.wait(100)
    assert picker.active                                # releasing that click picks nothing
    with qtbot.waitSignal(picker.picked, timeout=2000) as blocker:
        click(qtbot, fake, 700, 100)
    assert blocker.args == [202]


def test_ignored_windows_are_not_picked(qtbot):
    fake, picker = make(ignore=lambda hwnd: hwnd == 101)
    picker.start()
    click(qtbot, fake, 100, 100)
    qtbot.wait(100)
    assert picker.active
    with qtbot.waitSignal(picker.picked, timeout=2000) as blocker:
        click(qtbot, fake, 700, 100)
    assert blocker.args == [202]


def test_cancel_and_timeout(qtbot):
    fake, picker = make()
    picker.start()
    with qtbot.waitSignal(picker.cancelled, timeout=1000):
        picker.cancel()
    assert not picker.active
    fast = WindowPicker(fake, timeout_ms=100)
    with qtbot.waitSignal(fast.cancelled, timeout=2000):
        fast.start()
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_window_picker.py -q`
Expected: `ModuleNotFoundError: No module named 'kingdomwindows.ui.window_picker'`

- [ ] **Step 3: Implement**

`kingdomwindows/ui/window_picker.py`:
```python
"""WindowPicker: wait for the user to click a window (used by "Assign window…")."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QTimer, Signal

from ..engine.ports import WinAPI


class WindowPicker(QObject):
    picked = Signal(int)
    cancelled = Signal()
    POLL_MS = 30

    def __init__(self, api: WinAPI, ignore: Callable[[int], bool] = lambda hwnd: False,
                 timeout_ms: int = 15000, parent=None):
        super().__init__(parent)
        self.api = api
        self.ignore = ignore
        self.timeout_ms = timeout_ms
        self._timer = QTimer(self)
        self._timer.setInterval(self.POLL_MS)
        self._timer.timeout.connect(self._tick)
        self._elapsed = 0
        self._armed = False
        self._pressed_on = 0

    @property
    def active(self) -> bool:
        return self._timer.isActive()

    def start(self) -> None:
        self._elapsed = 0
        self._pressed_on = 0
        self._armed = not self.api.mouse_buttons_down()   # the click on "Assign" may still be held
        self._timer.start()

    def cancel(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self.cancelled.emit()

    def _tick(self) -> None:
        self._elapsed += self.POLL_MS
        if self._elapsed > self.timeout_ms:
            self.cancel()
            return
        down = self.api.mouse_buttons_down()
        if not self._armed:
            self._armed = not down
            return
        if down and not self._pressed_on:
            hwnd = self.api.window_at(*self.api.cursor_pos())
            if hwnd and not self.ignore(hwnd):
                self._pressed_on = hwnd
        elif not down and self._pressed_on:
            hwnd, self._pressed_on = self._pressed_on, 0
            self._timer.stop()
            self.picked.emit(hwnd)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_window_picker.py -q`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/ui/window_picker.py tests/test_window_picker.py
git commit -m "feat: WindowPicker waits for a click on a game window"
```

---

### Task 9: LayoutEditor and PresetDialog

**Files:**
- Create: `kingdomwindows/ui/preset_dialog.py`
- Create: `kingdomwindows/ui/layout_editor.py`
- Test: `tests/test_layout_editor.py`

**Interfaces:**
- Consumes: the `model/editing.py` functions and `PRESETS`/`build_preset`/`SIDES` (Task 4), plus `Layout`, `MonitorInfo` and `Rect`.
- Produces:
  - `PresetDialog(monitors, parent=None)`, a `QDialog`, with:
    - widgets `kind` (data = preset key), `monitor`, `second`, `side`, `n`, `fraction`, `cols`, `rows` and `error`
    - `result_layout: Layout | None`, set by `accept()` when valid
    - on an invalid choice, `accept()` shows the message in `error` and stays open
  - `LayoutEditor(QWidget)` with:
    - signal `changed()`
    - `set_layout(layout, monitors)`, `get_layout() -> Layout` (a copy), `slot(i)` and `item(i) -> SlotItem | None` (None for slots on missing monitors)
    - `selected: int` and `select(i)`
    - widgets `monitor_box`, `x_box`, `y_box`, `w_box`, `h_box`, `keep_aspect`, `main_btn`, `add_btn`, `del_btn`, `preset_btn` and `message`
    - methods `set_main()`, `add_slot()`, `delete_slot()`, `apply_preset(layout)`, `open_presets()` and `drag_slot(index, mode, start_rect, dx, dy)`
  - `SlotItem` with `scene_rect() -> Rect`, `in_handle(pos)` and the drag API `begin_drag(scene_pos)`, `drag_to(scene_pos)`, `end_drag()`, which the mouse events call. Note: the editor's method is `get_layout()` because `QWidget.layout()` already exists.

- [ ] **Step 1: Write the failing tests**

`tests/test_layout_editor.py`:
```python
from PySide6.QtCore import QPointF

from kingdomwindows.model import presets
from kingdomwindows.model.geometry import Rect
from kingdomwindows.model.presets import PRESETS
from kingdomwindows.ui.layout_editor import LayoutEditor
from kingdomwindows.ui.preset_dialog import PresetDialog
from support import M1, M2


def make(qtbot, layout=None, monitors=(M1, M2)):
    ed = LayoutEditor()
    qtbot.addWidget(ed)
    ed.set_layout(layout or presets.main_plus_strip(M1, "bottom", 2, 0.25), list(monitors))
    changes = []
    ed.changed.connect(lambda: changes.append(1))
    return ed, changes


def drag(item, start, end):
    item.begin_drag(QPointF(*start))
    item.drag_to(QPointF(*end))
    item.end_drag()


def test_set_layout_builds_items_and_selects_main(qtbot):
    ed, _ = make(qtbot)
    assert ed.selected == 0
    assert [ed.item(i).scene_rect() for i in range(3)] == [
        Rect(0, 0, 2560, 1080), Rect(0, 1080, 1280, 360), Rect(1280, 1080, 1280, 360)]
    assert (ed.w_box.value(), ed.h_box.value()) == (2560, 1080)
    assert not ed.main_btn.isEnabled()


def test_drag_moves_slot_to_other_monitor(qtbot):
    ed, changes = make(qtbot)
    drag(ed.item(2), (1500, 1200), (2800, 200))           # (+1300, -1000), away from the handle
    slot = ed.get_layout().slots[2]
    assert slot.monitor_id == M2.id and slot.rect == Rect(20, 80, 1280, 360)
    assert ed.selected == 2 and changes == [1]


def test_drag_snaps_to_neighbour_edge(qtbot):
    ed, _ = make(qtbot)
    drag(ed.item(2), (1500, 1200), (1494, 1200))           # 6 px left: snaps back to slot 2's left edge
    assert ed.get_layout().slots[2].rect == Rect(1280, 1080, 1280, 360)


def test_resize_handle_with_keep_aspect(qtbot):
    ed, _ = make(qtbot)
    ed.keep_aspect.setChecked(True)
    assert ed.item(2).in_handle(QPointF(2550, 1430))
    drag(ed.item(2), (2550, 1430), (2270, 1430))           # bottom-right handle, 280 px left
    assert ed.get_layout().slots[2].rect == Rect(1280, 1080, 640, 360)


def test_number_fields_update_the_layout(qtbot):
    ed, changes = make(qtbot)
    ed.select(1)
    ed.w_box.setValue(500)
    ed.w_box.editingFinished.emit()
    assert ed.get_layout().slots[1].rect == Rect(0, 1080, 500, 360)
    assert ed.item(1).scene_rect() == Rect(0, 1080, 500, 360) and changes == [1]
    ed.x_box.setValue(99999)
    ed.x_box.editingFinished.emit()                        # clamped inside the monitor
    assert ed.get_layout().slots[1].rect == Rect(2060, 1080, 500, 360)


def test_monitor_box_moves_slot_to_another_monitor(qtbot):
    ed, _ = make(qtbot)
    ed.select(1)
    ed.monitor_box.setCurrentIndex(1)
    ed.monitor_box.activated.emit(1)
    slot = ed.get_layout().slots[1]
    assert slot.monitor_id == M2.id and slot.rect == Rect(0, 720, 1280, 360)


def test_set_main_add_and_delete(qtbot):
    ed, changes = make(qtbot)
    ed.select(2)
    ed.set_main()
    assert [s.is_main for s in ed.get_layout().slots] == [False, False, True]
    ed.add_slot()
    lay = ed.get_layout()
    assert len(lay.slots) == 4 and ed.selected == 3 and lay.slots[3].monitor_id == M1.id
    ed.delete_slot()
    assert len(ed.get_layout().slots) == 3 and ed.selected == 2
    assert len(changes) == 3


def test_cannot_delete_the_last_slot(qtbot):
    ed, changes = make(qtbot, layout=presets.grid(M1, 1, 1))
    ed.delete_slot()
    assert len(ed.get_layout().slots) == 1
    assert "at least one slot" in ed.message.text() and changes == []


def test_slots_on_missing_monitors_are_kept_but_hidden(qtbot):
    ed, _ = make(qtbot, layout=presets.main_plus_grid(M1, M2, 2, 1), monitors=(M1,))
    assert ed.item(1) is None and ed.item(2) is None
    assert "2 slot(s)" in ed.message.text()
    assert len(ed.get_layout().slots) == 3


def test_apply_preset_replaces_layout(qtbot):
    ed, changes = make(qtbot)
    ed.apply_preset(presets.grid(M1, 2, 2))
    assert len(ed.get_layout().slots) == 4 and ed.item(3) is not None and changes == [1]


def test_preset_dialog_builds_layout_or_shows_error(qtbot):
    dlg = PresetDialog([M1, M2])
    qtbot.addWidget(dlg)
    dlg.kind.setCurrentIndex(list(PRESETS).index("grid"))
    dlg.cols.setValue(3)
    dlg.rows.setValue(1)
    dlg.accept()
    assert len(dlg.result_layout.slots) == 3
    bad = PresetDialog([M1])
    qtbot.addWidget(bad)
    bad.kind.setCurrentIndex(list(PRESETS).index("main_plus_grid"))
    bad.accept()
    assert bad.result_layout is None and "two different monitors" in bad.error.text()
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_layout_editor.py -q`
Expected: `ModuleNotFoundError: No module named 'kingdomwindows.ui.layout_editor'`

- [ ] **Step 3: Implement**

`kingdomwindows/ui/preset_dialog.py`:
```python
"""PresetDialog: pick a layout preset and its parameters."""
from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QLabel, QSpinBox, QVBoxLayout)

from ..model.geometry import MonitorInfo
from ..model.layout import Layout
from ..model.presets import PRESETS, SIDES, build_preset

_FIELDS = {
    "main_plus_strip": ("monitor", "side", "n", "fraction"),
    "grid": ("monitor", "cols", "rows"),
    "main_plus_grid": ("monitor", "second", "cols", "rows"),
    "grid_across_all": ("cols", "rows"),
}


def monitor_names(monitors: list[MonitorInfo]) -> list[str]:
    return [f"{i + 1}: {m.rect.w}×{m.rect.h}" + (" (primary)" if m.primary else "")
            for i, m in enumerate(monitors)]


class PresetDialog(QDialog):
    def __init__(self, monitors: list[MonitorInfo], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Layout presets")
        self.monitors = list(monitors)
        self.result_layout: Layout | None = None
        self.kind = QComboBox()
        for key, label in PRESETS.items():
            self.kind.addItem(label, key)
        names = monitor_names(self.monitors)
        self.monitor = QComboBox()
        self.monitor.addItems(names)
        self.second = QComboBox()
        self.second.addItems(names)
        self.second.setCurrentIndex(1 if len(self.monitors) > 1 else 0)
        self.side = QComboBox()
        self.side.addItems(list(SIDES))
        self.n = QSpinBox()
        self.n.setRange(1, 24)
        self.n.setValue(4)
        self.fraction = QDoubleSpinBox()
        self.fraction.setRange(0.05, 0.95)
        self.fraction.setSingleStep(0.05)
        self.fraction.setValue(0.25)
        self.cols = QSpinBox()
        self.cols.setRange(1, 12)
        self.cols.setValue(2)
        self.rows = QSpinBox()
        self.rows.setRange(1, 12)
        self.rows.setValue(2)
        self.error = QLabel()
        self.error.setStyleSheet("color: #d9534f")
        self.error.setWordWrap(True)

        self.form = QFormLayout()
        self.form.addRow("Preset", self.kind)
        self._rows = {
            "monitor": ("Monitor", self.monitor), "second": ("Grid monitor", self.second),
            "side": ("Strip side", self.side), "n": ("Small slots", self.n),
            "fraction": ("Strip size (fraction of monitor)", self.fraction),
            "cols": ("Columns", self.cols), "rows": ("Rows", self.rows),
        }
        for label, widget in self._rows.values():
            self.form.addRow(label, widget)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root = QVBoxLayout(self)
        root.addLayout(self.form)
        root.addWidget(self.error)
        root.addWidget(buttons)
        self.kind.currentIndexChanged.connect(self._update_fields)
        self._update_fields()

    def _update_fields(self) -> None:
        wanted = _FIELDS[self.kind.currentData()]
        for key, (_label, widget) in self._rows.items():
            self.form.setRowVisible(widget, key in wanted)

    def build(self) -> Layout:
        return build_preset(self.kind.currentData(), self.monitors,
                            monitor=self.monitor.currentIndex(), second_monitor=self.second.currentIndex(),
                            side=self.side.currentText(), n=self.n.value(),
                            strip_fraction=self.fraction.value(), cols=self.cols.value(),
                            rows=self.rows.value())

    def accept(self) -> None:
        try:
            layout = self.build()
            layout.validate()
        except ValueError as e:
            self.error.setText(str(e))
            return
        self.result_layout = layout
        super().accept()
```

`kingdomwindows/ui/layout_editor.py`:
```python
"""LayoutEditor: monitors drawn to scale, with draggable/resizable slots and number fields.

Scene units are physical pixels in virtual-screen coordinates, so the 8 px snap threshold is in
monitor pixels and no coordinate conversion is needed beyond the view's fit-to-window scaling."""
from __future__ import annotations

import copy

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QGraphicsRectItem, QGraphicsScene,
                               QGraphicsSimpleTextItem, QGraphicsView, QHBoxLayout, QLabel,
                               QPushButton, QSpinBox, QVBoxLayout, QWidget)

from ..model import editing
from ..model.geometry import MonitorInfo, Rect
from ..model.layout import Layout, Slot
from .preset_dialog import PresetDialog, monitor_names

SLOT_FILL = QColor(63, 169, 245, 90)
MAIN_FILL = QColor(255, 193, 7, 120)
SLOT_PEN = QColor("#3FA9F5")
SELECTED_PEN = QColor("#FFFFFF")
MONITOR_FILL = QColor(45, 45, 45)
MONITOR_PEN = QColor(130, 130, 130)
HANDLE_PX = 60          # resize handle size in scene (monitor) pixels


def _qrect(r: Rect) -> QRectF:
    return QRectF(r.x, r.y, r.w, r.h)


class SlotItem(QGraphicsRectItem):
    """One slot on the canvas. Its rect is in scene coordinates (the item's pos stays 0,0)."""

    def __init__(self, editor: "LayoutEditor", index: int, rect: Rect):
        super().__init__(_qrect(rect))
        self.editor = editor
        self.index = index
        self.setAcceptHoverEvents(True)
        self.setZValue(1)
        self._drag: tuple[str, QPointF, Rect] | None = None

    def scene_rect(self) -> Rect:
        r = self.rect()
        return Rect(round(r.x()), round(r.y()), round(r.width()), round(r.height()))

    def handle_size(self) -> float:
        r = self.rect()
        return min(HANDLE_PX, r.width() / 3, r.height() / 3)

    def in_handle(self, pos: QPointF) -> bool:
        r, size = self.rect(), self.handle_size()
        return pos.x() >= r.right() - size and pos.y() >= r.bottom() - size

    # Drag API: the mouse events call these; tests call them directly with scene positions.
    def begin_drag(self, scene_pos: QPointF) -> None:
        mode = "resize" if self.in_handle(scene_pos) else "move"
        self._drag = (mode, QPointF(scene_pos), self.scene_rect())
        self.editor.select(self.index)

    def drag_to(self, scene_pos: QPointF) -> None:
        if self._drag is None:
            return
        mode, start, rect = self._drag
        dx, dy = round(scene_pos.x() - start.x()), round(scene_pos.y() - start.y())
        self.editor.drag_slot(self.index, mode, rect, dx, dy)

    def end_drag(self) -> None:
        if self._drag is not None:
            self._drag = None
            self.editor.changed.emit()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.begin_drag(event.scenePos())
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        self.drag_to(event.scenePos())
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self.end_drag()
        event.accept()

    def hoverMoveEvent(self, event) -> None:
        self.setCursor(Qt.CursorShape.SizeFDiagCursor if self.in_handle(event.pos())
                       else Qt.CursorShape.SizeAllCursor)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        slot = self.editor.slot(self.index)
        r = self.rect()
        selected = self.index == self.editor.selected
        pen = QPen(SELECTED_PEN if selected else SLOT_PEN, 3 if selected else 2)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(MAIN_FILL if slot.is_main else SLOT_FILL)
        painter.drawRect(r)
        size = self.handle_size()
        painter.fillRect(QRectF(r.right() - size, r.bottom() - size, size, size), pen.color())
        font = QFont()
        font.setPixelSize(max(12, int(min(r.width(), r.height()) * 0.2)))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("white"))
        painter.drawText(r, Qt.AlignmentFlag.AlignCenter, "Main" if slot.is_main else str(self.index + 1))


class _FitView(QGraphicsView):
    def fit(self) -> None:
        if not self.sceneRect().isEmpty():
            self.fitInView(self.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.fit()


class LayoutEditor(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = Layout()
        self._monitors: list[MonitorInfo] = []
        self._items: list[SlotItem | None] = []
        self.selected = -1
        self.scene = QGraphicsScene(self)
        self.view = _FitView(self.scene)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setMinimumSize(480, 270)
        self.view.setBackgroundBrush(QColor(20, 20, 20))

        self.monitor_box = QComboBox()
        self.x_box, self.y_box, self.w_box, self.h_box = (QSpinBox() for _ in range(4))
        for box, low in ((self.x_box, 0), (self.y_box, 0), (self.w_box, 1), (self.h_box, 1)):
            box.setRange(low, 100_000)
            box.editingFinished.connect(self._fields_edited)
        self.keep_aspect = QCheckBox("Keep aspect ratio")
        self.main_btn = QPushButton("Set as main")
        self.add_btn = QPushButton("Add slot")
        self.del_btn = QPushButton("Delete slot")
        self.preset_btn = QPushButton("Presets…")
        self.message = QLabel()
        self.message.setStyleSheet("color: #d9534f")
        self.message.setWordWrap(True)

        fields = QHBoxLayout()
        fields.addWidget(QLabel("Monitor"))
        fields.addWidget(self.monitor_box, 1)
        for label, box in (("x", self.x_box), ("y", self.y_box), ("w", self.w_box), ("h", self.h_box)):
            fields.addWidget(QLabel(label))
            fields.addWidget(box)
        buttons = QHBoxLayout()
        for widget in (self.keep_aspect, self.main_btn, self.add_btn, self.del_btn):
            buttons.addWidget(widget)
        buttons.addStretch(1)
        buttons.addWidget(self.preset_btn)
        root = QVBoxLayout(self)
        root.addWidget(self.view, 1)
        root.addLayout(fields)
        root.addLayout(buttons)
        root.addWidget(self.message)

        self.monitor_box.activated.connect(self._monitor_chosen)
        self.main_btn.clicked.connect(self.set_main)
        self.add_btn.clicked.connect(self.add_slot)
        self.del_btn.clicked.connect(self.delete_slot)
        self.preset_btn.clicked.connect(self.open_presets)

    # ---- data -------------------------------------------------------------------
    def set_layout(self, layout: Layout, monitors: list[MonitorInfo]) -> None:
        self._layout = copy.deepcopy(layout)
        self._monitors = list(monitors)
        self.selected = next((i for i, s in enumerate(self._layout.slots) if s.is_main),
                             0 if self._layout.slots else -1)
        self._rebuild()

    def get_layout(self) -> Layout:
        return copy.deepcopy(self._layout)

    def slot(self, index: int) -> Slot:
        return self._layout.slots[index]

    def item(self, index: int) -> SlotItem | None:
        return self._items[index]

    def _monitor(self, monitor_id: str) -> MonitorInfo | None:
        return next((m for m in self._monitors if m.id == monitor_id), None)

    def _has_selection(self) -> bool:
        return 0 <= self.selected < len(self._items) and self._items[self.selected] is not None

    # ---- canvas -----------------------------------------------------------------
    def _rebuild(self) -> None:
        self.scene.clear()
        self._items = []
        bounds = QRectF()
        for i, m in enumerate(self._monitors):
            r = _qrect(m.rect)
            bounds = bounds.united(r)
            pen = QPen(MONITOR_PEN, 2)
            pen.setCosmetic(True)
            self.scene.addRect(r, pen, QBrush(MONITOR_FILL))
            label = QGraphicsSimpleTextItem(monitor_names(self._monitors)[i])
            font = QFont()
            font.setPixelSize(max(12, m.rect.h // 25))
            label.setFont(font)
            label.setBrush(QColor(170, 170, 170))
            label.setPos(m.rect.x + m.rect.w * 0.01, m.rect.y + m.rect.h * 0.01)
            self.scene.addItem(label)
        missing = 0
        for i, slot in enumerate(self._layout.slots):
            scene_rect = editing.slot_scene_rect(slot, self._monitors)
            if scene_rect is None:
                self._items.append(None)
                missing += 1
                continue
            item = SlotItem(self, i, scene_rect)
            self.scene.addItem(item)
            self._items.append(item)
        self.message.setText(f"{missing} slot(s) are on monitors that are not connected. They are kept "
                             "as they are but not shown." if missing else "")
        if not bounds.isEmpty():
            margin = max(bounds.width(), bounds.height()) * 0.02
            self.scene.setSceneRect(bounds.adjusted(-margin, -margin, margin, margin))
        self.monitor_box.clear()
        self.monitor_box.addItems(monitor_names(self._monitors))
        self.view.fit()
        self._sync_fields()

    def select(self, index: int) -> None:
        self.selected = index
        self._sync_fields()
        self.scene.update()

    def _others(self, index: int) -> list[Rect]:
        return [it.scene_rect() for i, it in enumerate(self._items) if it is not None and i != index]

    def drag_slot(self, index: int, mode: str, start: Rect, dx: int, dy: int) -> None:
        slot = self._layout.slots[index]
        if mode == "move":
            mon, rect = editing.move_slot(start, dx, dy, self._monitors, self._others(index))
        else:
            mon = self._monitor(slot.monitor_id)
            aspect = mon.rect.w / mon.rect.h if self.keep_aspect.isChecked() else None
            rect = editing.resize_slot(start, dx, dy, mon, self._others(index), aspect)
        editing.place_slot(slot, mon, rect)
        self._items[index].setRect(_qrect(rect))
        self._sync_fields()
        self.scene.update()

    # ---- number fields ----------------------------------------------------------
    def _sync_fields(self) -> None:
        has = self._has_selection()
        for widget in (self.monitor_box, self.x_box, self.y_box, self.w_box, self.h_box, self.del_btn):
            widget.setEnabled(has)
        self.main_btn.setEnabled(has and not self._layout.slots[self.selected].is_main)
        if not has:
            return
        slot = self._layout.slots[self.selected]
        for box, value in ((self.x_box, slot.rect.x), (self.y_box, slot.rect.y),
                           (self.w_box, slot.rect.w), (self.h_box, slot.rect.h)):
            box.blockSignals(True)
            box.setValue(value)
            box.blockSignals(False)
        index = next((i for i, m in enumerate(self._monitors) if m.id == slot.monitor_id), -1)
        self.monitor_box.blockSignals(True)
        self.monitor_box.setCurrentIndex(index)
        self.monitor_box.blockSignals(False)

    def _refresh_selected_item(self) -> None:
        slot = self._layout.slots[self.selected]
        self._items[self.selected].setRect(_qrect(editing.slot_scene_rect(slot, self._monitors)))
        self.scene.update()

    def _fields_edited(self) -> None:
        if not self._has_selection():
            return
        slot = self._layout.slots[self.selected]
        mon = self._monitor(slot.monitor_id)
        rect = Rect(self.x_box.value(), self.y_box.value(), self.w_box.value(), self.h_box.value())
        if self.keep_aspect.isChecked():
            rect = editing.with_aspect(rect, mon.rect.w / mon.rect.h)
        rect = editing.clamp_into(rect, Rect(0, 0, mon.rect.w, mon.rect.h))
        if rect != slot.rect:
            slot.rect = rect
            self._refresh_selected_item()
            self.changed.emit()
        self._sync_fields()

    def _monitor_chosen(self, index: int) -> None:
        if not self._has_selection() or not 0 <= index < len(self._monitors):
            return
        slot = self._layout.slots[self.selected]
        mon = self._monitors[index]
        if mon.id == slot.monitor_id:
            return
        slot.monitor_id = mon.id
        slot.rect = editing.clamp_into(slot.rect, Rect(0, 0, mon.rect.w, mon.rect.h))
        self._refresh_selected_item()
        self._sync_fields()
        self.changed.emit()

    # ---- buttons ----------------------------------------------------------------
    def set_main(self) -> None:
        if not self._has_selection():
            return
        editing.set_main(self._layout, self.selected)
        self._sync_fields()
        self.scene.update()
        self.changed.emit()

    def add_slot(self) -> None:
        if not self._monitors:
            return
        current = self._monitor(self._layout.slots[self.selected].monitor_id) if self._has_selection() else None
        mon = current or next((m for m in self._monitors if m.primary), self._monitors[0])
        index = editing.add_slot(self._layout, mon)
        self._rebuild()
        self.select(index)
        self.changed.emit()

    def delete_slot(self) -> None:
        if not self._has_selection():
            return
        try:
            editing.delete_slot(self._layout, self.selected)
        except ValueError as e:
            self.message.setText(str(e))
            return
        self.selected = min(self.selected, len(self._layout.slots) - 1)
        self._rebuild()
        self.changed.emit()

    def apply_preset(self, layout: Layout) -> None:
        self.set_layout(layout, self._monitors)
        self.changed.emit()

    def open_presets(self) -> None:
        dialog = PresetDialog(self._monitors, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.result_layout is not None:
            self.apply_preset(dialog.result_layout)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_layout_editor.py -q`
Expected: 11 passed. Then run `.venv\Scripts\python -m pytest -q`: all pass.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/ui/preset_dialog.py kingdomwindows/ui/layout_editor.py tests/test_layout_editor.py
git commit -m "feat: visual layout editor with snapping, number fields and presets"
```

---

### Task 10: SettingsWindow shell, Profiles tab and Options tab

**Files:**
- Create: `kingdomwindows/ui/settings/__init__.py` (empty)
- Create: `kingdomwindows/ui/settings/window.py`
- Create: `kingdomwindows/ui/settings/profiles_page.py`
- Create: `kingdomwindows/ui/settings/options_page.py`
- Test: `tests/test_settings_window.py`

**Interfaces:**
- Consumes:
  - `KingdomService` (Task 6): `active_name`, `names`, `get`, `create`, `duplicate`, `delete`, `save`, `apply`
  - the event names `PROFILES_CHANGED`, `CLIENT_ADDED`, `CLIENT_REMOVED`, `LAYOUT_APPLIED`
  - `EventBus.unsubscribe` (Task 1)
  - `support.build_service` (Task 6)
  - `make_icon` from `ui/tray.py`
- Produces: `SettingsWindow(service, api, parent=None)`, a `QWidget`, with:
  - state: `draft: Profile` (the profile being edited, a private copy), `original_name: str` (its saved name) and `dirty: bool`
  - widgets: `tabs` (QTabWidget), `pages: list[tuple[str, QWidget]]`, `status` (QLabel), `revert_btn`, `save_btn`, `apply_btn` and `close_btn`
  - `select_profile(name, force=False) -> bool`: loads another profile into the editor. Unless forced, it first resolves unsaved changes and returns False if the user cancels.
  - `mark_dirty()`: pages call this after writing into `draft`. Every page that has `draft_changed()` gets it called.
  - `save() -> bool`, `apply() -> bool` and `revert()`
  - `run(fn, *args)`: calls a service method; a `ValueError` goes to the status line and the call returns None
  - `show_status(text, error=False)`, which shows errors in red
  - `refresh_live()`, called on engine events
  - `ask_unsaved() -> "save" | "discard" | "cancel"`, `confirm(text) -> bool` and `notify(title, text)`. These are dialog hooks; tests replace them on the instance.
  - `closeEvent`: resolves unsaved changes, calls each page's `shutdown()` if it has one, and unsubscribes from the bus
- Page protocol (Tasks 11 and 12 add pages):
  - `Page(window)`
  - `load(profile: Profile, active: bool)`
  - optional `refresh_live()`, `draft_changed()` and `shutdown()`
- `SettingsWindow._build_pages()` returns the (title, page) list. Tasks 11 and 12 add to it.
- Also produces:
  - `ProfilesPage`, with widgets `list`, `new_btn`, `dup_btn`, `del_btn`, `activate_btn`, `name_edit`, `procs_edit` and `regex_edit`
  - `OptionsPage`, with widgets `borderless`, `hover_enabled`, `hover_fg`, `hover_delay`, `launch_delay`, `rename_titles`, `overlay_enabled`, `show_labels`, `border_px`, `active_border_px`, `dim_color` and `active_color`
  - `ColorButton(QPushButton)`, with signal `colorChanged(str)`, `color() -> str`, `set_color(text)` and the dialog hook `ask(initial: QColor) -> QColor | None`

- [ ] **Step 1: Write the failing tests**

`tests/test_settings_window.py`:
```python
import pytest
from PySide6.QtGui import QColor

from kingdomwindows.engine.events import PROFILES_CHANGED
from kingdomwindows.ui.settings.window import SettingsWindow
from support import build_service


@pytest.fixture
def env(qtbot, tmp_path):
    s = build_service(tmp_path)
    s.fake.add(101)
    s.service.start()
    w = SettingsWindow(s.service, s.fake)
    qtbot.addWidget(w)
    w.answer = "discard"
    w.ask_unsaved = lambda: w.answer
    w.confirm = lambda text: True
    s.win = w
    return s


def page(w, title):
    return dict(w.pages)[title]


def edit(line_edit, text):
    line_edit.setText(text)
    line_edit.textEdited.emit(text)


def list_texts(lst):
    return [lst.item(i).text() for i in range(lst.count())]


def test_opens_on_active_profile(env):
    w = env.win
    assert [w.tabs.tabText(i) for i in range(w.tabs.count())] == ["Profiles", "Options"]
    assert w.original_name == "World of Warcraft" and not w.dirty
    p = page(w, "Profiles")
    assert list_texts(p.list) == ["World of Warcraft (active)", "EverQuest", "EVE Online"]
    assert p.name_edit.text() == "World of Warcraft" and p.procs_edit.text() == "Wow.exe"
    assert not w.save_btn.isEnabled() and not w.revert_btn.isEnabled()


def test_rename_and_save(env):
    w = env.win
    p = page(w, "Profiles")
    edit(p.name_edit, "WoW box")
    assert w.dirty and w.save_btn.isEnabled() and w.draft.name == "WoW box"
    assert w.save()
    assert env.service.active_name == "WoW box" and w.original_name == "WoW box" and not w.dirty
    assert list_texts(p.list)[0] == "WoW box (active)"
    assert w.status.text() == "Saved."


def test_invalid_profile_is_reported_inline(env):
    w = env.win
    edit(page(w, "Profiles").procs_edit, " , ")
    assert w.draft.match.process_names == []
    assert not w.save()
    assert "process_names" in w.status.text() and "#d9534f" in w.status.styleSheet()
    assert w.dirty and env.library.get("World of Warcraft").match.process_names == ["Wow.exe"]


def test_switching_with_unsaved_changes_asks(env):
    w = env.win
    p = page(w, "Profiles")
    edit(p.regex_edit, "^World")
    w.answer = "cancel"
    assert not w.select_profile("EverQuest")
    assert w.original_name == "World of Warcraft" and w.draft.match.title_regex == "^World"
    w.answer = "save"
    assert w.select_profile("EverQuest")
    assert env.library.get("World of Warcraft").match.title_regex == "^World"
    edit(p.name_edit, "EQ")
    w.answer = "discard"
    p.list.setCurrentRow(2)                                # clicking the list switches too
    assert w.original_name == "EVE Online" and env.library.has("EverQuest")


def test_new_duplicate_delete(env):
    w = env.win
    p = page(w, "Profiles")
    p.new_btn.click()
    assert w.original_name == "New profile" and "New profile" in env.service.names()
    p.dup_btn.click()
    assert w.original_name == "New profile copy"
    p.del_btn.click()
    assert "New profile copy" not in env.service.names()
    assert w.original_name == "World of Warcraft"
    w.select_profile("World of Warcraft")
    p.del_btn.click()                                      # deleting the active profile switches
    assert env.service.active_name == "EverQuest" == w.original_name


def test_delete_needs_confirmation(env):
    w = env.win
    w.confirm = lambda text: False
    page(w, "Profiles").del_btn.click()
    assert env.library.has("World of Warcraft")


def test_apply_and_make_active(env):
    w = env.win
    w.select_profile("EverQuest")
    assert page(w, "Profiles").activate_btn.isEnabled()
    page(w, "Profiles").activate_btn.click()
    assert env.service.active_name == "EverQuest"
    assert not page(w, "Profiles").activate_btn.isEnabled()
    w.select_profile("EVE Online")
    assert w.apply() and env.service.active_name == "EVE Online"


def test_revert_restores_saved_profile(env):
    w = env.win
    edit(page(w, "Profiles").name_edit, "Changed")
    w.revert()
    assert w.draft.name == "World of Warcraft" and not w.dirty
    assert page(w, "Profiles").name_edit.text() == "World of Warcraft"


def test_options_page_writes_the_draft(env):
    w = env.win
    o = page(w, "Options")
    assert o.borderless.isChecked() and o.hover_delay.value() == 150
    o.borderless.setChecked(False)
    o.hover_delay.setValue(300)
    o.launch_delay.setValue(5.5)
    o.border_px.setValue(6)
    o.dim_color.ask = lambda initial: QColor(16, 32, 48, 255)
    o.dim_color.click()
    opts = w.draft.options
    assert (opts.borderless, opts.hover_delay_ms, opts.launch_delay_s) == (False, 300, 5.5)
    assert opts.overlay.border_px == 6 and opts.overlay.dim_color == "#FF102030"
    assert w.dirty
    o.active_color.ask = lambda initial: None              # dialog cancelled: no change
    o.active_color.click()
    assert opts.overlay.active_color == "#FFFFC107"


def test_profile_deleted_elsewhere_switches_editor(env):
    w = env.win
    w.select_profile("EverQuest")
    env.service.delete("EverQuest")
    assert w.original_name == "World of Warcraft"
    assert "no longer exists" in w.status.text()


def test_close_with_unsaved_changes_and_unsubscribe(env):
    w = env.win
    w.show()
    edit(page(w, "Profiles").name_edit, "Changed")
    w.answer = "cancel"
    w.close()
    assert w.isVisible()
    before = len(env.bus._subs[PROFILES_CHANGED])
    w.answer = "discard"
    w.close()
    assert not w.isVisible()
    assert len(env.bus._subs[PROFILES_CHANGED]) == before - 1
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_settings_window.py -q`
Expected: `ModuleNotFoundError: No module named 'kingdomwindows.ui.settings'`

- [ ] **Step 3: Implement**

`kingdomwindows/ui/settings/__init__.py`: an empty file.

`kingdomwindows/ui/settings/window.py`:
```python
"""SettingsWindow: edit profiles without touching JSON. Edits go into a private draft copy of
one profile; Save writes it, Apply writes it and makes it the active profile, Revert drops it."""
from __future__ import annotations

import copy

from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMessageBox, QPushButton, QTabWidget,
                               QVBoxLayout, QWidget)

from ...engine.events import CLIENT_ADDED, CLIENT_REMOVED, LAYOUT_APPLIED, PROFILES_CHANGED
from ...model.profile import Profile
from ..tray import make_icon
from .options_page import OptionsPage
from .profiles_page import ProfilesPage

ERROR_STYLE = "color: #d9534f"
LIVE_EVENTS = (PROFILES_CHANGED, CLIENT_ADDED, CLIENT_REMOVED, LAYOUT_APPLIED)


class SettingsWindow(QWidget):
    def __init__(self, service, api, parent=None):
        super().__init__(parent)
        self.setWindowTitle("KingdomWindows Settings")
        self.setWindowIcon(make_icon())
        self.resize(900, 640)
        self.service = service
        self.api = api
        self.draft: Profile | None = None
        self.original_name = ""
        self.dirty = False
        self._busy = False                  # our own service call is running: skip live refresh
        self._closed = False

        self.tabs = QTabWidget()
        self.pages = self._build_pages()
        for title, page in self.pages:
            self.tabs.addTab(page, title)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.revert_btn = QPushButton("Revert")
        self.save_btn = QPushButton("Save")
        self.apply_btn = QPushButton("Apply")
        self.apply_btn.setToolTip("Save, make this the active profile and arrange the windows")
        self.close_btn = QPushButton("Close")
        self.revert_btn.clicked.connect(self.revert)
        self.save_btn.clicked.connect(self.save)
        self.apply_btn.clicked.connect(self.apply)
        self.close_btn.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addWidget(self.status, 1)
        for b in (self.revert_btn, self.save_btn, self.apply_btn, self.close_btn):
            buttons.addWidget(b)
        root = QVBoxLayout(self)
        root.addWidget(self.tabs, 1)
        root.addLayout(buttons)

        for name in LIVE_EVENTS:
            self.service.bus.subscribe(name, self._on_live_event)
        self.select_profile(self.service.active_name or self.service.names()[0], force=True)

    def _build_pages(self) -> list[tuple[str, QWidget]]:
        return [("Profiles", ProfilesPage(self)), ("Options", OptionsPage(self))]

    # ---- dialog hooks (tests replace these on the instance) ---------------------
    def ask_unsaved(self) -> str:
        box = QMessageBox(QMessageBox.Icon.Question, "Unsaved changes",
                          f"Save your changes to '{self.original_name}'?", parent=self)
        save = box.addButton(QMessageBox.StandardButton.Save)
        discard = box.addButton(QMessageBox.StandardButton.Discard)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.exec()
        clicked = box.clickedButton()
        return "save" if clicked is save else "discard" if clicked is discard else "cancel"

    def confirm(self, text: str) -> bool:
        return QMessageBox.question(self, "KingdomWindows", text) == QMessageBox.StandardButton.Yes

    def notify(self, title: str, text: str) -> None:
        QMessageBox.information(self, title, text)

    # ---- draft handling ------------------------------------------------------------
    @property
    def is_active(self) -> bool:
        return bool(self.original_name) and self.original_name == self.service.active_name

    def select_profile(self, name: str, force: bool = False) -> bool:
        if not force and name != self.original_name and not self._resolve_unsaved():
            return False
        self.draft = self.service.get(name)
        self.original_name = name
        self.dirty = False
        self._load_pages()
        return True

    def _resolve_unsaved(self) -> bool:
        """True when it is fine to drop the draft (saved, discarded or not dirty)."""
        if not self.dirty:
            return True
        answer = self.ask_unsaved()
        if answer == "save":
            return self.save()
        return answer == "discard"

    def _load_pages(self) -> None:
        for _title, page in self.pages:
            page.load(self.draft, self.is_active)
        self._update_buttons()

    def mark_dirty(self) -> None:
        self.dirty = True
        for _title, page in self.pages:
            if hasattr(page, "draft_changed"):
                page.draft_changed()
        self._update_buttons()

    def _update_buttons(self) -> None:
        self.revert_btn.setEnabled(self.dirty)
        self.save_btn.setEnabled(self.dirty)

    def run(self, fn, *args):
        """Call a service method; a ValueError is shown in the status line and gives None."""
        self._busy = True
        try:
            return fn(*args)
        except ValueError as e:
            self.show_status(str(e), error=True)
            return None
        finally:
            self._busy = False

    def _store(self, fn) -> bool:
        self.show_status("")
        failures = self.run(fn, copy.deepcopy(self.draft), self.original_name)
        if failures is None:
            return False
        self.select_profile(self.draft.name, force=True)
        if failures:
            self.show_status("Some hotkeys could not be registered: " + "; ".join(failures), error=True)
        return True

    def save(self) -> bool:
        if not self._store(self.service.save):
            return False
        if not self.status.styleSheet():
            self.show_status("Saved.")
        return True

    def apply(self) -> bool:
        if not self._store(self.service.apply):
            return False
        if not self.status.styleSheet():
            self.show_status(f"'{self.original_name}' is active.")
        return True

    def revert(self) -> None:
        self.select_profile(self.original_name, force=True)
        self.show_status("Changes reverted.")

    def show_status(self, text: str, error: bool = False) -> None:
        self.status.setText(text)
        self.status.setStyleSheet(ERROR_STYLE if error else "")

    # ---- live updates ---------------------------------------------------------------
    def _on_live_event(self, **_payload) -> None:
        if not self._busy and not self._closed:
            self.refresh_live()

    def refresh_live(self) -> None:
        names = self.service.names()
        if self.original_name not in names:
            gone = self.original_name
            self.select_profile(self.service.active_name or names[0], force=True)
            self.show_status(f"Profile '{gone}' no longer exists.", error=True)
            return
        for _title, page in self.pages:
            if hasattr(page, "refresh_live"):
                page.refresh_live()

    def closeEvent(self, event) -> None:
        if not self._resolve_unsaved():
            event.ignore()
            return
        self._closed = True
        for _title, page in self.pages:
            if hasattr(page, "shutdown"):
                page.shutdown()
        for name in LIVE_EVENTS:
            self.service.bus.unsubscribe(name, self._on_live_event)
        event.accept()
```

Notes:
- `save()` and `apply()` show their success message only when `_store` left no error style. `_store` clears the status first and sets the red style only when some hotkeys failed to register, so the success message never hides a failure.
- `KingdomService` already stores the bus as `self.bus` (Task 6). The window uses `service.bus`.

`kingdomwindows/ui/settings/profiles_page.py`:
```python
"""Profiles tab: list of profiles, new/duplicate/delete/make active, name and window matching."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout, QWidget)

ACTIVE_SUFFIX = " (active)"


class ProfilesPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.list = QListWidget()
        self.new_btn = QPushButton("New")
        self.dup_btn = QPushButton("Duplicate")
        self.del_btn = QPushButton("Delete")
        self.activate_btn = QPushButton("Make active")
        self.activate_btn.setToolTip("Save this profile and make it the active one (same as Apply)")
        self.name_edit = QLineEdit()
        self.procs_edit = QLineEdit()
        self.procs_edit.setPlaceholderText("e.g. Wow.exe, WowClassic.exe")
        self.regex_edit = QLineEdit()
        self.regex_edit.setPlaceholderText("optional, e.g. ^EVE - ")

        buttons = QHBoxLayout()
        for b in (self.new_btn, self.dup_btn, self.del_btn, self.activate_btn):
            buttons.addWidget(b)
        form = QFormLayout()
        form.addRow("Profile name", self.name_edit)
        form.addRow("Game process names", self.procs_edit)
        form.addRow("Window title must match (regex)", self.regex_edit)
        hint = QLabel("A window belongs to this profile when its program is one of the process names "
                      "(comma-separated) and, if set, its title matches the regular expression.")
        hint.setWordWrap(True)
        root = QVBoxLayout(self)
        root.addWidget(self.list, 1)
        root.addLayout(buttons)
        root.addLayout(form)
        root.addWidget(hint)

        self.list.currentItemChanged.connect(self._picked)
        self.new_btn.clicked.connect(self._new)
        self.dup_btn.clicked.connect(self._duplicate)
        self.del_btn.clicked.connect(self._delete)
        self.activate_btn.clicked.connect(self.window.apply)
        self.name_edit.textEdited.connect(self._name_edited)
        self.procs_edit.textEdited.connect(self._procs_edited)
        self.regex_edit.textEdited.connect(self._regex_edited)

    # ---- page protocol ----------------------------------------------------------------
    def load(self, profile, active: bool) -> None:
        self.name_edit.setText(profile.name)
        self.procs_edit.setText(", ".join(profile.match.process_names))
        self.regex_edit.setText(profile.match.title_regex or "")
        self.refresh_live()

    def refresh_live(self) -> None:
        service, current = self.window.service, self.window.original_name
        names = service.names()
        self.list.blockSignals(True)
        # Update items in place when the names are unchanged: this also runs from inside the
        # list's own currentItemChanged handler, where clearing the list is unsafe.
        if [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())] != names:
            self.list.clear()
            for name in names:
                item = QListWidgetItem(name)
                item.setData(Qt.ItemDataRole.UserRole, name)
                self.list.addItem(item)
        for i, name in enumerate(names):
            self.list.item(i).setText(name + (ACTIVE_SUFFIX if name == service.active_name else ""))
            if name == current:
                self.list.setCurrentRow(i)
        self.list.blockSignals(False)
        self.draft_changed()

    def draft_changed(self) -> None:
        self.activate_btn.setEnabled(self.window.dirty or not self.window.is_active)
        self.del_btn.setEnabled(len(self.window.service.names()) > 1)

    # ---- actions ----------------------------------------------------------------------
    def _picked(self, item, _previous) -> None:
        if item is None:
            return
        if not self.window.select_profile(item.data(Qt.ItemDataRole.UserRole)):
            self.refresh_live()               # cancelled: put the selection back

    def _new(self) -> None:
        name = self.window.run(self.window.service.create)
        if name:
            self.window.select_profile(name)
        self.refresh_live()

    def _duplicate(self) -> None:
        name = self.window.run(self.window.service.duplicate, self.window.original_name)
        if name:
            self.window.select_profile(name)
        self.refresh_live()

    def _delete(self) -> None:
        name = self.window.original_name
        if not self.window.confirm(f"Delete the profile '{name}'? This cannot be undone."):
            return
        failures = self.window.run(self.window.service.delete, name)
        if failures is None:
            return
        service = self.window.service
        self.window.select_profile(service.active_name or service.names()[0], force=True)
        self.window.show_status(f"Deleted '{name}'." + (" Some hotkeys could not be registered: "
                                                        + "; ".join(failures) if failures else ""),
                                error=bool(failures))

    def _name_edited(self, text: str) -> None:
        self.window.draft.name = text.strip()
        self.window.mark_dirty()

    def _procs_edited(self, text: str) -> None:
        self.window.draft.match.process_names = [p.strip() for p in text.split(",") if p.strip()]
        self.window.mark_dirty()

    def _regex_edited(self, text: str) -> None:
        self.window.draft.match.title_regex = text or None
        self.window.mark_dirty()
```

`kingdomwindows/ui/settings/options_page.py`:
```python
"""Options tab: borderless, hover, launching, titles and overlay style."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QDoubleSpinBox, QFormLayout, QGroupBox,
                               QPushButton, QSpinBox, QVBoxLayout, QWidget)


class ColorButton(QPushButton):
    """A swatch button. Colors are '#AARRGGBB' strings, upper case."""
    colorChanged = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._color = "#FFFFFFFF"
        self.setMinimumWidth(90)
        self.clicked.connect(self._choose)

    def color(self) -> str:
        return self._color

    def set_color(self, text: str) -> None:
        self._color = text.upper()
        c = QColor(text)
        self.setText(self._color)
        self.setStyleSheet(f"background-color: rgba({c.red()},{c.green()},{c.blue()},{c.alpha()});"
                           f"color: {'black' if c.lightness() > 128 else 'white'}")

    def ask(self, initial: QColor) -> QColor | None:
        c = QColorDialog.getColor(initial, self, "Choose color",
                                  QColorDialog.ColorDialogOption.ShowAlphaChannel)
        return c if c.isValid() else None

    def _choose(self) -> None:
        c = self.ask(QColor(self._color))
        if c is None:
            return
        text = c.name(QColor.NameFormat.HexArgb).upper()
        if text != self._color:
            self.set_color(text)
            self.colorChanged.emit(text)


def _spin(low: int, high: int, suffix: str) -> QSpinBox:
    box = QSpinBox()
    box.setRange(low, high)
    box.setSuffix(suffix)
    return box


class OptionsPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self._loading = False
        self.borderless = QCheckBox("Remove window borders (borderless)")
        self.rename_titles = QCheckBox("Rename game windows to \"<profile> - <client>\"")
        self.hover_enabled = QCheckBox("Focus a window when the mouse rests on it")
        self.hover_fg = QCheckBox("Only while a game window is in front")
        self.hover_delay = _spin(0, 5000, " ms")
        self.launch_delay = QDoubleSpinBox()
        self.launch_delay.setRange(0, 120)
        self.launch_delay.setSingleStep(0.5)
        self.launch_delay.setSuffix(" s")
        self.overlay_enabled = QCheckBox("Show borders around game windows")
        self.show_labels = QCheckBox("Show client names")
        self.border_px = _spin(0, 20, " px")
        self.active_border_px = _spin(0, 20, " px")
        self.dim_color = ColorButton()
        self.active_color = ColorButton()

        windows = QGroupBox("Windows")
        f = QFormLayout(windows)
        f.addRow(self.borderless)
        f.addRow(self.rename_titles)
        f.addRow("Delay between launches", self.launch_delay)
        hover = QGroupBox("Hover to focus")
        f = QFormLayout(hover)
        f.addRow(self.hover_enabled)
        f.addRow(self.hover_fg)
        f.addRow("Hover delay", self.hover_delay)
        overlay = QGroupBox("Overlay")
        f = QFormLayout(overlay)
        f.addRow(self.overlay_enabled)
        f.addRow(self.show_labels)
        f.addRow("Border", self.border_px)
        f.addRow("Active window border", self.active_border_px)
        f.addRow("Border color", self.dim_color)
        f.addRow("Active window color", self.active_color)
        root = QVBoxLayout(self)
        for box in (windows, hover, overlay):
            root.addWidget(box)
        root.addStretch(1)

        # (widget, which part of the draft it edits, attribute name)
        opts = lambda: self.window.draft.options             # noqa: E731
        ovl = lambda: self.window.draft.options.overlay      # noqa: E731
        self._bindings = [
            (self.borderless, opts, "borderless"), (self.rename_titles, opts, "rename_titles"),
            (self.hover_enabled, opts, "hover_enabled"),
            (self.hover_fg, opts, "hover_only_when_game_foreground"),
            (self.hover_delay, opts, "hover_delay_ms"), (self.launch_delay, opts, "launch_delay_s"),
            (self.overlay_enabled, ovl, "enabled"), (self.show_labels, ovl, "show_labels"),
            (self.border_px, ovl, "border_px"), (self.active_border_px, ovl, "active_border_px"),
            (self.dim_color, ovl, "dim_color"), (self.active_color, ovl, "active_color"),
        ]
        for widget, part, attr in self._bindings:
            self._signal(widget).connect(lambda _value, w=widget, p=part, a=attr: self._changed(w, p, a))

    @staticmethod
    def _signal(widget):
        if isinstance(widget, QCheckBox):
            return widget.toggled
        if isinstance(widget, ColorButton):
            return widget.colorChanged
        return widget.valueChanged

    @staticmethod
    def _get(widget):
        if isinstance(widget, QCheckBox):
            return widget.isChecked()
        if isinstance(widget, ColorButton):
            return widget.color()
        return widget.value()

    @staticmethod
    def _set(widget, value) -> None:
        if isinstance(widget, QCheckBox):
            widget.setChecked(value)
        elif isinstance(widget, ColorButton):
            widget.set_color(value)
        else:
            widget.setValue(value)

    def load(self, profile, active: bool) -> None:
        self._loading = True
        try:
            for widget, part, attr in self._bindings:
                self._set(widget, getattr(part(), attr))
        finally:
            self._loading = False
        self._sync_enabled()

    def _changed(self, widget, part, attr) -> None:
        if self._loading:
            return
        setattr(part(), attr, self._get(widget))
        self._sync_enabled()
        self.window.mark_dirty()

    def _sync_enabled(self) -> None:
        hover = self.hover_enabled.isChecked()
        self.hover_fg.setEnabled(hover)
        self.hover_delay.setEnabled(hover)
        overlay = self.overlay_enabled.isChecked()
        for w in (self.show_labels, self.border_px, self.active_border_px, self.dim_color,
                  self.active_color):
            w.setEnabled(overlay)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_settings_window.py -q`
Expected: 11 passed. Then run `.venv\Scripts\python -m pytest -q`: all pass.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/ui/settings tests/test_settings_window.py
git commit -m "feat: Settings window with Profiles and Options tabs"
```

---

### Task 11: Clients tab (edit clients, live status, click-to-assign)

**Files:**
- Create: `kingdomwindows/ui/settings/clients_page.py`
- Modify: `kingdomwindows/ui/settings/window.py` (`_build_pages`)
- Test: `tests/test_settings_window.py` (append)

**Interfaces:**
- Consumes:
  - `SettingsWindow`'s page protocol, `run`, `show_status`, `is_active`, `dirty` and `draft` (Task 10)
  - `WindowPicker` (Task 8)
  - `KingdomService.client_status()`, `unplaced_windows()` and `assign(number, hwnd)`
  - `ClientDef` and `LaunchSpec`
- Produces: `ClientsPage(window)` with:
  - widgets `table` (columns `#, Name, Character, Status`), `name_edit`, `char_edit`, `exe_edit`, `browse_btn`, `args_edit`, `dir_edit`, `add_btn`, `remove_btn`, `unplaced`, `assign_btn`, `cancel_btn` and `picker`
  - `selected_row() -> int`
  - `status_text(number) -> str`, which gives `"Main slot"`, `"Slot N"`, `"Running (no free slot)"`, `"Not running"`, or `"—"` when this profile is not active
  - the dialog hook `ask_exe() -> str`
  - the tab is added at index 1: `["Profiles", "Clients", "Options"]`

- [ ] **Step 1: Write the failing tests**

In `tests/test_settings_window.py`, change the tab list in `test_opens_on_active_profile` to `["Profiles", "Clients", "Options"]`. Then append:
```python
@pytest.fixture
def crowd(qtbot, tmp_path):
    """WoW active with 6 game windows: 5 clients placed, window 106 unplaced (topmost)."""
    s = build_service(tmp_path)
    for hwnd in range(101, 107):
        s.fake.add(hwnd)
    s.service.start()
    w = SettingsWindow(s.service, s.fake)
    qtbot.addWidget(w)
    w.ask_unsaved = lambda: "discard"
    s.win, s.page = w, page(w, "Clients")
    return s


def cell(table, row, col):
    return table.item(row, col).text()


def test_clients_table_shows_live_status(crowd):
    p = crowd.page
    assert p.table.rowCount() == 5
    assert [cell(p.table, r, 3) for r in range(5)] == ["Main slot", "Slot 2", "Slot 3", "Slot 4", "Slot 5"]
    assert p.unplaced.count() == 1 and "(106)" in p.unplaced.item(0).text()
    crowd.fake.close(102)
    crowd.runtime.poll()            # client 2 frees up, adopts window 106; events refresh the page
    assert crowd.runtime.session.clients[1].hwnd == 106
    assert cell(p.table, 1, 3) == "Slot 2" and p.unplaced.count() == 0
    crowd.fake.close(106)
    crowd.runtime.poll()
    assert cell(p.table, 1, 3) == "Not running"


def test_inactive_profile_has_no_live_status(crowd):
    crowd.win.select_profile("EverQuest")
    p = crowd.page
    assert {cell(p.table, r, 3) for r in range(p.table.rowCount())} == {"—"}
    assert p.unplaced.count() == 0 and not p.assign_btn.isEnabled()


def test_editing_a_client(crowd):
    p, w = crowd.page, crowd.win
    p.table.selectRow(1)
    edit(p.name_edit, "Healer")
    edit(p.char_edit, "Mira")
    assert (w.draft.clients[1].name, w.draft.clients[1].character) == ("Healer", "Mira")
    assert cell(p.table, 1, 1) == "Healer" and w.dirty
    assert not p.args_edit.isEnabled()
    edit(p.exe_edit, r"C:\Games\Wow.exe")
    edit(p.args_edit, "-console")
    assert w.draft.clients[1].launch.exe_path == r"C:\Games\Wow.exe"
    assert w.draft.clients[1].launch.args == "-console"
    edit(p.exe_edit, "")
    assert w.draft.clients[1].launch is None
    p.ask_exe = lambda: r"D:\Wow\Wow.exe"
    p.browse_btn.click()
    assert p.exe_edit.text() == r"D:\Wow\Wow.exe" == w.draft.clients[1].launch.exe_path


def test_add_and_remove_clients(crowd):
    p, w = crowd.page, crowd.win
    p.add_btn.click()
    assert len(w.draft.clients) == 6 and w.draft.clients[5].name == "Client 6"
    assert p.selected_row() == 5
    p.remove_btn.click()
    assert len(w.draft.clients) == 5
    w.draft.clients[1:] = []
    p.load(w.draft, True)
    p.table.selectRow(0)
    p.remove_btn.click()
    assert len(w.draft.clients) == 1 and "at least one client" in w.status.text()


def test_assign_is_only_possible_for_the_active_saved_profile(crowd):
    p = crowd.page
    p.table.selectRow(0)
    assert p.assign_btn.isEnabled()
    edit(p.name_edit, "Tank")
    assert not p.assign_btn.isEnabled()


def test_click_to_assign(crowd, qtbot):
    p = crowd.page
    p.table.selectRow(0)
    p.assign_btn.click()
    assert p.picker.active and p.cancel_btn.isVisibleTo(crowd.win)
    assert "Click the game window" in crowd.win.status.text()
    crowd.fake.cursor = (100, 100)                       # window 106 is topmost there
    crowd.fake.buttons = True
    qtbot.wait(100)
    crowd.fake.buttons = False
    qtbot.waitUntil(lambda: not p.picker.active, timeout=2000)
    assert crowd.runtime.session.clients[0].hwnd == 106
    assert crowd.win.status.text() == "Window assigned to Client 1."
    assert not p.cancel_btn.isVisibleTo(crowd.win)


def test_assign_cancel_and_rejection(crowd):
    p = crowd.page
    p.table.selectRow(0)
    p.assign_btn.click()
    p.cancel_btn.click()
    assert not p.picker.active and crowd.win.status.text() == "Assign cancelled."
    crowd.fake.add(500, exe="notepad.exe", title="Untitled")
    p._picked(500)
    assert "notepad.exe" in crowd.win.status.text()
    assert "#d9534f" in crowd.win.status.styleSheet()
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_settings_window.py -q`
Expected: the new tests fail with `KeyError: 'Clients'`.

- [ ] **Step 3: Implement**

`kingdomwindows/ui/settings/clients_page.py`:
```python
"""Clients tab: names, characters and launch settings, live status, and click-to-assign."""
from __future__ import annotations

from PySide6.QtWidgets import (QAbstractItemView, QApplication, QFileDialog, QFormLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ...model.profile import ClientDef, LaunchSpec
from ..window_picker import WindowPicker

COLUMNS = ["#", "Name", "Character", "Status"]


class ClientsPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.active = False
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.add_btn = QPushButton("Add client")
        self.remove_btn = QPushButton("Remove client")
        self.assign_btn = QPushButton("Assign window…")
        self.assign_btn.setToolTip("Click this, then click the game window that belongs to the "
                                   "selected client")
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.hide()
        self.name_edit = QLineEdit()
        self.char_edit = QLineEdit()
        self.exe_edit = QLineEdit()
        self.exe_edit.setPlaceholderText("leave empty if you start this client yourself")
        self.browse_btn = QPushButton("Browse…")
        self.args_edit = QLineEdit()
        self.dir_edit = QLineEdit()
        self.unplaced = QListWidget()
        self.unplaced.setMaximumHeight(90)
        self.picker = WindowPicker(window.api, ignore=self._is_ours, parent=self)

        buttons = QHBoxLayout()
        for b in (self.add_btn, self.remove_btn):
            buttons.addWidget(b)
        buttons.addStretch(1)
        buttons.addWidget(self.assign_btn)
        buttons.addWidget(self.cancel_btn)
        exe_row = QHBoxLayout()
        exe_row.addWidget(self.exe_edit, 1)
        exe_row.addWidget(self.browse_btn)
        form = QFormLayout()
        form.addRow("Name", self.name_edit)
        form.addRow("Character", self.char_edit)
        form.addRow("Program to launch", exe_row)
        form.addRow("Arguments", self.args_edit)
        form.addRow("Start in folder", self.dir_edit)
        root = QVBoxLayout(self)
        root.addWidget(self.table, 1)
        root.addLayout(buttons)
        root.addLayout(form)
        root.addWidget(QLabel("Game windows without a client (more windows than clients):"))
        root.addWidget(self.unplaced)

        self.table.itemSelectionChanged.connect(self._row_changed)
        self.add_btn.clicked.connect(self._add)
        self.remove_btn.clicked.connect(self._remove)
        self.assign_btn.clicked.connect(self._start_assign)
        self.cancel_btn.clicked.connect(self.picker.cancel)
        self.picker.picked.connect(self._picked)
        self.picker.cancelled.connect(self._cancelled)
        self.browse_btn.clicked.connect(self._browse)
        self.name_edit.textEdited.connect(lambda t: self._edit_client("name", t))
        self.char_edit.textEdited.connect(lambda t: self._edit_client("character", t))
        self.exe_edit.textEdited.connect(self._edit_exe)
        self.args_edit.textEdited.connect(lambda t: self._edit_launch("args", t))
        self.dir_edit.textEdited.connect(lambda t: self._edit_launch("working_dir", t))

    # ---- page protocol ----------------------------------------------------------------
    def load(self, profile, active: bool) -> None:
        self.active = active
        row = max(0, min(self.selected_row(), len(profile.clients) - 1))
        self._fill_table()
        self.table.selectRow(row)
        self._row_changed()
        self.refresh_live()

    def refresh_live(self) -> None:
        for row in range(self.table.rowCount()):
            self.table.setItem(row, 3, QTableWidgetItem(self.status_text(row + 1)))
        self.unplaced.clear()
        if self.active:
            for info in self.window.service.unplaced_windows():
                self.unplaced.addItem(f"{info.exe} — {info.title} ({info.hwnd})")
        self._sync_buttons()

    def draft_changed(self) -> None:
        self._sync_buttons()

    def shutdown(self) -> None:
        if self.picker.active:
            self.picker.cancel()

    # ---- helpers ----------------------------------------------------------------------
    def selected_row(self) -> int:
        rows = self.table.selectionModel().selectedRows()
        return rows[0].row() if rows else -1

    def status_text(self, number: int) -> str:
        if not self.active:
            return "—"
        st = next((s for s in self.window.service.client_status() if s.number == number), None)
        if st is None or not st.running:
            return "Not running"
        if st.is_main:
            return "Main slot"
        return "Running (no free slot)" if st.slot is None else f"Slot {st.slot + 1}"

    def _fill_table(self) -> None:
        clients = self.window.draft.clients
        self.table.blockSignals(True)
        self.table.setRowCount(len(clients))
        for row, c in enumerate(clients):
            for col, text in enumerate((str(row + 1), c.name, c.character, self.status_text(row + 1))):
                self.table.setItem(row, col, QTableWidgetItem(text))
        self.table.blockSignals(False)

    def _client(self) -> ClientDef | None:
        row = self.selected_row()
        return self.window.draft.clients[row] if 0 <= row < len(self.window.draft.clients) else None

    def _row_changed(self) -> None:
        c = self._client()
        launch = c.launch if c else None
        self.name_edit.setText(c.name if c else "")
        self.char_edit.setText(c.character if c else "")
        self.exe_edit.setText(launch.exe_path if launch else "")
        self.args_edit.setText(launch.args if launch else "")
        self.dir_edit.setText(launch.working_dir if launch else "")
        self._sync_buttons()

    def _sync_buttons(self) -> None:
        has = self._client() is not None
        picking = self.picker.active
        for w in (self.name_edit, self.char_edit, self.exe_edit, self.browse_btn, self.remove_btn):
            w.setEnabled(has and not picking)
        has_launch = has and self._client().launch is not None
        self.args_edit.setEnabled(has_launch and not picking)
        self.dir_edit.setEnabled(has_launch and not picking)
        self.assign_btn.setEnabled(has and self.active and not self.window.dirty and not picking)
        self.assign_btn.setToolTip("" if self.active and not self.window.dirty else
                                   "Save this profile and make it active first")
        self.add_btn.setEnabled(not picking)

    def _changed(self) -> None:
        row = self.selected_row()
        self._fill_table()
        self.table.selectRow(row)
        self.window.mark_dirty()

    # ---- editing ----------------------------------------------------------------------
    def _edit_client(self, attr: str, text: str) -> None:
        c = self._client()
        if c is not None:
            setattr(c, attr, text)
            self._changed()

    def _edit_exe(self, text: str) -> None:
        c = self._client()
        if c is None:
            return
        if not text.strip():
            c.launch = None
        elif c.launch is None:
            c.launch = LaunchSpec(text)
        else:
            c.launch.exe_path = text
        self._changed()
        self._sync_buttons()

    def _edit_launch(self, attr: str, text: str) -> None:
        c = self._client()
        if c is not None and c.launch is not None:
            setattr(c.launch, attr, text)
            self._changed()

    def ask_exe(self) -> str:
        path, _ = QFileDialog.getOpenFileName(self, "Choose the game program", "", "Programs (*.exe)")
        return path

    def _browse(self) -> None:
        path = self.ask_exe()
        if path:
            self.exe_edit.setText(path)
            self._edit_exe(path)

    def _add(self) -> None:
        clients = self.window.draft.clients
        clients.append(ClientDef(f"Client {len(clients) + 1}"))
        self._fill_table()
        self.table.selectRow(len(clients) - 1)
        self.window.mark_dirty()

    def _remove(self) -> None:
        clients, row = self.window.draft.clients, self.selected_row()
        if len(clients) <= 1:
            self.window.show_status("A profile needs at least one client.", error=True)
            return
        if row < 0:
            return
        del clients[row]
        self._fill_table()
        self.table.selectRow(min(row, len(clients) - 1))
        self.window.mark_dirty()

    # ---- click-to-assign ---------------------------------------------------------------
    @staticmethod
    def _is_ours(hwnd: int) -> bool:
        return any(int(w.winId()) == hwnd for w in QApplication.topLevelWidgets() if w.isVisible())

    def _start_assign(self) -> None:
        c = self._client()
        if c is None:
            return
        self.picker.start()
        self.cancel_btn.show()
        self._sync_buttons()
        self.window.show_status(f"Click the game window for {c.name}… "
                                f"({self.picker.timeout_ms // 1000} s, or press Cancel)")

    def _end_assign(self) -> None:
        self.cancel_btn.hide()
        self._sync_buttons()

    def _picked(self, hwnd: int) -> None:
        self._end_assign()
        row = self.selected_row()
        if row < 0:
            return
        message = self.window.run(self.window.service.assign, row + 1, hwnd)
        if message:
            self.window.show_status(message, error=True)
        else:
            self.window.show_status(f"Window assigned to {self.window.draft.clients[row].name}.")
        self.refresh_live()

    def _cancelled(self) -> None:
        self._end_assign()
        self.window.show_status("Assign cancelled.")
```

In `kingdomwindows/ui/settings/window.py`, add `from .clients_page import ClientsPage`. Change `_build_pages` to:
```python
    def _build_pages(self) -> list[tuple[str, QWidget]]:
        return [("Profiles", ProfilesPage(self)), ("Clients", ClientsPage(self)),
                ("Options", OptionsPage(self))]
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_settings_window.py -q`
Expected: 18 passed. Then run `.venv\Scripts\python -m pytest -q`: all pass.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/ui/settings tests/test_settings_window.py
git commit -m "feat: Clients tab with live status and click-to-assign"
```

---

### Task 12: Layout tab and Hotkeys tab

**Files:**
- Create: `kingdomwindows/ui/settings/layout_page.py`
- Create: `kingdomwindows/ui/settings/hotkeys_page.py`
- Modify: `kingdomwindows/ui/settings/window.py` (`_build_pages`)
- Test: `tests/test_settings_window.py` (append)

**Interfaces:**
- Consumes:
  - `LayoutEditor` (Task 9)
  - `HotkeyEdit` (Task 7)
  - `hotkey_fields`, `set_hotkey` and `hotkey_conflicts` (Task 2)
  - `KingdomService.hotkey_failures()`, `suspend_hotkeys()` and `resume_hotkeys()`
  - the page protocol (Task 10)
- Produces:
  - `LayoutPage(window)`, with widget `editor`
  - `HotkeysPage(window)`, with:
    - `edits: dict[str, HotkeyEdit]` and `problems: dict[str, QLabel]`, both keyed by field id
    - `captures: int`
    - `shutdown()`
  - final tab order: `["Profiles", "Clients", "Layout", "Hotkeys", "Options"]`

- [ ] **Step 1: Write the failing tests**

In `tests/test_settings_window.py`, change the tab list in `test_opens_on_active_profile` to `["Profiles", "Clients", "Layout", "Hotkeys", "Options"]`. Then append:
```python
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFocusEvent, QKeyEvent
from PySide6.QtWidgets import QApplication

from kingdomwindows.model import presets
from kingdomwindows.model.hotkey import MOD_CONTROL
from support import M1


def press(widget, key, mods, vk):
    QApplication.sendEvent(widget, QKeyEvent(QEvent.Type.KeyPress, key, mods, 0, vk, 0))


def focus(widget, on):
    QApplication.sendEvent(widget, QFocusEvent(QEvent.Type.FocusIn if on else QEvent.Type.FocusOut))


def test_layout_tab_edits_and_saves_in_place(env):
    w = env.win
    lp = page(w, "Layout")
    assert len(lp.editor.get_layout().slots) == 5
    session = env.runtime.session
    lp.editor.apply_preset(presets.grid(M1, 2, 2))
    assert len(w.draft.layout.slots) == 4 and w.dirty
    assert w.save()
    assert env.runtime.session is session                 # layout-only change: re-arranged in place
    assert len(env.runtime.profile.layout.slots) == 4


def test_hotkeys_tab_rows_and_capture(env):
    w = env.win
    hp = page(w, "Hotkeys")
    assert list(hp.edits) == [f"client:{i}" for i in range(1, 6)] + \
        ["cycle_next", "cycle_prev", "toggle_hover", "reapply_layout"]
    assert hp.edits["client:1"].hotkey() == "Ctrl+F1"
    press(hp.edits["reapply_layout"], Qt.Key.Key_R, Qt.KeyboardModifier.ControlModifier
          | Qt.KeyboardModifier.AltModifier, 0x52)
    assert w.draft.hotkeys.reapply_layout == "Ctrl+Alt+R" and w.dirty


def test_hotkey_conflicts_show_in_red(env):
    w = env.win
    hp = page(w, "Hotkeys")
    press(hp.edits["client:2"], Qt.Key.Key_F1, Qt.KeyboardModifier.ControlModifier, 0x70)
    assert hp.problems["client:2"].text() == "same keys as Client 1"
    assert "#d9534f" in hp.problems["client:2"].styleSheet()
    assert hp.problems["client:1"].text() == ""


def test_live_registration_failures_are_shown(qtbot, tmp_path):
    s = build_service(tmp_path, deny={(MOD_CONTROL, 0x71)})
    s.service.start()
    w = SettingsWindow(s.service, s.fake)
    qtbot.addWidget(w)
    hp = page(w, "Hotkeys")
    assert hp.problems["client:2"].text() == "already used by another program"
    w.select_profile("EverQuest")                          # inactive profile: no live failures
    assert hp.problems["client:2"].text() == ""


def test_capturing_suspends_global_hotkeys(env):
    hp = page(env.win, "Hotkeys")
    assert len(env.reg.registered) == 8                   # 5 clients + 3 actions
    focus(hp.edits["client:1"], True)
    assert hp.captures == 1 and env.reg.registered == {}
    focus(hp.edits["client:1"], False)
    assert hp.captures == 0 and len(env.reg.registered) == 8
    focus(hp.edits["client:3"], True)
    env.win.ask_unsaved = lambda: "discard"
    env.win.close()                                        # closing mid-capture restores hotkeys
    assert len(env.reg.registered) == 8


def test_adding_a_client_adds_a_hotkey_row(env):
    page(env.win, "Clients").add_btn.click()
    assert "client:6" in page(env.win, "Hotkeys").edits
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_settings_window.py -q`
Expected: the new tests fail with `KeyError: 'Layout'` / `KeyError: 'Hotkeys'`.

- [ ] **Step 3: Implement**

`kingdomwindows/ui/settings/layout_page.py`:
```python
"""Layout tab: hosts the visual LayoutEditor for the draft profile."""
from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ..layout_editor import LayoutEditor


class LayoutPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.editor = LayoutEditor()
        hint = QLabel("Drag a slot to move it, drag its corner square to resize it. The main slot "
                      "(yellow) is where Ctrl+F-keys put a client. Click Apply to see it on screen.")
        hint.setWordWrap(True)
        root = QVBoxLayout(self)
        root.addWidget(hint)
        root.addWidget(self.editor, 1)
        self.editor.changed.connect(self._changed)

    def load(self, profile, active: bool) -> None:
        self.editor.set_layout(profile.layout, self.window.api.monitors())

    def _changed(self) -> None:
        self.window.draft.layout = self.editor.get_layout()
        self.window.mark_dirty()
```

`kingdomwindows/ui/settings/hotkeys_page.py`:
```python
"""Hotkeys tab: one capture box per client and action; problems shown in red."""
from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from ...model.profile import hotkey_conflicts, hotkey_fields, set_hotkey
from ..hotkey_edit import HotkeyEdit

ERROR_STYLE = "color: #d9534f"


class HotkeysPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.active = False
        self.captures = 0
        self.edits: dict[str, HotkeyEdit] = {}
        self.problems: dict[str, QLabel] = {}
        hint = QLabel("Click a box and press the new keys (at least one of Ctrl, Alt, Shift or Win). "
                      "Backspace clears a hotkey, Esc leaves the box. Your hotkeys are paused while a "
                      "box is selected.")
        hint.setWordWrap(True)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.grid_host)
        root = QVBoxLayout(self)
        root.addWidget(hint)
        root.addWidget(scroll, 1)

    # ---- page protocol ----------------------------------------------------------------
    def load(self, profile, active: bool) -> None:
        self.active = active
        self._build_rows()

    def draft_changed(self) -> None:
        if len(self.edits) != len(self._fields()):
            self._build_rows()                    # clients were added or removed
        else:
            self._show_problems()

    def refresh_live(self) -> None:
        self._show_problems()

    def shutdown(self) -> None:
        if self.captures:
            self.captures = 0
            self.window.service.resume_hotkeys()

    # ---- rows -------------------------------------------------------------------------
    def _fields(self) -> list[tuple[str, str, str]]:
        draft = self.window.draft
        return hotkey_fields(draft.hotkeys, len(draft.clients))

    def _build_rows(self) -> None:
        if self.captures:                         # a box being rebuilt may hold the focus
            self.shutdown()
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.edits, self.problems = {}, {}
        for row, (field, label, text) in enumerate(self._fields()):
            edit = HotkeyEdit(text)
            problem = QLabel()
            problem.setStyleSheet(ERROR_STYLE)
            edit.hotkeyChanged.connect(lambda t, f=field: self._edited(f, t))
            edit.captureStarted.connect(self._capture_started)
            edit.captureEnded.connect(self._capture_ended)
            self.grid.addWidget(QLabel(label), row, 0)
            self.grid.addWidget(edit, row, 1)
            self.grid.addWidget(problem, row, 2)
            self.edits[field], self.problems[field] = edit, problem
        self.grid.setColumnStretch(2, 1)
        self._show_problems()

    def _edited(self, field: str, text: str) -> None:
        set_hotkey(self.window.draft.hotkeys, field, text)
        self.window.mark_dirty()

    def _show_problems(self) -> None:
        draft = self.window.draft
        problems = hotkey_conflicts(draft.hotkeys, len(draft.clients))
        live = (self.window.service.hotkey_failures()
                if self.active and not self.window.dirty and not self.captures else {})
        for field, label in self.problems.items():
            label.setText(problems.get(field) or live.get(field, ""))

    # ---- capture: our own global hotkeys would swallow the keys being typed ----------
    def _capture_started(self) -> None:
        self.captures += 1
        if self.captures == 1:
            self.window.service.suspend_hotkeys()
        self._show_problems()

    def _capture_ended(self) -> None:
        if self.captures == 0:
            return
        self.captures -= 1
        if self.captures == 0:
            self.window.service.resume_hotkeys()
        self._show_problems()
```

In `kingdomwindows/ui/settings/window.py`, add `from .hotkeys_page import HotkeysPage` and `from .layout_page import LayoutPage`. Change `_build_pages` to:
```python
    def _build_pages(self) -> list[tuple[str, QWidget]]:
        return [("Profiles", ProfilesPage(self)), ("Clients", ClientsPage(self)),
                ("Layout", LayoutPage(self)), ("Hotkeys", HotkeysPage(self)),
                ("Options", OptionsPage(self))]
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python -m pytest tests/test_settings_window.py -q`
Expected: 24 passed. Then run `.venv\Scripts\python -m pytest -q`: all pass.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/ui/settings tests/test_settings_window.py
git commit -m "feat: Layout and Hotkeys tabs in Settings"
```

---

### Task 13: App wiring (service, Settings window, tray, restart race)

**Files:**
- Modify: `kingdomwindows/app.py`
- Modify: `kingdomwindows/ui/tray.py`
- Modify: `kingdomwindows/win32/process.py` (`restart_as_admin`)
- Test: `tests/test_process.py`, `tests/test_single_instance.py`, `tests/integration/test_app_smoke.py` (append)
- Docs: `README.md`, `docs/manual-test-checklist.md`

**Interfaces:**
- Consumes:
  - `ProfileLibrary` (Task 5)
  - `KingdomService` (Task 6): `start`, `switch`, `reload`, `names`, `get`, `active_name`
  - `PROFILES_CHANGED` (Task 1)
  - `SettingsWindow` (Tasks 10–12), including its `ask_unsaved` hook
- Produces:
  - `AppController` gains:
    - `library`, `service`, `settings_window: SettingsWindow | None` and `instance_server: QLocalServer | None`
    - `profiles` (a read-only property returning copies, used by the smoke tests)
    - `open_settings()`
  - `AppController.switch_profile` and `reload_profiles` delegate to the service. `launch_all` is unchanged apart from its message.
  - `process.RESTARTED_FLAG = "--restarted"`. `restart_as_admin()` passes it to the elevated copy, without duplicating it.
  - `app._acquire_single_instance(wait_ms: int = 0) -> QLocalServer | None`: while another instance answers and `wait_ms` has not run out, it waits 250 ms and retries. After that it hands over ("show") and returns None. A failed `listen` is logged.
  - Tray: a new top item **Settings…** (bold), plus double-click on the icon, both call `open_settings`. A second start of the app opens Settings in the running instance.

- [ ] **Step 1: Write the failing tests**

`tests/test_process.py`:
```python
import sys
from types import SimpleNamespace

from kingdomwindows.win32 import process


def fake_shell(monkeypatch, result=42):
    calls = []
    shell = SimpleNamespace(ShellExecuteW=lambda *args: calls.append(args) or result)
    monkeypatch.setattr(process.ctypes, "windll", SimpleNamespace(shell32=shell), raising=False)
    return calls


def test_restart_as_admin_marks_the_new_instance(monkeypatch):
    calls = fake_shell(monkeypatch)
    monkeypatch.setattr(process.sys, "argv", ["kingdomwindows"])
    assert process.restart_as_admin()
    _hwnd, verb, exe, params, _cwd, _show = calls[0]
    assert (verb, exe, params) == ("runas", sys.executable, "-m kingdomwindows --restarted")


def test_restart_flag_is_not_duplicated_and_frozen_build_has_no_module(monkeypatch):
    calls = fake_shell(monkeypatch)
    monkeypatch.setattr(process.sys, "argv", ["KingdomWindows.exe", "--restarted"])
    monkeypatch.setattr(process.sys, "frozen", True, raising=False)
    process.restart_as_admin()
    assert calls[0][3] == "--restarted"


def test_refused_uac_prompt_returns_false(monkeypatch):
    fake_shell(monkeypatch, result=5)
    monkeypatch.setattr(process.sys, "argv", ["kingdomwindows"])
    assert not process.restart_as_admin()
```

`tests/test_single_instance.py`:
```python
import uuid

from kingdomwindows import app


def test_second_instance_hands_over(qapp, monkeypatch):
    monkeypatch.setattr(app, "INSTANCE_KEY", f"KingdomWindows.Test.{uuid.uuid4()}")
    first = app._acquire_single_instance()
    try:
        assert first is not None and first.isListening()
        assert app._acquire_single_instance() is None
    finally:
        first.close()


def test_restarted_instance_waits_for_the_old_one_to_exit(qapp, monkeypatch):
    monkeypatch.setattr(app, "INSTANCE_KEY", f"KingdomWindows.Test.{uuid.uuid4()}")
    old = app._acquire_single_instance()
    waits = []
    monkeypatch.setattr(app.time, "sleep", lambda s: waits.append(s) or old.close())
    new = app._acquire_single_instance(wait_ms=5000)
    try:
        assert waits == [0.25] and new is not None and new.isListening()
    finally:
        new.close()
```

Append to `tests/integration/test_app_smoke.py`:
```python
def test_settings_window_opens_once_and_closes_on_shutdown(qtbot, tmp_path, qapp):
    ctl = AppController(qapp, safe_store(tmp_path))
    try:
        ctl.open_settings()
        w = ctl.settings_window
        ctl.open_settings()
        assert ctl.settings_window is w and w.isVisible()
        assert w.original_name == ctl.service.active_name == ctl.profiles[0].name
        ctl.switch_profile("EverQuest")
        profiles_list = dict(w.pages)["Profiles"].list
        assert "EverQuest (active)" in [profiles_list.item(i).text() for i in range(profiles_list.count())]
        w.mark_dirty()                                  # unsaved changes must not block shutdown
    finally:
        ctl.shutdown()
    qtbot.waitUntil(lambda: ctl.settings_window is None, timeout=2000)


def test_tray_lists_profiles_from_the_service(qtbot, tmp_path, qapp):
    ctl = AppController(qapp, safe_store(tmp_path))
    try:
        names = [a.text() for a in ctl.tray.profile_menu.actions()]
        assert names == ctl.service.names()
        ctl.service.create()                            # PROFILES_CHANGED updates the tray
        assert [a.text() for a in ctl.tray.profile_menu.actions()][-1] == "New profile"
    finally:
        ctl.shutdown()
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_process.py tests/test_single_instance.py -q`
Expected:
- `tests/test_process.py` fails: params do not end with `--restarted`.
- `tests/test_single_instance.py` fails with `AttributeError: module 'kingdomwindows.app' has no attribute 'time'` (and `_acquire_single_instance()` takes no `wait_ms`).

- [ ] **Step 3: Implement**

In `kingdomwindows/win32/process.py`, replace `restart_as_admin` with:
```python
RESTARTED_FLAG = "--restarted"   # tells the new copy to wait for this one to exit


def restart_as_admin() -> bool:
    """Start an elevated copy of this app. True if the UAC prompt was accepted."""
    args = [a for a in sys.argv[1:] if a != RESTARTED_FLAG] + [RESTARTED_FLAG]
    if getattr(sys, "frozen", False):
        exe, params = sys.executable, subprocess.list2cmdline(args)
    else:
        exe, params = sys.executable, subprocess.list2cmdline(["-m", "kingdomwindows", *args])
    result = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
    return result > 32
```

In `kingdomwindows/ui/tray.py`:
- In `Tray.__init__`, right after `self.menu = QMenu()`, add:
```python
        self.settings_action = self._add("Settings…", controller.open_settings)
        font = self.settings_action.font()
        font.setBold(True)
        self.settings_action.setFont(font)
        self.menu.addSeparator()
```
- After `self.icon.setContextMenu(self.menu)`, add:
```python
        self.icon.activated.connect(self._activated)
```
- Add this method to `Tray`:
```python
    def _activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.ctl.open_settings()
```
- Keep every existing item, including "Open profiles folder" and "Reload profiles", for people who edit the JSON files by hand.

In `kingdomwindows/app.py`:
- Add `import time` to the imports.
- Add `from PySide6.QtCore import Qt, QTimer` (replacing `from PySide6.QtCore import QTimer`).
- Add these imports:
```python
from .engine.events import ELEVATION, HOVER_STATE, PROFILES_CHANGED, WARNING, EventBus
from .profiles import ProfileLibrary
from .service import KingdomService
```
- Replace the body of `AppController.__init__` through `self.switch_profile(...)`, and the methods `switch_profile` and `reload_profiles`, with:
```python
class AppController:
    def __init__(self, app: QApplication, store: Store, api=None,
                 settings=None, settings_warnings: list[str] | None = None):
        self.app = app
        self.store = store
        self.api = api or RealWinAPI()
        self.bus = EventBus()
        self.sink = HotkeySink(self._on_hotkey)
        self.runtime = Runtime(self.api, self.bus, process.launch,
                               registrar=Win32HotkeyRegistrar(self.sink.hwnd))
        if settings is None:
            settings, settings_warnings = store.load_settings()
        self.settings = settings
        self._launch_generation = 0
        self._active = ""
        self.settings_window = None
        self.instance_server = None
        self.library = ProfileLibrary(store, self.api.monitors)
        self.service = KingdomService(store, self.library, self.runtime, settings, self.bus)
        self.tray = Tray(self)
        self.overlay = OverlayManager(self.runtime, self.bus, self.api)
        self.bus.subscribe(WARNING, lambda text: self.tray.notify("KingdomWindows", text, warn=True))
        self.bus.subscribe(ELEVATION, self._on_elevation)
        self.bus.subscribe(HOVER_STATE, lambda paused, enabled: self.tray.set_hover_paused(paused))
        self.bus.subscribe(PROFILES_CHANGED, self._on_profiles_changed)
        for text in settings_warnings or []:
            self.tray.notify("KingdomWindows", text, warn=True)
        self.poll_timer = QTimer()
        self.poll_timer.timeout.connect(self.runtime.poll)
        self.poll_timer.start(POLL_MS)
        self.hover_timer = QTimer()
        self.hover_timer.timeout.connect(self.runtime.hover_tick)
        self.hover_timer.start(HOVER_MS)
        warnings, failures = self.service.start()
        for text in warnings:
            self.tray.notify("KingdomWindows", text, warn=True)
        self._report_failures(failures)

    @property
    def profiles(self):
        """Copies of all profiles, in menu order (read-only view for tests and diagnostics)."""
        return [self.service.get(name) for name in self.service.names()]

    # ---- profile management ----
    def switch_profile(self, name: str) -> None:
        self._report_failures(self.service.switch(name))

    def reload_profiles(self) -> None:
        warnings, failures = self.service.reload()
        for text in warnings:
            self.tray.notify("KingdomWindows", text, warn=True)
        self._report_failures(failures)

    def _report_failures(self, failures: list[str]) -> None:
        if failures:
            self.tray.notify("Some hotkeys could not be registered", "\n".join(failures), warn=True)

    def _on_profiles_changed(self, names: list[str], active: str) -> None:
        if active != self._active:
            self._active = active
            self._launch_generation += 1    # cancels launches queued for the previous profile
            self.tray.set_hover_paused(False)
            log.info("profile active: %s", active)
        self.tray.set_profiles(names, active)

    def open_settings(self) -> None:
        if self.settings_window is None:
            from .ui.settings.window import SettingsWindow
            window = SettingsWindow(self.service, self.api)
            window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            window.destroyed.connect(self._settings_closed)
            self.settings_window = window
        self.settings_window.show()
        self.settings_window.raise_()
        self.settings_window.activateWindow()

    def _settings_closed(self, *_args) -> None:
        self.settings_window = None

    def _close_settings(self) -> None:
        if self.settings_window is not None:
            self.settings_window.ask_unsaved = lambda: "discard"   # exiting: never block on a dialog
            self.settings_window.close()
```
- In `launch_all`, change the "No clients to launch" message to:
```python
            self.tray.notify("KingdomWindows", "No clients to launch. Open Settings → Clients and set "
                             "the program to launch for each client.")
```
- Replace `restart_as_admin` with:
```python
    def restart_as_admin(self) -> None:
        if process.restart_as_admin():
            if self.instance_server is not None:
                self.instance_server.close()     # let the elevated copy take over right away
            self.exit()
```
- In `shutdown`, make `("close settings", self._close_settings)` the first entry of the steps tuple.
- Replace `_acquire_single_instance` and `_on_second_instance` with:
```python
def _acquire_single_instance(wait_ms: int = 0) -> QLocalServer | None:
    """Our instance server, or None if another instance is running (it was asked to show itself).
    wait_ms > 0 (after "Restart as administrator"): give the old instance that long to exit."""
    deadline = time.monotonic() + wait_ms / 1000
    while True:
        sock = QLocalSocket()
        sock.connectToServer(INSTANCE_KEY)
        if not sock.waitForConnected(300):
            break
        if time.monotonic() >= deadline:
            sock.write(b"show")
            sock.flush()
            sock.waitForBytesWritten(300)
            return None
        sock.abort()
        time.sleep(0.25)
    QLocalServer.removeServer(INSTANCE_KEY)
    server = QLocalServer()
    if not server.listen(INSTANCE_KEY):
        log.error("single-instance server could not listen: %s", server.errorString())
    return server


def _on_second_instance(server: QLocalServer, ctl: AppController) -> None:
    sock = server.nextPendingConnection()
    if sock is not None:
        sock.deleteLater()
    ctl.open_settings()
```
- In `main()`:
  - Replace `server = _acquire_single_instance()` with:
```python
    server = _acquire_single_instance(wait_ms=5000 if process.RESTARTED_FLAG in sys.argv else 0)
```
  - After `ctl = AppController(...)`, add `ctl.instance_server = server`.

Update the docs.

In `README.md`:
- Replace the "Profiles" section with:
```markdown
## Settings

Tray → **Settings…** (or double-click the tray icon). The tabs are:
- **Profiles**: create, duplicate, delete and rename profiles. Choose which programs belong to the game.
- **Clients**: names, characters, and the program to launch for each client. Shows what is running where. **Assign window…** tells the app which game window is which client: click it, then click the window.
- **Layout**: drag and resize slots on a picture of your monitors, or start from **Presets…**. The yellow slot is the main slot.
- **Hotkeys**: click a box and press the new keys. Conflicts and keys taken by other programs show in red.
- **Options**: borderless, hover focus, launch delay, window titles and overlay colors.

**Save** stores your changes. **Apply** also makes the profile active and arranges the windows. **Revert** throws your changes away.

Profiles are JSON files in `%APPDATA%\KingdomWindows\profiles\` (tray → Open profiles folder). If you edit one by hand, use tray → Reload profiles. Invalid files are renamed to `*.bad`.
```
- Add a line to the "Default hotkeys" table: `| (none by default) | Re-apply layout (set one in Settings → Hotkeys) |`.

In `docs/manual-test-checklist.md`, append:
```markdown

## Settings window (Plan 2)

- [ ] Tray → Settings… opens the window; double-clicking the tray icon and starting the app a second time both bring the same window to the front.
- [ ] Profiles: New, Duplicate, rename, Delete (with confirmation); the tray Profile menu follows each change immediately.
- [ ] Switching profiles with unsaved changes asks Save / Discard / Cancel, and each choice does what it says.
- [ ] Layout: dragging a slot snaps to monitor edges and other slots; dragging onto the second monitor moves it there; the corner handle resizes; Keep aspect ratio holds the monitor's shape.
- [ ] Layout: Presets… → Main + strip / Grid / Main + grid / Grid across all monitors each produce the expected slots; Apply re-arranges the running clients without restarting them.
- [ ] Clients: status column shows Main slot / Slot N / Not running live while clients start and close.
- [ ] Clients: with 6 game windows and 5 clients, the sixth appears under "Game windows without a client"; Assign window… on Client 1 and clicking that window makes it Client 1 (title and slot change).
- [ ] Assign window… then Cancel (or wait 15 s) does nothing; clicking Notepad shows a red message.
- [ ] Hotkeys: while a box is selected, Ctrl+F2 does not swap clients; after leaving the box it works again. Setting two actions to the same keys shows a red "same keys as" message.
- [ ] A hotkey taken by another program shows "already used by another program" in red after Apply.
- [ ] Options: changing border colors and Apply updates the overlay; turning off hover stops hover focus.
- [ ] Invalid input (empty process names, bad title regex) shows a red message in the status line and nothing is saved.
- [ ] Restart as administrator: the elevated copy starts, takes over the tray and Settings opens with a second start.
- [ ] Exit while Settings has unsaved changes: the app exits without a dialog and restores the windows.
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python -m pytest -q`
Expected: all pass.

Run: `.venv\Scripts\python -m pytest -m integration -q` (do not touch the mouse)
Expected: all pass. That is the earlier 14 plus 2 new tests.

- [ ] **Step 5: Commit**

```bash
git add kingdomwindows/app.py kingdomwindows/ui/tray.py kingdomwindows/win32/process.py tests/test_process.py tests/test_single_instance.py tests/integration/test_app_smoke.py README.md docs/manual-test-checklist.md
git commit -m "feat: wire KingdomService and the Settings window into the app"
```

---

### Task 14: Packaging (PyInstaller one-folder build, zipped)

**Files:**
- Create: `packaging/launch.py`, `packaging/app.manifest`, `packaging/KingdomWindows.spec`
- Create: `scripts/build.py`
- Modify: `kingdomwindows/__init__.py` and `pyproject.toml` (version `0.2.0`, `pyinstaller` dev dependency)
- Test: `tests/test_packaging.py`
- Docs: `README.md`

**Interfaces:**
- Consumes: `kingdomwindows.__version__`, `kingdomwindows.app.main` and `ui.tray.make_icon`.
- Produces: `scripts/build.py` with:
  - `make_icon(path: Path) -> None`
  - `run_pyinstaller() -> Path`, which returns the built folder
  - `check_manifest(exe: Path) -> None`, which raises `SystemExit` if PerMonitorV2 is missing
  - `zip_folder(folder: Path, zip_path: Path) -> None`, whose entries go under a top-level `KingdomWindows/`
  - `main() -> int`
  - output: `dist/KingdomWindows/KingdomWindows.exe` and `dist/KingdomWindows-0.2.0.zip`

- [ ] **Step 1: Write the failing tests**

`tests/test_packaging.py`:
```python
import importlib.util
import tomllib
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest

import kingdomwindows

ROOT = Path(__file__).resolve().parent.parent
PACKAGING = ROOT / "packaging"


def load_build():
    spec = importlib.util.spec_from_file_location("kw_build", ROOT / "scripts" / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_versions_match():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["version"] == kingdomwindows.__version__ == "0.2.0"
    assert any(d.startswith("pyinstaller") for d in pyproject["project"]["optional-dependencies"]["dev"])


def test_manifest_declares_dpi_awareness_and_as_invoker():
    text = (PACKAGING / "app.manifest").read_text(encoding="utf-8")
    root = ET.fromstring(text)                       # well-formed XML
    ns = {"a": "urn:schemas-microsoft-com:asm.v1"}
    assert root.find("a:assemblyIdentity", ns).get("version") == kingdomwindows.__version__ + ".0"
    assert "<dpiAwareness" in text and ">PerMonitorV2<" in text
    assert 'level="asInvoker"' in text


def test_spec_references_existing_files():
    spec = (PACKAGING / "KingdomWindows.spec").read_text(encoding="utf-8")
    for needed in ('"launch.py"', '"app.manifest"', 'name="KingdomWindows"', "console=False",
                   "COLLECT("):
        assert needed in spec
    assert (PACKAGING / "launch.py").exists() and (PACKAGING / "app.manifest").exists()


def test_zip_folder_puts_files_under_one_top_folder(tmp_path):
    build = load_build()
    folder = tmp_path / "KingdomWindows"
    (folder / "sub").mkdir(parents=True)
    (folder / "KingdomWindows.exe").write_bytes(b"MZ")
    (folder / "sub" / "a.dll").write_bytes(b"x")
    zip_path = tmp_path / "out.zip"
    build.zip_folder(folder, zip_path)
    with zipfile.ZipFile(zip_path) as z:
        assert sorted(z.namelist()) == ["KingdomWindows/KingdomWindows.exe", "KingdomWindows/sub/a.dll"]


def test_check_manifest(tmp_path):
    build = load_build()
    good, bad = tmp_path / "good.exe", tmp_path / "bad.exe"
    good.write_bytes(b"MZ...<dpiAwareness>PerMonitorV2</dpiAwareness>...")
    bad.write_bytes(b"MZ...")
    build.check_manifest(good)
    with pytest.raises(SystemExit):
        build.check_manifest(bad)


def test_make_icon_writes_an_ico(qapp, tmp_path):
    build = load_build()
    path = tmp_path / "icons" / "kw.ico"
    build.make_icon(path)
    assert path.read_bytes()[:4] == b"\x00\x00\x01\x00"     # ICO header
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_packaging.py -q`
Expected: failures. The version is still `0.1.0`, `packaging/app.manifest` is missing, and `scripts/build.py` is missing.

- [ ] **Step 3: Implement**

`kingdomwindows/__init__.py`:
```python
"""KingdomWindows: multiboxing window manager."""
__version__ = "0.2.0"
```

In `pyproject.toml`, set `version = "0.2.0"` and change the dev dependencies to:
```toml
dev = ["pytest>=8", "pytest-qt>=4.4", "pyinstaller>=6.10"]
```

`packaging/launch.py`:
```python
"""Entry point of the frozen (PyInstaller) build."""
import sys

from kingdomwindows.app import main

if __name__ == "__main__":
    sys.exit(main())
```

`packaging/app.manifest`:
```xml
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <assemblyIdentity type="win32" name="KingdomWindows" version="0.2.0.0" processorArchitecture="amd64"/>
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3">
    <security>
      <requestedPrivileges>
        <requestedExecutionLevel level="asInvoker" uiAccess="false"/>
      </requestedPrivileges>
    </security>
  </trustInfo>
  <compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1">
    <application>
      <!-- Windows 10 and 11 -->
      <supportedOS Id="{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}"/>
    </application>
  </compatibility>
  <application xmlns="urn:schemas-microsoft-com:asm.v3">
    <windowsSettings>
      <dpiAware xmlns="http://schemas.microsoft.com/SMI/2005/WindowsSettings">true/pm</dpiAware>
      <dpiAwareness xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">PerMonitorV2</dpiAwareness>
      <longPathAware xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">true</longPathAware>
    </windowsSettings>
  </application>
  <dependency>
    <dependentAssembly>
      <assemblyIdentity type="win32" name="Microsoft.Windows.Common-Controls" version="6.0.0.0"
                        processorArchitecture="*" publicKeyToken="6595b64144ccf1df" language="*"/>
    </dependentAssembly>
  </dependency>
</assembly>
```

`packaging/KingdomWindows.spec`:
```python
# PyInstaller spec: one-folder build of KingdomWindows. Run it through scripts/build.py.
# SPECPATH (set by PyInstaller) is the folder containing this file.
import os

ROOT = os.path.dirname(SPECPATH)
HERE = SPECPATH

a = Analysis(
    [os.path.join(HERE, "launch.py")],
    pathex=[ROOT],
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml",
              "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.QtMultimedia", "PySide6.Qt3DCore"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="KingdomWindows",
    console=False,
    upx=False,
    icon=os.path.join(ROOT, "build", "kingdomwindows.ico"),
    manifest=os.path.join(HERE, "app.manifest"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="KingdomWindows", upx=False)
```

`scripts/build.py`:
```python
"""Build the release zip: dist/KingdomWindows-<version>.zip (PyInstaller one-folder build).

Run from the repository root:  .venv\\Scripts\\python scripts/build.py
"""
from __future__ import annotations

import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from kingdomwindows import __version__  # noqa: E402

ICON = ROOT / "build" / "kingdomwindows.ico"
SPEC = ROOT / "packaging" / "KingdomWindows.spec"
DIST = ROOT / "dist"


def make_icon(path: Path) -> None:
    """Write the tray icon as a Windows .ico (PyInstaller embeds it in the exe)."""
    from PySide6.QtGui import QGuiApplication

    from kingdomwindows.ui.tray import make_icon as tray_icon
    _app = QGuiApplication.instance() or QGuiApplication([])
    path.parent.mkdir(parents=True, exist_ok=True)
    if not tray_icon().pixmap(64, 64).save(str(path), "ICO"):
        raise SystemExit(f"could not write {path}")


def run_pyinstaller() -> Path:
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                    "--distpath", str(DIST), "--workpath", str(ROOT / "build" / "pyinstaller"),
                    str(SPEC)], check=True, cwd=ROOT)
    return DIST / "KingdomWindows"


def check_manifest(exe: Path) -> None:
    if b"PerMonitorV2" not in exe.read_bytes():
        raise SystemExit(f"{exe} has no PerMonitorV2 manifest")


def zip_folder(folder: Path, zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                z.write(f, (Path("KingdomWindows") / f.relative_to(folder)).as_posix())


def main() -> int:
    make_icon(ICON)
    folder = run_pyinstaller()
    check_manifest(folder / "KingdomWindows.exe")
    zip_path = DIST / f"KingdomWindows-{__version__}.zip"
    zip_folder(folder, zip_path)
    print(f"built {zip_path} ({zip_path.stat().st_size // 1_000_000} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

In `README.md`, add before "## Tests":
```markdown
## Build a release

    .venv\Scripts\python -m pip install -e ".[dev]"
    .venv\Scripts\python scripts/build.py

This writes `dist/KingdomWindows/KingdomWindows.exe` and `dist/KingdomWindows-<version>.zip`. Unzip anywhere and run `KingdomWindows.exe`. No installer is needed. Settings and profiles stay in `%APPDATA%\KingdomWindows\`.
```

- [ ] **Step 4: Run the tests, then build for real**

Run: `.venv\Scripts\python -m pip install -e ".[dev]"`, then `.venv\Scripts\python -m pytest tests/test_packaging.py -q`
Expected: 6 passed.

Run: `.venv\Scripts\python -m pytest -q`
Expected: all pass.

Run: `.venv\Scripts\python scripts/build.py`
Expected: PyInstaller finishes, then `built ...\dist\KingdomWindows-0.2.0.zip (NN MB)` is printed.

Smoke-check the build:
1. Start `dist\KingdomWindows\KingdomWindows.exe`. The tray icon appears and Settings… opens.
2. Exit from the tray.
3. Check that `dist\KingdomWindows\` contains no `Qt6WebEngine*` files.

- [ ] **Step 5: Commit**

```bash
git add packaging scripts kingdomwindows/__init__.py pyproject.toml tests/test_packaging.py README.md
git commit -m "build: PyInstaller one-folder package zipped as KingdomWindows-<version>.zip"
```

---

## After all tasks

- Run the whole suite: `.venv\Scripts\python -m pytest -q`, then `.venv\Scripts\python -m pytest -m integration -q`.
- Go through the "Settings window (Plan 2)" section of `docs/manual-test-checklist.md` with a real game.
- In `docs/superpowers/plans/2026-12-20-kingdomwindows-core-followups.md`, tick off the follow-ups this plan fixed:
  - unsubscribe
  - exception-safe load
  - unplaced reconsideration
  - duplicate hotkeys
  - hover-toggle note
  - restart race
  - profile name/file collisions
