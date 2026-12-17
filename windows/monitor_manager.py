"""Win32 monitor work areas in physical desktop pixels."""

import ctypes as ct
from ctypes import wintypes as wt

from core.physics_engine import Screen


class _MonitorInfo(ct.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("rcMonitor", wt.RECT),
        ("rcWork", wt.RECT),
        ("dwFlags", wt.DWORD),
    ]


_MonitorProc = ct.WINFUNCTYPE(wt.BOOL, wt.HMONITOR, wt.HDC, wt.LPRECT, wt.LPARAM)
_user = ct.WinDLL("user32", use_last_error=True)
_shcore = ct.WinDLL("shcore")
_user.SetThreadDpiAwarenessContext.argtypes = [wt.HANDLE]
_user.SetThreadDpiAwarenessContext.restype = wt.HANDLE
_user.EnumDisplayMonitors.argtypes = [wt.HDC, wt.LPRECT, _MonitorProc, wt.LPARAM]
_user.EnumDisplayMonitors.restype = wt.BOOL
_user.GetMonitorInfoW.argtypes = [wt.HMONITOR, ct.POINTER(_MonitorInfo)]
_user.GetMonitorInfoW.restype = wt.BOOL
_shcore.GetDpiForMonitor.argtypes = [
    wt.HMONITOR, ct.c_int, ct.POINTER(wt.UINT), ct.POINTER(wt.UINT)
]
_shcore.GetDpiForMonitor.restype = wt.LONG  # HRESULT


def screens(multi: bool = True) -> list[Screen]:
    """Return the primary work area first, optionally followed by all others."""
    handles: list[int] = []

    @_MonitorProc
    def collect(handle, dc, rect, data):
        # Perform fallible API calls outside the native callback.
        handles.append(handle)
        return True

    previous = _user.SetThreadDpiAwarenessContext(-4)  # PER_MONITOR_AWARE_V2
    if not previous:
        raise ct.WinError(ct.get_last_error())
    try:
        if not _user.EnumDisplayMonitors(None, None, collect, 0):
            raise ct.WinError(ct.get_last_error())

        result: list[Screen] = []
        for handle in handles:
            info = _MonitorInfo(cbSize=ct.sizeof(_MonitorInfo))
            if not _user.GetMonitorInfoW(handle, info):
                raise ct.WinError(ct.get_last_error())
            primary = info.dwFlags & 1  # MONITORINFOF_PRIMARY
            if not multi and not primary:
                continue
            x, y = wt.UINT(), wt.UINT()
            status = _shcore.GetDpiForMonitor(handle, 0, x, y)  # MDT_EFFECTIVE_DPI
            if status < 0:
                raise ct.WinError(status)
            r = info.rcWork
            screen = Screen(handle, r.left, r.top, r.right, r.bottom, x.value / 96)
            result.insert(0 if primary else len(result), screen)
        return result
    finally:
        if not _user.SetThreadDpiAwarenessContext(previous):
            raise ct.WinError(ct.get_last_error())
