"""Clients tab: names, characters and launch settings, live status, and click-to-assign."""
from __future__ import annotations

from PySide6.QtWidgets import (QAbstractItemView, QApplication, QFileDialog, QFormLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ...model.profile import ClientDef, LaunchSpec
from ..window_picker import WindowPicker

COLUMNS = ["#", "Name", "Character", "Status"]


class ClientsPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.add_btn = QPushButton("Add client")
        self.remove_btn = QPushButton("Remove client")
        self.assign_btn = QPushButton("Assign window…")
        self.assign_btn.setToolTip("Click this, then click the game window that belongs to the "
                                   "selected client")
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.hide()
        self.name_edit = QLineEdit()
        self.char_edit = QLineEdit()
        self.exe_edit = QLineEdit()
        self.exe_edit.setPlaceholderText("leave empty if you start this client yourself")
        self.browse_btn = QPushButton("Browse…")
        self.args_edit = QLineEdit()
        self.dir_edit = QLineEdit()
        self.unplaced = QListWidget()
        self.unplaced.setMaximumHeight(90)
        self._pick_row = -1
        self.picker = WindowPicker(window.api, ignore=self._is_ours, parent=self)

        buttons = QHBoxLayout()
        for b in (self.add_btn, self.remove_btn):
            buttons.addWidget(b)
        buttons.addStretch(1)
        buttons.addWidget(self.assign_btn)
        buttons.addWidget(self.cancel_btn)
        exe_row = QHBoxLayout()
        exe_row.addWidget(self.exe_edit, 1)
        exe_row.addWidget(self.browse_btn)
        form = QFormLayout()
        form.addRow("Name", self.name_edit)
        form.addRow("Character", self.char_edit)
        form.addRow("Program to launch", exe_row)
        form.addRow("Arguments", self.args_edit)
        form.addRow("Start in folder", self.dir_edit)
        root = QVBoxLayout(self)
        root.addWidget(self.table, 1)
        root.addLayout(buttons)
        root.addLayout(form)
        root.addWidget(QLabel("Game windows without a client (more windows than clients):"))
        root.addWidget(self.unplaced)

        self.table.itemSelectionChanged.connect(self._row_changed)
        self.add_btn.clicked.connect(self._add)
        self.remove_btn.clicked.connect(self._remove)
        self.assign_btn.clicked.connect(self._start_assign)
        self.cancel_btn.clicked.connect(self.picker.cancel)
        self.picker.picked.connect(self._picked)
        self.picker.cancelled.connect(self._cancelled)
        self.browse_btn.clicked.connect(self._browse)
        self.name_edit.textEdited.connect(lambda t: self._edit_client("name", t))
        self.char_edit.textEdited.connect(lambda t: self._edit_client("character", t))
        self.exe_edit.textEdited.connect(self._edit_exe)
        self.args_edit.textEdited.connect(lambda t: self._edit_launch("args", t))
        self.dir_edit.textEdited.connect(lambda t: self._edit_launch("working_dir", t))

    # ---- page protocol ----------------------------------------------------------------
    @property
    def active(self) -> bool:
        return self.window.is_active        # live: the active profile can change outside the window

    def load(self, profile, active: bool) -> None:
        self.shutdown()     # a pick in flight belongs to the previous draft/profile
        row = max(0, min(self.selected_row(), len(profile.clients) - 1))
        self._fill_table()
        self.table.selectRow(row)
        self._row_changed()
        self.refresh_live()

    def refresh_live(self) -> None:
        for row in range(self.table.rowCount()):
            self.table.setItem(row, 3, QTableWidgetItem(self.status_text(row + 1)))
        self.unplaced.clear()
        if self.active:
            for info in self.window.service.unplaced_windows():
                self.unplaced.addItem(f"{info.exe} — {info.title} ({info.hwnd})")
        self._sync_buttons()

    def draft_changed(self) -> None:
        self._sync_buttons()

    def active_changed(self) -> None:
        self.shutdown()     # a pick in flight targeted the previous active profile

    def shutdown(self) -> None:
        if self.picker.active:
            self.picker.cancel()

    # ---- helpers ----------------------------------------------------------------------
    def selected_row(self) -> int:
        rows = self.table.selectionModel().selectedRows()
        return rows[0].row() if rows else -1

    def status_text(self, number: int) -> str:
        if not self.active:
            return "—"
        st = next((s for s in self.window.service.client_status() if s.number == number), None)
        if st is None or not st.running:
            return "Not running"
        if st.is_main:
            return "Main slot"
        return "Running (no free slot)" if st.slot is None else f"Slot {st.slot + 1}"

    def _fill_table(self) -> None:
        clients = self.window.draft.clients
        self.table.blockSignals(True)
        self.table.setRowCount(len(clients))
        for row, c in enumerate(clients):
            for col, text in enumerate((str(row + 1), c.name, c.character, self.status_text(row + 1))):
                self.table.setItem(row, col, QTableWidgetItem(text))
        self.table.blockSignals(False)

    def _client(self) -> ClientDef | None:
        row = self.selected_row()
        return self.window.draft.clients[row] if 0 <= row < len(self.window.draft.clients) else None

    def _row_changed(self) -> None:
        c = self._client()
        launch = c.launch if c else None
        self.name_edit.setText(c.name if c else "")
        self.char_edit.setText(c.character if c else "")
        self.exe_edit.setText(launch.exe_path if launch else "")
        self.args_edit.setText(launch.args if launch else "")
        self.dir_edit.setText(launch.working_dir if launch else "")
        self._sync_buttons()

    def _sync_buttons(self) -> None:
        has = self._client() is not None
        picking = self.picker.active
        for w in (self.name_edit, self.char_edit, self.exe_edit, self.browse_btn, self.remove_btn):
            w.setEnabled(has and not picking)
        has_launch = has and self._client().launch is not None
        self.args_edit.setEnabled(has_launch and not picking)
        self.dir_edit.setEnabled(has_launch and not picking)
        self.assign_btn.setEnabled(has and self.active and not self.window.dirty and not picking)
        self.assign_btn.setToolTip("" if self.active and not self.window.dirty else
                                   "Save this profile and make it active first")
        self.add_btn.setEnabled(not picking)

    def _changed(self) -> None:
        row = self.selected_row()
        self._fill_table()
        self.table.selectRow(row)
        self.window.mark_dirty()

    # ---- editing ----------------------------------------------------------------------
    def _edit_client(self, attr: str, text: str) -> None:
        c = self._client()
        if c is not None:
            setattr(c, attr, text)
            self._changed()

    def _edit_exe(self, text: str) -> None:
        c = self._client()
        if c is None:
            return
        if not text.strip():
            c.launch = None
            for w in (self.args_edit, self.dir_edit):    # keep widgets in step with the draft
                w.blockSignals(True)
                w.clear()
                w.blockSignals(False)
        elif c.launch is None:
            c.launch = LaunchSpec(text)
        else:
            c.launch.exe_path = text
        self._changed()
        self._sync_buttons()

    def _edit_launch(self, attr: str, text: str) -> None:
        c = self._client()
        if c is not None and c.launch is not None:
            setattr(c.launch, attr, text)
            self._changed()

    def ask_exe(self) -> str:
        path, _ = QFileDialog.getOpenFileName(self, "Choose the game program", "", "Programs (*.exe)")
        return path

    def _browse(self) -> None:
        path = self.ask_exe()
        if path:
            self.exe_edit.setText(path)
            self._edit_exe(path)

    def _add(self) -> None:
        clients = self.window.draft.clients
        clients.append(ClientDef(f"Client {len(clients) + 1}"))
        self._fill_table()
        self.table.selectRow(len(clients) - 1)
        self.window.mark_dirty()

    def _remove(self) -> None:
        clients, row = self.window.draft.clients, self.selected_row()
        if len(clients) <= 1:
            self.window.show_status("A profile needs at least one client.", error=True)
            return
        if row < 0:
            return
        del clients[row]
        self._fill_table()
        self.table.selectRow(min(row, len(clients) - 1))
        self.window.mark_dirty()

    # ---- click-to-assign ---------------------------------------------------------------
    @staticmethod
    def _is_ours(hwnd: int) -> bool:
        return any(int(w.winId()) == hwnd for w in QApplication.topLevelWidgets() if w.isVisible())

    def _start_assign(self) -> None:
        c = self._client()
        if c is None:
            return
        self._pick_row = self.selected_row()
        self.picker.start()
        self.cancel_btn.show()
        self._sync_buttons()
        self.window.show_status(f"Click the game window for {c.name}… "
                                f"({self.picker.timeout_ms // 1000} s, or press Cancel)")

    def _end_assign(self) -> None:
        self.cancel_btn.hide()
        self._sync_buttons()

    def _picked(self, hwnd: int) -> None:
        self._end_assign()
        row = self._pick_row                # the row the pick started on, not the current selection
        if not 0 <= row < len(self.window.draft.clients):
            return
        message = self.window.run(self.window.service.assign, row + 1, hwnd)
        if message:
            self.window.show_status(message, error=True)
        else:
            self.window.show_status(f"Window assigned to {self.window.draft.clients[row].name}.")
        self.refresh_live()

    def _cancelled(self) -> None:
        self._end_assign()
        self.window.show_status("Assign cancelled.")
