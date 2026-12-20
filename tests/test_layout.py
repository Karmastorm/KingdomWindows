import pytest

from kingdomwindows.model.geometry import MonitorInfo, Rect, monitor_id, split
from kingdomwindows.model.layout import Layout, Slot, resolve_slots
from support import M1, M2


def test_rect_helpers():
    r = Rect(10, 20, 100, 50)
    assert (r.right, r.bottom) == (110, 70)
    assert r.contains(10, 20) and r.contains(109, 69)
    assert not r.contains(110, 20) and not r.contains(10, 70)
    assert r.offset(5, -5) == Rect(15, 15, 100, 50)
    assert r.center == (60, 45)


def test_monitor_id():
    assert monitor_id(r"\\.\DISPLAY1", 2560, 1440) == r"\\.\DISPLAY1@2560x1440"
    assert M2.id == r"\\.\DISPLAY2@1920x1080"


def test_split_gives_remainder_to_last_part():
    assert split(100, 3) == [(0, 33), (33, 33), (66, 34)]
    assert split(10, 1) == [(0, 10)]
    with pytest.raises(ValueError):
        split(10, 0)


def test_validate_requires_exactly_one_main():
    Layout([Slot(M1.id, Rect(0, 0, 10, 10), True)]).validate()
    with pytest.raises(ValueError, match="at least one slot"):
        Layout([]).validate()
    with pytest.raises(ValueError, match="exactly one main"):
        Layout([Slot(M1.id, Rect(0, 0, 10, 10))]).validate()
    with pytest.raises(ValueError, match="exactly one main"):
        Layout([Slot(M1.id, Rect(0, 0, 10, 10), True), Slot(M1.id, Rect(0, 0, 10, 10), True)]).validate()
    with pytest.raises(ValueError, match="non-positive"):
        Layout([Slot(M1.id, Rect(0, 0, 0, 10), True)]).validate()


def test_main_index():
    layout = Layout([Slot(M1.id, Rect(0, 0, 10, 10)), Slot(M1.id, Rect(0, 0, 10, 10), True)])
    assert layout.main_index == 1


def test_resolve_slots_offsets_by_monitor_position():
    layout = Layout([Slot(M1.id, Rect(0, 0, 100, 100), True), Slot(M2.id, Rect(10, 20, 100, 50))])
    res = resolve_slots(layout, [M1, M2])
    assert res.rects == [Rect(0, 0, 100, 100), Rect(2570, 20, 100, 50)]
    assert res.missing_monitors == []


def test_resolve_slots_falls_back_to_grid_on_primary():
    gone = r"\\.\DISPLAY9@800x600"
    layout = Layout([Slot(gone, Rect(0, 0, 1, 1), True), Slot(gone, Rect(0, 0, 1, 1)), Slot(gone, Rect(0, 0, 1, 1))])
    res = resolve_slots(layout, [M2, M1])  # primary is not first in the list
    assert res.rects == [Rect(0, 0, 1280, 720), Rect(1280, 0, 1280, 720), Rect(0, 720, 1280, 720)]
    assert res.missing_monitors == [gone]
