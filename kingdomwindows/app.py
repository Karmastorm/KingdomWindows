"""Qt application wiring: timers, tray, overlay, hotkeys, logging, single instance."""
from __future__ import annotations

import logging
import os
import sys
import traceback
from functools import partial
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from .engine.events import ELEVATION, HOVER_STATE, WARNING, EventBus
from .runtime import Runtime
from .storage import Store
from .ui.hotkey_sink import HotkeySink
from .ui.overlay import OverlayManager
from .ui.tray import Tray
from .win32 import process
from .win32.api import RealWinAPI
from .win32.hotkeys import Win32HotkeyRegistrar

log = logging.getLogger("kingdomwindows")
POLL_MS = 1000
HOVER_MS = 30
INSTANCE_KEY = "KingdomWindows.SingleInstance"


def setup_logging(store: Store, level: str = "INFO") -> None:
    handler = RotatingFileHandler(store.logs_dir / "kingdomwindows.log", maxBytes=1_000_000,
                                  backupCount=5, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.addHandler(handler)
    root.addHandler(logging.StreamHandler())
    root.setLevel(level)


class AppController:
    def __init__(self, app: QApplication, store: Store, api=None,
                 settings=None, settings_warnings: list[str] | None = None):
        self.app = app
        self.store = store
        self.api = api or RealWinAPI()
        self.bus = EventBus()
        self.sink = HotkeySink(self._on_hotkey)
        self.runtime = Runtime(self.api, self.bus, process.launch,
                               registrar=Win32HotkeyRegistrar(self.sink.hwnd))
        if settings is None:
            settings, settings_warnings = store.load_settings()
        self.settings = settings
        warnings = settings_warnings or []
        self.profiles, profile_warnings = store.load_or_create_profiles(self.api.monitors())
        self.tray = Tray(self)
        self.overlay = OverlayManager(self.runtime, self.bus, self.api)
        self.bus.subscribe(WARNING, lambda text: self.tray.notify("KingdomWindows", text, warn=True))
        self.bus.subscribe(ELEVATION, self._on_elevation)
        self.bus.subscribe(HOVER_STATE, lambda paused, enabled: self.tray.set_hover_paused(paused))
        for text in warnings + profile_warnings:
            self.tray.notify("KingdomWindows", text, warn=True)
        self.poll_timer = QTimer()
        self.poll_timer.timeout.connect(self.runtime.poll)
        self.poll_timer.start(POLL_MS)
        self.hover_timer = QTimer()
        self.hover_timer.timeout.connect(self.runtime.hover_tick)
        self.hover_timer.start(HOVER_MS)
        self.switch_profile(self.settings.last_profile or self.profiles[0].name)

    # ---- profile management ----
    def switch_profile(self, name: str) -> None:
        profile = next((p for p in self.profiles if p.name == name), self.profiles[0])
        failures = self.runtime.load(profile)
        self.settings.last_profile = profile.name
        self.store.save_settings(self.settings)
        self.tray.set_profiles([p.name for p in self.profiles], profile.name)
        self.tray.set_hover_paused(False)
        if failures:
            self.tray.notify("Some hotkeys could not be registered", "\n".join(failures), warn=True)
        log.info("profile loaded: %s", profile.name)

    def reload_profiles(self) -> None:
        profiles, warnings = self.store.load_or_create_profiles(self.api.monitors())
        self.profiles = profiles
        for text in warnings:
            self.tray.notify("KingdomWindows", text, warn=True)
        self.switch_profile(self.settings.last_profile)

    # ---- tray actions ----
    def launch_all(self) -> None:
        queue = self.runtime.launch_queue()
        if not queue:
            self.tray.notify("KingdomWindows", "No clients to launch. Add \"launch\" settings to the "
                             "profile's clients (Open profiles folder), then Reload profiles.")
            return
        delay_ms = int(self.runtime.profile.options.launch_delay_s * 1000)
        for i, number in enumerate(queue):
            QTimer.singleShot(i * delay_ms, partial(self.runtime.launch_client, number))

    def reapply(self) -> None:
        if self.runtime.actions:
            self.runtime.actions.reapply()

    def toggle_hover(self) -> None:
        if self.runtime.actions:
            self.runtime.actions.toggle_hover()

    def release_windows(self) -> None:
        if self.runtime.arranger:
            self.runtime.arranger.release_all()

    def open_profiles_folder(self) -> None:
        os.startfile(self.store.profiles_dir)

    def restart_as_admin(self) -> None:
        if process.restart_as_admin():
            self.exit()

    def exit(self) -> None:
        self.app.quit()

    def shutdown(self) -> None:
        self.poll_timer.stop()
        self.hover_timer.stop()
        self.runtime.shutdown_profile()
        self.overlay.close_all()
        self.tray.icon.hide()

    # ---- callbacks ----
    def _on_hotkey(self, hotkey_id: int) -> None:
        if self.runtime.hotkeys:
            self.runtime.hotkeys.handle(hotkey_id)

    def _on_elevation(self) -> None:
        self.tray.show_admin_action(True)
        self.tray.notify("Game runs as administrator",
                         "KingdomWindows cannot control it. Use the tray menu: Restart as administrator.",
                         warn=True)

    def handle_exception(self, exc_type, exc, tb) -> None:
        log.error("unhandled exception:\n%s", "".join(traceback.format_exception(exc_type, exc, tb)))
        self.tray.notify("KingdomWindows error", f"{exc_type.__name__}: {exc} (see log)", warn=True)


def _acquire_single_instance() -> QLocalServer | None:
    sock = QLocalSocket()
    sock.connectToServer(INSTANCE_KEY)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        return None
    QLocalServer.removeServer(INSTANCE_KEY)
    server = QLocalServer()
    server.listen(INSTANCE_KEY)
    return server


def main() -> int:
    store = Store(Store.default_root())
    store.ensure()
    settings, settings_warnings = store.load_settings()
    setup_logging(store, settings.log_level)
    app = QApplication(sys.argv)
    app.setApplicationName("KingdomWindows")
    app.setQuitOnLastWindowClosed(False)
    server = _acquire_single_instance()
    if server is None:
        log.info("another instance is running; exiting")
        return 0
    ctl = AppController(app, store, settings=settings, settings_warnings=settings_warnings)
    server.newConnection.connect(lambda: ctl.tray.notify(
        "KingdomWindows", "KingdomWindows is already running (see the tray icon)."))
    sys.excepthook = ctl.handle_exception
    app.aboutToQuit.connect(ctl.shutdown)
    return app.exec()
