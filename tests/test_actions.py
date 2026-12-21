from kingdomwindows.engine.events import HOVER_STATE, LAYOUT_APPLIED, NOTE
from kingdomwindows.model.geometry import Rect
from support import Recorder, build_engine

MAIN = Rect(0, 0, 2560, 1080)


def main_number(e):
    return e.session.main_client().number


def test_activate_swaps_focuses_and_starts_cooldown():
    e = build_engine()
    e.fake.cursor = (5, 6)
    e.actions.activate(3)
    assert main_number(e) == 3 and e.fake.windows[103].rect == MAIN
    assert e.fake.fg == 103
    assert e.logic.cooldown_active


def test_activate_main_client_only_focuses():
    e = build_engine()
    e.fake.calls.clear()
    e.actions.activate(1)
    assert e.fake.fg == 101
    assert not any(c[0] == "move_many" for c in e.fake.calls)


def test_activate_missing_client_notes():
    e = build_engine(n_clients=3, n_windows=1)
    rec = Recorder(e.bus, NOTE)
    e.actions.activate(2)
    e.actions.activate(9)
    assert [p["text"] for _, p in rec.events] == ["Client 2 not running", "Client 9 not running"]
    assert main_number(e) == 1


def test_cycle_next_and_wrap():
    e = build_engine()
    e.actions.cycle(1)
    assert main_number(e) == 2
    e.actions.cycle(1)
    assert main_number(e) == 3
    e.actions.cycle(1)
    assert main_number(e) == 1


def test_cycle_prev_wraps_backwards():
    e = build_engine()
    e.actions.cycle(-1)
    assert main_number(e) == 3


def test_cycle_skips_clients_not_running():
    e = build_engine(n_clients=4, n_windows=3)
    e.fake.close(102)
    e.arranger.forget(e.session.client(2))
    e.actions.cycle(1)
    assert main_number(e) == 3


def test_cycle_with_empty_main_starts_from_focused_client():
    e = build_engine()
    e.fake.close(101)
    e.arranger.forget(e.session.client(1))
    e.fake.fg = 102
    e.actions.cycle(1)
    assert main_number(e) == 3


def test_cycle_with_nothing_running_notes():
    e = build_engine(n_windows=0)
    rec = Recorder(e.bus, NOTE)
    e.actions.cycle(1)
    assert rec.names() == [NOTE]


def test_toggle_hover_and_reapply():
    e = build_engine()
    rec = Recorder(e.bus, HOVER_STATE, LAYOUT_APPLIED)
    e.actions.toggle_hover()
    assert e.logic.paused
    e.actions.toggle_hover()
    assert not e.logic.paused
    e.actions.reapply()
    assert rec.events == [(HOVER_STATE, {"paused": True, "enabled": True}),
                          (HOVER_STATE, {"paused": False, "enabled": True}),
                          (LAYOUT_APPLIED, {})]


def test_toggle_hover_when_disabled_only_shows_a_note():
    e = build_engine()
    e.logic.enabled = False
    rec = Recorder(e.bus, NOTE, HOVER_STATE)
    e.actions.toggle_hover()
    assert e.logic.paused is False
    assert rec.names() == [NOTE]
    assert "turned off" in rec.events[0][1]["text"]
