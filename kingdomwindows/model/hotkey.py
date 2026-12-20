"""Parse hotkey strings like "Ctrl+Alt+Right" into Win32 modifier flags + virtual-key code."""
from __future__ import annotations

from dataclasses import dataclass

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

_MODS = {"ctrl": MOD_CONTROL, "control": MOD_CONTROL, "alt": MOD_ALT,
         "shift": MOD_SHIFT, "win": MOD_WIN}

_NAMED = {
    "LEFT": 0x25, "UP": 0x26, "RIGHT": 0x27, "DOWN": 0x28, "TAB": 0x09, "PAUSE": 0x13,
    "HOME": 0x24, "END": 0x23, "PAGEUP": 0x21, "PAGEDOWN": 0x22, "INSERT": 0x2D,
    "DELETE": 0x2E, "SPACE": 0x20, "BACKTICK": 0xC0, "ESC": 0x1B,
}
_NAMED.update({f"F{i}": 0x6F + i for i in range(1, 25)})
_NAMED.update({f"NUM{i}": 0x60 + i for i in range(10)})
_NAMED.update({
    "ENTER": 0x0D, "BACKSPACE": 0x08, "SEMICOLON": 0xBA, "EQUALS": 0xBB, "COMMA": 0xBC,
    "MINUS": 0xBD, "PERIOD": 0xBE, "SLASH": 0xBF, "LBRACKET": 0xDB, "BACKSLASH": 0xDC,
    "RBRACKET": 0xDD, "QUOTE": 0xDE, "NUMMULTIPLY": 0x6A, "NUMADD": 0x6B,
    "NUMSUBTRACT": 0x6D, "NUMDECIMAL": 0x6E, "NUMDIVIDE": 0x6F,
})


@dataclass(frozen=True)
class Hotkey:
    mods: int
    vk: int


def parse_hotkey(text: str) -> Hotkey:
    parts = [p.strip() for p in text.split("+")]
    if not text.strip() or any(not p for p in parts):
        raise ValueError(f"invalid hotkey: {text!r}")
    *mod_parts, key = parts
    mods = 0
    for p in mod_parts:
        flag = _MODS.get(p.lower())
        if flag is None:
            raise ValueError(f"unknown modifier {p!r} in {text!r}")
        mods |= flag
    if mods == 0:
        raise ValueError(f"hotkey {text!r} needs at least one modifier")
    k = key.upper()
    if k in _NAMED:
        vk = _NAMED[k]
    elif len(k) == 1 and k.isascii() and k.isalnum():
        vk = ord(k)
    else:
        raise ValueError(f"unknown key {key!r} in {text!r}")
    return Hotkey(mods, vk)


_DISPLAY_OVERRIDES = {
    "PAGEUP": "PageUp", "PAGEDOWN": "PageDown", "LBRACKET": "LBracket", "RBRACKET": "RBracket",
    "NUMMULTIPLY": "NumMultiply", "NUMADD": "NumAdd", "NUMSUBTRACT": "NumSubtract",
    "NUMDECIMAL": "NumDecimal", "NUMDIVIDE": "NumDivide",
}


def _display(name: str) -> str:
    if name in _DISPLAY_OVERRIDES:
        return _DISPLAY_OVERRIDES[name]
    if name.startswith("NUM") and name[3:].isdigit():
        return "Num" + name[3:]
    if name.startswith("F") and name[1:].isdigit():
        return name
    return name.capitalize()


_VK_NAMES = {vk: _display(name) for name, vk in _NAMED.items()}

# Shift, Ctrl, Alt, left/right Win, and the left/right variants of Shift/Ctrl/Alt.
MODIFIER_VKS = frozenset({0x10, 0x11, 0x12, 0x5B, 0x5C, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5})


def vk_name(vk: int) -> str | None:
    """The hotkey-string name of a virtual key, or None if it can't be used in a hotkey."""
    if vk in _VK_NAMES:
        return _VK_NAMES[vk]
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        return chr(vk)
    return None


def format_hotkey(mods: int, vk: int) -> str:
    """Inverse of parse_hotkey: modifiers in the order Ctrl, Alt, Shift, Win, then the key."""
    name = vk_name(vk)
    if name is None:
        raise ValueError(f"virtual key {vk:#x} can't be used in a hotkey")
    order = ((MOD_CONTROL, "Ctrl"), (MOD_ALT, "Alt"), (MOD_SHIFT, "Shift"), (MOD_WIN, "Win"))
    return "+".join([label for flag, label in order if mods & flag] + [name])
