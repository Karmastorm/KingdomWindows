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
