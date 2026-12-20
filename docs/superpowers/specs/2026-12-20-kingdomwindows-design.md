# KingdomWindows: Design Spec

**Date:** 2026-12-20
**Status:** Approved in brainstorming; awaiting written-spec review

## 1. Purpose

KingdomWindows is a Windows desktop app for multiboxing. It arranges several game client windows (World of Warcraft, EverQuest, EVE Online, or any windowed game) into a layout of slots: one large **main** slot and any number of smaller ones, across one or more monitors. It switches between clients with hotkeys and mouse hover.

The first target is a small WoW group (2–5 clients) on one monitor. The design must also handle many clients (EverQuest, EVE) and layouts that span two or more monitors, for any game.

### Goals

- Arrange game windows into user-defined layouts, either borderless or with borders.
- **Hover:** the client under the mouse gets focus where it is. Nothing moves.
- **Hotkey (Ctrl+F1…F12 by default):** the matching client swaps into the main slot and gets focus.
- **Cycle hotkeys (next and previous):** do the same as a hotkey swap, stepping through clients in order.
- Profiles per game setup, a visual layout editor with presets, and the option to launch clients or adopt ones already running.
- A click-through overlay that shows slot labels and highlights the focused client.

### Non-goals

- **Input broadcasting** (sending one keystroke to several clients) and key or mouse repeating. Several games' rules prohibit these. Excluded on purpose.
- Exclusive fullscreen games. Clients must run in windowed or borderless-windowed mode.
- More than one active profile at the same time.
- Live thumbnails (DWM previews). This can be added later; v1 resizes the real windows.
- Constant re-snapping of windows the user has moved.
- Platforms other than Windows 10/11.

## 2. Technology

- Python 3.13
- **PySide6** (Qt): UI, tray icon, layout editor, overlays, event loop
- **pywin32** + **ctypes**: Win32 calls
- **psutil**: process information
- **pytest**, **pytest-qt**: tests
- **PyInstaller**: one-folder build, shipped as a zipped folder containing `KingdomWindows.exe`

## 3. Architecture

A single process that runs in the system tray. **All logic runs on the Qt main thread:**
- Hotkey messages arrive through a native event filter.
- The hover check runs on a `QTimer`.
- Client discovery runs on a `QTimer`.

Because nothing runs in parallel, hover and hotkey actions can never race each other.

```
kingdomwindows/
  app.py              startup: DPI awareness, single-instance mutex, load settings, wire modules, Qt loop
  win32/              the only code that calls Win32 directly
    windows.py        enumerate, rect get/set, deferred multi-move, style get/set, title get/set,
                      restore from minimized, window under point, top-level ancestor, process id
    focus.py          SetForegroundWindow plus fallbacks (Alt press, AttachThreadInput), foreground query
    monitors.py       list monitors (device name, resolution, work area, position), DPI
    hotkeys.py        RegisterHotKey / UnregisterHotKey, WM_HOTKEY decode
    process.py        launch process, exe name of a PID, elevation check
  model/              plain dataclasses + JSON (de)serialization + validation; no Win32, no Qt
    profile.py        Profile, MatchRule, ClientDef, HotkeyMap, ProfileOptions
    layout.py         Layout, Slot (monitor_id, rect, is_main), presets
    settings.py       global settings (last profile, hover default, log level)
  engine/             all window-state changes; depends on win32 (via an interface) + model
    tracker.py        ClientTracker: discover, identify, adopt, launch, detect exit/return
    arranger.py       Arranger: apply layout, borderless, swap, release, re-apply
    focus.py          FocusController: the only place focus changes
    hover.py          HoverWatcher: hover rules (delay, buttons, cooldown, pause, game-foreground)
    events.py         event bus: client_added/removed, focus_changed, layout_applied, warning
  input/
    hotkey_service.py maps registered hotkeys to engine actions
  ui/
    tray.py           tray icon + menu
    settings_window.py tabs: Profiles, Clients, Layout, Hotkeys, Options
    layout_editor.py  QGraphicsView monitor canvas, draggable/resizable slots
    overlay.py        one click-through always-on-top overlay per monitor
```

### Main rules

1. Only `win32/` imports Win32 APIs. The engine talks to it through an interface (a `Protocol`), so tests can swap in a fake Windows layer that keeps imaginary windows in memory.
2. Only `engine/` changes window state. Only `FocusController` changes focus.
3. The UI calls engine methods and subscribes to engine events. The engine never imports UI code.
4. The UI can be closed or rebuilt at any time without affecting the engine's state.

## 4. Data model

### Profile

| Field | Description |
|---|---|
| `name` | e.g. "WoW 5-box" |
| `match` | `process_names: list[str]` (case-insensitive, e.g. `["Wow.exe"]`), `title_regex: str \| None` |
| `clients` | ordered `list[ClientDef]`. Client number = position + 1 |
| `layout` | `Layout` |
| `hotkeys` | client hotkeys, `cycle_next`, `cycle_prev`, `toggle_hover`, `reapply_layout` (optional) |
| `options` | `borderless: bool = true`, `hover_enabled: bool = true`, `hover_delay_ms: int = 150`, `hover_only_when_game_foreground: bool = true`, `launch_delay_s: float = 3.0`, `rename_titles: bool = true`, overlay colors and border widths |

