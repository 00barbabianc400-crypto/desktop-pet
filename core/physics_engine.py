"""Physical screen pixels, positive Y downward. Surfaces are one-way ledges."""
from dataclasses import dataclass
from math import sqrt


def clamp(x, lo, hi):
    return max(lo, min(x, hi))


@dataclass(frozen=True)
class Screen:
    id: int
    left: int
    top: int
    right: int
    bottom: int
    dpi: float

    def distance(self, x, y):
        return (x - clamp(x, self.left, self.right - 1)) ** 2 + (y - clamp(y, self.top, self.bottom)) ** 2


@dataclass(frozen=True)
class Surface:
    owner: int
    left: int
    right: int
    y: int
    origin: int | None = None  # unclipped left edge, independent of occlusion
    bottom: int = 0
    wall_left: bool = False
    wall_right: bool = False

    @property
    def base(self):
        return self.left if self.origin is None else self.origin

    def contains(self, x, margin=0):
        return self.left + margin <= x <= self.right - margin


class Body:
    def __init__(self, screens, size=1.0):
        self.size = size
        self.x = (screens[0].left + screens[0].right) / 2
        self.y = screens[0].bottom
        self.vx = self.vy = 0
        self.support = None
        self.refresh(screens, [])
        self.support = self.floors[0]

    @property
    def screen(self):
        owner = self.support.owner if self.support else None
        return min(self.screens, key=lambda s: (s.distance(self.x, self.y), -s.id != owner))

    @property
    def scale(self):
        s = self.screen
        return min(self.size * s.dpi, (s.right - s.left) / 256, (s.bottom - s.top) / 256)

    def refresh(self, screens, ledges):
        self.screens = screens
        self.floors = [Surface(-s.id, s.left, s.right, s.bottom) for s in screens]
        self.surfaces = self.floors + ledges
        old = self.support
        if old:
            self.support = None
            for new in self.surfaces:
                if new.owner == old.owner:
                    x = self.x + new.base - old.base
                    if new.contains(x):
                        self.x, self.y, self.support = x, new.y, new
                        break
        self.bound()

    def bound(self):
        s = self.screen
        pad = 116 * self.scale
        left, right = s.left + pad, s.right - pad
        for other in self.screens:
            if other.top < self.y <= other.bottom:
                if other.right == s.left:
                    left = s.left
                if other.left == s.right:
                    right = s.right
        self.x = clamp(self.x, left, right)
        self.y = clamp(self.y, s.top + 208 * self.scale, s.bottom)

    def drop(self, x, y):
        self.x, self.y = x, y
        self.vx = self.vy = 0
        self.support = None
        self.bound()
        self.gravity = 1800 * self.scale

    def jump(self, x, y, arc=80):
        self.drop(self.x, self.y)
        peak = max(self.screen.top + 208 * self.scale, min(y, self.y) - arc * self.scale)
        self.vy = -sqrt(2 * self.gravity * max(0, self.y - peak))
        duration = -self.vy / self.gravity + sqrt(2 * max(0, y - peak) / self.gravity)
        self.vx = (x - self.x) / max(.1, duration)

    def step(self, dt, speed=0):
        while dt > 1e-9:
            h = min(dt, 1 / 120)
            dt -= h
            if self.support:
                acc = 2000 * self.scale * h
                self.vx += clamp(speed - self.vx, -acc, acc)
                self.x += self.vx * h
                floor = self.support.owner < 0
                if not floor:
                    edge = self.support
                    pad = min(32 * self.scale, (edge.right - edge.left) / 2)
                    self.x = clamp(self.x, edge.left + pad, edge.right - pad)
                self.bound()
                if floor and self.support.owner != -self.screen.id:
                    if self.y < self.screen.bottom:
                        self.drop(self.x, self.y)
                    else:
                        self.support = next(f for f in self.floors if f.owner == -self.screen.id)
                        self.y = self.support.y
                continue
            old = self.y
            g = getattr(self, "gravity", 1800 * self.scale)
            self.x += self.vx * h
            self.y += (self.vy + g * h / 2) * h
            self.vy += g * h
            if self.vy >= 0:
                hit = min((s for s in self.surfaces if old <= s.y <= self.y and s.contains(self.x)),
                          key=lambda s: s.y, default=None)
                if not hit and self.y >= self.screen.bottom:
                    hit = next(f for f in self.floors if f.owner == -self.screen.id)
                if hit:
                    self.support, self.y = hit, hit.y
                    self.vx = self.vy = 0
                    self.bound()
                    return
            self.bound()
