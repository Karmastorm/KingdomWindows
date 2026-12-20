import pytest

from kingdomwindows.model.hotkey import (MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, Hotkey,
                                         parse_hotkey)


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
