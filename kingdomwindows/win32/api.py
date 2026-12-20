"""RealWinAPI: ctypes implementation of engine.ports.WinAPI. The only module that touches user32."""
from __future__ import annotations

import ctypes
import logging
import os
from ctypes import wintypes

from ..engine.ports import WindowInfo
from ..model.geometry import MonitorInfo, Rect

log = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)

LONG_PTR = ctypes.c_ssize_t
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
MONITORENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                     ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32)]


def _sig(fn, restype, *argtypes):
    fn.restype = restype
    fn.argtypes = list(argtypes)
    return fn


H, B, I, U, D = wintypes.HWND, wintypes.BOOL, ctypes.c_int, wintypes.UINT, wintypes.DWORD
EnumWindows = _sig(user32.EnumWindows, B, WNDENUMPROC, wintypes.LPARAM)
IsWindowVisible = _sig(user32.IsWindowVisible, B, H)
IsWindow = _sig(user32.IsWindow, B, H)
IsIconic = _sig(user32.IsIconic, B, H)
IsZoomed = _sig(user32.IsZoomed, B, H)
GetWindowTextLengthW = _sig(user32.GetWindowTextLengthW, I, H)
GetWindowTextW = _sig(user32.GetWindowTextW, I, H, wintypes.LPWSTR, I)
SendMessageTimeoutW = _sig(user32.SendMessageTimeoutW, LONG_PTR, H, U, wintypes.WPARAM,
                           wintypes.LPARAM, U, U, ctypes.POINTER(ctypes.c_size_t))
GetWindowThreadProcessId = _sig(user32.GetWindowThreadProcessId, D, H, ctypes.POINTER(D))
GetWindowRect = _sig(user32.GetWindowRect, B, H, ctypes.POINTER(wintypes.RECT))
ShowWindow = _sig(user32.ShowWindow, B, H, I)
GetWindowLongPtrW = _sig(user32.GetWindowLongPtrW, LONG_PTR, H, I)
SetWindowLongPtrW = _sig(user32.SetWindowLongPtrW, LONG_PTR, H, I, LONG_PTR)
SetWindowPos = _sig(user32.SetWindowPos, B, H, H, I, I, I, I, U)
BeginDeferWindowPos = _sig(user32.BeginDeferWindowPos, wintypes.HANDLE, I)
DeferWindowPos = _sig(user32.DeferWindowPos, wintypes.HANDLE, wintypes.HANDLE, H, H, I, I, I, I, U)
EndDeferWindowPos = _sig(user32.EndDeferWindowPos, B, wintypes.HANDLE)
GetForegroundWindow = _sig(user32.GetForegroundWindow, H)
SetForegroundWindow = _sig(user32.SetForegroundWindow, B, H)
BringWindowToTop = _sig(user32.BringWindowToTop, B, H)
AttachThreadInput = _sig(user32.AttachThreadInput, B, D, D, B)
GetCurrentThreadId = _sig(kernel32.GetCurrentThreadId, D)
keybd_event = _sig(user32.keybd_event, None, wintypes.BYTE, wintypes.BYTE, D, ctypes.c_size_t)
WindowFromPoint = _sig(user32.WindowFromPoint, H, wintypes.POINT)
GetAncestor = _sig(user32.GetAncestor, H, H, U)
GetCursorPos = _sig(user32.GetCursorPos, B, ctypes.POINTER(wintypes.POINT))
GetAsyncKeyState = _sig(user32.GetAsyncKeyState, ctypes.c_short, I)
EnumDisplayMonitors = _sig(user32.EnumDisplayMonitors, B, wintypes.HDC, ctypes.c_void_p,
                           MONITORENUMPROC, wintypes.LPARAM)
GetMonitorInfoW = _sig(user32.GetMonitorInfoW, B, wintypes.HMONITOR, ctypes.POINTER(MONITORINFOEXW))
OpenProcess = _sig(kernel32.OpenProcess, wintypes.HANDLE, D, B, D)
CloseHandle = _sig(kernel32.CloseHandle, B, wintypes.HANDLE)
GetCurrentProcess = _sig(kernel32.GetCurrentProcess, wintypes.HANDLE)
QueryFullProcessImageNameW = _sig(kernel32.QueryFullProcessImageNameW, B, wintypes.HANDLE, D,
                                  wintypes.LPWSTR, ctypes.POINTER(D))
