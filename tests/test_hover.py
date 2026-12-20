from fakes import FakeWin32
from kingdomwindows.engine.events import EventBus
from kingdomwindows.engine.focus import FocusController
from kingdomwindows.engine.hover import HoverInput, HoverLogic, HoverWatcher
from kingdomwindows.engine.session import Session
from kingdomwindows.model.geometry import Rect
from support import make_profile

CLIENTS = {1, 2}.__contains__


def inp(t, under=2, fg=1, buttons=False, cursor=(100, 100)):
    return HoverInput(t, cursor, buttons, under, fg)


def test_fires_once_after_delay():
    h = HoverLogic(150, True)
    assert h.step(inp(0), CLIENTS) is None
    assert h.step(inp(100), CLIENTS) is None
    assert h.step(inp(150), CLIENTS) == 2
    assert h.step(inp(200), CLIENTS) is None


def test_zero_delay_fires_immediately():
    assert HoverLogic(0, True).step(inp(0), CLIENTS) == 2


def test_button_held_resets_timer():
    h = HoverLogic(150, True)
    h.step(inp(0), CLIENTS)
    assert h.step(inp(150, buttons=True), CLIENTS) is None
    assert h.step(inp(160), CLIENTS) is None
    assert h.step(inp(309), CLIENTS) is None
    assert h.step(inp(310), CLIENTS) == 2


def test_non_game_foreground_blocks_only_when_option_on():
    on, off = HoverLogic(0, True), HoverLogic(0, False)
    assert on.step(inp(0, fg=99), CLIENTS) is None
    assert off.step(inp(0, fg=99), CLIENTS) == 2


def test_hovering_focused_window_or_non_client_does_nothing():
    h = HoverLogic(0, True)
    assert h.step(inp(0, under=1, fg=1), CLIENTS) is None
    assert h.step(inp(10, under=50, fg=1), CLIENTS) is None


def test_moving_to_another_client_restarts_delay():
    h = HoverLogic(150, False)
    h.step(inp(0, under=2, fg=99), CLIENTS)
    assert h.step(inp(100, under=1, fg=99), CLIENTS) is None
    assert h.step(inp(249, under=1, fg=99), CLIENTS) is None
    assert h.step(inp(250, under=1, fg=99), CLIENTS) == 1


def test_cooldown_until_cursor_moves_4px():
    h = HoverLogic(150, True)
    h.start_cooldown((10, 10))
    assert h.cooldown_active
    assert h.step(inp(0, cursor=(12, 11)), CLIENTS) is None
    assert h.step(inp(1000, cursor=(12, 11)), CLIENTS) is None
    assert h.step(inp(1000, cursor=(14, 10)), CLIENTS) is None   # moved 4px: cooldown over, delay starts
    assert not h.cooldown_active
    assert h.step(inp(1150, cursor=(14, 10)), CLIENTS) == 2


def test_paused_or_disabled():
    h = HoverLogic(0, True)
    h.paused = True
    assert h.step(inp(0), CLIENTS) is None
    h = HoverLogic(0, True, enabled=False)
    assert h.step(inp(0), CLIENTS) is None


def test_watcher_focuses_hovered_client():
    fake, bus = FakeWin32(), EventBus()
    session = Session(make_profile(2))
    fake.add(1, rect=Rect(0, 0, 100, 100))
    fake.add(2, rect=Rect(100, 0, 100, 100))
    session.client(1).hwnd, session.client(2).hwnd = 1, 2
    fake.fg = 1
    fake.cursor = (150, 50)
    times = iter([0.0, 200.0])
    watcher = HoverWatcher(fake, session, FocusController(fake, bus), HoverLogic(150, True), lambda: next(times))
    watcher.tick()
    assert fake.fg == 1
    watcher.tick()
    assert fake.fg == 2
