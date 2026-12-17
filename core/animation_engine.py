"""Timeline WebP indipendente dal timer Qt. Il manifest è la fonte dei tempi."""
import json
import logging
from array import array
from bisect import bisect_right
from collections import OrderedDict
from itertools import accumulate
from pathlib import Path

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

ROOT = Path(__file__).resolve().parents[1]
CLIPS = {a["id"]: a for a in json.loads((ROOT / "manifest.json").read_text("utf-8"))["animations"]}
FALLBACK = {"sleep_loop": "loaf", "run_left": "walk_left", "run_right": "walk_right",
            "picked_up": "fall", "purring": "sit_idle", "scratch_wall_left": "scratch_screen",
            "scratch_wall_right": "scratch_screen", "hang_edge": "climb_up"}


def ginger(rgba):
    """Porta il lilla, anche nelle ombre, sull'arancione. Contorno, orecchie e petto restano."""
    px = array("B", rgba)
    for i in range(0, len(px), 4):
        r, g, b = px[i], px[i + 1], px[i + 2]
        if px[i + 3] < 16:
            continue
        cool = b - r if b - r < b - g else b - g
        peak = r if r > g and r > b else g if g > b else b
        if cool < 12 or peak < 70:
            continue
        shade = (peak - 70) / 16
        if shade > 1:
            shade = 1
        weight = shade if cool >= 22 else shade * (cool - 12) / 10
        tone = (peak - 70) / 110
        if tone > 1:
            tone = 1
        px[i] = round(r + (150 + 70 * tone - r) * weight)
        px[i + 1] = round(g + (62 + 90 * tone - g) * weight)
        px[i + 2] = round(b + (18 + 40 * tone - b) * weight)
    return px.tobytes()


class AnimationEngine:
    def __init__(self):
        self.clips = CLIPS
        self.missing = {k for k, a in CLIPS.items() if not (ROOT / a["file"]).is_file()}
        self.cache = OrderedDict()
        self.source = None
        self.source_key = None
        self.play("idle")

    @property
    def cached_frames(self):
        return len(self.cache)

    def play(self, key, mirror=False, phase=0.0):
        if key not in CLIPS:
            self.missing.add(key)
        candidates = (key, FALLBACK.get(key), "idle", "sit_idle", *CLIPS)
        for candidate in candidates:
            if candidate not in CLIPS or candidate in self.missing:
                continue
            try:
                self._load(candidate, 0)
            except (OSError, ValueError, EOFError):
                logging.getLogger(__name__).exception("Animazione non leggibile: %s", candidate)
                self.missing.add(candidate)
                continue
            self.key, self.mirror = candidate, mirror
            self.clip = CLIPS[candidate]
            self.ends = list(accumulate(self.clip["frame_durations_ms"]))
            self.elapsed = self.ends[-1] * phase
            self._rendered = None
            self.advance(0)
            return
        raise RuntimeError("Nessuna animazione leggibile")

    def _load(self, key, index):
        slot = key, index
        if slot in self.cache:
            self.cache.move_to_end(slot)
            return self.cache[slot]
        if self.source_key != key:
            if self.source is not None:
                self.source.close()
            self.source_key = None
            a = CLIPS[key]
            self.source = Image.open(ROOT / a["file"])
            if self.source.n_frames != a["frame_count"] or self.source.size != (256, 256):
                self.source.close()
                raise ValueError("Formato incompatibile")
            self.source_key = key
        self.source.seek(index)
        rgba = ginger(self.source.convert("RGBA").tobytes())
        self.cache[slot] = QImage(rgba, 256, 256, QImage.Format.Format_RGBA8888).copy()
        if len(self.cache) > 224:
            self.cache.popitem(last=False)
        return self.cache[slot]

    def advance(self, seconds, speed=1.0):
        self.elapsed += seconds * speed * 1000
        if self.clip["loop"]:
            self.elapsed %= self.ends[-1]
        self.index = min(bisect_right(self.ends, self.elapsed), len(self.ends) - 1)

    @property
    def anchor(self):
        a = self.clip
        if "frame_anchors" in a:
            x, y = a["frame_anchors"][self.index]
        else:
            x, y = a["anchor"]["x"], a["anchor"]["y"]
        return (256 - x if self.mirror else x), y

    def frame(self):
        if self._rendered != self.index:
            try:
                frame = self._load(self.key, self.index)
            except (OSError, ValueError, EOFError):
                logging.getLogger(__name__).exception("Fotogramma non leggibile: %s", self.key)
                self.missing.add(self.key)
                self.play(self.key, self.mirror)
                return self.frame()
            self._image = frame.flipped(Qt.Orientation.Horizontal) if self.mirror else frame
            self._rendered = self.index
        return self._image