OpenProcessToken = _sig(advapi32.OpenProcessToken, B, wintypes.HANDLE, D,
                        ctypes.POINTER(wintypes.HANDLE))
GetTokenInformation = _sig(advapi32.GetTokenInformation, B, wintypes.HANDLE, I, ctypes.c_void_p, D,
                           ctypes.POINTER(D))

GWL_STYLE, GWL_EXSTYLE = -16, -20
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x1, 0x2, 0x4, 0x10
SWP_FRAMECHANGED, SWP_NOOWNERZORDER = 0x20, 0x200
SW_RESTORE = 9
GA_ROOT = 2
WM_SETTEXT = 0x000C
SMTO_ABORTIFHUNG = 0x2
VK_MENU = 0x12
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP = 0x1, 0x2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x8
TOKEN_ELEVATION_CLASS = 20
MOUSE_VKS = (0x01, 0x02, 0x04, 0x05, 0x06)   # left, right, middle, X1, X2


def _rect(r: wintypes.RECT) -> Rect:
    return Rect(r.left, r.top, r.right - r.left, r.bottom - r.top)


def _token_elevated(process_handle, default: bool) -> bool:
    token = wintypes.HANDLE()
    if not OpenProcessToken(process_handle, TOKEN_QUERY, ctypes.byref(token)):
        return default
    try:
        elevation, size = wintypes.DWORD(), wintypes.DWORD()
        if not GetTokenInformation(token, TOKEN_ELEVATION_CLASS, ctypes.byref(elevation),
                                   ctypes.sizeof(elevation), ctypes.byref(size)):
            return default
        return bool(elevation.value)
    finally:
        CloseHandle(token)


