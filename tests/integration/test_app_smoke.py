import pytest

from kingdomwindows.app import AppController
from kingdomwindows.storage import Store

pytestmark = pytest.mark.integration


def safe_store(tmp_path):
    """A Store whose profiles match no real process, so tests never adopt or move running games."""
    from kingdomwindows.model.profile import default_profiles
    from kingdomwindows.win32.api import RealWinAPI

    store = Store(tmp_path)
    store.ensure()
    for p in default_profiles(RealWinAPI().monitors()):
        p.match.process_names = ["kw-smoke-test-no-such-game.exe"]
        store.save_profile(p)
    return store


def test_controller_starts_with_default_profiles(qtbot, tmp_path, qapp):
    store = safe_store(tmp_path)
    ctl = AppController(qapp, store)
    try:
        assert ctl.runtime.profile.name == ctl.profiles[0].name
        assert (tmp_path / "settings.json").exists()
        ctl.switch_profile("EverQuest")
        assert ctl.runtime.profile.name == "EverQuest"
        assert store.load_settings()[0].last_profile == "EverQuest"
    finally:
        ctl.shutdown()


def test_wm_hotkey_reaches_hotkey_service(qtbot, tmp_path, qapp):
    import ctypes
    from ctypes import wintypes

    from kingdomwindows.win32.hotkeys import WM_HOTKEY

    user32 = ctypes.WinDLL("user32")
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    store = safe_store(tmp_path)
    ctl = AppController(qapp, store)
    try:
        got = []
        ctl.runtime.hotkeys.handle = lambda hotkey_id: got.append(hotkey_id) or True
        user32.PostMessageW(ctl.sink.hwnd, WM_HOTKEY, 4242, 0)
        qtbot.waitUntil(lambda: got == [4242], timeout=2000)
    finally:
        ctl.shutdown()


def test_settings_quarantine_warning_reaches_tray(qtbot, tmp_path, qapp, monkeypatch):
    from kingdomwindows.ui.tray import Tray

    store = safe_store(tmp_path)
    (tmp_path / "settings.json").write_text("{not json", encoding="utf-8")
    settings, warnings = store.load_settings()  # what main() does, once
    assert warnings
    notes = []
    monkeypatch.setattr(Tray, "notify", lambda self, title, text, warn=False: notes.append(text))
    ctl = AppController(qapp, store, settings=settings, settings_warnings=warnings)
    try:
        assert any(w in notes for w in warnings)
    finally:
        ctl.shutdown()


def test_queued_launches_are_cancelled_on_profile_switch(qtbot, tmp_path, qapp):
    store = safe_store(tmp_path)
    ctl = AppController(qapp, store)
    try:
        launched = []
        ctl.runtime.launch_queue = lambda: [1, 2]
        ctl.runtime.launch_client = lambda number: launched.append(number) or True
        ctl.runtime.profile.options.launch_delay_s = 0.05
        ctl.launch_all()
        ctl.switch_profile("EverQuest")
        qtbot.wait(300)
        assert launched == []
    finally:
        ctl.shutdown()


def test_shutdown_continues_after_a_failing_step(qtbot, tmp_path, qapp):
    store = safe_store(tmp_path)
    ctl = AppController(qapp, store)
    hidden = []

    def boom():
        raise RuntimeError("boom")
    ctl.runtime.shutdown_profile = boom
    ctl.overlay.close_all = boom
    ctl.tray.icon.hide = lambda: hidden.append(True)
    ctl.shutdown()
    assert hidden == [True] and not ctl.poll_timer.isActive()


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


def test_exit_with_unsaved_settings_shows_no_prompt(qtbot, tmp_path, qapp, monkeypatch):
    ctl = AppController(qapp, safe_store(tmp_path))
    try:
        ctl.open_settings()
        w = ctl.settings_window
        w.mark_dirty()
        w.ask_unsaved = lambda: pytest.fail("prompt shown on exit")
        quits = []
        monkeypatch.setattr(ctl.app, "quit", lambda: quits.append(1))
        ctl.exit()
        assert quits == [1]
        qtbot.waitUntil(lambda: ctl.settings_window is None, timeout=2000)
    finally:
        ctl.shutdown()


