"""Baut Snippy ohne Python auf dem Zielrechner.

Windows: dist/Snippy.exe (eine Datei) und daraus dist/Snippy-Setup-<version>.exe (braucht Inno Setup 6).
macOS:   dist/Snippy.app und daraus dist/Snippy-<version>-macOS.dmg (nur Apple Silicon, ad hoc signiert).

Aufruf: python scripts/build.py   (braucht pip install -e ".[build]")
Zwischendateien landen außerhalb des Projektordners: %LOCALAPPDATA%\\snippy\\build bzw. ~/Library/Caches/snippy/build.
"""

import os
import plistlib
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

MAC = sys.platform == "darwin"
CACHE = Path.home() / "Library" / "Caches" if MAC else Path(os.environ["LOCALAPPDATA"])
WORK = CACHE / "snippy" / "build"
WORK.mkdir(parents=True, exist_ok=True)
DIST = ROOT / "dist"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
# Inno Setup: per winget für den Benutzer installiert, als Programm für alle oder im PATH (z. B. auf GitHub Actions)
ISCC_PLACES = (Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
               Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6" / "ISCC.exe")


def save_icon(path: Path, size: int):
    if not tray_icon(size).pixmap(size, size).save(str(path)):
        sys.exit(f"Icon konnte nicht geschrieben werden: {path}")


def mac_icon() -> Path:
    """Dasselbe Bild wie in der Menüleiste, als .icns aus allen Größen, die macOS erwartet (iconutil ist dabei)."""
    iconset = WORK / "snippy.iconset"
    shutil.rmtree(iconset, ignore_errors=True)
    iconset.mkdir()
    for size in (16, 32, 128, 256, 512):
        save_icon(iconset / f"icon_{size}x{size}.png", size)
        save_icon(iconset / f"icon_{size}x{size}@2x.png", size * 2)
    icon = WORK / "snippy.icns"
    subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(icon)], check=True)
    return icon


def build_mac(icon: Path):
    app = DIST / "Snippy.app"
    PyInstaller.__main__.run([
        *COMMON, "--icon", str(icon),
        "--onedir",  # eine .app ist schon ein Ordner; --onefile ist dafür bei PyInstaller veraltet
        "--osx-bundle-identifier", "io.github.snippy",
    ])
    # Nur Menüleiste, kein Dock-Symbol; Version für den Finder
    plist = app / "Contents" / "Info.plist"
    info = plistlib.loads(plist.read_bytes())
    info.update(LSUIElement=True, CFBundleShortVersionString=VERSION, CFBundleVersion=VERSION)
    plist.write_bytes(plistlib.dumps(info))
    # Info.plist gehört zur Signatur: neu ad hoc signieren (ohne Apple-Konto), sonst startet die App am Mac nicht
    subprocess.run(["codesign", "--force", "--sign", "-", str(app)], check=True)
    subprocess.run(["codesign", "--verify", "--strict", str(app)], check=True)
    print("Fertig:", app)

    # DMG mit Verknüpfung auf „Programme“, zum Hineinziehen
    stage = WORK / "dmg"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir()
    shutil.copytree(app, stage / app.name, symlinks=True)  # Symlinks im Bundle erhalten, sonst bricht die Signatur
    (stage / "Applications").symlink_to("/Applications")
    dmg = DIST / f"Snippy-{VERSION}-macOS.dmg"
    subprocess.run(["hdiutil", "create", "-volname", "Snippy", "-srcfolder", str(stage), "-format", "UDZO", "-ov",
                    str(dmg)], check=True)
    print("Fertig:", dmg)


def build_windows(icon: Path):
    PyInstaller.__main__.run([*COMMON, "--icon", str(icon), "--onefile"])
    print("Fertig:", DIST / "Snippy.exe")

    iscc = next((str(p) for p in ISCC_PLACES if p.is_file()), None) or shutil.which("ISCC")
    if iscc is None:
        sys.exit("Inno Setup 6 nicht gefunden: winget install JRSoftware.InnoSetup --scope user")
    subprocess.run([iscc, "/Q", f"/DAppVersion={VERSION}", f"/DSourceExe={DIST / 'Snippy.exe'}", f"/DIconFile={icon}",
                    f"/O{DIST}", str(ROOT / "installer" / "snippy.iss")], check=True)
    print("Fertig:", DIST / f"Snippy-Setup-{VERSION}.exe")


COMMON = [
    str(ROOT / "snippy" / "__main__.py"),
    "--name", "Snippy",
    "--windowed",  # kein Konsolenfenster; am Mac eine .app
    "--noconfirm",
    "--clean",
    "--paths", str(ROOT),
    "--add-data", f"{ROOT / 'pyproject.toml'}{os.pathsep}.",  # Version für „Über Snippy“, liegt dort wie im Quellordner
    "--distpath", str(DIST),
    "--workpath", str(WORK),
    "--specpath", str(WORK),
]

app = QGuiApplication([])
if MAC:
    build_mac(mac_icon())
else:
    ico = WORK / "snippy.ico"  # dasselbe Icon wie im Tray, damit die .exe im Explorer erkennbar ist
    save_icon(ico, 256)
    build_windows(ico)
