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
