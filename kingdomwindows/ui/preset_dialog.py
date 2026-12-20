"""PresetDialog: pick a layout preset and its parameters."""
from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QLabel, QSpinBox, QVBoxLayout)

from ..model.geometry import MonitorInfo
from ..model.layout import Layout
from ..model.presets import PRESETS, SIDES, build_preset

_FIELDS = {
    "main_plus_strip": ("monitor", "side", "n", "fraction"),
    "grid": ("monitor", "cols", "rows"),
    "main_plus_grid": ("monitor", "second", "cols", "rows"),
    "grid_across_all": ("cols", "rows"),
}


def monitor_names(monitors: list[MonitorInfo]) -> list[str]:
    return [f"{i + 1}: {m.rect.w}×{m.rect.h}" + (" (primary)" if m.primary else "")
            for i, m in enumerate(monitors)]


class PresetDialog(QDialog):
    def __init__(self, monitors: list[MonitorInfo], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Layout presets")
        self.monitors = list(monitors)
        self.result_layout: Layout | None = None
        self.kind = QComboBox()
        for key, label in PRESETS.items():
            self.kind.addItem(label, key)
        names = monitor_names(self.monitors)
        self.monitor = QComboBox()
        self.monitor.addItems(names)
        self.second = QComboBox()
        self.second.addItems(names)
        self.second.setCurrentIndex(1 if len(self.monitors) > 1 else 0)
        self.side = QComboBox()
        self.side.addItems(list(SIDES))
        self.n = QSpinBox()
        self.n.setRange(1, 24)
        self.n.setValue(4)
        self.fraction = QDoubleSpinBox()
        self.fraction.setRange(0.05, 0.95)
        self.fraction.setSingleStep(0.05)
        self.fraction.setValue(0.25)
        self.cols = QSpinBox()
        self.cols.setRange(1, 12)
        self.cols.setValue(2)
        self.rows = QSpinBox()
        self.rows.setRange(1, 12)
        self.rows.setValue(2)
        self.error = QLabel()
        self.error.setStyleSheet("color: #d9534f")
        self.error.setWordWrap(True)

        self.form = QFormLayout()
        self.form.addRow("Preset", self.kind)
        self._rows = {
            "monitor": ("Monitor", self.monitor), "second": ("Grid monitor", self.second),
            "side": ("Strip side", self.side), "n": ("Small slots", self.n),
            "fraction": ("Strip size (fraction of monitor)", self.fraction),
            "cols": ("Columns", self.cols), "rows": ("Rows", self.rows),
        }
        for label, widget in self._rows.values():
            self.form.addRow(label, widget)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root = QVBoxLayout(self)
        root.addLayout(self.form)
        root.addWidget(self.error)
        root.addWidget(buttons)
        self.kind.currentIndexChanged.connect(self._update_fields)
        self._update_fields()

    def _update_fields(self) -> None:
        wanted = _FIELDS[self.kind.currentData()]
        for key, (_label, widget) in self._rows.items():
            self.form.setRowVisible(widget, key in wanted)

    def build(self) -> Layout:
        return build_preset(self.kind.currentData(), self.monitors,
                            monitor=self.monitor.currentIndex(), second_monitor=self.second.currentIndex(),
                            side=self.side.currentText(), n=self.n.value(),
                            strip_fraction=self.fraction.value(), cols=self.cols.value(),
                            rows=self.rows.value())

    def accept(self) -> None:
        try:
            layout = self.build()
            layout.validate()
        except ValueError as e:
            self.error.setText(str(e))
            return
        self.result_layout = layout
        super().accept()
