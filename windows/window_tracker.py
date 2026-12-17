"""Read top-level window geometry in physical pixels, front to back."""

import ctypes as ct
import os
from ctypes import wintypes as wt
from typing import NamedTuple

from core.physics_engine import Screen, Surface
from windows.monitor_manager import _MonitorInfo, _user

_EnumProc = ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
_user.EnumWindows.argtypes = [_EnumProc, wt.LPARAM]
_user.EnumWindows.restype = wt.BOOL
_user.GetForegroundWindow.argtypes = []
_user.GetForegroundWindow.restype = wt.HWND
_user.MonitorFromWindow.argtypes = [wt.HWND, wt.DWORD]
_user.MonitorFromWindow.restype = wt.HMONITOR
for _func in (_user.IsWindowVisible, _user.IsIconic, _user.IsZoomed):
    _func.argtypes = [wt.HWND]
    _func.restype = wt.BOOL
_user.GetWindowThreadProcessId.argtypes = [wt.HWND, wt.LPDWORD]
_user.GetWindowThreadProcessId.restype = wt.DWORD
_user.GetWindowLongPtrW.argtypes = [wt.HWND, ct.c_int]
_user.GetWindowLongPtrW.restype = ct.c_ssize_t
_user.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ct.c_int]
_user.GetClassNameW.restype = ct.c_int
_dwm = ct.WinDLL("dwmapi")
_dwm.DwmGetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, ct.c_void_p, wt.DWORD]
_dwm.DwmGetWindowAttribute.restype = wt.LONG

_SHELL = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}
_DWMWA_EXTENDED_FRAME_BOUNDS = 9
_DWMWA_CLOAKED = 14


class _Frame(NamedTuple):
    hwnd: int
    left: int
    top: int
    right: int
    bottom: int


def _frame(hwnd: int) -> _Frame | None:
    """Skip excluded windows and HWNDs that disappeared since enumeration."""
    if not _user.IsWindowVisible(hwnd) or _user.IsIconic(hwnd):
        return None
    pid = wt.DWORD()
    if not _user.GetWindowThreadProcessId(hwnd, pid) or pid.value == os.getpid():
        return None
    if _user.GetWindowLongPtrW(hwnd, -20) & 0x80:  # GWL_EXSTYLE, WS_EX_TOOLWINDOW
        return None
    name = ct.create_unicode_buffer(256)
    if not _user.GetClassNameW(hwnd, name, len(name)) or name.value in _SHELL:
        return None
    cloaked = wt.DWORD()
    r = wt.RECT()
    get = _dwm.DwmGetWindowAttribute
    if get(hwnd, _DWMWA_CLOAKED, ct.byref(cloaked), ct.sizeof(cloaked)) < 0 or cloaked.value:
        return None
    if get(hwnd, _DWMWA_EXTENDED_FRAME_BOUNDS, ct.byref(r), ct.sizeof(r)) < 0:
        return None
    if r.left >= r.right or r.top >= r.bottom:
        return None
    return _Frame(hwnd, r.left, r.top, r.right, r.bottom)


def _ledges(frames: list[_Frame], screens: list[Screen], size: float) -> list[Surface]:
    result = []
    for i, frame in enumerate(frames):
        y = frame.top
        for screen in screens:
            scale = size * screen.dpi
            left = max(screen.left, frame.left)
            right = min(screen.right, frame.right)
            bottom = min(screen.bottom, frame.bottom)
            # Behavior.leap targets a point at least 70 scaled pixels from each end.
            width = 140 * scale
            if not screen.top + 212 * scale <= y < bottom or right - left < width:
                continue

            wall_left = left == frame.left and left > screen.left
            wall_right = right == frame.right and right < screen.right
            cuts = []
            for front in frames[:i]:
                if front.bottom <= y or front.top >= bottom:
                    continue
                if front.left <= left < front.right:
                    wall_left = False
                if front.left < right <= front.right:
                    wall_right = False
                if front.top <= y and front.left < right and front.right > left:
                    cuts.append((front.left, front.right))

            # Sweep overlapping cuts; only real, unobstructed sides can be climbed.
            start = left
            for end, resume in sorted(cuts) + [(right, right)]:
                if end - start >= width:
                    result.append(Surface(
                        frame.hwnd, start, end, y, frame.left, bottom,
                        wall_left and start == left, wall_right and end == right,
                    ))
                start = max(start, resume)
    return result


def surfaces(screens: list[Screen], size: float = .75) -> list[Surface]:
    handles = []

    @_EnumProc
    def collect(hwnd, data):
        handles.append(hwnd)
        return True

    if not _user.EnumWindows(collect, 0):
        raise ct.WinError(ct.get_last_error())
    frames = [frame for hwnd in handles if (frame := _frame(hwnd)) is not None]
    return _ledges(frames, screens, size)


def fullscreen() -> bool:
    """Compare the foreground frame with the physical monitor, not its work area."""
    hwnd = _user.GetForegroundWindow()
    if not hwnd or _user.IsZoomed(hwnd):
        return False
    frame = _frame(hwnd)
    if not frame:
        return False
    previous = _user.SetThreadDpiAwarenessContext(-4)  # PER_MONITOR_AWARE_V2
    if not previous:
        raise ct.WinError(ct.get_last_error())
    try:
        monitor = _user.MonitorFromWindow(hwnd, 0)
        info = _MonitorInfo(cbSize=ct.sizeof(_MonitorInfo))
        if not monitor or not _user.GetMonitorInfoW(monitor, info):
            return False
        r = info.rcMonitor
        return (frame.left <= r.left and frame.top <= r.top
                and frame.right >= r.right and frame.bottom >= r.bottom)
    finally:
        if not _user.SetThreadDpiAwarenessContext(previous):
            raise ct.WinError(ct.get_last_error())
