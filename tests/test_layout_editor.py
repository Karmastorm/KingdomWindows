from PySide6.QtCore import QPointF

from kingdomwindows.model import presets
from kingdomwindows.model.geometry import Rect
from kingdomwindows.model.presets import PRESETS
from kingdomwindows.ui.layout_editor import LayoutEditor
from kingdomwindows.ui.preset_dialog import PresetDialog
from support import M1, M2


def make(qtbot, layout=None, monitors=(M1, M2)):
    ed = LayoutEditor()
    qtbot.addWidget(ed)
    ed.set_layout(layout or presets.main_plus_strip(M1, "bottom", 2, 0.25), list(monitors))
    changes = []
    ed.changed.connect(lambda: changes.append(1))
    return ed, changes


def drag(item, start, end):
    item.begin_drag(QPointF(*start))
    item.drag_to(QPointF(*end))
    item.end_drag()


def test_set_layout_builds_items_and_selects_main(qtbot):
    ed, _ = make(qtbot)
    assert ed.selected == 0
    assert [ed.item(i).scene_rect() for i in range(3)] == [
        Rect(0, 0, 2560, 1080), Rect(0, 1080, 1280, 360), Rect(1280, 1080, 1280, 360)]
    assert (ed.w_box.value(), ed.h_box.value()) == (2560, 1080)
    assert not ed.main_btn.isEnabled()


def test_drag_moves_slot_to_other_monitor(qtbot):
    ed, changes = make(qtbot)
    drag(ed.item(2), (1500, 1200), (2800, 200))           # (+1300, -1000), away from the handle
    slot = ed.get_layout().slots[2]
    assert slot.monitor_id == M2.id and slot.rect == Rect(20, 80, 1280, 360)
    assert ed.selected == 2 and changes == [1]


def test_drag_snaps_to_neighbour_edge(qtbot):
    ed, _ = make(qtbot)
    drag(ed.item(2), (1500, 1200), (1494, 1200))           # 6 px left: snaps back to slot 2's left edge
    assert ed.get_layout().slots[2].rect == Rect(1280, 1080, 1280, 360)


def test_resize_handle_with_keep_aspect(qtbot):
    ed, _ = make(qtbot)
    ed.keep_aspect.setChecked(True)
    assert ed.item(2).in_handle(QPointF(2550, 1430))
    drag(ed.item(2), (2550, 1430), (2270, 1430))           # bottom-right handle, 280 px left
    assert ed.get_layout().slots[2].rect == Rect(1280, 1080, 640, 360)


def test_number_fields_update_the_layout(qtbot):
    ed, changes = make(qtbot)
    ed.select(1)
    ed.w_box.setValue(500)
    ed.w_box.editingFinished.emit()
    assert ed.get_layout().slots[1].rect == Rect(0, 1080, 500, 360)
    assert ed.item(1).scene_rect() == Rect(0, 1080, 500, 360) and changes == [1]
    ed.x_box.setValue(99999)
    ed.x_box.editingFinished.emit()                        # clamped inside the monitor
    assert ed.get_layout().slots[1].rect == Rect(2060, 1080, 500, 360)


def test_monitor_box_moves_slot_to_another_monitor(qtbot):
    ed, _ = make(qtbot)
    ed.select(1)
    ed.monitor_box.setCurrentIndex(1)
    ed.monitor_box.activated.emit(1)
    slot = ed.get_layout().slots[1]
    assert slot.monitor_id == M2.id and slot.rect == Rect(0, 720, 1280, 360)


def test_set_main_add_and_delete(qtbot):
    ed, changes = make(qtbot)
    ed.select(2)
    ed.set_main()
    assert [s.is_main for s in ed.get_layout().slots] == [False, False, True]
    ed.add_slot()
    lay = ed.get_layout()
    assert len(lay.slots) == 4 and ed.selected == 3 and lay.slots[3].monitor_id == M1.id
    ed.delete_slot()
    assert len(ed.get_layout().slots) == 3 and ed.selected == 2
    assert len(changes) == 3


def test_cannot_delete_the_last_slot(qtbot):
    ed, changes = make(qtbot, layout=presets.grid(M1, 1, 1))
    ed.delete_slot()
    assert len(ed.get_layout().slots) == 1
    assert "at least one slot" in ed.message.text() and changes == []


def test_slots_on_missing_monitors_are_kept_but_hidden(qtbot):
    ed, _ = make(qtbot, layout=presets.main_plus_grid(M1, M2, 2, 1), monitors=(M1,))
    assert ed.item(1) is None and ed.item(2) is None
    assert "2 slot(s)" in ed.message.text()
    assert len(ed.get_layout().slots) == 3


def test_apply_preset_replaces_layout(qtbot):
    ed, changes = make(qtbot)
    ed.apply_preset(presets.grid(M1, 2, 2))
    assert len(ed.get_layout().slots) == 4 and ed.item(3) is not None and changes == [1]


def test_preset_dialog_builds_layout_or_shows_error(qtbot):
    dlg = PresetDialog([M1, M2])
    qtbot.addWidget(dlg)
    dlg.kind.setCurrentIndex(list(PRESETS).index("grid"))
    dlg.cols.setValue(3)
    dlg.rows.setValue(1)
    dlg.accept()
    assert len(dlg.result_layout.slots) == 3
    bad = PresetDialog([M1])
    qtbot.addWidget(bad)
    bad.kind.setCurrentIndex(list(PRESETS).index("main_plus_grid"))
    bad.accept()
    assert bad.result_layout is None and "two different monitors" in bad.error.text()


def test_click_without_moving_does_not_emit_changed(qtbot):
    ed, changes = make(qtbot)
    item = ed.item(2)
    item.begin_drag(QPointF(1500, 1200))
    item.end_drag()
    assert changes == [] and ed.selected == 2


def test_drag_that_returns_to_start_does_not_emit_changed(qtbot):
    ed, changes = make(qtbot)
    item = ed.item(2)
    item.begin_drag(QPointF(1500, 1200))
    item.drag_to(QPointF(1700, 1250))
    item.drag_to(QPointF(1500, 1200))
    item.end_drag()
    assert changes == []


def test_focus_out_with_keep_aspect_and_unchanged_fields_changes_nothing(qtbot):
    ed, changes = make(qtbot)
    ed.select(1)                                          # 1280x360: not the monitor's aspect
    before = ed.get_layout().slots[1].rect
    ed.keep_aspect.setChecked(True)
    ed.x_box.editingFinished.emit()
    assert ed.get_layout().slots[1].rect == before and changes == []
