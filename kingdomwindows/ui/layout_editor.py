"""LayoutEditor: monitors drawn to scale, with draggable/resizable slots and number fields.

Scene units are physical pixels in virtual-screen coordinates, so the 8 px snap threshold is in
monitor pixels and no coordinate conversion is needed beyond the view's fit-to-window scaling."""
from __future__ import annotations

import copy

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QGraphicsRectItem, QGraphicsScene,
                               QGraphicsSimpleTextItem, QGraphicsView, QHBoxLayout, QLabel,
                               QPushButton, QSpinBox, QVBoxLayout, QWidget)

from ..model import editing
from ..model.geometry import MonitorInfo, Rect
from ..model.layout import Layout, Slot
from .preset_dialog import PresetDialog, monitor_names

SLOT_FILL = QColor(63, 169, 245, 90)
MAIN_FILL = QColor(255, 193, 7, 120)
SLOT_PEN = QColor("#3FA9F5")
SELECTED_PEN = QColor("#FFFFFF")
MONITOR_FILL = QColor(45, 45, 45)
MONITOR_PEN = QColor(130, 130, 130)
HANDLE_PX = 60          # resize handle size in scene (monitor) pixels


def _qrect(r: Rect) -> QRectF:
    return QRectF(r.x, r.y, r.w, r.h)


class SlotItem(QGraphicsRectItem):
    """One slot on the canvas. Its rect is in scene coordinates (the item's pos stays 0,0)."""

    def __init__(self, editor: "LayoutEditor", index: int, rect: Rect):
        super().__init__(_qrect(rect))
        self.editor = editor
        self.index = index
        self.setAcceptHoverEvents(True)
        self.setZValue(1)
        self._drag: tuple[str, QPointF, Rect] | None = None
        self._start_slot: tuple[str, Rect] | None = None

    def scene_rect(self) -> Rect:
        r = self.rect()
        return Rect(round(r.x()), round(r.y()), round(r.width()), round(r.height()))

    def handle_size(self) -> float:
        r = self.rect()
        return min(HANDLE_PX, r.width() / 3, r.height() / 3)

    def in_handle(self, pos: QPointF) -> bool:
        r, size = self.rect(), self.handle_size()
        return pos.x() >= r.right() - size and pos.y() >= r.bottom() - size

    # Drag API: the mouse events call these; tests call them directly with scene positions.
    def begin_drag(self, scene_pos: QPointF) -> None:
        mode = "resize" if self.in_handle(scene_pos) else "move"
        self._drag = (mode, QPointF(scene_pos), self.scene_rect())
        slot = self.editor.slot(self.index)
        self._start_slot = (slot.monitor_id, copy.copy(slot.rect))
        self.editor.select(self.index)

    def drag_to(self, scene_pos: QPointF) -> None:
        if self._drag is None:
            return
        mode, start, rect = self._drag
        dx, dy = round(scene_pos.x() - start.x()), round(scene_pos.y() - start.y())
        self.editor.drag_slot(self.index, mode, rect, dx, dy)

    def end_drag(self) -> None:
        if self._drag is not None:
            self._drag = None
            slot = self.editor.slot(self.index)
            if self._start_slot != (slot.monitor_id, slot.rect):    # a plain click is not an edit
                self.editor.changed.emit()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.begin_drag(event.scenePos())
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        self.drag_to(event.scenePos())
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self.end_drag()
        event.accept()

    def hoverMoveEvent(self, event) -> None:
        self.setCursor(Qt.CursorShape.SizeFDiagCursor if self.in_handle(event.pos())
                       else Qt.CursorShape.SizeAllCursor)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        slot = self.editor.slot(self.index)
        r = self.rect()
        selected = self.index == self.editor.selected
        pen = QPen(SELECTED_PEN if selected else SLOT_PEN, 3 if selected else 2)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(MAIN_FILL if slot.is_main else SLOT_FILL)
        painter.drawRect(r)
        size = self.handle_size()
        painter.fillRect(QRectF(r.right() - size, r.bottom() - size, size, size), pen.color())
        font = QFont()
        font.setPixelSize(max(12, int(min(r.width(), r.height()) * 0.2)))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("white"))
        painter.drawText(r, Qt.AlignmentFlag.AlignCenter, "Main" if slot.is_main else str(self.index + 1))


