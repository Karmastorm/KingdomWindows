"""System tray icon and menu."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

if TYPE_CHECKING:
    from ..app import AppController


def make_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(QColor(0, 0, 0, 0))
    p = QPainter(pm)
    p.fillRect(2, 2, 60, 38, QColor("#FFC107"))
    for i in range(3):
        p.fillRect(2 + i * 21, 44, 18, 18, QColor("#3FA9F5"))
    p.end()
    return QIcon(pm)


class Tray:
    def __init__(self, controller: "AppController"):
        self.ctl = controller
        self.icon = QSystemTrayIcon(make_icon())
        self.icon.setToolTip("KingdomWindows")
        self.menu = QMenu()
        self.settings_action = self._add("Settings…", controller.open_settings)
        font = self.settings_action.font()
        font.setBold(True)
        self.settings_action.setFont(font)
        self.menu.addSeparator()
        self.profile_menu = self.menu.addMenu("Profile")
        self.profile_group = QActionGroup(self.menu)
        self.profile_group.setExclusive(True)
        self.menu.addSeparator()
        self._add("Launch all clients", controller.launch_all)
        self._add("Re-apply layout", controller.reapply)
        self.hover_action = self._add("Pause hover", controller.toggle_hover)
        self.hover_action.setCheckable(True)
        self._add("Release windows", controller.release_windows)
        self.menu.addSeparator()
        self._add("Open profiles folder", controller.open_profiles_folder)
        self._add("Reload profiles", controller.reload_profiles)
        self.admin_action = self._add("Restart as administrator", controller.restart_as_admin)
        self.admin_action.setVisible(False)
        self.menu.addSeparator()
        self._add("Exit", controller.exit)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self._activated)
        self.icon.show()

    def _activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.ctl.open_settings()

    def _add(self, text, slot) -> QAction:
        action = self.menu.addAction(text)
        action.triggered.connect(lambda _checked=False: slot())
        return action

    def set_profiles(self, names: list[str], active: str) -> None:
        self.profile_menu.clear()
        for action in self.profile_group.actions():
            self.profile_group.removeAction(action)
        for name in names:
            action = self.profile_menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(name == active)
            self.profile_group.addAction(action)
            action.triggered.connect(lambda _checked=False, n=name: self.ctl.switch_profile(n))

    def set_hover_paused(self, paused: bool) -> None:
        self.hover_action.setChecked(paused)

    def show_admin_action(self, visible: bool) -> None:
        self.admin_action.setVisible(visible)

    def notify(self, title: str, text: str, warn: bool = False) -> None:
        kind = QSystemTrayIcon.MessageIcon.Warning if warn else QSystemTrayIcon.MessageIcon.Information
        self.icon.showMessage(title, text, kind, 5000)
