# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

root = Path(SPECPATH)
data = [
    ("manifest.json", "."),
    ("config/defaults.json", "config"),
    ("config/release.json", "config"),
    ("DesktopPet.ico", "."),
]
data.extend((str(path), str(path.parent.relative_to(root))) for path in (root / "animations").rglob("*.webp"))
a = Analysis(
    ["main.py"], pathex=[str(root)], binaries=[], datas=data,
    hiddenimports=["PIL.WebPImagePlugin"],
    excludes=["unittest", "tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [], name="DesktopPet",
    console=False, icon=str(root / "DesktopPet.ico"), uac_admin=False,
)
