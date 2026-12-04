"""Baut dist/Snippy.exe (eine Datei, ohne Python auf dem Zielrechner) und daraus dist/Snippy-Setup-<version>.exe.

Aufruf: python scripts/build.py   (braucht pip install -e ".[build]" und Inno Setup 6 für den Installer)
Zwischendateien landen außerhalb des Projektordners unter %LOCALAPPDATA%\\snippy\\build.
"""

import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import PyInstaller.__main__
from PySide6.QtGui import QGuiApplication

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from snippy.app import tray_icon

WORK = Path(os.environ["LOCALAPPDATA"]) / "snippy" / "build"
WORK.mkdir(parents=True, exist_ok=True)
DIST = ROOT / "dist"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
# Inno Setup: per winget für den Benutzer installiert, als Programm für alle oder im PATH (z. B. auf GitHub Actions)
ISCC_PLACES = (Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Inno Setup 6" / "ISCC.exe",
               Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6" / "ISCC.exe")

app = QGuiApplication([])
icon = WORK / "snippy.ico"  # dasselbe Icon wie im Tray, damit die .exe im Explorer erkennbar ist
if not tray_icon(256).pixmap(256, 256).save(str(icon)):
    sys.exit("Icon konnte nicht geschrieben werden")

PyInstaller.__main__.run([
    str(ROOT / "snippy" / "__main__.py"),
    "--name", "Snippy",
    "--onefile",
    "--windowed",  # kein Konsolenfenster
    "--noconfirm",
    "--clean",
    "--icon", str(icon),
    "--paths", str(ROOT),
    "--add-data", f"{ROOT / 'pyproject.toml'};.",  # Version für „Über Snippy“, liegt dort wie im Quellordner
    "--distpath", str(DIST),
    "--workpath", str(WORK),
    "--specpath", str(WORK),
])
print("Fertig:", DIST / "Snippy.exe")

iscc = next((str(p) for p in ISCC_PLACES if p.is_file()), None) or shutil.which("ISCC")
if iscc is None:
    sys.exit("Inno Setup 6 nicht gefunden: winget install JRSoftware.InnoSetup --scope user")
subprocess.run([iscc, "/Q", f"/DAppVersion={VERSION}", f"/DSourceExe={DIST / 'Snippy.exe'}", f"/DIconFile={icon}",
                f"/O{DIST}", str(ROOT / "installer" / "snippy.iss")], check=True)
print("Fertig:", DIST / f"Snippy-Setup-{VERSION}.exe")
