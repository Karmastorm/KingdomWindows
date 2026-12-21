# Plan 1 (core) — deferred follow-ups for Plan 2

Minor findings deferred during Plan 1 reviews (items fixed in the final fix wave 82d5068..08bab2c are excluded there but may still appear below; check before acting).

- Task 1: minor (deferred): resolve_slots IndexError on empty monitor list (layout.py) — plan-mandated
- Task 1: minor (deferred): Resolved frozen with mutable lists + type: ignore
- Task 1: minor (deferred): Layout.validate does not check negative coords / empty monitor_id
- Task 2: minor (deferred): presets can yield zero-size slots for tiny strip_fraction / cols>width (only validate() catches)
- Task 2: minor (deferred): presets.py main_plus_grid signature line >100 chars
- Task 3: minor (deferred): no test pins MOD_* constant values; small key vocabulary (no Enter/Backspace/punctuation); duplicate modifiers accepted; a few invalid-input cases untested
- Task 4: minor (deferred): overlay border/color values not validated; no slots>=clients or <=12 client-hotkey check; support.py mid-file imports (E402); unused imports in test_profile.py; duplicated client-list construction
- Task 4: minor (deferred): "process_names": "Wow.exe" (string) is split into chars by list(); RED for new tests unverified
- Task 5: minor (deferred): read JSON with utf-8 (BOM-saved hand edits get quarantined) — consider utf-8-sig
- Task 5: minor (deferred): sanitized profile filenames can collide / reserved names; duplicate profile names across files
- Task 5: minor (deferred): OSError on read quarantines possibly-fine file; _quarantine rename failure can crash startup
- Task 5: minor (deferred): save_* require ensure() first; test gaps (valid-JSON-invalid-profile quarantine, all-corrupt → defaults, no .tmp leftover)
- Task 6: minor (deferred): FakeWin32.close leaves fg pointing at closed hwnd; no Protocol conformance check for FakeWin32
- Task 7: minor (deferred): adopt on already-running client overwrites orig_style/title; adopt onto fallback grid gives no WARNING; swap_to_main lacks guard for non-running cs; test gaps (borderless=False swap, release with rename off, last_slot reclaim via adopt, choose_slot rule 4)
- Task 8: minor (deferred): give-up test doesn't assert full fallback chain; no-op test doesn't assert no FOCUS_CHANGED
- Task 9: minor (deferred): pending_launch duplicates/never expire; unplaced windows never reconsidered; matches() relies on exe already lowercase; launched_pids never pruned; test gaps (PID beats character, launcher pending-order fallback, no ELEVATION when self elevated)
- Task 10: minor (deferred): _since not reset while hovering the focused window → instant refocus if focus changes externally with cursor resting (would refocus after 150ms anyway); watcher test only happy path
- Task 11: minor (deferred): untested branch (empty main + no focused client); nothing-running test doesn't check text; already-main test doesn't assert cooldown; SimpleNamespace import mid-file in support.py
- Task 12: minor (deferred): duplicate combo inside one profile reported as "used by another program"; MOD_NOREPEAT import mid-file in fakes.py
- Task 13: minor (deferred): Runtime.load not exception-safe (half-assigned state if a constructor raises); FOCUS_CHANGED emitted while idle; bus subscription never removed
- Task 14: minor (deferred): Win32 failures silent (no get_last_error logging); ShellExecuteW lacks restype; launch() builds command string by hand (quotes in path); no tests for focus fallbacks / move_many fallback / launch / restart_as_admin; weak assertions in test_monitors_and_misc
- Task 15: minor (deferred): hotkey_sink on_hotkey exceptions propagate into Qt event loop (wrap+log); conflict test assumes Ctrl+Alt+Shift+F12 free; registrar never reads get_last_error
- Task 16: minor (deferred): if primary screen unmatched, badge/flash have no overlay (fallback to any overlay); screenAdded/Removed lambdas never disconnected; MonitorOverlay/OverlayManager wiring untested beyond smoke
- Task 17: minor (deferred): server.listen() unchecked; newConnection never takes/closes pending sockets; excepthook installed after AppController construction; launch singleShots not cancelled on profile switch/exit; admin tray action never re-hidden; shutdown steps not try/finally; no tests for single-instance/setup_logging/handle_exception/tray menu
- Task 17: minor (deferred): quarantine regression test RED failed on TypeError not the behavior; main() loads settings before single-instance check (second launch could quarantine + drop warning)
- Final review: deferred to Plan 2: everything else in the review (T1-T17 minors listed there, launch-triggered poll, re-apply on restore, toggle-hover badge when disabled, Alt fallback menu, restart-as-admin race, T9 pending_launch expiry)
- Final fix wave: re-review — 14/14 ADDRESSED, no new Critical/Important (commits 82d5068..08bab2c); residual minors parked for Plan 2: failed-rename bad profile may be overwritten by same-named default; smoke test no longer asserts WoW is first-run default (production unchanged)
