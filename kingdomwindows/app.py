"""Qt application wiring: timers, tray, overlay, hotkeys, logging, single instance."""
from __future__ import annotations

import logging
import os
import signal
import sys
import time
import traceback
from functools import partial
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import Qt, QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from .engine.events import (ELEVATION, HOVER_STATE, PROFILE_LOADED, PROFILES_CHANGED, WARNING,
                            EventBus)
from .profiles import ProfileLibrary
from .runtime import Runtime
from .service import KingdomService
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
    if sys.stderr is not None:          # None in the windowed (no-console) frozen build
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
        self._launch_generation = 0
        self.settings_window = None
        self.instance_server = None
        self.library = ProfileLibrary(store, self.api.monitors)
        self.service = KingdomService(store, self.library, self.runtime, settings, self.bus)
        self.tray = Tray(self)
        self.overlay = OverlayManager(self.runtime, self.bus, self.api)
        self.bus.subscribe(WARNING, lambda text: self.tray.notify("KingdomWindows", text, warn=True))
        self.bus.subscribe(ELEVATION, self._on_elevation)
        self.bus.subscribe(HOVER_STATE, lambda paused, enabled: self.tray.set_hover_paused(paused))
        self.bus.subscribe(PROFILES_CHANGED, self._on_profiles_changed)
        self.bus.subscribe(PROFILE_LOADED, self._on_profile_loaded)
        self._sigint_timer = None
        for text in settings_warnings or []:
            self.tray.notify("KingdomWindows", text, warn=True)
        self.poll_timer = QTimer()
        self.poll_timer.timeout.connect(self.runtime.poll)
        self.poll_timer.start(POLL_MS)
        self.hover_timer = QTimer()
        self.hover_timer.timeout.connect(self.runtime.hover_tick)
        self.hover_timer.start(HOVER_MS)
        warnings, failures = self.service.start()
        for text in warnings:
            self.tray.notify("KingdomWindows", text, warn=True)
        self._report_failures(failures)

    @property
    def profiles(self):
        """Copies of all profiles, in menu order (read-only view for tests and diagnostics)."""
        return [self.service.get(name) for name in self.service.names()]

    # ---- profile management ----
    def switch_profile(self, name: str) -> None:
        self._report_failures(self.service.switch(name))

    def reload_profiles(self) -> None:
        warnings, failures = self.service.reload()
        for text in warnings:
            self.tray.notify("KingdomWindows", text, warn=True)
        self._report_failures(failures)

    def _report_failures(self, failures: list[str]) -> None:
        if failures:
            self.tray.notify("Some hotkeys could not be registered", "\n".join(failures), warn=True)

    def _on_profiles_changed(self, names: list[str], active: str) -> None:
        self.tray.set_profiles(names, active)

    def _on_profile_loaded(self, profile) -> None:
        """Every runtime.load (switch, reload, Apply/Save of the active profile), same name or not."""
        self._launch_generation += 1        # cancels launches queued for the previous load
        self.tray.set_hover_paused(False)
        log.info("profile active: %s", profile.name)

    def open_settings(self) -> None:
        if self.settings_window is None:
            from .ui.settings.window import SettingsWindow
            window = SettingsWindow(self.service, self.api)
            window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            window.destroyed.connect(self._settings_closed)
            self.settings_window = window
        self.settings_window.show()
        self.settings_window.raise_()
        self.settings_window.activateWindow()

    def _settings_closed(self, *_args) -> None:
        self.settings_window = None

    def _close_settings(self) -> None:
        if self.settings_window is not None:
            self.settings_window.ask_unsaved = lambda: "discard"   # exiting: never block on a dialog
            self.settings_window.close()

    # ---- tray actions ----
    def launch_all(self) -> None:
        queue = self.runtime.launch_queue()
        if not queue:
            self.tray.notify("KingdomWindows", "No clients to launch. Open Settings → Clients and set "
                             "the program to launch for each client.")
            return
        delay_ms = int(self.runtime.profile.options.launch_delay_s * 1000)
        for i, number in enumerate(queue):
            QTimer.singleShot(i * delay_ms, partial(self._launch_queued, self._launch_generation, number))

    def _launch_queued(self, generation: int, number: int) -> None:
        if generation != self._launch_generation:   # profile switched / shut down since queueing
            return
        self.runtime.launch_client(number)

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
        if self.settings_window is not None:
            self.settings_window.close()     # normal unsaved prompt: cancelling UAC must not lose edits
            if self.settings_window is not None and self.settings_window.isVisible():
                return                       # the user cancelled the prompt: do not restart
        if process.restart_as_admin():
            self.exit()

    def exit(self) -> None:
        self._close_settings()           # app.quit() closes windows first; a prompt could cancel it
        self.app.quit()

    def request_exit(self) -> None:
        """Orderly exit (same as tray Exit) from a signal handler or exception hook: queued, so it
        runs from the event loop and not from inside whatever was interrupted."""
        QTimer.singleShot(0, self.exit)

    def shutdown(self) -> None:
        self._launch_generation += 1
        for step, fn in (("unsubscribe", self._unsubscribe),
                         ("close settings", self._close_settings),
                         ("stop poll timer", self.poll_timer.stop),
                         ("stop hover timer", self.hover_timer.stop),
                         ("release profile", self.runtime.shutdown_profile),
                         ("close overlays", self.overlay.close_all),
                         ("hide tray", self.tray.icon.hide),
                         ("release instance server", self._close_instance_server)):
            try:
                fn()
            except Exception:
                log.exception("shutdown step failed: %s", step)

    def _unsubscribe(self) -> None:
        self.bus.unsubscribe(PROFILES_CHANGED, self._on_profiles_changed)
        self.bus.unsubscribe(PROFILE_LOADED, self._on_profile_loaded)
        if self._sigint_timer is not None:
            self._sigint_timer.stop()

    def _close_instance_server(self) -> None:
        if self.instance_server is not None:
            self.instance_server.close()     # last: the elevated copy waits for this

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
        if issubclass(exc_type, KeyboardInterrupt):     # Ctrl+C raised inside a Qt callback
            self.request_exit()
            return
        log.error("unhandled exception:\n%s", "".join(traceback.format_exception(exc_type, exc, tb)))
        self.tray.notify("KingdomWindows error", f"{exc_type.__name__}: {exc} (see log)", warn=True)


