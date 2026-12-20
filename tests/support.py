"""Shared test fixtures and helpers (imported by tests as `support`)."""
from kingdomwindows.model.geometry import MonitorInfo, Rect

M1 = MonitorInfo(r"\\.\DISPLAY1", Rect(0, 0, 2560, 1440), Rect(0, 0, 2560, 1400), primary=True)
M2 = MonitorInfo(r"\\.\DISPLAY2", Rect(2560, 0, 1920, 1080), Rect(2560, 0, 1920, 1040))

from kingdomwindows.model import presets
from kingdomwindows.model.profile import ClientDef, MatchRule, Profile, ProfileOptions


def make_profile(n_clients=3, layout=None, **options) -> Profile:
    """Profile "Test" matching Wow.exe. Default layout slots on M1:
    0 main Rect(0,0,2560,1080), 1 Rect(0,1080,1280,360), 2 Rect(1280,1080,1280,360)."""
    return Profile(
        name="Test",
        match=MatchRule(["Wow.exe"]),
        clients=[ClientDef(f"Client {i}") for i in range(1, n_clients + 1)],
        layout=layout or presets.main_plus_strip(M1, "bottom", 2, 0.25),
        options=ProfileOptions(**options),
    )


class Recorder:
    """Records bus events as (name, payload) tuples."""

    def __init__(self, bus, *names):
        self.events: list[tuple[str, dict]] = []
        for name in names:
            bus.subscribe(name, lambda _name=name, **payload: self.events.append((_name, payload)))

    def names(self) -> list[str]:
        return [n for n, _ in self.events]


from types import SimpleNamespace


def build_engine(n_clients=3, n_windows=3, **options):
    from fakes import FakeWin32
    from kingdomwindows.engine.actions import Actions
    from kingdomwindows.engine.arranger import Arranger
    from kingdomwindows.engine.events import EventBus
    from kingdomwindows.engine.focus import FocusController
    from kingdomwindows.engine.hover import HoverLogic
    from kingdomwindows.engine.session import Session

    fake, bus = FakeWin32(), EventBus()
    profile = make_profile(n_clients, **options)
    session = Session(profile)
    arranger = Arranger(fake, session, bus)
    focus = FocusController(fake, bus)
    logic = HoverLogic(profile.options.hover_delay_ms, profile.options.hover_only_when_game_foreground)
    actions = Actions(session, arranger, focus, logic, fake, bus)
    for i in range(n_windows):
        fake.add(101 + i)
        arranger.adopt(session.clients[i], fake.info(101 + i))
    return SimpleNamespace(fake=fake, bus=bus, session=session, arranger=arranger,
                           focus=focus, logic=logic, actions=actions)


def build_service(tmp_path, monitors=None, deny=()):
    """A real KingdomService on a temp Store, with FakeWin32 + FakeRegistrar (not started)."""
    from fakes import FakeRegistrar, FakeWin32
    from kingdomwindows.engine.events import EventBus
    from kingdomwindows.model.settings import Settings
    from kingdomwindows.profiles import ProfileLibrary
    from kingdomwindows.runtime import Runtime
    from kingdomwindows.service import KingdomService
    from kingdomwindows.storage import Store

    fake, bus, reg = FakeWin32(monitors), EventBus(), FakeRegistrar(deny)
    store = Store(tmp_path)
    store.ensure()
    library = ProfileLibrary(store, fake.monitors)
    runtime = Runtime(fake, bus, lambda spec: 4242, registrar=reg, clock=lambda: 0.0)
    settings = Settings()
    service = KingdomService(store, library, runtime, settings, bus)
    return SimpleNamespace(fake=fake, bus=bus, reg=reg, store=store, library=library,
                           runtime=runtime, settings=settings, service=service)
