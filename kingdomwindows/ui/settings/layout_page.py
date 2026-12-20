"""Layout tab: hosts the visual LayoutEditor for the draft profile."""
from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ..layout_editor import LayoutEditor


class LayoutPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.editor = LayoutEditor()
        hint = QLabel("Drag a slot to move it, drag its corner square to resize it. The main slot "
                      "(yellow) is where Ctrl+F-keys put a client. Click Apply to see it on screen.")
        hint.setWordWrap(True)
        root = QVBoxLayout(self)
        root.addWidget(hint)
        root.addWidget(self.editor, 1)
        self.editor.changed.connect(self._changed)

    def load(self, profile, active: bool) -> None:
        self.editor.set_layout(profile.layout, self.window.api.monitors())

    def _changed(self) -> None:
        self.window.draft.layout = self.editor.get_layout()
        self.window.mark_dirty()