**ClientDef:** `name` (e.g. "Tank"), optional `launch` (`exe_path`, `args`, `working_dir`), optional `character` (used to match the EVE title).

**Default hotkeys:** Ctrl+F1…Ctrl+F12 for clients 1–12, Ctrl+Alt+Right = cycle next, Ctrl+Alt+Left = cycle previous, Ctrl+Alt+H = toggle hover. Re-apply layout has no default. Every hotkey can be changed.

Hotkeys are registered system-wide (`RegisterHotKey`), so they work whichever app has focus, and other apps don't receive them while KingdomWindows runs. That's why the defaults avoid common shortcuts such as Ctrl+Tab, which browsers use to switch tabs.

### Layout

- `slots: list[Slot]`, with exactly one `is_main = true`.
- Slot: `monitor_id` (device name + resolution, e.g. `\\.\DISPLAY1@2560x1440`) and `rect` (x, y, w, h) in physical pixels, measured from that monitor's top-left corner.
- **Slot assignment:** clients fill the main slot and other slots in client order when first adopted. After that, swaps change which client is in which slot. The current assignment is runtime state only and is not saved.
- **Presets** generate a Layout from parameters:
  - `main_plus_strip(monitor, side ∈ {bottom, right, left, top}, n, strip_fraction)`
  - `grid(monitor, cols, rows)` (the first cell is main)
  - `main_plus_grid(main_monitor, grid_monitor, cols, rows)`
  - `grid_across_all(monitors, cols_per_monitor, rows)`

### Storage

