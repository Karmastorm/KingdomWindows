import logging
import signal
import sys

from kingdomwindows import app as app_mod
from kingdomwindows.storage import Store


def _isolated_root(monkeypatch):
    root = logging.getLogger()
    monkeypatch.setattr(root, "handlers", list(root.handlers))
    monkeypatch.setattr(root, "level", root.level)
    return root


def test_logging_without_stderr_adds_no_stream_handler(tmp_path, monkeypatch):
    root = _isolated_root(monkeypatch)
    store = Store(tmp_path)
    store.ensure()
    monkeypatch.setattr(sys, "stderr", None)           # windowed frozen build
    before = list(root.handlers)
    app_mod.setup_logging(store, "INFO")
    added = [h for h in root.handlers if h not in before]
    for h in added:
        h.close()
    assert added and all(not type(h) is logging.StreamHandler for h in added)


def test_logging_with_stderr_keeps_the_stream_handler(tmp_path, monkeypatch):
    root = _isolated_root(monkeypatch)
    store = Store(tmp_path)
    store.ensure()
    before = list(root.handlers)
    app_mod.setup_logging(store, "INFO")
    added = [h for h in root.handlers if h not in before]
    for h in added:
        h.close()
    assert any(type(h) is logging.StreamHandler for h in added)


class FakeCtl:
    def __init__(self):
        self.exits = 0

    def exit(self):
        self.exits += 1


def test_sigint_handler_queues_an_orderly_exit(qtbot):
    ctl = FakeCtl()
    handler = app_mod.make_sigint_handler(ctl)
    handler(signal.SIGINT, None)
    assert ctl.exits == 0                              # queued, not run inside the signal handler
    qtbot.waitUntil(lambda: ctl.exits == 1, timeout=2000)


def test_install_sigint_sets_handler_and_wake_timer(qtbot, monkeypatch):
    seen = {}
    monkeypatch.setattr(signal, "signal", lambda sig, fn: seen.update(sig=sig, fn=fn))
    timer = app_mod.install_sigint(FakeCtl())
    try:
        assert seen["sig"] == signal.SIGINT and callable(seen["fn"])
        assert timer.isActive() and timer.interval() <= 250
    finally:
        timer.stop()
