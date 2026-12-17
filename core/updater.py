"""Controllo della versione pubblicata. Nessun download senza conferma."""
import json
import os
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "config" / "release.json"
KEEP = {"main.py", "requirements.txt", "manifest.json", "README.md", "avvia.ps1", "build.ps1",
        "DesktopPet.ico", "config", "core", "ui", "windows", "animations"}
HOSTS = {"api.github.com", "github.com", "codeload.github.com", "objects.githubusercontent.com",
         "release-assets.githubusercontent.com"}


def version():
    return json.loads(RELEASE.read_text(encoding="utf-8"))["version"]


def repository():
    name = json.loads(RELEASE.read_text(encoding="utf-8")).get("repository", "")
    if not name:
        return ""
    parts = name.split("/")
    if len(parts) != 2 or not all(part and part.replace("-", "").replace("_", "").replace(".", "").isalnum() for part in parts):
        raise ValueError("Repository non valido")
    return name


def numbers(value):
    found = []
    current = ""
    for char in value:
        if char.isdigit():
            current += char
        elif current:
            found.append(int(current))
            current = ""
    if current:
        found.append(int(current))
    return tuple(found[:3] or [0])


def newer(remote, local):
    return numbers(remote) > numbers(local)


def _open(url, opener, timeout):
    host = urlparse(url).hostname
    if urlparse(url).scheme != "https" or host not in HOSTS:
        raise ValueError("Indirizzo di aggiornamento non ammesso")
    request = urllib.request.Request(url, headers={"User-Agent": "DesktopPet", "Accept": "application/vnd.github+json"})
    response = opener(request, timeout=timeout)
    final = urlparse(response.geturl()).hostname
    if final not in HOSTS:
        response.close()
        raise ValueError("Reindirizzamento non ammesso")
    return response


def latest(opener=urllib.request.urlopen, timeout=8):
    name = repository()
    if not name:
        return None
    with _open(f"https://api.github.com/repos/{name}/releases/latest", opener, timeout) as response:
        payload = json.load(response)
    remote = str(payload.get("tag_name", "")).lstrip("vV")
    if not remote or not newer(remote, version()):
        return None
    exe = next((item["browser_download_url"] for item in payload.get("assets", [])
                if item.get("name") == "DesktopPet.exe"), None)
    return {"version": remote, "notes": payload.get("body") or "", "exe": exe, "zip": payload.get("zipball_url")}


def _download(url, opener, timeout):
    with _open(url, opener, timeout) as response:
        return response.read()


def _safe_members(archive, destination):
    for member in archive.infolist():
        target = (destination / member.filename).resolve()
        if target.is_relative_to(destination.resolve()) and not member.is_dir():
            yield member, target


def apply_source(info, opener=urllib.request.urlopen, timeout=60):
    payload = _download(info["zip"], opener, timeout)
    with tempfile.TemporaryDirectory() as temporary:
        archive_path = Path(temporary) / "update.zip"
        archive_path.write_bytes(payload)
        with zipfile.ZipFile(archive_path) as archive:
            for member in archive.infolist():
                target = (Path(temporary) / member.filename).resolve()
                if not target.is_relative_to(Path(temporary).resolve()):
                    raise ValueError("Archivio di aggiornamento non valido")
                if not member.is_dir():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(member))
        source = next(path for path in Path(temporary).iterdir() if path.is_dir() and path.name != "update.zip")
        for name in KEEP:
            origin = source / name
            if origin.exists():
                target = ROOT / name
                if origin.is_dir():
                    shutil.copytree(origin, target, dirs_exist_ok=True)
                else:
                    shutil.copy2(origin, target)


def stage_executable(info, opener=urllib.request.urlopen, timeout=120):
    if not info.get("exe") or not getattr(sys, "frozen", False):
        raise ValueError("Aggiornamento dell'eseguibile non disponibile")
    payload = _download(info["exe"], opener, timeout)
    current = Path(sys.executable)
    pending = current.with_name("DesktopPet-update.exe")
    pending.write_bytes(payload)
    command = (
        f"Wait-Process -Id {os.getpid()}; "
        f"Move-Item -LiteralPath '{pending}' -Destination '{current}' -Force; "
        f"Start-Process -LiteralPath '{current}'"
    )
    os.spawnv(os.P_NOWAIT, os.environ.get("SystemRoot", r"C:\Windows") + r"\System32\WindowsPowerShell\v1.0\powershell.exe",
              ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", command])
