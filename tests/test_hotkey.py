import pytest

from kingdomwindows.model import hotkey as hotkey_mod
from kingdomwindows.model.hotkey import (MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MODIFIER_VKS,
                                         Hotkey, format_hotkey, parse_hotkey, vk_name)


def test_function_keys():
    assert parse_hotkey("Ctrl+F1") == Hotkey(MOD_CONTROL, 0x70)
    assert parse_hotkey("Ctrl+F12") == Hotkey(MOD_CONTROL, 0x7B)


def test_case_and_spaces_are_ignored():
    assert parse_hotkey(" ctrl + alt + right ") == Hotkey(MOD_CONTROL | MOD_ALT, 0x27)


def test_letters_digits_and_named_keys():
    assert parse_hotkey("Ctrl+Alt+H") == Hotkey(MOD_CONTROL | MOD_ALT, ord("H"))
    assert parse_hotkey("Shift+Win+5") == Hotkey(MOD_SHIFT | MOD_WIN, ord("5"))
    assert parse_hotkey("Alt+Backtick") == Hotkey(MOD_ALT, 0xC0)
    assert parse_hotkey("Ctrl+Num3") == Hotkey(MOD_CONTROL, 0x63)
    assert parse_hotkey("Ctrl+PageDown") == Hotkey(MOD_CONTROL, 0x22)


@pytest.mark.parametrize("text", ["", "F1", "Ctrl+Foo", "Hyper+F1", "Ctrl++", "Ctrl+"])
def test_invalid(text):
    with pytest.raises(ValueError):
        parse_hotkey(text)


def test_format_orders_modifiers_and_names_keys():
    assert format_hotkey(MOD_WIN | MOD_SHIFT | MOD_ALT | MOD_CONTROL, 0x70) == "Ctrl+Alt+Shift+Win+F1"
    assert format_hotkey(MOD_CONTROL, ord("A")) == "Ctrl+A"
    assert format_hotkey(MOD_ALT, 0x22) == "Alt+PageDown"
    assert format_hotkey(MOD_CONTROL, 0x65) == "Ctrl+Num5"
    assert format_hotkey(MOD_CONTROL, 0xBD) == "Ctrl+Minus"


def test_every_named_key_round_trips():
    for vk in list(hotkey_mod._VK_NAMES) + [ord(c) for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"]:
        assert parse_hotkey(format_hotkey(MOD_CONTROL, vk)) == Hotkey(MOD_CONTROL, vk)


def test_vk_name_ignores_modifiers_and_unknown_keys():
    assert vk_name(0x11) is None and 0x11 in MODIFIER_VKS
    assert vk_name(0xFF) is None
    assert vk_name(0x0D) == "Enter"
    with pytest.raises(ValueError):
        format_hotkey(MOD_CONTROL, 0xFF)
