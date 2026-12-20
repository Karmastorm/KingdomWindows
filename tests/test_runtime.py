from fakes import FakeRegistrar, FakeWin32
from kingdomwindows.engine.events import FOCUS_CHANGED, PROFILE_LOADED, EventBus
from kingdomwindows.model.geometry import Rect
from kingdomwindows.model.profile import ClientDef, LaunchSpec, MatchRule
from kingdomwindows.runtime import Runtime, SlotView
from support import Recorder, make_profile


def setup():
    fake, bus, reg = FakeWin32(), EventBus(), FakeRegistrar()
    launched = []
    rt = Runtime(fake, bus, lambda spec: launched.append(spec) or 777, registrar=reg, clock=lambda: 0.0)
    return fake, bus, reg, rt, launched


def test_load_adopts_windows_and_binds_hotkeys():
    fake, bus, reg, rt, _ = setup()
    rec = Recorder(bus, PROFILE_LOADED)
    fake.add(101)
    fake.add(102)
    assert rt.load(make_profile(3)) == []
    assert [c.hwnd for c in rt.session.clients] == [101, 102, None]
    assert len(reg.registered) == 6
    assert rec.names() == [PROFILE_LOADED]


def test_switching_profile_releases_previous_windows():
    fake, bus, reg, rt, _ = setup()
    fake.add(101)
    rt.load(make_profile(1))
    assert fake.windows[101].title == "Test - Client 1"
    other = make_profile(2)
    other.name, other.match = "EQ", MatchRule(["eqgame.exe"])
    rt.load(other)
    assert fake.windows[101].title == "World of Warcraft"
    assert fake.windows[101].style == 0x10CF0000
    assert len(reg.registered) == 5   # 2 clients + 3 others for the new profile


def test_slot_views_mark_focused_client():
    fake, bus, reg, rt, _ = setup()
    fake.add(101)
    fake.add(102)
    rt.load(make_profile(3))
    fake.fg = 102
    assert rt.slot_views() == [
        SlotView(Rect(0, 0, 2560, 1080), 1, "Client 1", False),
        SlotView(Rect(0, 1080, 1280, 360), 2, "Client 2", True),
    ]


def test_hover_tick_reports_external_focus_changes():
    fake, bus, reg, rt, _ = setup()
    fake.add(101)
    rt.load(make_profile(1))
    rec = Recorder(bus, FOCUS_CHANGED)
    fake.fg = 555       # e.g. the user alt-tabbed somewhere
    rt.hover_tick()
    rt.hover_tick()
    assert rec.events == [(FOCUS_CHANGED, {"hwnd": 555})]


def test_launch_queue_and_launch():
    fake, bus, reg, rt, launched = setup()
    p = make_profile(2)
    p.clients[0] = ClientDef("A", launch=LaunchSpec(r"C:\x.exe"))
    rt.load(p)
    assert rt.launch_queue() == [1]
    assert rt.launch_client(1) and launched[0].exe_path == r"C:\x.exe"


def test_no_profile_is_safe():
    fake, bus, reg, rt, _ = setup()
    rt.poll()
    rt.hover_tick()
    assert rt.slot_views() == [] and rt.launch_queue() == []
    rt.shutdown_profile()


def test_load_failure_leaves_no_half_loaded_profile():
    import pytest

    class Boom(FakeRegistrar):
        def register(self, hotkey_id, mods, vk):
            raise RuntimeError("boom")

    fake, bus = FakeWin32(), EventBus()
    rt = Runtime(fake, bus, lambda spec: 1, registrar=Boom(), clock=lambda: 0.0)
    fake.add(101)
    with pytest.raises(RuntimeError):
        rt.load(make_profile(1))
    assert (rt.profile, rt.session, rt.arranger, rt.tracker, rt.actions, rt.hover_logic) == (
        None, None, None, None, None, None)
