"""Logdatei für die Fehlersuche: Fehler, Warnungen und eine Startzeile. Nie Bildinhalte oder erkannten Text.

Windows: %LOCALAPPDATA%\\Snippy\\logs\\snippy.log, Mac: ~/Library/Logs/Snippy/snippy.log (Tray → Log-Ordner öffnen).
"""

import logging
import os
import platform
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6 import __version__ as pyside_version
from PySide6.QtCore import QtMsgType, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication

LOG_DIR = (Path.home() / "Library" / "Logs" / "Snippy" if sys.platform == "darwin"
           else Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Snippy" / "logs")
LOG_FILE = LOG_DIR / "snippy.log"
log = logging.getLogger("snippy")
_QT_LEVELS = {QtMsgType.QtWarningMsg: logging.WARNING, QtMsgType.QtCriticalMsg: logging.ERROR,
              QtMsgType.QtFatalMsg: logging.CRITICAL}


def setup(version: str):
    """Einmal beim Start. Klappt die Datei nicht, läuft Snippy trotzdem, nur ohne Log."""
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(LOG_FILE, maxBytes=500_000, backupCount=2, encoding="utf-8")
    except OSError:
        return
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(logging.WARNING)
    log.setLevel(logging.INFO)  # Snippys eigene Infos (Start, Texterkennung bereit), von Bibliotheken nur Warnungen
    # Fehler in Qt-Slots landen sonst nur auf stderr, und das gibt es im gebauten Programm nicht
    previous = sys.excepthook

    def excepthook(*exc):
        log.critical("Unbehandelter Fehler", exc_info=exc)
        previous(*exc)  # beim Start aus dem Terminal weiter sichtbar

    sys.excepthook = excepthook
    qInstallMessageHandler(_qt_message)
    screens = ", ".join(f"{s.size().width()}x{s.size().height()}@{s.devicePixelRatio():g}"
                        for s in QGuiApplication.screens())
    log.info("Snippy %s, %s, Python %s, PySide6 %s, Bildschirme: %s", version, platform.platform(),
             platform.python_version(), pyside_version, screens or "?")


def _qt_message(kind, _context, message):
    if kind in _QT_LEVELS:
        logging.getLogger("qt").log(_QT_LEVELS[kind], message)