- Folder: `%APPDATA%\KingdomWindows\`
- `settings.json`: global settings and the last-used profile name.
- `profiles\<name>.json`: one profile per file. Plain JSON that can be edited by hand.
- Each file has a `schema_version` field and is validated when loaded.
- A file that is invalid or can't be parsed is renamed `<file>.bad`, defaults are used in its place, and the user is notified.

## 5. Client tracking

### Discovery

Every 1 s (a QTimer), and right away after a launch, the tracker lists visible top-level windows whose process exe name matches `match.process_names` and whose title matches `title_regex`, if one is set.

### Identification order

For each new matching window:
1. Its process ID belongs to a process the app launched for client *n* → client *n*.
2. Its title contains a client's `character` name → that client.
3. Its title equals a title the app set earlier ("<Game> – <Client name>") → that client. This keeps assignments when KingdomWindows restarts during a session.
4. Otherwise → the lowest-numbered client that doesn't have a window yet.
5. No free client left → the window goes in the **unplaced** list (shown in the Clients tab and not arranged).

The user can reassign any window from the Clients tab: click "Assign", then click the game window.

### Adoption

- Record the window's original style and title.
- Rename the title, if `rename_titles` is on.
- Place the window in its slot: the main slot if it's empty and this is the lowest-numbered client, otherwise its saved slot from this session, otherwise the first empty slot.
- Make it borderless, if that option is on.

### Launch

- "Launch all" starts each client that has launch settings, one at a time, `launch_delay_s` apart.
- If the launched program is a launcher (the game window shows up under a different process ID, as with EVE), identification falls back to rules 2–4 in launch order.

### Exit and return

- When a client's window disappears, its slot stays **empty**. Nothing reshuffles. If it was in the main slot, the main slot stays empty until the next swap.
- When the client returns and is identified as the same client, it goes back into its previous slot.

## 6. Swap, cycle, hover and focus

### Hotkey swap (client *n*)

1. Client *n* has no window → show a brief "Client *n* not running" note on the overlay and stop.
2. Client *n* is already in the main slot → focus it.
3. Otherwise:
   - Restore any minimized windows involved.
   - The client currently in the main slot (if any) moves to client *n*'s slot, and client *n* moves to the main slot.
   - Both windows move in one deferred batch (`BeginDeferWindowPos`) to reduce flicker.
   - Focus client *n*.
4. Start the **hover cooldown**.

### Cycle next and previous

- Target client = (the current main client's number ± 1), wrapping around and skipping clients that have no window.
- Then do a hotkey swap to that client.
- If the main slot is empty, start counting from the client that currently has focus, or from client 1.

### Hover (focus in place)

Every 30 ms:
1. Read the cursor position, find the window under it, and take its top-level window.
2. If that's not a tracked client → reset the hover timer.
3. Skip and reset if any of these is true:
   - hover is turned off, or paused with the toggle
   - any mouse button is held (`GetAsyncKeyState` for left, right, middle, X1, X2)
   - `hover_only_when_game_foreground` is on and the focused window isn't a tracked client
   - the cooldown is active, which lasts until the cursor moves at least 4 px from where it was when the cooldown started
4. Same client under the cursor for at least `hover_delay_ms`, and it isn't the focused window → `FocusController.focus(client)`.

The hover rules are written as a pure state machine fed (time, cursor position, buttons, window under cursor, focused window). Time comes from an injected clock, so tests can use a fake one.

### FocusController.focus(client)

1. Already focused → do nothing.
2. Call `SetForegroundWindow`.
3. Check with `GetForegroundWindow`. If it didn't work, send a fake Alt press and release, then try again.
4. If that still didn't work, attach to the focused window's input thread with `AttachThreadInput`, try again, then detach.
5. Still failed → log it, send a `warning` event (the overlay flashes), and don't keep retrying.
6. Succeeded → send `focus_changed`.

## 7. Arranger

- **Apply layout:** place every assigned client in its slot. Slot rects are converted to screen coordinates using the current monitor positions. Restore minimized clients, then make them borderless if that's on. All moves go in one deferred batch.
- **Borderless:**
  - Remove `WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX`, and remove the border flags from the extended style.
  - Call `SetWindowPos(..., SWP_FRAMECHANGED)`.
  - Set the window rect to exactly the slot rect.
- **Release:** put back the original styles and titles. Positions are left as they are. This runs from the tray menu and automatically when the app exits normally.
- **Re-apply:** run "Apply layout" again. Available from the tray menu and an optional hotkey. It also runs automatically when a client is adopted or restored.
- **Missing monitor:** slots on a monitor that isn't connected go into a temporary grid on the primary monitor. Send a `warning` event. The saved layout isn't changed.

## 8. UI

- **Tray icon menu:**
  - Active profile (submenu to switch profiles)
  - Launch all
  - Re-apply layout
  - Pause/resume hover
  - Release windows
  - Settings…
  - Exit
- **Settings window tabs:**
  - **Profiles:** new, duplicate, rename, delete; match rule.
  - **Clients:** client names, characters and launch settings; live status (running, missing or unplaced); Assign button.
  - **Layout:** the editor.
  - **Hotkeys:** capture a new key combination; keys that failed to register are shown in red with the reason.
  - **Options.**
- **Layout editor:**
  - Monitors drawn to scale in their real arrangement.
  - Slots are rectangles you can drag and resize. They snap to monitor edges and to other slots' edges (8 px threshold, in monitor pixels).
  - Number fields (x, y, w, h) for the selected slot.
  - "Keep aspect ratio" lock, using the monitor's aspect ratio by default.
  - Buttons: "Set as main", add slot, delete slot, and a Presets dropdown with parameters.
  - Save, and Apply (save + re-apply).
- **Overlay:**
  - One frameless, see-through, always-on-top Qt window per monitor.
  - Styles `WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE`: mouse clicks pass through, it never takes focus, and it doesn't appear in the taskbar or Alt+Tab.
  - Draws a dim border just inside each occupied slot, plus a corner label "*n* · *name*". The focused client gets a thicker, brighter border.
  - Shows a "Hover paused" badge while hover is paused, and brief messages for notes and warnings.
  - Redraws only when an engine event arrives.

## 9. Error handling

| Situation | Behavior |
|---|---|
| A game runs as administrator and this app doesn't (process can't be opened, or moving its window fails with access denied) | Tray warning + "Restart as administrator" option (relaunch with the `runas` verb) |
| Hotkey already taken by another app | That key shows in red in the Hotkeys tab; other keys keep working; tray notification once at startup |
| Invalid or unreadable profile or settings file | Rename to `.bad`, load defaults, notify |
| Focus failure | Log + overlay warning; no retry loop |
| Unexpected exception in a Qt slot or timer | A global exception hook logs it to `%APPDATA%\KingdomWindows\logs\kingdomwindows.log` (rotating, 5 × 1 MB) and shows a tray notification; the app keeps running |
| Second copy started | A named mutex detects it; the new copy tells the existing one to show Settings, then exits |

## 10. Testing

- **Unit tests (pytest), with no real windows and no Qt:**
  - model: JSON round-trip, validation, rejecting bad files
  - presets: each one produces the expected rectangles
  - identification order
  - swap, cycle and wrap-around, skipping missing clients
  - empty-slot behavior on exit and return
  - missing-monitor fallback
  - hover state machine with a fake clock: delay, held buttons, cooldown and cursor movement, pause, game-not-focused
  - FocusController fallback order, using a fake win32 layer
- **Integration tests (marked `integration`):** open a real test window; move and resize it; make it borderless and release it; rename its title; focus it; register and unregister a hotkey.
- **UI tests (pytest-qt):** the settings window opens; the editor's drag and number fields update the Layout; saving persists to disk.
- **Manual checklist with real games (WoW first):** launch and adopt, swap by hotkey, hover focus, camera drag with the right mouse button doesn't steal focus, borderless tiling, release on exit, behavior when a game runs as administrator.

## 11. Packaging

- PyInstaller **one-folder** build, zipped, with `KingdomWindows.exe` inside. One-folder starts faster, and antivirus tools are less likely to flag it as suspicious than a single-file build.
- An app manifest declares per-monitor DPI awareness (v2). The app also calls `SetProcessDpiAwarenessContext` at startup.
- No installer in v1.
