"""Piani di pose: le interruzioni fisiche hanno precedenza sulle intenzioni."""
from collections import deque
from dataclasses import dataclass

from core.animation_engine import CLIPS


@dataclass(frozen=True)
class Rule:
    state: str
    minimum: float
    maximum: float
    priority: int
    cooldown: float


def rule(key, meta):
    state = {
        "sit_down": "SITTING", "sit_idle": "SITTING", "lie_down": "LYING", "loaf": "LYING",
        "sleep_start": "SLEEPING", "sleep_loop": "SLEEPING", "wake_up": "WAKING_UP",
        "groom": "GROOMING", "stretch": "STRETCHING", "cursor_watch": "WATCHING_CURSOR",
        "cursor_stalk": "CHASING_CURSOR", "cursor_pounce": "POUNCING", "hang_edge": "HANGING",
        "jump_start": "JUMPING", "jump_air": "JUMPING", "fall": "FALLING", "land": "LANDING",
        "picked_up": "DRAGGED", "petting": "PETTED", "purring": "HAPPY", "pull_up": "CLIMBING",
    }.get(key, key.upper())
    for prefix, value in (("walk_", "WALKING"), ("run_", "RUNNING"), ("scratch_", "SCRATCHING"),
                          ("climb_", "CLIMBING")):
        if key.startswith(prefix):
            state = value
    t = meta["duration_ms"] / 1000
    low, high = (t, t) if not meta["loop"] else (t, 2 * t)
    low, high = {"idle": (.8, 3.6), "sleep_loop": (5, 30), "sit_idle": (4, 15),
                 "loaf": (4, 12), "fall": (0, 5), "picked_up": (0, 60),
                 "cursor_watch": (1, 3.25)}.get(key, (low, high))
    priority = 10 if key == "idle" else 20
    if meta["loop"] and state in {"WALKING", "RUNNING", "CLIMBING"}:
        low, high = .15, 15
    if state in {"PETTED", "HAPPY", "ANNOYED"}:
        priority = 60
    if state in {"JUMPING", "FALLING", "LANDING", "HANGING", "CLIMBING", "WAKING_UP"}:
        priority = 80
    if state == "DRAGGED":
        priority = 100
    cooldown = 0 if priority >= 80 or key in {"idle", "turn", "sit_idle", "loaf", "sleep_loop"} else 3
    return Rule(state, low, high, priority, cooldown)


RULES = {k: rule(k, a) for k, a in CLIPS.items()}


class Machine:
    def __init__(self, rng):
        self.rng = rng
        self.clock = 0
        self.serial = 0
        self.facing = -1
        self.queue = deque()
        self.ready = {}
        self.enter("idle")

    @property
    def state(self):
        return self.rule.state

    @property
    def mirrored(self):
        return self.facing > 0 and CLIPS[self.clip]["direction"] in ("left", "left_to_right") and not self.clip.startswith(("walk_", "run_", "scratch_wall"))

    def interruptible(self, priority):
        return priority > self.rule.priority and (self.age >= self.rule.minimum or priority >= 60)

    def available(self, key):
        return self.clock >= self.ready.get(key, 0)

    def enter(self, key):
        self.serial += 1
        self.clip, self.rule = key, RULES[key]
        self.age = 0
        self.rate = 1
        self.limit = self.rng.uniform(self.rule.minimum, self.rule.maximum)
        if key.startswith(("walk_", "run_", "climb_")):
            self.limit = self.rule.maximum  # fine a destinazione o timeout
        self.ready[key] = self.clock + self.limit + self.rule.cooldown

    def plan(self, *clips):
        self.queue = deque(clips[1:])
        self.enter(clips[0])

    def advance_plan(self):
        if self.clip == "turn":
            self.facing *= -1
        if self.queue:
            self.enter(self.queue.popleft())
            return True
        return False

    def oriented(self, dx, *clips):
        self.plan(*(("turn",) if dx * self.facing < 0 else ()), *clips)