def _acquire_single_instance(wait_ms: int = 0) -> QLocalServer | None:
    """Our instance server, or None if another instance is running (it was asked to show itself).
    wait_ms > 0 (after "Restart as administrator"): give the old instance that long to exit."""
    deadline = time.monotonic() + wait_ms / 1000
    while True:
        sock = QLocalSocket()
        sock.connectToServer(INSTANCE_KEY)
        if not sock.waitForConnected(300):
            break
        if time.monotonic() >= deadline:
            sock.write(b"show")
            sock.flush()
            sock.waitForBytesWritten(300)
            return None
        sock.abort()
        time.sleep(0.25)
    QLocalServer.removeServer(INSTANCE_KEY)
    server = QLocalServer()
    if not server.listen(INSTANCE_KEY):
        log.error("single-instance server could not listen: %s", server.errorString())
    return server


def _on_second_instance(server: QLocalServer, ctl: AppController) -> None:
    sock = server.nextPendingConnection()
    if sock is not None:
        sock.deleteLater()
    ctl.open_settings()


def make_sigint_handler(ctl):
    def handler(_signum, _frame) -> None:
        QTimer.singleShot(0, ctl.exit)      # queued: not run inside the signal handler
    return handler


def install_sigint(ctl, interval_ms: int = 200) -> QTimer:
    """Ctrl+C in the console quits like tray Exit. Python only runs signal handlers while the
    interpreter executes, so an idle Qt loop needs a periodic empty timer to give it the chance."""
    signal.signal(signal.SIGINT, make_sigint_handler(ctl))
    timer = QTimer()
    timer.timeout.connect(lambda: None)
    timer.start(interval_ms)
    return timer


def main() -> int:
    store = Store(Store.default_root())
    store.ensure()
    app = QApplication(sys.argv)
    app.setApplicationName("KingdomWindows")
    app.setQuitOnLastWindowClosed(False)
    server = _acquire_single_instance(wait_ms=5000 if process.RESTARTED_FLAG in sys.argv else 0)   # before touching config: a 2nd launch must not quarantine files
    if server is None:
        return 0
    settings, settings_warnings = store.load_settings()
    setup_logging(store, settings.log_level)
    ctl = AppController(app, store, settings=settings, settings_warnings=settings_warnings)
    ctl.instance_server = server
    server.newConnection.connect(lambda: _on_second_instance(server, ctl))
    sys.excepthook = ctl.handle_exception
    ctl._sigint_timer = install_sigint(ctl)
    app.aboutToQuit.connect(ctl.shutdown)
    return app.exec()
