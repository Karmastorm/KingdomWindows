"""HotkeyEdit: a read-only line edit that captures a key combination as a hotkey string."""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import QLineEdit

from ..model.hotkey import MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MODIFIER_VKS, format_hotkey, vk_name

_KM = Qt.KeyboardModifier
_ANY_MOD = _KM.ControlModifier | _KM.AltModifier | _KM.ShiftModifier | _KM.MetaModifier
_QT_MODS = ((_KM.ControlModifier, MOD_CONTROL), (_KM.AltModifier, MOD_ALT),
            (_KM.ShiftModifier, MOD_SHIFT), (_KM.MetaModifier, MOD_WIN))
_K = Qt.Key
_QT_KEYS = {k.value: vk for k, vk in (
    (_K.Key_Left, 0x25), (_K.Key_Up, 0x26), (_K.Key_Right, 0x27), (_K.Key_Down, 0x28),
    (_K.Key_Tab, 0x09), (_K.Key_Pause, 0x13), (_K.Key_Home, 0x24), (_K.Key_End, 0x23),
    (_K.Key_PageUp, 0x21), (_K.Key_PageDown, 0x22), (_K.Key_Insert, 0x2D), (_K.Key_Delete, 0x2E),
    (_K.Key_Space, 0x20), (_K.Key_QuoteLeft, 0xC0), (_K.Key_Escape, 0x1B), (_K.Key_Return, 0x0D),
    (_K.Key_Enter, 0x0D), (_K.Key_Backspace, 0x08),
)}


def _qt_to_vk(key: int, modifiers) -> int | None:
    if key in _QT_KEYS:
        return _QT_KEYS[key]
    f1 = _K.Key_F1.value
    if f1 <= key < f1 + 24:
        return 0x70 + (key - f1)
    if _K.Key_0.value <= key <= _K.Key_9.value:
        digit = key - _K.Key_0.value
        return 0x60 + digit if modifiers & _KM.KeypadModifier else 0x30 + digit
    if _K.Key_A.value <= key <= _K.Key_Z.value:
        return key
    return None


def event_to_hotkey(key: int, modifiers, native_vk: int) -> tuple[int, int] | None:
    """(Win32 modifier flags, virtual key) for a key press; None for a lone modifier or unknown key."""
    vk = native_vk if native_vk and vk_name(native_vk) is not None else _qt_to_vk(key, modifiers)
    if vk is None or vk in MODIFIER_VKS or vk_name(vk) is None:
        return None   # lone modifier, or a key a hotkey string cannot name
    mods = 0
    for qt_mod, flag in _QT_MODS:
        if modifiers & qt_mod:
            mods |= flag
    return mods, vk


class HotkeyEdit(QLineEdit):
    hotkeyChanged = Signal(str)
    captureStarted = Signal()
    captureEnded = Signal()

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setPlaceholderText("Click, then press keys")
        self.setText(text)

    def hotkey(self) -> str:
        return self.text()

    def set_hotkey(self, text: str) -> None:
        self.setText(text)

    def event(self, e) -> bool:
        if e.type() == QEvent.Type.ShortcutOverride:
            e.accept()                 # keep application shortcuts from eating the combination
            return True
        if e.type() == QEvent.Type.KeyPress:
            self.keyPressEvent(e)      # includes Tab: no focus change while capturing
            return True
        return super().event(e)

    def keyPressEvent(self, e) -> None:
        mods = e.modifiers()
        plain = not (mods & _ANY_MOD)
        if plain and e.key() == _K.Key_Escape:
            self.clearFocus()
            return
        if plain and e.key() in (_K.Key_Backspace, _K.Key_Delete):
            self._set("")
            return
        got = event_to_hotkey(e.key(), mods, e.nativeVirtualKey())
        if got is None or got[0] == 0:
            return                     # a hotkey needs at least one modifier
        self._set(format_hotkey(*got))

    def _set(self, text: str) -> None:
        if text != self.text():
            self.setText(text)
            self.hotkeyChanged.emit(text)

    def focusInEvent(self, e) -> None:
        super().focusInEvent(e)
        self.captureStarted.emit()

    def focusOutEvent(self, e) -> None:
        super().focusOutEvent(e)
        self.captureEnded.emit()