class _FitView(QGraphicsView):
    def fit(self) -> None:
        if not self.sceneRect().isEmpty():
            self.fitInView(self.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.fit()


class LayoutEditor(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = Layout()
        self._monitors: list[MonitorInfo] = []
        self._items: list[SlotItem | None] = []
        self.selected = -1
        self.scene = QGraphicsScene(self)
        self.view = _FitView(self.scene)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setMinimumSize(480, 270)
        self.view.setBackgroundBrush(QColor(20, 20, 20))

        self.monitor_box = QComboBox()
        self.x_box, self.y_box, self.w_box, self.h_box = (QSpinBox() for _ in range(4))
        for box, low in ((self.x_box, 0), (self.y_box, 0), (self.w_box, 1), (self.h_box, 1)):
            box.setRange(low, 100_000)
            box.editingFinished.connect(self._fields_edited)
        self.keep_aspect = QCheckBox("Keep aspect ratio")
        self.main_btn = QPushButton("Set as main")
        self.add_btn = QPushButton("Add slot")
        self.del_btn = QPushButton("Delete slot")
        self.preset_btn = QPushButton("Presets…")
        self.message = QLabel()
        self.message.setStyleSheet("color: #d9534f")
        self.message.setWordWrap(True)

        fields = QHBoxLayout()
        fields.addWidget(QLabel("Monitor"))
        fields.addWidget(self.monitor_box, 1)
        for label, box in (("x", self.x_box), ("y", self.y_box), ("w", self.w_box), ("h", self.h_box)):
            fields.addWidget(QLabel(label))
            fields.addWidget(box)
        buttons = QHBoxLayout()
        for widget in (self.keep_aspect, self.main_btn, self.add_btn, self.del_btn):
            buttons.addWidget(widget)
        buttons.addStretch(1)
        buttons.addWidget(self.preset_btn)
        root = QVBoxLayout(self)
        root.addWidget(self.view, 1)
        root.addLayout(fields)
        root.addLayout(buttons)
        root.addWidget(self.message)

        self.monitor_box.activated.connect(self._monitor_chosen)
        self.main_btn.clicked.connect(self.set_main)
        self.add_btn.clicked.connect(self.add_slot)
        self.del_btn.clicked.connect(self.delete_slot)
        self.preset_btn.clicked.connect(self.open_presets)

    # ---- data -------------------------------------------------------------------
    def set_layout(self, layout: Layout, monitors: list[MonitorInfo]) -> None:
        self._layout = copy.deepcopy(layout)
        self._monitors = list(monitors)
        self.selected = next((i for i, s in enumerate(self._layout.slots) if s.is_main),
                             0 if self._layout.slots else -1)
        self._rebuild()

    def get_layout(self) -> Layout:
        return copy.deepcopy(self._layout)

    def slot(self, index: int) -> Slot:
        return self._layout.slots[index]

    def item(self, index: int) -> SlotItem | None:
        return self._items[index]

    def _monitor(self, monitor_id: str) -> MonitorInfo | None:
        return next((m for m in self._monitors if m.id == monitor_id), None)

    def _has_selection(self) -> bool:
        return 0 <= self.selected < len(self._items) and self._items[self.selected] is not None

    # ---- canvas -----------------------------------------------------------------
    def _rebuild(self) -> None:
        self.scene.clear()
        self._items = []
        bounds = QRectF()
        for i, m in enumerate(self._monitors):
            r = _qrect(m.rect)
            bounds = bounds.united(r)
            pen = QPen(MONITOR_PEN, 2)
            pen.setCosmetic(True)
            self.scene.addRect(r, pen, QBrush(MONITOR_FILL))
            label = QGraphicsSimpleTextItem(monitor_names(self._monitors)[i])
            font = QFont()
            font.setPixelSize(max(12, m.rect.h // 25))
            label.setFont(font)
            label.setBrush(QColor(170, 170, 170))
            label.setPos(m.rect.x + m.rect.w * 0.01, m.rect.y + m.rect.h * 0.01)
            self.scene.addItem(label)
        missing = 0
        for i, slot in enumerate(self._layout.slots):
            scene_rect = editing.slot_scene_rect(slot, self._monitors)
            if scene_rect is None:
                self._items.append(None)
                missing += 1
                continue
            item = SlotItem(self, i, scene_rect)
            self.scene.addItem(item)
            self._items.append(item)
        self.message.setText(f"{missing} slot(s) are on monitors that are not connected. They are kept "
                             "as they are but not shown." if missing else "")
        if not bounds.isEmpty():
            margin = max(bounds.width(), bounds.height()) * 0.02
            self.scene.setSceneRect(bounds.adjusted(-margin, -margin, margin, margin))
        self.monitor_box.clear()
        self.monitor_box.addItems(monitor_names(self._monitors))
        self.view.fit()
        self._sync_fields()

    def select(self, index: int) -> None:
        self.selected = index
        self._sync_fields()
        self.scene.update()

    def _others(self, index: int) -> list[Rect]:
        return [it.scene_rect() for i, it in enumerate(self._items) if it is not None and i != index]

    def drag_slot(self, index: int, mode: str, start: Rect, dx: int, dy: int) -> None:
        slot = self._layout.slots[index]
        if mode == "move":
            mon, rect = editing.move_slot(start, dx, dy, self._monitors, self._others(index))
        else:
            mon = self._monitor(slot.monitor_id)
            aspect = mon.rect.w / mon.rect.h if self.keep_aspect.isChecked() else None
            rect = editing.resize_slot(start, dx, dy, mon, self._others(index), aspect)
        editing.place_slot(slot, mon, rect)
        self._items[index].setRect(_qrect(rect))
        self._sync_fields()
        self.scene.update()

    # ---- number fields ----------------------------------------------------------
    def _sync_fields(self) -> None:
        has = self._has_selection()
        for widget in (self.monitor_box, self.x_box, self.y_box, self.w_box, self.h_box, self.del_btn):
            widget.setEnabled(has)
        self.main_btn.setEnabled(has and not self._layout.slots[self.selected].is_main)
        if not has:
            return
        slot = self._layout.slots[self.selected]
        for box, value in ((self.x_box, slot.rect.x), (self.y_box, slot.rect.y),
                           (self.w_box, slot.rect.w), (self.h_box, slot.rect.h)):
            box.blockSignals(True)
            box.setValue(value)
            box.blockSignals(False)
        index = next((i for i, m in enumerate(self._monitors) if m.id == slot.monitor_id), -1)
        self.monitor_box.blockSignals(True)
        self.monitor_box.setCurrentIndex(index)
        self.monitor_box.blockSignals(False)

    def _refresh_selected_item(self) -> None:
        slot = self._layout.slots[self.selected]
        self._items[self.selected].setRect(_qrect(editing.slot_scene_rect(slot, self._monitors)))
        self.scene.update()

    def _fields_edited(self) -> None:
        if not self._has_selection():
            return
        slot = self._layout.slots[self.selected]
        mon = self._monitor(slot.monitor_id)
        rect = Rect(self.x_box.value(), self.y_box.value(), self.w_box.value(), self.h_box.value())
        if rect == slot.rect:               # focus-out without an edit: leave the slot alone
            return
        if self.keep_aspect.isChecked():
            rect = editing.with_aspect(rect, mon.rect.w / mon.rect.h)
        rect = editing.clamp_into(rect, Rect(0, 0, mon.rect.w, mon.rect.h))
        if rect != slot.rect:
            slot.rect = rect
            self._refresh_selected_item()
            self.changed.emit()
        self._sync_fields()

    def _monitor_chosen(self, index: int) -> None:
        if not self._has_selection() or not 0 <= index < len(self._monitors):
            return
        slot = self._layout.slots[self.selected]
        mon = self._monitors[index]
        if mon.id == slot.monitor_id:
            return
        slot.monitor_id = mon.id
        slot.rect = editing.clamp_into(slot.rect, Rect(0, 0, mon.rect.w, mon.rect.h))
        self._refresh_selected_item()
        self._sync_fields()
        self.changed.emit()

    # ---- buttons ----------------------------------------------------------------
    def set_main(self) -> None:
        if not self._has_selection():
            return
        editing.set_main(self._layout, self.selected)
        self._sync_fields()
        self.scene.update()
        self.changed.emit()

    def add_slot(self) -> None:
        if not self._monitors:
            return
        current = self._monitor(self._layout.slots[self.selected].monitor_id) if self._has_selection() else None
        mon = current or next((m for m in self._monitors if m.primary), self._monitors[0])
        index = editing.add_slot(self._layout, mon)
        self._rebuild()
        self.select(index)
        self.changed.emit()

    def delete_slot(self) -> None:
        if not self._has_selection():
            return
        try:
            editing.delete_slot(self._layout, self.selected)
        except ValueError as e:
            self.message.setText(str(e))
            return
        self.selected = min(self.selected, len(self._layout.slots) - 1)
        self._rebuild()
        self.changed.emit()

    def apply_preset(self, layout: Layout) -> None:
        self.set_layout(layout, self._monitors)
        self.changed.emit()

    def open_presets(self) -> None:
        dialog = PresetDialog(self._monitors, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.result_layout is not None:
            self.apply_preset(dialog.result_layout)
