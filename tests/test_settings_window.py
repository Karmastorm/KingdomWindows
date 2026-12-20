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
