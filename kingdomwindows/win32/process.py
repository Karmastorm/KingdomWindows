"""Launching game clients and relaunching ourselves elevated."""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys

from ..model.profile import LaunchSpec


def launch(spec: LaunchSpec) -> int:
    """Start a client; returns its pid. Raises OSError (e.g. missing file, needs elevation)."""
    cmd = f'"{spec.exe_path}" {spec.args}'.strip()
    cwd = spec.working_dir or os.path.dirname(spec.exe_path) or None
    return subprocess.Popen(cmd, cwd=cwd).pid


def restart_as_admin() -> bool:
    """Start an elevated copy of this app. True if the UAC prompt was accepted."""
    if getattr(sys, "frozen", False):
        exe, params = sys.executable, subprocess.list2cmdline(sys.argv[1:])
    else:
        exe, params = sys.executable, subprocess.list2cmdline(["-m", "kingdomwindows", *sys.argv[1:]])
    result = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
    return result > 32
