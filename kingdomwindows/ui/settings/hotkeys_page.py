"""Hotkeys tab: one capture box per client and action; problems shown in red."""
from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from ...model.profile import hotkey_conflicts, hotkey_fields, set_hotkey
from ..hotkey_edit import HotkeyEdit

ERROR_STYLE = "color: #d9534f"


class HotkeysPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.captures = 0
        self.edits: dict[str, HotkeyEdit] = {}
        self.problems: dict[str, QLabel] = {}
        hint = QLabel("Click a box and press the new keys (at least one of Ctrl, Alt, Shift or Win). "
                      "Backspace clears a hotkey, Esc leaves the box. Your hotkeys are paused while a "
                      "box is selected.")
        hint.setWordWrap(True)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.grid_host)
        root = QVBoxLayout(self)
        root.addWidget(hint)
        root.addWidget(scroll, 1)

    # ---- page protocol ----------------------------------------------------------------
    @property
    def active(self) -> bool:
        return self.window.is_active        # live: the active profile can change outside the window

    def load(self, profile, active: bool) -> None:
        self._build_rows()

    def draft_changed(self) -> None:
        if len(self.edits) != len(self._fields()):
            self._build_rows()                    # clients were added or removed
        else:
            self._show_problems()

    def refresh_live(self) -> None:
        self._show_problems()

    def shutdown(self) -> None:
        if self.captures:
            self.captures = 0
            self.window.service.resume_hotkeys()

    # ---- rows -------------------------------------------------------------------------
    def _fields(self) -> list[tuple[str, str, str]]:
        draft = self.window.draft
        return hotkey_fields(draft.hotkeys, len(draft.clients))

    def _build_rows(self) -> None:
        if self.captures:                         # a box being rebuilt may hold the focus
            self.shutdown()
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.edits, self.problems = {}, {}
        for row, (field, label, text) in enumerate(self._fields()):
            edit = HotkeyEdit(text)
            problem = QLabel()
            problem.setStyleSheet(ERROR_STYLE)
            edit.hotkeyChanged.connect(lambda t, f=field: self._edited(f, t))
            edit.captureStarted.connect(self._capture_started)
            edit.captureEnded.connect(self._capture_ended)
            self.grid.addWidget(QLabel(label), row, 0)
            self.grid.addWidget(edit, row, 1)
            self.grid.addWidget(problem, row, 2)
            self.edits[field], self.problems[field] = edit, problem
        self.grid.setColumnStretch(2, 1)
        self._show_problems()

    def _edited(self, field: str, text: str) -> None:
        set_hotkey(self.window.draft.hotkeys, field, text)
        self.window.mark_dirty()

    def _show_problems(self) -> None:
        draft = self.window.draft
        problems = hotkey_conflicts(draft.hotkeys, len(draft.clients))
        live = (self.window.service.hotkey_failures()
                if self.active and not self.window.dirty and not self.captures else {})
        for field, label in self.problems.items():
            label.setText(problems.get(field) or live.get(field, ""))

    # ---- capture: our own global hotkeys would swallow the keys being typed ----------
    def _capture_started(self) -> None:
        self.captures += 1
        if self.captures == 1:
            self.window.service.suspend_hotkeys()
        self._show_problems()

    def _capture_ended(self) -> None:
        if self.captures == 0:
            return
        self.captures -= 1
        if self.captures == 0:
            self.window.service.resume_hotkeys()
        self._show_problems()
