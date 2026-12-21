"""Options tab: borderless, hover, launching, titles and overlay style."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QDoubleSpinBox, QFormLayout, QGroupBox,
                               QPushButton, QSpinBox, QVBoxLayout, QWidget)


class ColorButton(QPushButton):
    """A swatch button. Colors are '#AARRGGBB' strings, upper case."""
    colorChanged = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._color = "#FFFFFFFF"
        self.setMinimumWidth(90)
        self.clicked.connect(self._choose)

    def color(self) -> str:
        return self._color

    def set_color(self, text: str) -> None:
        self._color = text.upper()
        c = QColor(text)
        self.setText(self._color)
        self.setStyleSheet(f"background-color: rgba({c.red()},{c.green()},{c.blue()},{c.alpha()});"
                           f"color: {'black' if c.lightness() > 128 else 'white'}")

    def ask(self, initial: QColor) -> QColor | None:
        c = QColorDialog.getColor(initial, self, "Choose color",
                                  QColorDialog.ColorDialogOption.ShowAlphaChannel)
        return c if c.isValid() else None

    def _choose(self) -> None:
        c = self.ask(QColor(self._color))
        if c is None:
            return
        text = c.name(QColor.NameFormat.HexArgb).upper()
        if text != self._color:
            self.set_color(text)
            self.colorChanged.emit(text)


def _spin(low: int, high: int, suffix: str) -> QSpinBox:
    box = QSpinBox()
    box.setRange(low, high)
    box.setSuffix(suffix)
    return box


class OptionsPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self._loading = False
        self.borderless = QCheckBox("Remove window borders (borderless)")
        self.rename_titles = QCheckBox("Rename game windows to \"<profile> - <client>\"")
        self.hover_enabled = QCheckBox("Focus a window when the mouse rests on it")
        self.hover_fg = QCheckBox("Only while a game window is in front")
        self.hover_delay = _spin(0, 5000, " ms")
        self.launch_delay = QDoubleSpinBox()
        self.launch_delay.setRange(0, 120)
        self.launch_delay.setSingleStep(0.5)
        self.launch_delay.setSuffix(" s")
        self.overlay_enabled = QCheckBox("Show borders around game windows")
        self.show_labels = QCheckBox("Show client names")
        self.border_px = _spin(0, 20, " px")
        self.active_border_px = _spin(0, 20, " px")
        self.dim_color = ColorButton()
        self.active_color = ColorButton()

        windows = QGroupBox("Windows")
        f = QFormLayout(windows)
        f.addRow(self.borderless)
        f.addRow(self.rename_titles)
        f.addRow("Delay between launches", self.launch_delay)
        hover = QGroupBox("Hover to focus")
        f = QFormLayout(hover)
        f.addRow(self.hover_enabled)
        f.addRow(self.hover_fg)
        f.addRow("Hover delay", self.hover_delay)
        overlay = QGroupBox("Overlay")
        f = QFormLayout(overlay)
        f.addRow(self.overlay_enabled)
        f.addRow(self.show_labels)
        f.addRow("Border", self.border_px)
        f.addRow("Active window border", self.active_border_px)
        f.addRow("Border color", self.dim_color)
        f.addRow("Active window color", self.active_color)
        root = QVBoxLayout(self)
        for box in (windows, hover, overlay):
            root.addWidget(box)
        root.addStretch(1)

        # (widget, which part of the draft it edits, attribute name)
        opts = lambda: self.window.draft.options             # noqa: E731
        ovl = lambda: self.window.draft.options.overlay      # noqa: E731
        self._bindings = [
            (self.borderless, opts, "borderless"), (self.rename_titles, opts, "rename_titles"),
            (self.hover_enabled, opts, "hover_enabled"),
            (self.hover_fg, opts, "hover_only_when_game_foreground"),
            (self.hover_delay, opts, "hover_delay_ms"), (self.launch_delay, opts, "launch_delay_s"),
            (self.overlay_enabled, ovl, "enabled"), (self.show_labels, ovl, "show_labels"),
            (self.border_px, ovl, "border_px"), (self.active_border_px, ovl, "active_border_px"),
            (self.dim_color, ovl, "dim_color"), (self.active_color, ovl, "active_color"),
        ]
        for widget, part, attr in self._bindings:
            self._signal(widget).connect(lambda _value, w=widget, p=part, a=attr: self._changed(w, p, a))

    @staticmethod
    def _signal(widget):
        if isinstance(widget, QCheckBox):
            return widget.toggled
        if isinstance(widget, ColorButton):
            return widget.colorChanged
        return widget.valueChanged

    @staticmethod
    def _get(widget):
        if isinstance(widget, QCheckBox):
            return widget.isChecked()
        if isinstance(widget, ColorButton):
            return widget.color()
        return widget.value()

    @staticmethod
    def _set(widget, value) -> None:
        if isinstance(widget, QCheckBox):
            widget.setChecked(value)
        elif isinstance(widget, ColorButton):
            widget.set_color(value)
        else:
            widget.setValue(value)

    def load(self, profile, active: bool) -> None:
        self._loading = True
        try:
            for widget, part, attr in self._bindings:
                self._set(widget, getattr(part(), attr))
        finally:
            self._loading = False
        self._sync_enabled()

    def _changed(self, widget, part, attr) -> None:
        if self._loading:
            return
        setattr(part(), attr, self._get(widget))
        self._sync_enabled()
        self.window.mark_dirty()

    def _sync_enabled(self) -> None:
        hover = self.hover_enabled.isChecked()
        self.hover_fg.setEnabled(hover)
        self.hover_delay.setEnabled(hover)
        overlay = self.overlay_enabled.isChecked()
        for w in (self.show_labels, self.border_px, self.active_border_px, self.dim_color,
                  self.active_color):
            w.setEnabled(overlay)
