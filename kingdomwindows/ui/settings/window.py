"""SettingsWindow: edit profiles without touching JSON. Edits go into a private draft copy of
one profile; Save writes it, Apply writes it and makes it the active profile, Revert drops it."""
from __future__ import annotations

import copy
import logging

from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMessageBox, QPushButton, QTabWidget,
                               QVBoxLayout, QWidget)

from ...engine.events import CLIENT_ADDED, CLIENT_REMOVED, LAYOUT_APPLIED, PROFILES_CHANGED
from ...model.profile import Profile
from ..tray import make_icon
from .clients_page import ClientsPage
from .hotkeys_page import HotkeysPage
from .layout_page import LayoutPage
from .options_page import OptionsPage
from .profiles_page import ProfilesPage

log = logging.getLogger(__name__)
ERROR_STYLE = "color: #d9534f"
LIVE_EVENTS = (PROFILES_CHANGED, CLIENT_ADDED, CLIENT_REMOVED, LAYOUT_APPLIED)


class SettingsWindow(QWidget):
    def __init__(self, service, api, parent=None):
        super().__init__(parent)
        self.setWindowTitle("KingdomWindows Settings")
        self.setWindowIcon(make_icon())
        self.resize(900, 640)
        self.service = service
        self.api = api
        self.draft: Profile | None = None
        self.original_name = ""
        self.dirty = False
        self._busy = False                  # our own service call is running: skip live refresh
        self._closed = False
        self._was_active = False            # is_active as the pages last saw it

        self.tabs = QTabWidget()
        self.pages = self._build_pages()
        for title, page in self.pages:
            self.tabs.addTab(page, title)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.revert_btn = QPushButton("Revert")
        self.save_btn = QPushButton("Save")
        self.apply_btn = QPushButton("Apply")
        self.apply_btn.setToolTip("Save, make this the active profile and arrange the windows")
        self.close_btn = QPushButton("Close")
        self.revert_btn.clicked.connect(self.revert)
        self.save_btn.clicked.connect(self.save)
        self.apply_btn.clicked.connect(self.apply)
        self.close_btn.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addWidget(self.status, 1)
        for b in (self.revert_btn, self.save_btn, self.apply_btn, self.close_btn):
            buttons.addWidget(b)
        root = QVBoxLayout(self)
        root.addWidget(self.tabs, 1)
        root.addLayout(buttons)

        for name in LIVE_EVENTS:
            self.service.bus.subscribe(name, self._on_live_event)
        self.select_profile(self.service.active_name or self.service.names()[0], force=True)

    def _build_pages(self) -> list[tuple[str, QWidget]]:
        return [("Profiles", ProfilesPage(self)), ("Clients", ClientsPage(self)),
                ("Layout", LayoutPage(self)), ("Hotkeys", HotkeysPage(self)),
                ("Options", OptionsPage(self))]

    # ---- dialog hooks (tests replace these on the instance) ---------------------
    def ask_unsaved(self) -> str:
        box = QMessageBox(QMessageBox.Icon.Question, "Unsaved changes",
                          f"Save your changes to '{self.original_name}'?", parent=self)
        save = box.addButton(QMessageBox.StandardButton.Save)
        discard = box.addButton(QMessageBox.StandardButton.Discard)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.exec()
        clicked = box.clickedButton()
        return "save" if clicked is save else "discard" if clicked is discard else "cancel"

    def confirm(self, text: str) -> bool:
        return QMessageBox.question(self, "KingdomWindows", text) == QMessageBox.StandardButton.Yes

    def notify(self, title: str, text: str) -> None:
        QMessageBox.information(self, title, text)

    # ---- draft handling ------------------------------------------------------------
    @property
    def is_active(self) -> bool:
        return bool(self.original_name) and self.original_name == self.service.active_name

    def select_profile(self, name: str, force: bool = False) -> bool:
        if not force and name != self.original_name and not self._resolve_unsaved():
            return False
        try:
            draft = self.service.get(name)
        except ValueError as e:
            self.show_status(str(e), error=True)
            return False
        self.draft = draft
        self.original_name = name
        self.dirty = False
        self._load_pages()
        return True

    def _resolve_unsaved(self) -> bool:
        """True when it is fine to drop the draft (saved, discarded or not dirty)."""
        if not self.dirty:
            return True
        answer = self.ask_unsaved()
        if answer == "save":
            return self.save()
        return answer == "discard"

    def _load_pages(self) -> None:
        self._was_active = self.is_active
        for _title, page in self.pages:
            page.load(self.draft, self.is_active)
        self._update_buttons()

    def mark_dirty(self) -> None:
        self.dirty = True
        for _title, page in self.pages:
            if hasattr(page, "draft_changed"):
                page.draft_changed()
        self._update_buttons()

    def _update_buttons(self) -> None:
        self.revert_btn.setEnabled(self.dirty)
        self.save_btn.setEnabled(self.dirty)

    def run(self, fn, *args):
        """Call a service method; a ValueError is shown in the status line and gives None."""
        self._busy = True
        try:
            return fn(*args)
        except ValueError as e:
            self.show_status(str(e), error=True)
            return None
        except Exception as e:
            log.exception("Settings action failed")
            self.show_status(f"Unexpected error: {e}", error=True)
            return None
        finally:
            self._busy = False

    def _store(self, fn) -> bool:
        self.show_status("")
        failures = self.run(fn, copy.deepcopy(self.draft), self.original_name)
        if failures is None:
            self._resync_name()
            return False
        self.select_profile(self.draft.name, force=True)
        if failures:
            self.show_status("Some hotkeys could not be registered: " + "; ".join(failures), error=True)
        return True

    def _resync_name(self) -> None:
        """After a failed save/apply: the library may already have written the rename."""
        names = [n.casefold() for n in self.service.names()]
        if self.draft.name.casefold() in names and self.original_name.casefold() not in names:
            self.original_name = self.draft.name

    def save(self) -> bool:
        if not self._store(self.service.save):
            return False
        if not self.status.styleSheet():
            self.show_status("Saved.")
        return True

    def apply(self) -> bool:
        if not self._store(self.service.apply):
            return False
        if not self.status.styleSheet():
            self.show_status(f"'{self.original_name}' is active.")
        return True

    def revert(self) -> None:
        self.select_profile(self.original_name, force=True)
        self.show_status("Changes reverted.")

    def show_status(self, text: str, error: bool = False) -> None:
        self.status.setText(text)
        self.status.setStyleSheet(ERROR_STYLE if error else "")

    # ---- live updates ---------------------------------------------------------------
    def _on_live_event(self, **_payload) -> None:
        if not self._busy and not self._closed:
            self.refresh_live()

    def refresh_live(self) -> None:
        names = self.service.names()
        if self.original_name not in names:
            gone = self.original_name
            self.select_profile(self.service.active_name or names[0], force=True)
            self.show_status(f"Profile '{gone}' no longer exists.", error=True)
            return
        if self.is_active != self._was_active:      # switched from the tray, reload, failed switch…
            self._was_active = self.is_active
            for _title, page in self.pages:
                if hasattr(page, "active_changed"):
                    page.active_changed()
        for _title, page in self.pages:
            if hasattr(page, "refresh_live"):
                page.refresh_live()

    def closeEvent(self, event) -> None:
        if not self._resolve_unsaved():
            event.ignore()
            return
        self._closed = True
        for _title, page in self.pages:
            if hasattr(page, "shutdown"):
                page.shutdown()
        for name in LIVE_EVENTS:
            self.service.bus.unsubscribe(name, self._on_live_event)
        event.accept()
