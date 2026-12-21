from kingdomwindows.engine.session import Session
from support import make_profile


def run(session, number, hwnd, slot=None):
    cs = session.client(number)
    cs.hwnd, cs.slot = hwnd, slot
    return cs


def test_lookup_helpers():
    s = Session(make_profile(3))
    assert [c.number for c in s.clients] == [1, 2, 3]
    assert s.client(0) is None and s.client(4) is None
    run(s, 2, 102, 0)
    assert s.by_hwnd(102) is s.client(2) and s.is_client_hwnd(102) and not s.is_client_hwnd(5)
    assert s.running() == [s.client(2)]
    assert s.main_slot == 0 and s.main_client() is s.client(2) and s.occupant(1) is None


def test_choose_slot_first_client_gets_main():
    s = Session(make_profile(3))
    cs = run(s, 1, 101)
    assert s.choose_slot(cs) == 0


def test_choose_slot_higher_client_alone_gets_main():
    s = Session(make_profile(3))
    assert s.choose_slot(run(s, 2, 102)) == 0


def test_choose_slot_skips_main_when_lower_client_runs():
    s = Session(make_profile(3))
    run(s, 1, 101, slot=1)          # client 1 running, sitting in slot 1; main empty
    assert s.choose_slot(run(s, 2, 102)) == 2


def test_choose_slot_prefers_last_slot():
    s = Session(make_profile(3))
    cs = run(s, 3, 103)
    cs.last_slot = 2
    assert s.choose_slot(cs) == 2


def test_choose_slot_full_layout_returns_none():
    s = Session(make_profile(4))
    for n, slot in [(1, 0), (2, 1), (3, 2)]:
        run(s, n, 100 + n, slot)
    assert s.choose_slot(run(s, 4, 104)) is None
