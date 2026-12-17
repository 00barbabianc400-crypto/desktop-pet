"""Read cursor and idle time on the overlay's per-monitor DPI-aware thread."""

from __future__ import annotations

import ctypes as ct
import math
from ctypes import wintypes as wt
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.behavior_engine import Behavior


class _LastInputInfo(ct.Structure):
    _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]


_user = ct.WinDLL("user32", use_last_error=True)
_kernel = ct.WinDLL("kernel32", use_last_error=True)
_user.GetCursorPos.argtypes = [ct.POINTER(wt.POINT)]
_user.GetCursorPos.restype = wt.BOOL
_user.GetLastInputInfo.argtypes = [ct.POINTER(_LastInputInfo)]
_user.GetLastInputInfo.restype = wt.BOOL
_kernel.GetTickCount.argtypes = []
_kernel.GetTickCount.restype = wt.DWORD


class MouseTracker:
    def __init__(self) -> None:
        self._position: tuple[int, int] | None = None
        self._still_since = 0.0
        self._origin: tuple[int, int] | None = None
        self._hold_at = 0.0
        self._held: tuple[int, int] | None = None
        self._stroke: tuple[int, int] | None = None
        self._stroke_until = 0.0
        self._direction = (0, 0)
        self._turns = 0

    def sample(self, now: float, pet: Behavior) -> tuple[tuple[int, int], float, float]:
        point = wt.POINT()
        info = _LastInputInfo(ct.sizeof(_LastInputInfo))
        if not _user.GetCursorPos(point) or not _user.GetLastInputInfo(info):
            raise ct.WinError(ct.get_last_error())
        idle_ms = (_kernel.GetTickCount() - info.dwTime) & 0xFFFFFFFF
        pos = point.x, point.y
        if pos != self._position:
            self._position = pos
            self._still_since = now
        if pet.cfg["passthrough"]:
            self.cancel(pet)
        elif self._origin is not None:
            self._follow(pos, now, pet)
        return pos, now - self._still_since, idle_ms / 1000

    def event(self, kind: str, x: int, y: int, now: float, pet: Behavior) -> None:
        if pet.cfg["passthrough"]:
            self.cancel(pet)
            return
        pos = x, y
        if kind == "down":
            self.cancel(pet)
            self._origin = pos
            self._hold_at = now + .35
        elif kind == "move" and self._origin is None:
            self._hover(x, y, now, pet)
        elif kind in ("move", "up") and self._origin is not None:
            self._follow(pos, now, pet)
            if kind == "up":
                click = self._held is None
                self.cancel(pet)
                if click:
                    pet.touch()

    def _follow(self, pos: tuple[int, int], now: float, pet: Behavior) -> None:
        if self._origin is None or pos == self._held:
            return
        if self._held is not None or now >= self._hold_at or math.dist(pos, self._origin) > 6:
            pet.hold(*pos)
            self._held = pos

    def _hover(self, x: int, y: int, now: float, pet: Behavior) -> None:
        # Count reversals over the sprite, ignoring jitter and isolated passes.
        if self._stroke is None or now > self._stroke_until:
            self._stroke = x, y
            self._stroke_until = now + 1.0
            self._direction = (0, 0)
            self._turns = 0
            return
        dx, dy = x - self._stroke[0], y - self._stroke[1]
        if math.hypot(dx, dy) < 8:
            return
        if dx * self._direction[0] + dy * self._direction[1] < 0:
            self._turns += 1
        self._direction = dx, dy
        self._stroke = x, y
        if self._turns >= 2:
            self._stroke = None
            pet.touch(True)

    def cancel(self, pet: Behavior) -> None:
        self._stroke = self._origin = None
        if self._held is not None:
            self._held = None
            pet.release()
