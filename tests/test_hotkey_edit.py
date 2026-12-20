from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFocusEvent, QKeyEvent
from PySide6.QtWidgets import QApplication

from kingdomwindows.model.hotkey import MOD_ALT, MOD_CONTROL
from kingdomwindows.ui.hotkey_edit import HotkeyEdit, event_to_hotkey

K, M = Qt.Key, Qt.KeyboardModifier


def press(widget, key, mods=M.NoModifier, vk=0):
    QApplication.sendEvent(widget, QKeyEvent(QEvent.Type.KeyPress, key, mods, 0, vk, 0))


def test_event_to_hotkey_prefers_native_virtual_key():
    assert event_to_hotkey(K.Key_F1.value, M.ControlModifier, 0x70) == (MOD_CONTROL, 0x70)
    assert event_to_hotkey(K.Key_A.value, M.ControlModifier | M.AltModifier, 0) == \
        (MOD_CONTROL | MOD_ALT, 0x41)
    assert event_to_hotkey(K.Key_5.value, M.ControlModifier | M.KeypadModifier, 0) == (MOD_CONTROL, 0x65)
    assert event_to_hotkey(K.Key_Control.value, M.ControlModifier, 0x11) is None
    assert event_to_hotkey(K.Key_Less.value, M.ControlModifier, 0xE2) is None


def test_capture_sets_text_and_emits(qtbot):
    edit = HotkeyEdit("Ctrl+F1")
    qtbot.addWidget(edit)
    got = []
    edit.hotkeyChanged.connect(got.append)
    press(edit, K.Key_F5, M.ControlModifier | M.ShiftModifier, 0x74)
    assert edit.hotkey() == "Ctrl+Shift+F5" and got == ["Ctrl+Shift+F5"]
    press(edit, K.Key_Tab, M.ControlModifier, 0x09)       # Tab is captured, not focus navigation
    assert edit.hotkey() == "Ctrl+Tab"


def test_ignores_lone_modifiers_and_unmodified_keys(qtbot):
    edit = HotkeyEdit("Ctrl+F1")
    qtbot.addWidget(edit)
    press(edit, K.Key_Control, M.ControlModifier, 0x11)
    press(edit, K.Key_A, M.NoModifier, 0x41)
    assert edit.hotkey() == "Ctrl+F1"


def test_backspace_clears_and_escape_keeps(qtbot):
    edit = HotkeyEdit("Ctrl+F1")
    qtbot.addWidget(edit)
    got = []
    edit.hotkeyChanged.connect(got.append)
    press(edit, K.Key_Backspace)
    assert edit.hotkey() == "" and got == [""]
    edit.set_hotkey("Ctrl+F2")
    press(edit, K.Key_Escape)
    assert edit.hotkey() == "Ctrl+F2" and got == [""]


def test_focus_in_and_out_signal_capture(qtbot):
    edit = HotkeyEdit()
    qtbot.addWidget(edit)
    events = []
    edit.captureStarted.connect(lambda: events.append("start"))
    edit.captureEnded.connect(lambda: events.append("end"))
    QApplication.sendEvent(edit, QFocusEvent(QEvent.Type.FocusIn))
    QApplication.sendEvent(edit, QFocusEvent(QEvent.Type.FocusOut))
    assert events == ["start", "end"]
