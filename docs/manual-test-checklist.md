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
- [ ] Second start of KingdomWindows opens Settings in the running instance and exits.
- [ ] Repeat swap, hover and cycle with EverQuest and with EVE (multiple monitors if available).
- [ ] Kill KingdomWindows in Task Manager, restart it, Exit → borders and titles come back.
- [ ] Start WoW with Maximized ticked → placed at exact slot size.
- [ ] Swap across monitors with different scaling keeps exact slot size.
- [ ] Hand-edit settings.json with a bad `log_level` (e.g. "LOUD") → app still starts, the file is moved to settings.json.bad and a tray warning appears.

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
- [ ] Clicking a layout slot without dragging does not enable Save.
