"""Einstellungen aus %APPDATA%\\Snippy\\settings.json, mit Standardwerten."""

import json
import os
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtGui import QColor

from . import annotations
from .i18n import LANGUAGES, t
from .toolbar import ACTIONS, HISTORY_TIPS

SETTINGS_FILE = Path(os.environ.get("APPDATA", Path.home())) / "Snippy" / "settings.json"
FORMATS = ("png", "jpg")


def defaults() -> dict:
    pictures = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
    return {
        "hotkey": "F10",
        "quick_hotkey": "",  # Schnellkopie: markieren und sofort kopieren; leer = aus
        "save_dir": str(Path(pictures) / "Snippy"),
        "format": "png",
        "pin_shadow": True,
        "language": "auto",  # "auto" = Windows-Sprache
        "tools": list(annotations.TOOLS),  # in der Leiste sichtbare Werkzeuge
        "actions": list(ACTIONS),  # in der Leiste sichtbare Knöpfe rechts davon
        # zuletzt gewählt in der Leiste
        "color": "#FF3B30",
        "size": annotations.DEFAULT_SIZE,
        "filled": False,
    }


def load() -> dict:
    """Liest die Einstellungen. Wirft ValueError bei kaputter Datei."""
    settings = defaults()
    try:
        settings.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
    except FileNotFoundError:
        pass
    except (OSError, ValueError, TypeError) as e:  # TypeError: JSON ist kein Objekt, z. B. nur 5
        raise ValueError(t("{file} ist nicht lesbar: {error}").format(file=SETTINGS_FILE, error=e)) from e
    for key, default in defaults().items():
        if type(settings[key]) is not type(default):  # exakt, damit 1 nicht als true durchgeht
            raise ValueError(t("{file}: '{key}' hat den falschen Typ").format(file=SETTINGS_FILE, key=key))
    # Rückgängig/Wiederholen waren früher abwählbar, jetzt gehören sie fest zu den Werkzeugen
    settings["actions"] = [name for name in settings["actions"] if name not in HISTORY_TIPS]
    valid = {
        "format": settings["format"] in FORMATS,
        "language": settings["language"] in LANGUAGES,
        # Listen in Leisten-Reihenfolge: nur bekannte Namen, jeder höchstens einmal
        "tools": set(settings["tools"]) <= set(annotations.TOOLS) and len(set(settings["tools"])) == len(settings["tools"]),
        "actions": set(settings["actions"]) <= set(ACTIONS) and len(set(settings["actions"])) == len(settings["actions"]),
        "size": annotations.MIN_SIZE <= settings["size"] <= annotations.MAX_SIZE,
        "color": QColor.isValidColorName(settings["color"]),
    }
    for key, ok in valid.items():
        if not ok:
            raise ValueError(t("{file}: ungültiger Wert für '{key}'").format(file=SETTINGS_FILE, key=key))
    return settings


def save(settings: dict):
    """Schreibt die Einstellungen; erst in eine Hilfsdatei, damit ein Absturz die alte nicht zerstört."""
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = SETTINGS_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(settings, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(SETTINGS_FILE)
