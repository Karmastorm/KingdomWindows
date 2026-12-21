# KingdomWindows

Multiboxing window manager for Windows: arranges game clients (WoW, EverQuest, EVE, ...) into
a main slot plus smaller slots, swaps clients into the main slot with hotkeys, and focuses the
client under the mouse.

## Run (development)

    python -m venv .venv
    .venv\Scripts\python -m pip install -e ".[dev]"
    .venv\Scripts\python -m kingdomwindows

The app lives in the system tray (notification area, possibly under the ^ overflow arrow) and has no taskbar window. Stop it with tray icon → Exit, or Ctrl+C when started from a console. Games must run in windowed or borderless-windowed mode.

## Default hotkeys

| Keys | Action |
|---|---|
| Ctrl+F1 … Ctrl+F12 | Swap client 1–12 into the main slot and focus it |
| Ctrl+Alt+Right / Left | Next / previous client into the main slot |
| Ctrl+Alt+H | Pause / resume hover focus |
| (none by default) | Re-apply layout (set one in Settings → Hotkeys) |

## Settings

Tray → **Settings…** (or double-click the tray icon). The tabs are:
- **Profiles**: create, duplicate, delete and rename profiles. Choose which programs belong to the game.
- **Clients**: names, characters, and the program to launch for each client. Shows what is running where. **Assign window…** tells the app which game window is which client: click it, then click the window.
- **Layout**: drag and resize slots on a picture of your monitors, or start from **Presets…**. The yellow slot is the main slot.
- **Hotkeys**: click a box and press the new keys. Conflicts and keys taken by other programs show in red.
- **Options**: borderless, hover focus, launch delay, window titles and overlay colors.

**Save** stores your changes. **Apply** also makes the profile active and arranges the windows. **Revert** throws your changes away.

Profiles are JSON files in `%APPDATA%\KingdomWindows\profiles\` (tray → Open profiles folder). If you edit one by hand, use tray → Reload profiles. Invalid files are renamed to `*.bad`.

## Build a release

    .venv\Scripts\python -m pip install -e ".[dev]"
    .venv\Scripts\python scripts/build.py

This writes `dist/KingdomWindows/KingdomWindows.exe` and `dist/KingdomWindows-<version>.zip`. Unzip anywhere and run `KingdomWindows.exe`. No installer is needed. Settings and profiles stay in `%APPDATA%\KingdomWindows\`.

## Tests

    .venv\Scripts\python -m pytest                    # unit tests
    .venv\Scripts\python -m pytest -m integration     # real-window tests (do not touch the mouse)