class RealWinAPI:
    def __init__(self) -> None:
        self._exe_cache: dict[int, str] = {}

    # ---- discovery ----
    def list_windows(self) -> list[WindowInfo]:
        out: list[WindowInfo] = []

        def callback(hwnd, _lparam):
            if IsWindowVisible(hwnd):
                title = self.get_title(hwnd)
                if title:
                    pid = self._pid(hwnd)
                    out.append(WindowInfo(int(hwnd), pid, title, self._exe(pid)))
            return True

        EnumWindows(WNDENUMPROC(callback), 0)
        live = {w.pid for w in out}
        self._exe_cache = {pid: exe for pid, exe in self._exe_cache.items() if pid in live}
        return out

    def _pid(self, hwnd) -> int:
        pid = wintypes.DWORD()
        GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value

    def _exe(self, pid: int) -> str:
        if pid in self._exe_cache:
            return self._exe_cache[pid]
        name = ""
        handle = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if handle:
            try:
                buf = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(1024)
                if QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                    name = os.path.basename(buf.value).lower()
            finally:
                CloseHandle(handle)
        self._exe_cache[pid] = name
        return name

    def is_window(self, hwnd: int) -> bool:
        return bool(hwnd) and bool(IsWindow(hwnd))

    # ---- geometry / style / title ----
    def get_rect(self, hwnd: int) -> Rect:
        r = wintypes.RECT()
        GetWindowRect(hwnd, ctypes.byref(r))
        return _rect(r)

    def move_many(self, moves: list[tuple[int, Rect]]) -> None:
        if not moves:
            return
        flags = SWP_NOZORDER | SWP_NOACTIVATE | SWP_NOOWNERZORDER
        hdwp = BeginDeferWindowPos(len(moves))
        for hwnd, r in moves:
            if hdwp:
                hdwp = DeferWindowPos(hdwp, hwnd, None, r.x, r.y, r.w, r.h, flags)
        if hdwp and EndDeferWindowPos(hdwp):
            # Windows moved across monitors with different DPI can be rescaled in transit:
            # set twice, i.e. re-place any window whose rect is not the target.
            for hwnd, r in moves:
                if self.get_rect(hwnd) != r and not SetWindowPos(hwnd, None, r.x, r.y, r.w, r.h, flags):
                    log.debug("SetWindowPos(%s) failed: error %s", hwnd, ctypes.get_last_error())
            return
        log.debug("deferred window move failed: error %s; moving one at a time", ctypes.get_last_error())
        for hwnd, r in moves:   # fallback: one at a time
            if not SetWindowPos(hwnd, None, r.x, r.y, r.w, r.h, flags):
                log.debug("SetWindowPos(%s) failed: error %s", hwnd, ctypes.get_last_error())

    def is_minimized(self, hwnd: int) -> bool:
        return bool(IsIconic(hwnd))

    def is_maximized(self, hwnd: int) -> bool:
        return bool(IsZoomed(hwnd))

    def restore(self, hwnd: int) -> None:
        ShowWindow(hwnd, SW_RESTORE)

    def get_style(self, hwnd: int) -> tuple[int, int]:
        return (GetWindowLongPtrW(hwnd, GWL_STYLE) & 0xFFFFFFFF,
                GetWindowLongPtrW(hwnd, GWL_EXSTYLE) & 0xFFFFFFFF)

    def set_style(self, hwnd: int, style: int, exstyle: int) -> None:
        ctypes.set_last_error(0)
        SetWindowLongPtrW(hwnd, GWL_STYLE, style)
        SetWindowLongPtrW(hwnd, GWL_EXSTYLE, exstyle)
        if ctypes.get_last_error():
            log.debug("SetWindowLongPtrW(%s) failed: error %s", hwnd, ctypes.get_last_error())
        if not SetWindowPos(hwnd, None, 0, 0, 0, 0,
                            SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED):
            log.debug("SetWindowPos(%s, FRAMECHANGED) failed: error %s", hwnd, ctypes.get_last_error())

    def get_title(self, hwnd: int) -> str:
        n = GetWindowTextLengthW(hwnd)
        if n <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(n + 1)
        GetWindowTextW(hwnd, buf, n + 1)
        return buf.value

    def set_title(self, hwnd: int, title: str) -> None:
        buf = ctypes.create_unicode_buffer(title)
        result = ctypes.c_size_t()
        if not SendMessageTimeoutW(hwnd, WM_SETTEXT, 0, ctypes.addressof(buf), SMTO_ABORTIFHUNG, 500,
                                   ctypes.byref(result)):
            log.debug("WM_SETTEXT(%s) failed or timed out: error %s", hwnd, ctypes.get_last_error())

    # ---- focus ----
    def foreground(self) -> int:
        return int(GetForegroundWindow() or 0)

    def set_foreground(self, hwnd: int) -> None:
        SetForegroundWindow(hwnd)

    def press_alt(self) -> None:
        keybd_event(VK_MENU, 0, KEYEVENTF_EXTENDEDKEY, 0)
        keybd_event(VK_MENU, 0, KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP, 0)

    def set_foreground_attached(self, hwnd: int) -> None:
        fg = GetForegroundWindow()
        me = GetCurrentThreadId()
        other = GetWindowThreadProcessId(fg, None) if fg else 0
        attached = bool(other and other != me and AttachThreadInput(me, other, True))
        try:
            BringWindowToTop(hwnd)
            SetForegroundWindow(hwnd)
        finally:
            if attached:
                AttachThreadInput(me, other, False)

    # ---- mouse ----
    def window_at(self, x: int, y: int) -> int:
        h = WindowFromPoint(wintypes.POINT(x, y))
        if not h:
            return 0
        return int(GetAncestor(h, GA_ROOT) or 0)

    def cursor_pos(self) -> tuple[int, int]:
        p = wintypes.POINT()
        GetCursorPos(ctypes.byref(p))
        return (p.x, p.y)

    def mouse_buttons_down(self) -> bool:
        return any(GetAsyncKeyState(vk) & 0x8000 for vk in MOUSE_VKS)

    # ---- monitors ----
    def monitors(self) -> list[MonitorInfo]:
        out: list[MonitorInfo] = []

        def callback(hmon, _hdc, _lprc, _lparam):
            info = MONITORINFOEXW()
            info.cbSize = ctypes.sizeof(MONITORINFOEXW)
            if GetMonitorInfoW(hmon, ctypes.byref(info)):
                out.append(MonitorInfo(info.szDevice, _rect(info.rcMonitor), _rect(info.rcWork),
                                       bool(info.dwFlags & 1)))
            return True

        EnumDisplayMonitors(None, None, MONITORENUMPROC(callback), 0)
        return out

    # ---- elevation ----
    def process_elevated(self, pid: int) -> bool:
        handle = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return True     # cannot even query it: treat as elevated
        try:
            return _token_elevated(handle, default=True)
        finally:
            CloseHandle(handle)

    def self_elevated(self) -> bool:
        return _token_elevated(GetCurrentProcess(), default=False)
