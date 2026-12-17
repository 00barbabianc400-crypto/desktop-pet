"""Per-pixel Win32 overlay. Create, draw and close on the Qt event-loop thread."""

from __future__ import annotations

import ctypes as ct
import logging
import struct
from collections.abc import Callable
from ctypes import wintypes as wt

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

logger = logging.getLogger(__name__)
_user = ct.WinDLL("user32", use_last_error=True)
_gdi = ct.WinDLL("gdi32", use_last_error=True)
_kernel = ct.WinDLL("kernel32", use_last_error=True)
_Proc = ct.WINFUNCTYPE(ct.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class _WindowClass(ct.Structure):
    _fields_ = [
        ("style", wt.UINT),
        ("proc", _Proc),
        ("class_extra", ct.c_int),
        ("window_extra", ct.c_int),
        ("instance", wt.HINSTANCE),
        ("icon", wt.HICON),
        ("cursor", wt.HANDLE),
        ("brush", wt.HBRUSH),
        ("menu", wt.LPCWSTR),
        ("name", wt.LPCWSTR),
    ]


class _Blend(ct.Structure):
    _fields_ = [(name, ct.c_ubyte) for name in ("op", "flags", "alpha", "format")]


def _bind(function, result, *args):
    function.restype = result
    function.argtypes = args


_bind(_kernel.GetModuleHandleW, wt.HMODULE, wt.LPCWSTR)
_bind(_user.SetProcessDpiAwarenessContext, wt.BOOL, wt.HANDLE)
_bind(_user.GetThreadDpiAwarenessContext, wt.HANDLE)
_bind(_user.AreDpiAwarenessContextsEqual, wt.BOOL, wt.HANDLE, wt.HANDLE)
_bind(_user.SetThreadDpiAwarenessContext, wt.HANDLE, wt.HANDLE)
_bind(_user.RegisterClassW, wt.ATOM, ct.POINTER(_WindowClass))
_bind(_user.LoadCursorW, wt.HANDLE, wt.HINSTANCE, ct.c_void_p)
_bind(
    _user.CreateWindowExW,
    wt.HWND,
    wt.DWORD,
    wt.LPCWSTR,
    wt.LPCWSTR,
    wt.DWORD,
    ct.c_int,
    ct.c_int,
    ct.c_int,
    ct.c_int,
    wt.HWND,
    wt.HMENU,
    wt.HINSTANCE,
    wt.LPVOID,
)
_bind(_user.DefWindowProcW, ct.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
_bind(_user.GetWindowLongW, wt.LONG, wt.HWND, ct.c_int)
_bind(_user.SetWindowLongW, wt.LONG, wt.HWND, ct.c_int, wt.LONG)
_bind(
    _user.SetWindowPos,
    wt.BOOL,
    wt.HWND,
    wt.HWND,
    ct.c_int,
    ct.c_int,
    ct.c_int,
    ct.c_int,
    wt.UINT,
)
_bind(_user.ShowWindow, wt.BOOL, wt.HWND, ct.c_int)
_bind(_user.DestroyWindow, wt.BOOL, wt.HWND)
_bind(_user.ClientToScreen, wt.BOOL, wt.HWND, ct.POINTER(wt.POINT))
_bind(_user.GetCursorPos, wt.BOOL, ct.POINTER(wt.POINT))
_bind(_user.SetCapture, wt.HWND, wt.HWND)
_bind(_user.GetCapture, wt.HWND)
_bind(_user.ReleaseCapture, wt.BOOL)
_bind(
    _user.UpdateLayeredWindow,
    wt.BOOL,
    wt.HWND,
    wt.HDC,
    ct.POINTER(wt.POINT),
    ct.POINTER(wt.SIZE),
    wt.HDC,
    ct.POINTER(wt.POINT),
    wt.COLORREF,
    ct.POINTER(_Blend),
    wt.DWORD,
)
_bind(_gdi.CreateCompatibleDC, wt.HDC, wt.HDC)
_bind(
    _gdi.CreateDIBSection,
    wt.HBITMAP,
    wt.HDC,
    wt.LPVOID,
    wt.UINT,
    ct.POINTER(wt.LPVOID),
    wt.HANDLE,
    wt.DWORD,
)
_bind(_gdi.SelectObject, wt.HGDIOBJ, wt.HDC, wt.HGDIOBJ)
_bind(_gdi.DeleteObject, wt.BOOL, wt.HGDIOBJ)
_bind(_gdi.DeleteDC, wt.BOOL, wt.HDC)

_GWL_EXSTYLE = -20
_WS_EX_TRANSPARENT = 0x20
_SWP_NOSIZE, _SWP_NOMOVE, _SWP_NOZORDER = 1, 2, 4
_SWP_NOACTIVATE, _SWP_FRAMECHANGED, _SWP_SHOWWINDOW = 0x10, 0x20, 0x40
_MOVE, _DOWN, _UP, _RIGHT = 0x200, 0x201, 0x202, 0x205
_CANCEL, _CAPTURE_CHANGED = 0x1F, 0x215
_windows: dict[int, Overlay] = {}
_class_name = f"DesktopPetOverlay_{id(_windows):x}"
_instance = _kernel.GetModuleHandleW(None)
_registered = False


def _check(value):
    if not value:
        raise ct.WinError(ct.get_last_error())
    return value


def enable_dpi() -> None:
    """Call before QApplication; respect an existing PerMonitorV2 manifest."""
    pmv2 = -4
    if not _user.SetProcessDpiAwarenessContext(pmv2):
        error = ct.get_last_error()
        if error != 5:  # ERROR_ACCESS_DENIED: process DPI policy already set
            raise ct.WinError(error)
        if not _user.AreDpiAwarenessContextsEqual(
            _user.GetThreadDpiAwarenessContext(), pmv2
        ):
            _check(_user.SetThreadDpiAwarenessContext(pmv2))


@_Proc
def _wndproc(hwnd, msg, wparam, lparam):
    if msg == 0x21:  # WM_MOUSEACTIVATE
        return 3  # MA_NOACTIVATE: deliver the click without activating
    if msg == 0x2E0:  # WM_DPICHANGED: draw() already supplies physical bounds
        return 0
    window = _windows.get(hwnd)
    if window is not None:
        if msg == 0x82:  # WM_NCDESTROY
            del _windows[hwnd]
            window.hwnd = 0
        elif msg in (_MOVE, _DOWN, _UP, _RIGHT, _CANCEL, _CAPTURE_CHANGED):
            try:
                window._mouse(msg, lparam)
            except Exception:
                # Python exceptions cannot cross the Win32 callback boundary.
                logger.exception("Overlay mouse callback failed")
            return 0
    return _user.DefWindowProcW(hwnd, msg, wparam, lparam)


def _register() -> None:
    global _registered
    if not _registered:
        wc = _WindowClass(
            proc=_wndproc,
            instance=_instance,
            name=_class_name,
            cursor=_user.LoadCursorW(None, 32512),
        )  # IDC_ARROW
        _check(_user.RegisterClassW(wc))
        _registered = True


def _upload(hwnd: int, image: QImage, left: int, top: int, size: int) -> None:
    # Qt's premultiplied ARGB32 is BGRA in little-endian Windows memory.
    frame = image.scaled(
        size,
        size,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    frame = frame.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    if frame.isNull():
        raise MemoryError("Cannot scale overlay frame")
    # BITMAPINFOHEADER, negative height for a top-down, uncompressed 32-bit DIB.
    header = struct.pack("<IiiHHIIiiII", 40, size, -size, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = wt.LPVOID()
    dc = _check(_gdi.CreateCompatibleDC(None))
    bitmap = previous = None
    try:
        bitmap = _check(_gdi.CreateDIBSection(dc, header, 0, ct.byref(bits), None, 0))
        previous = _check(_gdi.SelectObject(dc, bitmap))
        if frame.bytesPerLine() != 4 * size:
            frame = frame.copy()  # remove padding in externally backed QImages
        pixels = (ct.c_ubyte * (4 * size * size)).from_address(bits.value)
        memoryview(pixels).cast("B")[:] = frame.constBits()
        _check(
            _user.UpdateLayeredWindow(
                hwnd,
                None,
                wt.POINT(left, top),
                wt.SIZE(size, size),
                dc,
                wt.POINT(),
                0,
                _Blend(0, 0, 255, 1),
                2,  # AC_SRC_ALPHA, ULW_ALPHA
            )
        )
    finally:
        if previous:
            _gdi.SelectObject(dc, previous)
        if bitmap:
            _gdi.DeleteObject(bitmap)
        _gdi.DeleteDC(dc)


class Overlay:
    """Non-activating native popup. All coordinates and dimensions are pixels."""

    def __init__(self, callback: Callable[[str, int, int], None]) -> None:
        _register()
        self._callback = callback
        self._drag: tuple[int, int] | None = None
        self._frame: tuple[int, int] | None = None
        self._passthrough = False
        style = 0x80000 | 0x8000000 | 0x80  # WS_EX_LAYERED | NOACTIVATE | TOOLWINDOW
        self.hwnd: int = _check(
            _user.CreateWindowExW(
                style,
                _class_name,
                "",
                0x80000000,
                0,
                0,
                1,
                1,  # WS_POPUP
                None,
                None,
                _instance,
                None,
            )
        )
        _windows[self.hwnd] = self

    def configure(self, topmost: bool, passthrough: bool) -> None:
        style = _check(_user.GetWindowLongW(self.hwnd, _GWL_EXSTYLE))
        flags = _SWP_NOACTIVATE | _SWP_NOMOVE | _SWP_NOSIZE
        if self._passthrough != passthrough:
            _check(
                _user.SetWindowLongW(
                    self.hwnd, _GWL_EXSTYLE, style ^ _WS_EX_TRANSPARENT
                )
            )
            self._passthrough = passthrough
            flags |= _SWP_FRAMECHANGED
        _check(_user.SetWindowPos(self.hwnd, -1 if topmost else -2, 0, 0, 0, 0, flags))
        if passthrough:
            self._cancel_drag()

    def draw(self, image: QImage, left: int, top: int, size: int) -> None:
        if image.isNull() or size <= 0:
            raise ValueError("Expected a nonempty image and positive pixel size")
        key = image.cacheKey(), size
        if self._frame != key:
            _upload(self.hwnd, image, left, top, size)
            self._frame = key
        flags = _SWP_NOACTIVATE | _SWP_NOZORDER | _SWP_NOSIZE | _SWP_SHOWWINDOW
        _check(_user.SetWindowPos(self.hwnd, None, left, top, 0, 0, flags))

    def _finish_drag(self, x: int, y: int) -> None:
        self._drag = None  # ReleaseCapture synchronously sends WM_CAPTURECHANGED.
        if _user.GetCapture() == self.hwnd:
            _check(_user.ReleaseCapture())
        self._callback("up", x, y)

    def _cancel_drag(self) -> None:
        if self._drag is not None:
            point = wt.POINT()
            coords = (point.x, point.y) if _user.GetCursorPos(point) else self._drag
            self._finish_drag(*coords)

    def _mouse(self, msg: int, lparam: int) -> None:
        if msg in (_CANCEL, _CAPTURE_CHANGED):
            self._cancel_drag()
            return
        if self._passthrough:
            return
        point = wt.POINT(ct.c_short(lparam).value, ct.c_short(lparam >> 16).value)
        _check(_user.ClientToScreen(self.hwnd, point))
        x, y = point.x, point.y
        if msg == _DOWN:
            _user.SetCapture(self.hwnd)
            self._drag = x, y
            self._callback("down", x, y)
        elif msg == _MOVE:
            if self._drag is not None:
                self._drag = x, y
            self._callback("move", x, y)
        elif msg == _UP and self._drag is not None:
            self._finish_drag(x, y)
        elif msg == _RIGHT:
            self._callback("right", x, y)

    def hide(self) -> None:
        if self.hwnd:
            _user.ShowWindow(self.hwnd, 0)
            self._cancel_drag()

    def close(self) -> None:
        try:
            self._cancel_drag()
        finally:
            if self.hwnd:
                _check(_user.DestroyWindow(self.hwnd))
