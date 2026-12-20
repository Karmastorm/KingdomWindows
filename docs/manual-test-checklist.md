# Manual test checklist (real games)

Run with `.venv\Scripts\python -m kingdomwindows`. Start with WoW in windowed mode.

- [ ] Tray icon appears; the Profile submenu lists the three default profiles and the active one is checked.
- [ ] Start 3 WoW clients manually: within ~1 s each becomes borderless and tiles into the layout; titles read "World of Warcraft - Client N".
- [ ] Overlay: each occupied slot has a label; the focused client has the bright border.
- [ ] Ctrl+F2 swaps client 2 into the main slot and focuses it; the old main client moves to client 2's former slot.
- [ ] Ctrl+Alt+Right / Left cycle through clients (wrapping) the same way.
- [ ] Hovering a small client for ~150 ms focuses it without moving anything.
- [ ] Holding the right mouse button (camera turn) and dragging across another client does NOT change focus.
- [ ] Right after a hotkey swap, a client under the still cursor is not focused until the mouse moves.
- [ ] With Discord or a browser focused, hovering over a game window does not take focus.
- [ ] Ctrl+Alt+H shows "Hover paused" on the overlay and stops hover focus; pressing it again resumes.
- [ ] Close client 2: its slot stays empty. Start a new client: it returns to that slot.
- [ ] Tray → Release windows restores borders and titles; Re-apply layout makes them borderless again.
- [ ] Exit from the tray restores borders and titles.
- [ ] Run WoW as administrator (and KingdomWindows not): a warning appears with "Restart as administrator"; after restarting elevated, control works.
- [ ] Second start of KingdomWindows shows "already running" and exits.
- [ ] Repeat swap, hover and cycle with EverQuest and with EVE (multiple monitors if available).
- [ ] Kill KingdomWindows in Task Manager, restart it, Exit → borders and titles come back.
- [ ] Start WoW with Maximized ticked → placed at exact slot size.
- [ ] Swap across monitors with different scaling keeps exact slot size.
- [ ] Hand-edit settings.json with a bad `log_level` (e.g. "LOUD") → app still starts, the file is moved to settings.json.bad and a tray warning appears.
