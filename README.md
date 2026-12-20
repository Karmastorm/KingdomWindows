# KingdomWindows

Multiboxing window manager for Windows: arranges game clients (WoW, EverQuest, EVE, ...) into
a main slot plus smaller slots, swaps clients into the main slot with hotkeys, and focuses the
client under the mouse.

## Run (development)

    python -m venv .venv
    .venv\Scripts\python -m pip install -e ".[dev]"
    .venv\Scripts\python -m kingdomwindows

The app lives in the system tray. Games must run in windowed or borderless-windowed mode.

## Default hotkeys

| Keys | Action |
|---|---|
| Ctrl+F1 … Ctrl+F12 | Swap client 1–12 into the main slot and focus it |
| Ctrl+Alt+Right / Left | Next / previous client into the main slot |
| Ctrl+Alt+H | Pause / resume hover focus |

## Profiles

Profiles are JSON files in `%APPDATA%\KingdomWindows\profiles\` (tray → Open profiles folder).
Edit one, then use tray → Reload profiles. Invalid files are renamed to `*.bad`.
To let the app start a client, give it a `launch` block:

    "launch": {"exe_path": "C:\\Games\\World of Warcraft\\_retail_\\Wow.exe", "args": "", "working_dir": ""}

## Tests

    .venv\Scripts\python -m pytest                    # unit tests
    .venv\Scripts\python -m pytest -m integration     # real-window tests (do not touch the mouse)
