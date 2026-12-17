"""Desktop Pet per Windows. Input: manifest e WebP. Output: overlay e preferenze locali."""
import argparse
import ctypes as ct
import json
import logging
import os
import subprocess
import sys
import time
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QMessageBox

from core import preferences
from core.animation_engine import AnimationEngine
from core.audio import Audio
from core.behavior_engine import Behavior
from core.personality import DEFAULTS
from core import updater
from core.physics_engine import Body
from ui.settings_window import SettingsWindow
from ui.system_tray import Tray
from windows.desktop_overlay import Overlay, enable_dpi
from windows.monitor_manager import screens
from windows.mouse_tracker import MouseTracker
from windows.window_tracker import fullscreen, surfaces

log = logging.getLogger("DesktopPet")


def memory_mb():
    # PROCESS_MEMORY_COUNTERS: two DWORDs followed by eight SIZE_T values.
    buf = (ct.c_size_t * 9)()
    buf[0] = ct.sizeof(buf)
    if ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(-1), ct.byref(buf), ct.sizeof(buf)):
        return buf[2] / 1048576
    return 0


class PetApp:
    def __init__(self, app, cfg, folder):
        self.app, self.cfg, self.folder = app, cfg, folder
        self.hidden = self.paused = self.suspended = False
        self.panel = None
        self.animation = AnimationEngine()
        self.audio = Audio()
        self.mouse = MouseTracker()
        self.body = Body(screens(cfg["multi"]), cfg["size"]/100)
        self.pet = Behavior(self.body, cfg)
        self.overlay = Overlay(self.on_mouse)
        icon = QIcon(QPixmap.fromImage(self.animation.frame()))
        app.setWindowIcon(icon)
        self.tray = Tray(icon, self.command)
        self.overlay.configure(cfg["topmost"], cfg["passthrough"])
        self.tray.sync(cfg, False, False)
        self.serial = -1
        self.last_draw = None
        self.last_time = self.measured = time.monotonic()
        self.frames = self.fps = 0
        self.writer = QTimer(singleShot=True)
        self.writer.timeout.connect(self.save)
        self.scene = QTimer()
        self.scene.timeout.connect(self.scan)
        self.timer = QTimer()
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.scan()
        self.tick()

    def save(self):
        self.writer.stop()
        try:
            preferences.save(self.cfg, self.folder)
        except OSError:
            log.exception("Salvataggio preferenze")
            self.tray.showMessage("Desktop Pet", "Impossibile salvare le preferenze in AppData.")

    def change(self, patch):
        if "startup" in patch and patch["startup"] != self.cfg["startup"]:
            try:
                preferences.set_startup(patch["startup"])
            except OSError:
                log.exception("Avvio automatico")
                self.tray.showMessage("Desktop Pet", "Avvio automatico non modificato.")
                if self.panel:
                    self.panel.sync()
                return
        self.cfg.update(patch)
        self.writer.start(300)
        self.body.size = self.cfg["size"]/100
        if patch.keys() & {"topmost", "passthrough"}:
            self.mouse.cancel(self.pet)
            self.overlay.configure(self.cfg["topmost"], self.cfg["passthrough"])
        if patch.keys() & {"audio", "meow", "purr", "focus", "volume"}:
            self.audio.stop()
        self.tray.sync(self.cfg, self.hidden, self.paused)
        self.scan()

    def command(self, key):
        if key == "exit":
            self.app.quit()
            return
        if key == "settings":
            if not self.panel:
                self.panel = SettingsWindow(self.cfg, self.change, self.animation.frame, self.diagnostics)
            self.panel.showNormal()
            self.panel.raise_()
            self.panel.activateWindow()
            return
        if key == "focus":
            self.change({"focus": not self.cfg["focus"]})
            if self.panel:
                self.panel.sync()
        elif key == "hide":
            self.hidden = not self.hidden
        elif key == "pause":
            self.paused = not self.paused
        elif key in ("restart", "recall"):
            self.hidden = self.paused = False
            self.mouse.cancel(self.pet)
            self.body = Body(screens(self.cfg["multi"]), self.cfg["size"]/100)
            self.pet = Behavior(self.body, self.cfg)
            self.serial = -1
            if key == "recall":
                (x, y), _, _ = self.mouse.sample(time.monotonic(), self.pet)
                self.body.drop(x + 90*self.body.scale, y + 50*self.body.scale)
                self.pet.release()
        elif key == "pet":
            self.pet.touch(True)
        elif key == "play" and self.body.support and not self.cfg["focus"]:
            self.pet.plan("cursor_watch", "cursor_stalk", "cursor_pounce", "idle")
        self.tray.sync(self.cfg, self.hidden, self.paused)
        self.scan()

    def on_mouse(self, kind, x, y):
        if kind == "right":
            self.tray.popup()
        elif not (self.paused or self.hidden or self.suspended):
            self.mouse.event(kind, x, y, time.monotonic(), self.pet)

    def scan(self):
        try:
            self.suspended = self.cfg["fullscreen"] and fullscreen()
            sleeping = self.pet.clip == "sleep_loop"
            slow = self.cfg["eco"] or sleeping or self.cfg["focus"]
            blocked = self.hidden or self.suspended or self.paused
            if not blocked:
                displays = screens(self.cfg["multi"])
                edges = surfaces(displays, self.body.size) if self.cfg["windows"] else []
                self.body.refresh(displays, edges)
            anchored = (self.body.support and self.body.support.owner > 0) or self.pet.clip == "climb_up"
            interval = 800 if blocked else (90 if anchored else (950 if slow else 380))
            self.scene.start(interval)
        except OSError:
            log.exception("Desktop temporaneamente non disponibile")
            self.suspended = True
            self.scene.start(2000)
        if self.hidden or self.suspended or self.paused:
            self.timer.stop()
            self.mouse.cancel(self.pet)
            self.audio.stop()
            self.fps = 0
            if self.hidden or self.suspended:
                self.overlay.hide()
                self.last_draw = None
            elif self.last_draw is None:
                self.render()
        elif not self.timer.isActive():
            self.last_time = time.monotonic()
            self.timer.start(16)

    def tick(self):
        if self.paused or self.hidden or self.suspended:
            return
        now = time.monotonic()
        dt, self.last_time = min(.2, now - self.last_time), now
        try:
            mouse, still, idle = self.mouse.sample(now, self.pet)
            self.pet.tick(dt, mouse, still, idle)
            if self.serial != self.pet.serial:
                self.serial = self.pet.serial
                self.animation.play(self.pet.clip, self.pet.mirrored)
                self.audio.play(self.pet.clip, self.cfg)
            else:
                self.animation.advance(dt, self.pet.rate)
            self.render()
        except OSError:
            log.exception("Desktop non accessibile")
            self.suspended = True
            self.timer.stop()
            self.mouse.cancel(self.pet)
            self.audio.stop()
            self.overlay.hide()
            self.last_draw = None
            self.scene.start(2000)
            return
        active = self.pet.moving or not self.body.support or self.pet.clip == "cursor_pounce"
        interval = 16 if active else 40
        if self.cfg["eco"]:
            interval = 33 if active else 65
        if self.pet.clip == "sleep_loop":
            interval = 125
        elif self.cfg["focus"] and not active:
            interval = 80
        if self.timer.interval() != interval:
            self.timer.setInterval(interval)
        if now - self.measured >= 1:
            self.fps = self.frames / (now - self.measured)
            self.frames, self.measured = 0, now

    def render(self):
        x, y = self.pet.position
        ax, ay = self.animation.anchor
        z = self.body.scale
        image = self.animation.frame()
        bounds = round(x-ax*z), round(y-ay*z), round(256*z)
        key = image.cacheKey(), bounds
        if self.last_draw != key:
            self.overlay.draw(image, *bounds)
            self.last_draw = key
            self.frames += 1

    def diagnostics(self):
        state = "In pausa" if self.paused or self.suspended else self.pet.state
        return {"Stato": state, "Animazione": self.animation.key,
                "FPS": f"{self.fps:.1f}", "Memoria": f"{memory_mb():.1f} MiB",
                "Posizione": f"{self.body.x:.0f}, {self.body.y:.0f}",
                "Asset mancanti": ", ".join(sorted(self.animation.missing)) or "Nessuno"}

    def close(self):
        self.timer.stop()
        self.scene.stop()
        if self.writer.isActive():
            self.save()
        self.audio.stop()
        self.tray.hide()
        if self.panel:
            self.panel.hide()
        self.overlay.close()


