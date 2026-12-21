from kingdomwindows.model.geometry import Rect
from kingdomwindows.runtime import SlotView
from kingdomwindows.ui.overlay import assign_views, match_screens, to_local
from support import M1, M2


def test_to_local_subtracts_monitor_origin_and_scales():
    assert to_local(Rect(2570, 20, 150, 60), M2, 1.5) == (10 / 1.5, 20 / 1.5, 100.0, 40.0)
    assert to_local(Rect(0, 0, 100, 100), M1, 1.0) == (0.0, 0.0, 100.0, 100.0)


def test_assign_views_by_center():
    a = SlotView(Rect(0, 0, 100, 100), 1, "A", True)
    b = SlotView(Rect(2600, 0, 100, 100), 2, "B", False)
    straddle = SlotView(Rect(2400, 0, 400, 100), 3, "C", False)   # center x=2600 -> M2
    off = SlotView(Rect(-5000, 0, 10, 10), 4, "D", False)
    got = assign_views([a, b, straddle, off], [M1, M2])
    assert got == {M1.device: [a], M2.device: [b, straddle]}


def test_match_screens_exact_origin_either_order():
    assert match_screens([(0, 0), (2560, 0)], [M1, M2]) == [M1.device, M2.device]
    assert match_screens([(0, 0), (2560, 0)], [M2, M1]) == [M1.device, M2.device]
    assert match_screens([(2560, 0), (0, 0)], [M1, M2]) == [M2.device, M1.device]


def test_match_screens_unmatched_origin_is_none():
    assert match_screens([(0, 0), (123, 45)], [M1, M2]) == [M1.device, None]
