from fakes import FakeWin32
from kingdomwindows.engine.arranger import (WS_CAPTION, WS_THICKFRAME, Arranger, borderless_style,
                                            client_title)
from kingdomwindows.engine.events import (CLIENT_ADDED, CLIENT_REMOVED, LAYOUT_APPLIED, WARNING,
                                          EventBus)
from kingdomwindows.engine.session import Session
from kingdomwindows.model import presets
from kingdomwindows.model.geometry import Rect
from support import M2, Recorder, build_engine, make_profile

MAIN = Rect(0, 0, 2560, 1080)
S1 = Rect(0, 1080, 1280, 360)
S2 = Rect(1280, 1080, 1280, 360)


def setup(n_clients=3, n_windows=3, **opts):
    fake, bus = FakeWin32(), EventBus()
    session = Session(make_profile(n_clients, **opts))
    arr = Arranger(fake, session, bus)
    rec = Recorder(bus, CLIENT_ADDED, CLIENT_REMOVED, LAYOUT_APPLIED, WARNING)
    for i in range(n_windows):
        fake.add(101 + i)
        arr.adopt(session.clients[i], fake.info(101 + i))
    return fake, session, arr, rec


def test_borderless_style_and_title():
    style, ex = borderless_style(0x10CF0000, 0x100)
    assert style & (WS_CAPTION | WS_THICKFRAME) == 0 and style & 0x10000000
    assert ex == 0
    assert client_title("Test", "Tank") == "Test - Tank"


def test_adopt_places_renames_and_strips_borders():
    fake, session, arr, rec = setup(n_windows=1)
    cs = session.client(1)
    assert (cs.hwnd, cs.slot, cs.orig_title) == (101, 0, "World of Warcraft")
    assert cs.orig_style == (0x10CF0000, 0x100)
    w = fake.windows[101]
    assert w.rect == MAIN and w.title == "Test - Client 1" and w.style & WS_CAPTION == 0
    assert rec.names() == [CLIENT_ADDED]


def test_adopt_respects_options():
    fake, session, arr, rec = setup(n_windows=1, borderless=False, rename_titles=False)
    w = fake.windows[101]
    assert w.title == "World of Warcraft" and w.style == 0x10CF0000


def test_adopt_fills_slots_then_leaves_extras_unplaced():
    fake, session, arr, rec = setup(n_clients=4, n_windows=4)
    assert [c.slot for c in session.clients] == [0, 1, 2, None]
    assert fake.windows[103].rect == S2
    assert fake.windows[104].rect == Rect(50, 50, 800, 600)


def test_swap_to_main_exchanges_slots_in_one_batch():
    fake, session, arr, rec = setup()
    fake.calls.clear()
    arr.swap_to_main(session.client(3))
    assert session.client(3).slot == 0 and session.client(1).slot == 2
    assert fake.windows[103].rect == MAIN and fake.windows[101].rect == S2
    assert [c[0] for c in fake.calls].count("move_many") == 1
    assert rec.names()[-1] == LAYOUT_APPLIED


def test_swap_when_already_main_does_nothing():
    fake, session, arr, rec = setup()
    fake.calls.clear()
    arr.swap_to_main(session.client(1))
    assert fake.calls == []


def test_swap_into_empty_main():
    fake, session, arr, rec = setup()
    fake.close(101)
    arr.forget(session.client(1))
    arr.swap_to_main(session.client(2))
    assert session.client(2).slot == 0 and fake.windows[102].rect == MAIN
    assert session.occupant(1) is None


def test_swap_unplaced_client_trades_rects_with_main():
    fake, session, arr, rec = setup(n_clients=4, n_windows=4)
    arr.swap_to_main(session.client(4))
    assert session.client(4).slot == 0 and session.client(1).slot is None
    assert fake.windows[104].rect == MAIN and fake.windows[101].rect == Rect(50, 50, 800, 600)


def test_swap_restores_minimized_windows():
    fake, session, arr, rec = setup()
    fake.windows[102].minimized = True
    arr.swap_to_main(session.client(2))
    assert ("restore", 102) in fake.calls and not fake.windows[102].minimized


def test_swap_unplaced_minimized_client_restores_before_reading_rect():
    fake, session, arr, rec = setup(n_clients=4, n_windows=4)
    # Windows parks minimized windows off-screen; restoring brings back the real rect.
    fake.windows[104].minimized = True
    fake.windows[104].rect = Rect(-32000, -32000, 160, 28)
    orig_restore = fake.restore

    def restore(hwnd):
        orig_restore(hwnd)
        if hwnd == 104:
            fake.windows[104].rect = Rect(50, 50, 800, 600)

    fake.restore = restore
    arr.swap_to_main(session.client(4))
    assert fake.windows[101].rect == Rect(50, 50, 800, 600)
    assert fake.windows[104].rect == MAIN