def offer_update():
    """Prima attività dell'avvio. Un errore di rete non impedisce di usare il gatto."""
    try:
        info = updater.latest()
    except (OSError, ValueError, KeyError, json.JSONDecodeError, TimeoutError):
        log.exception("Controllo versione non riuscito")
        return True
    if not info:
        return True
    notes = f"\n\n{info['notes']}" if info["notes"] else ""
    choice = QMessageBox.question(
        None, "Desktop Pet",
        f"È disponibile la versione {info['version']}. I file del programma verranno sostituiti; "
        f"le preferenze restano in AppData. Se l'elenco dei componenti è cambiato, "
        f"PySide6 e Pillow verranno scaricati di nuovo.{notes}\n\nAggiornare ora?",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
    )
    if choice != QMessageBox.StandardButton.Yes:
        return True
    try:
        if getattr(sys, "frozen", False):
            updater.stage_executable(info)
            QMessageBox.information(None, "Desktop Pet", "L'aggiornamento viene applicato alla chiusura.")
            return False
        updater.apply_source(info)
        requirements = updater.ROOT / "requirements.txt"
        if requirements.exists():
            QMessageBox.information(None, "Desktop Pet", "Controllo i componenti indicati in requirements.txt.")
            subprocess.check_call([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                                   "--only-binary=:all:", "-r", str(requirements)])
        os.execv(sys.executable, [sys.executable, *sys.argv])
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        log.exception("Aggiornamento non applicato")
        QMessageBox.warning(None, "Desktop Pet", f"Aggiornamento non applicato.\n{error}")
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke-test", action="store_true")
    args = parser.parse_args()
    enable_dpi()
    app = QApplication(["DesktopPet"])
    app.setQuitOnLastWindowClosed(False)
    folder = preferences.DATA_DIR
    if args.smoke_test:
        folder = folder / "Smoke"
    folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, handlers=[RotatingFileHandler(
        folder / "pet.log", maxBytes=512000, backupCount=3, encoding="utf-8")],
        format="%(asctime)s %(levelname)s %(message)s")

    def fatal(kind, error, trace):
        log.critical("Errore applicazione", exc_info=(kind, error, trace))
        if not args.smoke_test:
            QMessageBox.critical(None, "Desktop Pet", "Errore inatteso. Consulta il log in %APPDATA%\\DesktopPet.")
        app.exit(1)

    sys.excepthook = fatal
    if not args.smoke_test and not offer_update():
        return 0
    cfg = DEFAULTS | {"passthrough": True, "fullscreen": False} if args.smoke_test else preferences.load()
    pet = PetApp(app, cfg, folder)
    app.aboutToQuit.connect(pet.close)
    if args.smoke_test:
        start = time.process_time()

        def finish():
            summary = pet.diagnostics() | {"frozen": bool(getattr(sys, "frozen", False)),
                "cpu_seconds": round(time.process_time() - start, 3), "monitors": len(pet.body.screens),
                "tray": pet.tray.isVisible(), "overlay": bool(pet.overlay.hwnd)}
            (folder / "smoke.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
            ok = pet.fps > 0 and not pet.animation.missing and summary["tray"] and summary["overlay"]
            app.exit(0 if ok else 2)

        QTimer.singleShot(1500, lambda: pet.command("pause"))
        QTimer.singleShot(1800, lambda: pet.command("pause"))
        QTimer.singleShot(2500, lambda: pet.command("restart"))
        QTimer.singleShot(6000, finish)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
