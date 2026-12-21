import pytest

from kingdomwindows.model import presets
from kingdomwindows.model.geometry import Rect
from support import M1, M2


def rects(layout):
    return [s.rect for s in layout.slots]


def test_strip_bottom():
    lay = presets.main_plus_strip(M1, "bottom", 4, 0.25)
    lay.validate()
    assert lay.main_index == 0
    assert rects(lay) == [
        Rect(0, 0, 2560, 1080),
        Rect(0, 1080, 640, 360), Rect(640, 1080, 640, 360),
        Rect(1280, 1080, 640, 360), Rect(1920, 1080, 640, 360),
    ]
    assert all(s.monitor_id == M1.id for s in lay.slots)


def test_strip_top():
    lay = presets.main_plus_strip(M1, "top", 2, 0.25)
    assert rects(lay) == [Rect(0, 360, 2560, 1080), Rect(0, 0, 1280, 360), Rect(1280, 0, 1280, 360)]


def test_strip_right():
    lay = presets.main_plus_strip(M1, "right", 3, 0.25)
    assert rects(lay) == [
        Rect(0, 0, 1920, 1440),
        Rect(1920, 0, 640, 480), Rect(1920, 480, 640, 480), Rect(1920, 960, 640, 480),
    ]


def test_strip_left():
    lay = presets.main_plus_strip(M1, "left", 1, 0.25)
    assert rects(lay) == [Rect(640, 0, 1920, 1440), Rect(0, 0, 640, 1440)]


def test_strip_rejects_bad_args():
    with pytest.raises(ValueError):
        presets.main_plus_strip(M1, "diagonal", 2)
    with pytest.raises(ValueError):
        presets.main_plus_strip(M1, "bottom", 0)
    with pytest.raises(ValueError):
        presets.main_plus_strip(M1, "bottom", 2, 1.0)


def test_grid():
    lay = presets.grid(M2, 3, 2)
    lay.validate()
    assert len(lay.slots) == 6
    assert lay.main_index == 0
    assert lay.slots[0].rect == Rect(0, 0, 640, 540)
    assert lay.slots[5].rect == Rect(1280, 540, 640, 540)
    assert all(s.monitor_id == M2.id for s in lay.slots)


def test_main_plus_grid():
    lay = presets.main_plus_grid(M1, M2, 2, 2)
    lay.validate()
    assert len(lay.slots) == 5
    assert lay.slots[0].is_main and lay.slots[0].monitor_id == M1.id
    assert lay.slots[0].rect == Rect(0, 0, 2560, 1440)
    assert all(s.monitor_id == M2.id and not s.is_main for s in lay.slots[1:])


def test_grid_across_all():
    lay = presets.grid_across_all([M1, M2], 2, 1)
    lay.validate()
    assert len(lay.slots) == 4
    assert lay.slots[0].is_main and lay.slots[0].monitor_id == M1.id
    assert lay.slots[2].monitor_id == M2.id
    with pytest.raises(ValueError):
        presets.grid_across_all([], 2, 1)
