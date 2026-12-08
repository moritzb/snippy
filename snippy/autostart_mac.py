"""Bei der Anmeldung starten (macOS): LaunchAgent in ~/Library/LaunchAgents, nur für diesen Benutzer.

macOS lädt die Datei bei der nächsten Anmeldung von selbst; ab macOS 13 meldet es das als „Hintergrundobjekt“.
"""

import plistlib
import sys
from pathlib import Path

LABEL = "io.github.snippy"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def command() -> list[str]:
    if getattr(sys, "frozen", False):  # als Snippy.app gebaut: das Programm in der App selbst starten
        return [sys.executable]
    return [sys.executable, "-m", "snippy"]


def is_enabled() -> bool:
    return PLIST.exists()


def set_enabled(on: bool):
    """Wirft OSError, wenn die Datei nicht geschrieben oder gelöscht werden kann."""
    if on:
        PLIST.parent.mkdir(parents=True, exist_ok=True)
        PLIST.write_bytes(plistlib.dumps({"Label": LABEL, "ProgramArguments": command(), "RunAtLoad": True}))
    else:
        PLIST.unlink(missing_ok=True)
