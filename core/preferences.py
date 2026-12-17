import json
import logging
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from core.personality import DEFAULTS, LIMITS, PROFILES

DATA_DIR = Path(os.getenv("APPDATA") or Path.home() / "AppData" / "Roaming") / "DesktopPet"
_log = logging.getLogger(__name__)


def _validated(raw: object) -> dict:
    cfg = DEFAULTS.copy()
    if not isinstance(raw, dict):
        _log.warning("Formato delle preferenze non valido.")
        return cfg

    invalid = False
    for key, value in raw.items():
        if key not in DEFAULTS or type(value) is not type(DEFAULTS[key]):
            invalid = True
            continue
        if key in LIMITS:
            low, high = LIMITS[key]
            invalid |= not low <= value <= high
            value = max(low, min(high, value))
        elif key == "personality" and value not in PROFILES:
            invalid = True
            continue
        elif key == "name":
            value = value.strip()
            if not value or not value.isprintable():
                invalid = True
                continue
        cfg[key] = value
    if invalid:
        _log.warning("Alcune preferenze non valide sono state ignorate o corrette.")
    return cfg


def load(folder: Path = DATA_DIR) -> dict:
    try:
        raw = json.loads((folder / "settings.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return DEFAULTS.copy()
    except (OSError, ValueError, RecursionError):
        _log.warning("Preferenze illeggibili: uso i valori predefiniti.")
        return DEFAULTS.copy()
    return _validated(raw)


def save(cfg: dict, folder: Path = DATA_DIR) -> None:
    data = _validated(cfg)
    folder.mkdir(parents=True, exist_ok=True)
    pending = None
    try:
        with NamedTemporaryFile("w", encoding="utf-8", dir=folder, delete=False) as tmp:
            pending = Path(tmp.name)
            json.dump(data, tmp, ensure_ascii=False, indent=2)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(pending, folder / "settings.json")
        pending = None
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


def set_startup(enabled: bool) -> None:
    """Call only in response to an explicit user choice, never on load/save."""
    if type(enabled) is not bool:
        raise TypeError("enabled must be a boolean")
    import winreg

    _update_run_key(winreg, enabled)


def _update_run_key(reg, enabled: bool) -> None:
    run = r"Software\Microsoft\Windows\CurrentVersion\Run"
    with reg.OpenKey(reg.HKEY_CURRENT_USER, run, 0, reg.KEY_SET_VALUE) as key:
        if not enabled:
            try:
                reg.DeleteValue(key, "DesktopPet")
            except FileNotFoundError:
                return  # Already disabled.
            return

        exe = Path(sys.executable)
        if getattr(sys, "frozen", False):
            command = f'"{exe}"'
        else:
            main = Path(__file__).resolve().parents[1] / "main.py"
            command = f'"{exe.with_name("pythonw.exe")}" "{main}"'
        reg.SetValueEx(key, "DesktopPet", 0, reg.REG_SZ, command)
