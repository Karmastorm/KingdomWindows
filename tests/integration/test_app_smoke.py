import pytest

from kingdomwindows.app import AppController
from kingdomwindows.storage import Store

pytestmark = pytest.mark.integration


def test_controller_starts_with_default_profiles(qtbot, tmp_path, qapp):
    store = Store(tmp_path)
    store.ensure()
    ctl = AppController(qapp, store)
    try:
        assert ctl.runtime.profile.name == "World of Warcraft"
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
    store = Store(tmp_path)
    store.ensure()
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

    store = Store(tmp_path)
    store.ensure()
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
