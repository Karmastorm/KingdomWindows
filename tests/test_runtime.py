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

def test_client_status_and_unplaced_windows():
    fake, bus, reg, rt, _ = setup()
    assert rt.client_status() == [] and rt.unplaced_windows() == []
    fake.add(101)
    rt.load(make_profile(2))
    st = rt.client_status()
    assert [(s.number, s.running, s.slot, s.is_main) for s in st] == [(1, True, 0, True), (2, False, None, False)]


def test_update_layout_keeps_assignments_and_rehomes_displaced_clients():
    from kingdomwindows.model import presets
    from support import M1
    fake, bus, reg, rt, _ = setup()
    for h in (101, 102, 103):
        fake.add(h)
    rt.load(make_profile(3))                       # slots: main, small 1, small 2
    assert [c.slot for c in rt.session.clients] == [0, 1, 2]
    rt.update_layout(presets.grid(M1, 2, 1))      # only 2 slots now
    assert [c.slot for c in rt.session.clients] == [0, 1, None]
    assert fake.windows[101].rect == Rect(0, 0, 1280, 1440)
    assert rt.profile.layout.slots[1].rect == Rect(1280, 0, 1280, 1440)


def test_suspend_and_resume_hotkeys():
    fake, bus, reg, rt, _ = setup()
    rt.load(make_profile(2))
    assert len(reg.registered) == 5
    rt.suspend_hotkeys()
    assert reg.registered == {}
    assert rt.resume_hotkeys() == []
    assert len(reg.registered) == 5
    assert rt.resume_hotkeys() == []               # not suspended: no-op
    assert len(reg.registered) == 5


def test_hotkey_failures_and_assign_passthrough():
    from kingdomwindows.model.hotkey import MOD_CONTROL
    fake, bus = FakeWin32(), EventBus()
    rt = Runtime(fake, bus, lambda spec: 1, registrar=FakeRegistrar(deny={(MOD_CONTROL, 0x70)}),
                 clock=lambda: 0.0)
    assert rt.assign(1, 101) == "No profile is active."
    rt.load(make_profile(1))
    assert rt.hotkey_failures() == {"client:1": "already used by another program"}
