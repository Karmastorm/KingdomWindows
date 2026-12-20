"""Shared test fixtures and helpers (imported by tests as `support`)."""
from kingdomwindows.model.geometry import MonitorInfo, Rect

M1 = MonitorInfo(r"\\.\DISPLAY1", Rect(0, 0, 2560, 1440), Rect(0, 0, 2560, 1400), primary=True)
M2 = MonitorInfo(r"\\.\DISPLAY2", Rect(2560, 0, 1920, 1080), Rect(2560, 0, 1920, 1040))
