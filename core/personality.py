import json
from pathlib import Path

DEFAULTS = json.loads((Path(__file__).resolve().parents[1] / "config/defaults.json").read_text("utf-8"))
TRAITS = ("energy", "curiosity", "affection", "frequency", "sleepiness", "mischief", "speed")
PROFILES = {
    "Pigro": dict(zip(TRAITS, (18, 30, 68, 20, 95, 12, 65))),
    "Curioso": {k: DEFAULTS[k] for k in TRAITS},
    "Giocherellone": dict(zip(TRAITS, (95, 80, 85, 90, 20, 40, 135))),
    "Dispettoso": dict(zip(TRAITS, (75, 65, 35, 80, 30, 95, 115))),
}

LIMITS = {
    **{k: (0, 100) for k in (*TRAITS, "volume", "chase_chance")},
    "size": (30, 170), "speed": (40, 200), "radius": (80, 1600), "cooldown": (3, 180),
    **{k: (1, 3600) for k in ("watch", "approach", "attention", "rest", "sleep")},
}
