"""Sintesi PCM locale e riproduzione asincrona su Windows."""

import ctypes
import io
import wave
import winsound
from array import array
from functools import lru_cache
from math import pi, sin, tau
from random import Random
from threading import Lock

_RATE = 16000
_FLAGS = winsound.SND_MEMORY | winsound.SND_ASYNC | winsound.SND_NODEFAULT
_SWITCH = {"meow": "meow", "purring": "purr"}
_play_sound = ctypes.WinDLL("winmm").PlaySoundW
_play_sound.argtypes = (ctypes.c_char_p, ctypes.c_void_p, ctypes.c_uint)
_play_sound.restype = ctypes.c_int

# WinMM conserva il puntatore anche dopo il ritorno, oltre la vita della cache.
_playing: bytes | None = None
_lock = Lock()


@lru_cache(maxsize=8)
def _wave(clip: str, volume: int) -> bytes:
    meow = clip == "meow"
    count = int(_RATE * (0.78 if meow else 1.8))
    pcm = array("h")
    phase = noise = 0.0
    rng = Random(7)
    gain = 18000 * volume / 100
    for i in range(count):
        t = i / _RATE
        x = i / (count - 1)
        if meow:
            # Attacco nasale, vocale aperta e discesa con lieve vibrato.
            vowel = sin(pi * x ** 0.7)
            pitch = 435 + 250 * vowel - 125 * x + 9 * sin(tau * 6 * t)
            phase += tau * pitch / _RATE
            tone = sin(phase) + 0.42 * vowel * sin(2 * phase) + 0.16 * sin(3 * phase)
            sample = vowel * tone
        else:
            # Impulsi laringei a circa 25 Hz con respiro e fruscio filtrato.
            breath = sin(tau * 0.8 * t)
            phase += tau * (25 + 1.2 * breath) / _RATE
            pulse = (0.5 + 0.5 * sin(phase)) ** 2
            noise = 0.9 * noise + 0.1 * rng.uniform(-1, 1)
            tone = 0.55 * sin(4 * phase) + 0.23 * sin(5 * phase) + noise
            fade = min(1.0, 10 * x, 8 * (1 - x))
            sample = fade * (0.75 + 0.2 * breath) * (0.3 + 0.7 * pulse) * tone
        pcm.append(int(gain * sample))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setparams((1, 2, _RATE, count, "NONE", ""))
        wav.writeframes(pcm.tobytes())
    return buf.getvalue()


class Audio:
    def play(self, clip: str, cfg: dict) -> None:
        global _playing
        volume = cfg.get("volume", 25)
        if cfg.get("focus") or not cfg.get("audio") or not isinstance(volume, int) or volume <= 0:
            self.stop()
            return
        if clip not in _SWITCH or not cfg.get(_SWITCH[clip], True):
            return
        data = _wave(clip, min(100, volume))
        with _lock:
            if _play_sound(data, None, _FLAGS):
                _playing = data

    def stop(self) -> None:
        global _playing
        with _lock:
            if _playing is not None and _play_sound(None, None, 0):
                _playing = None
