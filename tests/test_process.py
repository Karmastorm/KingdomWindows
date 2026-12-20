import sys
from types import SimpleNamespace

from kingdomwindows.win32 import process


def fake_shell(monkeypatch, result=42):
    calls = []
    shell = SimpleNamespace(ShellExecuteW=lambda *args: calls.append(args) or result)
    monkeypatch.setattr(process.ctypes, "windll", SimpleNamespace(shell32=shell), raising=False)
    return calls


def test_restart_as_admin_marks_the_new_instance(monkeypatch):
    calls = fake_shell(monkeypatch)
    monkeypatch.setattr(process.sys, "argv", ["kingdomwindows"])
    assert process.restart_as_admin()
    _hwnd, verb, exe, params, _cwd, _show = calls[0]
    assert (verb, exe, params) == ("runas", sys.executable, "-m kingdomwindows --restarted")


def test_restart_flag_is_not_duplicated_and_frozen_build_has_no_module(monkeypatch):
    calls = fake_shell(monkeypatch)
    monkeypatch.setattr(process.sys, "argv", ["KingdomWindows.exe", "--restarted"])
    monkeypatch.setattr(process.sys, "frozen", True, raising=False)
    process.restart_as_admin()
    assert calls[0][3] == "--restarted"


def test_refused_uac_prompt_returns_false(monkeypatch):
    fake_shell(monkeypatch, result=5)
    monkeypatch.setattr(process.sys, "argv", ["kingdomwindows"])
    assert not process.restart_as_admin()
