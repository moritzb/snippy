"""Fenster „Über Snippy“ (Tray → Über Snippy): Version, Lizenz, verwendete Bibliotheken."""

import tomllib
from pathlib import Path

from PySide6 import __version__ as pyside_version
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMessageBox

from .i18n import t

# liegt neben dem Paket; scripts/build.py legt sie im gebauten Programm an dieselbe Stelle
PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def version() -> str:
    try:
        return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["version"]
    except (OSError, ValueError, KeyError):
        return "?"  # nur die Anzeige fehlt, Snippy läuft weiter


def about_box(icon: QIcon) -> QMessageBox:
    """Nicht modal, damit Aufnahmen per Hotkey weiter gehen, solange das Fenster offen ist."""
    box = QMessageBox(QMessageBox.NoIcon, t("Über Snippy"), "", QMessageBox.Ok)
    box.setWindowFlag(Qt.WindowStaysOnTopHint)
    box.setAttribute(Qt.WA_DeleteOnClose)
    box.setIconPixmap(icon.pixmap(64, 64))
    box.setTextFormat(Qt.RichText)
    box.setText(f"<h3>Snippy {version()}</h3>"
                + t("Schlankes Screenshot-Tool für Windows: markieren, beschriften, anheften, Text erkennen.")
                + "<br><br>" + t("MIT-Lizenz")
                + "<br>" + t("Mit Qt für Python (PySide6 {version}, LGPLv3)").format(version=pyside_version))
    return box
