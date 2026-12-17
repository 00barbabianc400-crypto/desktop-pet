"""Decisioni in secondi monotoni. Nessuna lettura di input o finestre nel motore."""
import math
import random

from core.animation_engine import CLIPS
from core.physics_engine import clamp
from core.state_machine import Machine


class Behavior(Machine):
    def __init__(self, body, cfg, rng=None):
        super().__init__(rng or random.Random())
        self.body, self.cfg = body, cfg
        self.target = body.x
        self.pointer = None
        self.interest = 0
        self.next_watch = self.next_chase = self.next_attention = 0
        self.jitter = self.rng.uniform(.93, 1.07)
        self.chasing = False
        self.wall = None
        self.destination = None
        self.focus = cfg["focus"]
        self.resting = False

    @property
    def state(self):
        if self.chasing and self.moving:
            return "CHASING_CURSOR"
        return super().state

    @property
    def moving(self):
        return self.clip.startswith(("run_", "walk_"))

    def travel(self, x, run=False, chase=False, after=()):
        self.target, self.chasing = x, chase
        dx = x - self.body.x
        direction = "right" if dx > 0 else "left"
        self.oriented(dx, ("run_" if run else "walk_") + direction, *after)

    def leap(self, surface):
        b = self.body
        self.destination = surface
        self.target = clamp(b.x, surface.left + 70*b.scale, surface.right - 70*b.scale)
        self.oriented(self.target - b.x, "jump_start", "jump_air")

    def touch(self, stroke=False):
        care = ("petting", "sit_down", "purring", "stand_up", "idle")
        if self.clip == "sleep_loop":
            self.wake()
        if self.clip == "wake_up":
            if stroke and self.available("petting") and "petting" not in self.queue:
                self.queue.pop()
                self.queue.extend(care)
            return
        if not self.body.support or not self.interruptible(70):
            return
        if stroke and self.available("petting"):
            self.plan(*care)
        elif not stroke:
            if not self.available("happy") and not self.available("curious"):
                self.plan("annoyed", "idle")
            else:
                self.plan("happy" if self.rng.randrange(100) < self.cfg["affection"] else "curious", "idle")

    def wake(self):
        self.resting = False
        self.jitter = self.rng.uniform(.93, 1.07)
        self.plan("wake_up", "stretch", "idle")

    def hold(self, x, y):
        if self.clip != "picked_up":
            self.plan("picked_up")
        self.body.drop(x, y + 109*self.body.scale)

    def release(self):
        self.plan("fall")

    def _rest(self, sleep):
        self.resting = True
        if self.clip == "sleep_loop":
            self.enter("sleep_loop")
        elif self.clip == "loaf":
            self.plan("sleep_start", "sleep_loop") if sleep else self.plan("loaf")
        elif self.clip == "sit_idle" and not sleep:
            self.plan("sit_idle")
        else:
            prefix = ("stand_up",) if self.clip == "sit_idle" else ()
            if sleep:
                self.plan(*prefix, "lie_down", "sleep_start", "sleep_loop")
            elif self.rng.randrange(100) < self.cfg["sleepiness"]:
                self.plan("lie_down", "loaf")
            else:
                self.plan("sit_down", "sit_idle")

    def _cursor(self, mouse, still, distance):
        c, b = self.cfg, self.body
        if not c["mouse"] or distance > c["radius"] or not c["frequency"]:
            return False
        dx = mouse[0] - b.x
        if self.clock >= self.next_chase and self.interest > .4:
            approach = still >= c["approach"] * self.jitter
            chase = still < .4 and self.rng.randrange(100) < c["chase_chance"]
            if approach or chase:
                self.next_chase = self.clock + c["cooldown"]
                if self.rng.randrange(100) < c["frequency"]:
                    if distance < 105:
                        self.oriented(dx, "paw_reach", "idle")
                    else:
                        self.travel(mouse[0], run=chase, chase=True)
                    return True
        if self.clock >= self.next_watch and (still >= c["watch"] * self.jitter or distance < 185):
            self.next_watch = self.clock + max(4, c["cooldown"]/2)
            if self.rng.randrange(100) < c["curiosity"]:
                self.oriented(dx, "cursor_watch")
                return True
        return False

    def visit_wall(self, s, climb):
        b = self.body
        options = []
        if s.wall_left and s.left - b.screen.left > 225*b.scale:
            options.append((s.left - 104*b.scale, "scratch_wall_right"))
        if s.wall_right and b.screen.right - s.right > 225*b.scale:
            options.append((s.right + 104*b.scale, "scratch_wall_left"))
        if not options or not (s.y + 170*b.scale < b.y <= s.bottom + 100*b.scale):
            return False
        x, action = min(options, key=lambda opt: abs(opt[0] - b.x))
        self.wall = s
        self.side = -1 if action.endswith("right") else 1
        self.travel(x, after=("climb_up",) if climb else (action, "idle"))
        return True

    def _choose(self, idle):
        b, c, r = self.body, self.cfg, self.rng
        windows = [s for s in b.surfaces if s.owner > 0 and s != b.support] if c["windows"] else []
        if idle >= c["attention"] * self.jitter and self.clock >= self.next_attention:
            self.next_attention = self.clock + max(c["attention"], c["cooldown"])
            if c["scratch"] and r.randrange(100) < c["mischief"]:
                if not any(self.visit_wall(s, False) for s in windows):
                    self.plan("scratch_screen", "idle")
            else:
                self.plan("meow", "idle")
            return
        if b.support.owner > 0 and r.random() < .32:
            if r.random() < .22:
                self.plan("balance", "slip")
            else:
                self.plan(r.choice(["peek_bottom", "balance"]), "idle")
            return
        if windows and r.randrange(180) < c["curiosity"]:
            s = r.choice(windows)
            if c["scratch"] and r.randrange(100) < c["mischief"] and self.visit_wall(s, False):
                return
            if c["climb"] and r.random() < .6 and self.visit_wall(s, True):
                return
            if abs(s.y - b.y) < 650*b.scale and abs(s.left + s.right - 2*b.x) < 1700*b.scale:
                self.leap(s)
                return
        if r.randrange(120) < c["energy"]:
            dx = r.choice([-1, 1]) * r.uniform(145, 580) * b.scale
            self.travel(b.x + dx, r.randrange(230) < c["energy"])
        elif r.randrange(150) < c["sleepiness"]:
            self.plan("sit_down", "sit_idle", r.choice(["groom", "yawn"]), "stand_up", "idle")
        else:
            key = r.choice(["blink", "look_around", "ear_twitch", "tail_wag", "stretch"])
            self.plan(key, "idle") if self.available(key) else self.plan("idle")

    def _walk(self, dt, mouse):
        b = self.body
        if self.chasing and self.interest > .2:
            self.target = mouse[0]
        meta = CLIPS[self.clip]
        speed = meta["movement_per_cycle_px"]["x"] * b.scale * 1000 / meta["duration_ms"]
        old = b.x
        b.step(dt, speed * self.cfg["speed"]/100)
        self.rate = abs(b.x - old) / max(.00001, abs(speed)*dt)
        dx = (self.target - b.x)*self.facing
        if (dx <= (86*b.scale if self.chasing else 3) or self.age >= self.limit
                or self.rate < .001 or (self.chasing and self.interest <= 0)):
            b.vx = 0
            if self.queue and self.queue[0].startswith(("scratch_wall", "climb_")):
                if self.wall in b.surfaces and abs(dx) <= 24*b.scale:
                    self.advance_plan()
                    self._wall_action(0)
                else:
                    self.plan("idle")
            elif self.chasing and self.interest > .2 and abs(dx) < 130*b.scale:
                self.plan("cursor_stalk", "cursor_pounce", "idle")
            elif not self.advance_plan():
                self.plan("idle")
            self.chasing = False

    def _wall_action(self, dt):
        b = self.body
        s = next((s for s in b.surfaces if self.wall and s.owner == self.wall.owner
                  and (s.wall_left if self.side < 0 else s.wall_right)), None)
        climbing = self.clip == "climb_up"
        enabled = self.cfg["climb" if climbing else "scratch"]
        if not s or not enabled or not self.cfg["windows"] or self.cfg["focus"]:
            if climbing:
                b.drop(b.x, b.y)
                self.release()
            else:
                self.plan("idle")
            return
        edge = s.left if self.side < 0 else s.right
        if not climbing:
            b.x = edge + self.side * 104*b.scale
            if self.age >= self.limit:
                self.plan("idle")
            return
        b.support = None
        self.rate = self.cfg["speed"]/100
        b.x = edge + self.side * 20*b.scale
        meta = CLIPS[self.clip]
        b.y += meta["movement_per_cycle_px"]["y"] * b.scale * dt * self.rate * 1000 / meta["duration_ms"]
        if b.y <= s.y + 145*b.scale:
            b.x, b.y, b.support = edge - self.side*48*b.scale, s.y, s
            self.facing = -1
            self.plan("hang_edge", "pull_up", "balance", "idle")
        elif self.age >= self.limit:
            b.drop(b.x, b.y)
            self.release()

    @property
    def position(self):
        b = self.body
        if self.clip == "picked_up":
            return b.x, b.y - 109*b.scale
        if self.clip == "climb_up":
            return b.x, b.y - 96*b.scale
        if self.clip.startswith("scratch_wall"):
            return b.x - self.side*104*b.scale, b.y
        if self.clip == "cursor_pounce":
            return b.x, b.y - math.sin(math.pi*min(1, self.age/self.limit))*38*b.scale
        return b.x, b.y

    def tick(self, dt, mouse, still, idle):
        self.clock += dt
        self.age += dt
        b, c = self.body, self.cfg
        if self.clip == "picked_up":
            return
        if self.clip == "climb_up":
            self._wall_action(dt)
            return
        if not b.support:
            if self.clip not in ("jump_air", "fall") or (self.clip == "jump_air" and b.vy > 0):
                self.plan("fall")
            b.step(dt)
            if b.support:
                self.plan("land", "idle")
            return
        if not c["mouse"] and (self.chasing or self.clip in ("cursor_watch", "cursor_stalk")):
            self.chasing = False
            self.interest = b.vx = 0
            self.plan("idle")
        if c["focus"] != self.focus:
            self.focus = c["focus"]
            if self.focus:
                self.chasing = False
                self.queue.clear()
                b.vx = 0
                if self.clip not in ("sleep_loop", "loaf", "sit_idle"):
                    self.plan("idle")
            elif self.clip == "sleep_loop":
                self.wake()
        if self.clip.startswith("scratch_wall"):
            self._wall_action(dt)
            return
        distance = math.dist(mouse, (b.x, b.y - 88*b.scale))/b.scale
        abrupt = self.pointer and math.dist(mouse, self.pointer) > 140*b.scale
        self.pointer = mouse
        near = distance < c["radius"] and c["mouse"] and not self.focus
        self.interest = clamp(self.interest + dt*(1 if near else -.6), 0, 1)
        if self.moving:
            self._walk(dt, mouse)
            return
        if self.clip == "jump_start" and self.age >= self.limit:
            if self.destination in b.surfaces:
                b.jump(self.target, self.destination.y)
                self.advance_plan()
            else:
                self.plan("idle")
            return
        if self.clip == "slip" and self.age >= self.limit:
            b.drop(b.x, b.y + 1)
            self.release()
            return
        if self.clip == "sleep_loop" and not self.focus and idle < 2:
            self.wake()
            return
        if self.clip == "idle" and not self.focus and idle < c["rest"]*self.jitter:
            if abrupt and near and self.available("curious"):
                self.plan("curious", "idle")
                return
            if self.interruptible(30) and self._cursor(mouse, still, distance):
                return
        if self.age < self.limit or self.advance_plan():
            return
        if self.focus or idle >= c["rest"]*self.jitter:
            self._rest(idle >= c["sleep"]*self.jitter or (self.focus and self.resting))
        elif self.clip == "sit_idle":
            self.plan("stand_up", "idle")
        elif self.clip in ("loaf", "sleep_loop"):
            self.wake()
        elif self.clip in ("idle", "cursor_watch"):
            if not self._cursor(mouse, still, distance):
                self._choose(idle)
        else:
            self.plan("idle")