def test_forget_keeps_slot_empty_and_remembers_it():
    fake, session, arr, rec = setup()
    cs = session.client(2)
    arr.forget(cs)
    assert (cs.hwnd, cs.slot, cs.last_slot) == (None, None, 1)
    assert session.occupant(1) is None and rec.names()[-1] == CLIENT_REMOVED


def test_apply_layout_moves_everything_back():
    fake, session, arr, rec = setup()
    fake.windows[102].rect = Rect(1, 1, 1, 1)
    arr.apply_layout()
    assert fake.windows[102].rect == S1 and rec.names()[-1] == LAYOUT_APPLIED


def test_apply_layout_warns_about_missing_monitor():
    fake, bus = FakeWin32(), EventBus()   # fake only has M1
    session = Session(make_profile(2, layout=presets.grid(M2, 2, 1)))
    arr = Arranger(fake, session, bus)
    rec = Recorder(bus, WARNING)
    for i in range(2):
        fake.add(101 + i)
        arr.adopt(session.clients[i], fake.info(101 + i))
    arr.apply_layout()
    assert fake.windows[101].rect == Rect(0, 0, 1280, 1440)
    assert fake.windows[102].rect == Rect(1280, 0, 1280, 1440)
    assert rec.names() == [WARNING] and "DISPLAY2" in rec.events[0][1]["text"]


def test_release_all_restores_style_and_title():
    fake, session, arr, rec = setup(n_windows=2)
    arr.release_all()
    for h in (101, 102):
        assert fake.windows[h].style == 0x10CF0000 and fake.windows[h].exstyle == 0x100
        assert fake.windows[h].title == "World of Warcraft"


# ---- final-fix wave ----
def test_adopt_already_stripped_and_renamed_window_restores_sensible_originals():
    """I1: the app was killed; a restart sees a stripped, renamed window."""
    fake, bus = FakeWin32(), EventBus()
    session = Session(make_profile(3))
    arr = Arranger(fake, session, bus)
    fake.add(101, title="Test - Client 1", style=0x10000000, exstyle=0)
    arr.adopt(session.client(1), fake.info(101))
    arr.release_all()
    w = fake.windows[101]
    assert w.style & (WS_CAPTION | WS_THICKFRAME) == WS_CAPTION | WS_THICKFRAME
    assert w.title == "Wow"


def test_adopt_renamed_window_with_unknown_exe_falls_back_to_profile_name():
    fake, bus = FakeWin32(), EventBus()
    session = Session(make_profile(3))
    arr = Arranger(fake, session, bus)
    fake.add(101, title="Test - Client 2", exe="")
    arr.adopt(session.client(2), fake.info(101))
    assert session.client(2).orig_title == "Test"


def test_adopt_borderless_window_with_foreign_title_keeps_title():
    fake, bus = FakeWin32(), EventBus()
    session = Session(make_profile(3))
    arr = Arranger(fake, session, bus)
    fake.add(101, title="Some Game", style=0x10000000, exstyle=0)
    arr.adopt(session.client(1), fake.info(101))
    assert session.client(1).orig_title == "Some Game"


def test_prepare_restores_maximized_windows():
    """I3"""
    fake, session, arr, rec = setup(n_windows=1)
    fake.windows[101].maximized = True
    fake.calls.clear()
    arr.apply_layout()
    assert ("restore", 101) in fake.calls
    assert fake.windows[101].maximized is False

def test_release_one_restores_only_that_window():
    e = build_engine()
    e.arranger.release(e.session.clients[0])
    assert e.fake.windows[101].title == "World of Warcraft"
    assert e.fake.windows[101].style == 0x10CF0000
    assert e.fake.windows[102].title == "Test - Client 2"


def test_swap_identities_trades_windows_without_moving_them():
    from kingdomwindows.engine.events import LAYOUT_APPLIED
    e = build_engine()
    rec = Recorder(e.bus, LAYOUT_APPLIED)
    a, b = e.session.clients[0], e.session.clients[1]
    rect_a, rect_b = e.fake.windows[101].rect, e.fake.windows[102].rect
    slot_a, slot_b = a.slot, b.slot
    e.arranger.swap_identities(a, b)
    assert (a.hwnd, b.hwnd) == (102, 101)
    assert (a.slot, b.slot) == (slot_b, slot_a)
    assert e.fake.windows[101].rect == rect_a and e.fake.windows[102].rect == rect_b
    assert e.fake.windows[102].title == "Test - Client 1"
    assert e.fake.windows[101].title == "Test - Client 2"
    assert rec.names() == [LAYOUT_APPLIED]
