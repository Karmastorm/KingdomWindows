import pytest

from fakes import FakeWin32
from kingdomwindows.engine.events import FOCUS_CHANGED, NOTE, WARNING, EventBus
from kingdomwindows.engine.focus import FocusController
from support import Recorder


def focus_calls(fake):
    return [c for c in fake.calls if c[0] in ("set_foreground", "press_alt", "attached")]


@pytest.mark.parametrize("refusals, expected", [
    (0, [("set_foreground", 7)]),
    (1, [("set_foreground", 7), ("press_alt",), ("set_foreground", 7)]),
    (2, [("set_foreground", 7), ("press_alt",), ("set_foreground", 7), ("attached", 7)]),
])
def test_fallback_order(refusals, expected):
    fake, bus = FakeWin32(), EventBus()
    fake.add(7)
    fake.focus_refusals = refusals
    rec = Recorder(bus, FOCUS_CHANGED, WARNING)
    assert FocusController(fake, bus).focus(7) is True
    assert focus_calls(fake) == expected
    assert rec.events == [(FOCUS_CHANGED, {"hwnd": 7})]


def test_gives_up_with_overlay_note_not_tray_warning():
    """S5: spec section 9 says log + overlay; WARNING would spam tray toasts during play."""
    fake, bus = FakeWin32(), EventBus()
    fake.add(7)
    fake.focus_refusals = 3
    rec = Recorder(bus, FOCUS_CHANGED, WARNING, NOTE)
    assert FocusController(fake, bus).focus(7) is False
    assert rec.names() == [NOTE]


def test_already_focused_is_a_no_op():
    fake, bus = FakeWin32(), EventBus()
    fake.add(7)
    fake.fg = 7
    assert FocusController(fake, bus).focus(7) is True
    assert focus_calls(fake) == []
