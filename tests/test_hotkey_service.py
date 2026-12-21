from fakes import FakeRegistrar
from kingdomwindows.input.hotkey_service import HotkeyService
from kingdomwindows.model.hotkey import MOD_ALT, MOD_CONTROL, MOD_NOREPEAT
from kingdomwindows.model.profile import HotkeyMap


class StubActions:
    def __init__(self):
        self.calls = []

    def activate(self, n):
        self.calls.append(("activate", n))

    def cycle(self, step):
        self.calls.append(("cycle", step))

    def toggle_hover(self):
        self.calls.append(("toggle_hover",))

    def reapply(self):
        self.calls.append(("reapply",))


def test_binds_clients_cycle_and_toggle():
    reg, acts = FakeRegistrar(), StubActions()
    svc = HotkeyService(reg)
    assert svc.bind(HotkeyMap(), acts, client_count=3) == []
    assert sorted(reg.registered.values()) == sorted([
        (MOD_CONTROL | MOD_NOREPEAT, 0x70), (MOD_CONTROL | MOD_NOREPEAT, 0x71),
        (MOD_CONTROL | MOD_NOREPEAT, 0x72),
        (MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x27), (MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x25),
        (MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("H")),
    ])
    for hid in sorted(reg.registered):
        assert svc.handle(hid)
    assert acts.calls == [("activate", 1), ("activate", 2), ("activate", 3),
                          ("cycle", 1), ("cycle", -1), ("toggle_hover",)]
    assert svc.handle(999) is False


def test_reapply_binding_when_configured():
    reg, acts = FakeRegistrar(), StubActions()
    svc = HotkeyService(reg)
    svc.bind(HotkeyMap(reapply_layout="Ctrl+Alt+R"), acts, client_count=1)
    hid = next(h for h, (m, vk) in reg.registered.items() if vk == ord("R"))
    svc.handle(hid)
    assert acts.calls == [("reapply",)]


def test_conflicts_are_reported_and_others_still_work():
    reg, acts = FakeRegistrar(deny={(MOD_CONTROL, 0x71)}), StubActions()
    svc = HotkeyService(reg)
    failures = svc.bind(HotkeyMap(), acts, client_count=3)
    assert failures == ["Ctrl+F2 (Client 2): already used by another program"]
    assert svc.failed == {"client:2": "already used by another program"}
    assert len(reg.registered) == 5


def test_duplicate_combo_is_registered_once_and_reported():
    reg, acts = FakeRegistrar(), StubActions()
    svc = HotkeyService(reg)
    failures = svc.bind(HotkeyMap(cycle_next="Ctrl+F1"), acts, client_count=2)
    assert failures == ["Ctrl+F1 (Cycle next): same keys as Client 1"]
    assert svc.failed == {"cycle_next": "same keys as Client 1"}
    assert len(reg.registered) == 4          # F1, F2, cycle prev, toggle hover
    svc.clear()
    assert svc.failed == {}


def test_rebind_and_clear_unregister_everything():
    reg, acts = FakeRegistrar(), StubActions()
    svc = HotkeyService(reg)
    svc.bind(HotkeyMap(), acts, client_count=12)
    assert len(reg.registered) == 15
    svc.bind(HotkeyMap(), acts, client_count=1)
    assert len(reg.registered) == 4
    svc.clear()
    assert reg.registered == {} and svc.failures == []
