"""Profiles tab: list of profiles, new/duplicate/delete/make active, name and window matching."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout, QWidget)

ACTIVE_SUFFIX = " (active)"


class ProfilesPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.list = QListWidget()
        self.new_btn = QPushButton("New")
        self.dup_btn = QPushButton("Duplicate")
        self.del_btn = QPushButton("Delete")
        self.activate_btn = QPushButton("Make active")
        self.activate_btn.setToolTip("Save this profile and make it the active one (same as Apply)")
        self.name_edit = QLineEdit()
        self.procs_edit = QLineEdit()
        self.procs_edit.setPlaceholderText("e.g. Wow.exe, WowClassic.exe")
        self.regex_edit = QLineEdit()
        self.regex_edit.setPlaceholderText("optional, e.g. ^EVE - ")

        buttons = QHBoxLayout()
        for b in (self.new_btn, self.dup_btn, self.del_btn, self.activate_btn):
            buttons.addWidget(b)
        form = QFormLayout()
        form.addRow("Profile name", self.name_edit)
        form.addRow("Game process names", self.procs_edit)
        form.addRow("Window title must match (regex)", self.regex_edit)
        hint = QLabel("A window belongs to this profile when its program is one of the process names "
                      "(comma-separated) and, if set, its title matches the regular expression.")
        hint.setWordWrap(True)
        root = QVBoxLayout(self)
        root.addWidget(self.list, 1)
        root.addLayout(buttons)
        root.addLayout(form)
        root.addWidget(hint)

        self.list.currentItemChanged.connect(self._picked)
        self.new_btn.clicked.connect(self._new)
        self.dup_btn.clicked.connect(self._duplicate)
        self.del_btn.clicked.connect(self._delete)
        self.activate_btn.clicked.connect(self.window.apply)
        self.name_edit.textEdited.connect(self._name_edited)
        self.procs_edit.textEdited.connect(self._procs_edited)
        self.regex_edit.textEdited.connect(self._regex_edited)

    # ---- page protocol ----------------------------------------------------------------
    def load(self, profile, active: bool) -> None:
        self.name_edit.setText(profile.name)
        self.procs_edit.setText(", ".join(profile.match.process_names))
        self.regex_edit.setText(profile.match.title_regex or "")
        self.refresh_live()

    def refresh_live(self) -> None:
        service, current = self.window.service, self.window.original_name
        names = service.names()
        self.list.blockSignals(True)
        # Update items in place when the names are unchanged: this also runs from inside the
        # list's own currentItemChanged handler, where clearing the list is unsafe.
        if [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())] != names:
            self.list.clear()
            for name in names:
                item = QListWidgetItem(name)
                item.setData(Qt.ItemDataRole.UserRole, name)
                self.list.addItem(item)
        for i, name in enumerate(names):
            self.list.item(i).setText(name + (ACTIVE_SUFFIX if name == service.active_name else ""))
            if name == current:
                self.list.setCurrentRow(i)
        self.list.blockSignals(False)
        self.draft_changed()

    def draft_changed(self) -> None:
        self.activate_btn.setEnabled(self.window.dirty or not self.window.is_active)
        self.del_btn.setEnabled(len(self.window.service.names()) > 1)

    # ---- actions ----------------------------------------------------------------------
    def _picked(self, item, _previous) -> None:
        if item is None:
            return
        if not self.window.select_profile(item.data(Qt.ItemDataRole.UserRole)):
            self.refresh_live()               # cancelled: put the selection back

    def _new(self) -> None:
        name = self.window.run(self.window.service.create)
        if name:
            self.window.select_profile(name)
        self.refresh_live()

    def _duplicate(self) -> None:
        name = self.window.run(self.window.service.duplicate, self.window.original_name)
        if name:
            self.window.select_profile(name)
        self.refresh_live()

    def _delete(self) -> None:
        name = self.window.original_name
        if not self.window.confirm(f"Delete the profile '{name}'? This cannot be undone."):
            return
        failures = self.window.run(self.window.service.delete, name)
        if failures is None:
            return
        service = self.window.service
        self.window.select_profile(service.active_name or service.names()[0], force=True)
        self.window.show_status(f"Deleted '{name}'." + (" Some hotkeys could not be registered: "
                                                        + "; ".join(failures) if failures else ""),
                                error=bool(failures))

    def _name_edited(self, text: str) -> None:
        self.window.draft.name = text.strip()
        self.window.mark_dirty()

    def _procs_edited(self, text: str) -> None:
        self.window.draft.match.process_names = [p.strip() for p in text.split(",") if p.strip()]
        self.window.mark_dirty()

    def _regex_edited(self, text: str) -> None:
        self.window.draft.match.title_regex = text or None
        self.window.mark_dirty()