def test_shutdown_closes_the_instance_server_last(qtbot, tmp_path, qapp):
    from PySide6.QtNetwork import QLocalServer
    import uuid
    ctl = AppController(qapp, safe_store(tmp_path))
    server = QLocalServer()
    assert server.listen(f"KingdomWindows.Test.{uuid.uuid4()}")
    ctl.instance_server = server
    ctl.shutdown()
    assert not server.isListening()


def test_reactivating_the_active_profile_cancels_launches_and_resets_hover(qtbot, tmp_path, qapp):
    ctl = AppController(qapp, safe_store(tmp_path))
    try:
        launched = []
        ctl.runtime.launch_queue = lambda: [1, 2]
        ctl.runtime.launch_client = lambda number: launched.append(number) or True
        ctl.runtime.profile.options.launch_delay_s = 0.05
        ctl.launch_all()
        ctl.tray.set_hover_paused(True)
        gen = ctl._launch_generation
        draft = ctl.service.get(ctl.service.active_name)
        draft.options.hover_delay_ms += 1                # non-layout change: full runtime.load
        ctl.service.apply(draft, draft.name)
        assert ctl._launch_generation > gen
        assert not ctl.tray.hover_action.isChecked()
        qtbot.wait(300)
        assert launched == []
    finally:
        ctl.shutdown()


def test_tray_reload_also_cancels_queued_launches(qtbot, tmp_path, qapp):
    ctl = AppController(qapp, safe_store(tmp_path))
    try:
        gen = ctl._launch_generation
        ctl.reload_profiles()
        assert ctl._launch_generation > gen
    finally:
        ctl.shutdown()


def test_restart_as_admin_keeps_unsaved_settings_when_the_prompt_is_cancelled(qtbot, tmp_path, qapp, monkeypatch):
    from kingdomwindows.win32 import process
    ctl = AppController(qapp, safe_store(tmp_path))
    try:
        monkeypatch.setattr(process, "restart_as_admin", lambda: pytest.fail("restarted despite cancel"))
        ctl.open_settings()
        w = ctl.settings_window
        w.mark_dirty()
        w.ask_unsaved = lambda: "cancel"
        ctl.restart_as_admin()
        assert w.isVisible() and w.dirty
    finally:
        ctl.shutdown()


def test_restart_as_admin_closes_settings_normally_then_restarts(qtbot, tmp_path, qapp, monkeypatch):
    from kingdomwindows.win32 import process
    ctl = AppController(qapp, safe_store(tmp_path))
    try:
        prompts, quits = [], []
        monkeypatch.setattr(process, "restart_as_admin", lambda: True)
        monkeypatch.setattr(ctl.app, "quit", lambda: quits.append(1))
        ctl.open_settings()
        w = ctl.settings_window
        w.mark_dirty()
        w.ask_unsaved = lambda: prompts.append(1) or "discard"
        ctl.restart_as_admin()
        assert prompts == [1] and quits == [1]
    finally:
        ctl.shutdown()


def test_excepthook_routes_keyboard_interrupt_to_exit(qtbot, tmp_path, qapp, monkeypatch):
    ctl = AppController(qapp, safe_store(tmp_path))
    try:
        exits, notes = [], []
        monkeypatch.setattr(ctl, "exit", lambda: exits.append(1))
        monkeypatch.setattr(ctl.tray, "notify", lambda *a, **k: notes.append(a))
        ctl.handle_exception(KeyboardInterrupt, KeyboardInterrupt(), None)
        qtbot.waitUntil(lambda: exits == [1], timeout=2000)
        assert notes == []
    finally:
        ctl.shutdown()
