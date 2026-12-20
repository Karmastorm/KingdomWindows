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
    assert [w.tabs.tabText(i) for i in range(w.tabs.count())] == ["Profiles", "Clients", "Layout", "Hotkeys", "Options"]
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


def test_unexpected_error_is_reported_inline(env):
    w = env.win
    edit(page(w, "Profiles").regex_edit, "^x")

    def boom(*a):
        raise OSError("disk full")
    env.service.save = boom
    assert not w.save()
    assert "disk full" in w.status.text() and "#d9534f" in w.status.styleSheet()
    assert w.dirty


def test_partial_failure_resyncs_original_name(env):
    w = env.win
    edit(page(w, "Profiles").name_edit, "Renamed")
    real = env.service.switch

    def fail(name):
        raise RuntimeError("load failed")
    env.service.switch = fail
    assert not w.save()
    assert w.original_name == "Renamed" and w.dirty
    env.service.switch = real
    assert w.save()
    assert w.original_name == "Renamed" and not w.dirty and env.library.has("Renamed")


def test_select_unknown_profile_does_not_raise(env):
    w = env.win
    assert not w.select_profile("Nope")
    assert "#d9534f" in w.status.styleSheet() and w.original_name == "World of Warcraft"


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
    w.tabs.setCurrentWidget(s.page)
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


def test_loading_another_profile_cancels_a_pending_assign(crowd, qtbot):
    p = crowd.page
    before = crowd.runtime.session.clients[0].hwnd
    p.table.selectRow(0)
    p.assign_btn.click()
    assert p.picker.active
    crowd.win.select_profile("EverQuest")
    assert not p.picker.active and not p.cancel_btn.isVisibleTo(crowd.win)
    crowd.fake.cursor = (100, 100)
    crowd.fake.buttons = True
    qtbot.wait(150)
    crowd.fake.buttons = False
    qtbot.wait(150)                     # a stale click must not reach the runtime
    assert crowd.runtime.session.clients[0].hwnd == before


def test_clearing_exe_resets_launch_widgets(crowd):
    p, w = crowd.page, crowd.win
    p.table.selectRow(1)
    edit(p.exe_edit, r"C:\Games\Wow.exe")
    edit(p.args_edit, "-console")
    edit(p.exe_edit, "")
    assert p.args_edit.text() == "" and p.dir_edit.text() == ""
    edit(p.exe_edit, r"D:\Wow.exe")
    assert w.draft.clients[1].launch.args == p.args_edit.text() == ""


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


# ---- final review fixes --------------------------------------------------------------

def test_active_change_outside_the_window_updates_clients_page(crowd, qtbot):
    p, w = crowd.page, crowd.win
    p.table.selectRow(0)
    assert p.assign_btn.isEnabled()
    p.assign_btn.click()
    assert p.picker.active
    crowd.service.switch("EverQuest")                    # tray Profile menu, from outside
    assert w.original_name == "World of Warcraft" and not w.is_active
    assert not p.picker.active and not p.cancel_btn.isVisibleTo(w)
    assert not p.assign_btn.isEnabled()
    assert {cell(p.table, r, 3) for r in range(p.table.rowCount())} == {"—"}
    assert p.unplaced.count() == 0
    crowd.service.switch("World of Warcraft")            # and back
    assert w.is_active and p.assign_btn.isEnabled()
    assert cell(p.table, 0, 3) != "—"


def test_edited_profile_becoming_active_outside_enables_assign(crowd):
    w, p = crowd.win, crowd.page
    w.select_profile("EverQuest")
    assert not p.assign_btn.isEnabled()
    crowd.service.switch("EverQuest")
    assert w.is_active and p.assign_btn.isEnabled()


def test_hotkeys_page_follows_the_active_profile(crowd):
    hp = page(crowd.win, "Hotkeys")
    assert hp.active
    crowd.service.switch("EverQuest")
    assert not hp.active


def test_assign_targets_the_row_selected_when_the_pick_started(crowd):
    p = crowd.page
    before = crowd.runtime.session.clients[1].hwnd
    p.table.selectRow(0)
    p.assign_btn.click()
    p.table.selectRow(1)                                 # user clicks elsewhere meanwhile
    p._picked(106)
    assert crowd.runtime.session.clients[0].hwnd == 106
    assert crowd.runtime.session.clients[1].hwnd == before
