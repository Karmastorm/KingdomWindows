import pytest

from kingdomwindows.model.editing import (MIN_SIZE, SNAP_PX, add_slot, clamp_into, delete_slot,
                                          monitor_at, move_slot, place_slot, resize_slot, set_main,
                                          slot_scene_rect, snap_move, snap_resize, with_aspect)
from kingdomwindows.model.geometry import Rect
from kingdomwindows.model.layout import Layout, Slot
from kingdomwindows.model.presets import PRESETS, build_preset
from support import M1, M2


def test_constants():
    assert (SNAP_PX, MIN_SIZE) == (8, 50)


def test_snap_move_aligns_nearest_edge_within_threshold():
    others = [Rect(0, 0, 1000, 500)]
    assert snap_move(Rect(1005, 503, 200, 100), others) == Rect(1000, 500, 200, 100)
    assert snap_move(Rect(1009, 0, 200, 100), others) == Rect(1009, 0, 200, 100)   # 9 px is too far
    assert snap_move(Rect(795, 600, 200, 100), others) == Rect(800, 600, 200, 100)  # right edge snaps


def test_snap_resize_moves_only_right_and_bottom_edges():
    assert snap_resize(Rect(0, 0, 995, 497), [Rect(0, 0, 1000, 500)]) == Rect(0, 0, 1000, 500)
    assert snap_resize(Rect(3, 3, 300, 300), [Rect(0, 0, 1000, 500)]) == Rect(3, 3, 300, 300)


def test_clamp_into_and_with_aspect():
    assert clamp_into(Rect(-10, 1400, 3000, 30), M1.rect) == Rect(0, 1390, 2560, 50)
    assert with_aspect(Rect(0, 0, 1600, 100), 16 / 9) == Rect(0, 0, 1600, 900)


def test_monitor_at_uses_center():
    assert monitor_at(Rect(2600, 10, 100, 100), [M1, M2]) == M2
    assert monitor_at(Rect(-500, 0, 100, 100), [M1, M2]) is None


def test_move_slot_snaps_changes_monitor_and_clamps():
    start = Rect(100, 100, 400, 300)
    assert move_slot(start, 2560, 0, [M1, M2], []) == (M2, Rect(2660, 100, 400, 300))
    assert move_slot(start, -95, 0, [M1, M2], []) == (M1, Rect(0, 100, 400, 300))      # snaps to edge
    assert move_slot(start, -5000, 0, [M1, M2], []) == (M1, Rect(0, 100, 400, 300))    # off-screen: stays


def test_resize_slot_min_size_aspect_and_monitor_cap():
    start = Rect(100, 100, 400, 300)
    assert resize_slot(start, -1000, 0, M1, []) == Rect(100, 100, MIN_SIZE, 300)
    assert resize_slot(start, 200, 0, M1, [], aspect=2.0) == Rect(100, 100, 600, 300)
    assert resize_slot(Rect(2000, 1000, 400, 300), 1000, 1000, M1, []) == Rect(2000, 1000, 560, 440)
    # aspect lock hitting the bottom edge: height capped, width follows the ratio
    assert resize_slot(Rect(1280, 1080, 1280, 360), -280, 0, M1, [], aspect=2560 / 1440) == \
        Rect(1280, 1080, 640, 360)


def test_resize_slot_aspect_lock_when_right_edge_caps_width():
    r = resize_slot(Rect(2000, 100, 400, 300), 1000, 0, M1, [], aspect=16 / 9)
    assert r == Rect(2000, 100, 560, 315)
    assert abs(r.w / r.h - 16 / 9) < 0.01


def test_scene_rect_and_place_slot():
    slot = Slot(M2.id, Rect(10, 20, 100, 100))
    assert slot_scene_rect(slot, [M1, M2]) == Rect(2570, 20, 100, 100)
    assert slot_scene_rect(slot, [M1]) is None
    place_slot(slot, M1, Rect(5, 6, 100, 100))
    assert (slot.monitor_id, slot.rect) == (M1.id, Rect(5, 6, 100, 100))
    place_slot(slot, M2, Rect(2570, 20, 100, 100))
    assert (slot.monitor_id, slot.rect) == (M2.id, Rect(10, 20, 100, 100))


def test_add_set_main_delete():
    lay = Layout([Slot(M1.id, Rect(0, 0, 100, 100), True)])
    assert add_slot(lay, M1) == 1
    assert lay.slots[1] == Slot(M1.id, Rect(40, 40, 640, 360), False)
    set_main(lay, 1)
    assert [s.is_main for s in lay.slots] == [False, True]
    delete_slot(lay, 1)                       # deleting the main slot: the first slot becomes main
    assert [s.is_main for s in lay.slots] == [True]
    with pytest.raises(ValueError, match="at least one slot"):
        delete_slot(lay, 0)
    empty = Layout([])
    assert add_slot(empty, M1) == 0 and empty.slots[0].is_main


def test_build_preset_dispatches_and_validates():
    assert set(PRESETS) == {"main_plus_strip", "grid", "main_plus_grid", "grid_across_all"}
    assert len(build_preset("grid", [M1, M2], monitor=1, cols=3, rows=2).slots) == 6
    lay = build_preset("main_plus_grid", [M1, M2], monitor=0, second_monitor=1, cols=2, rows=2)
    assert lay.slots[0].monitor_id == M1.id and lay.slots[1].monitor_id == M2.id
    assert len(build_preset("main_plus_strip", [M1], side="right", n=3, strip_fraction=0.2).slots) == 4
    assert len(build_preset("grid_across_all", [M1, M2], cols=2, rows=1).slots) == 4
    bad = [dict(kind="main_plus_grid", monitor=0, second_monitor=0), dict(kind="grid", monitor=5),
           dict(kind="nope")]
    for kwargs in bad:
        with pytest.raises(ValueError):
            build_preset(monitors=[M1, M2], **kwargs)
    with pytest.raises(ValueError):
        build_preset("grid", [])
