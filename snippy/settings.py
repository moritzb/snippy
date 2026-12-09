"""Einstellungen aus %APPDATA%\\Snippy\\settings.json (Mac: ~/Library/Application Support/Snippy), mit Standardwerten."""

import json
import os
import re
import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtGui import QColor

from . import annotations, redact
from .i18n import LANGUAGES, t
from .toolbar import ACTIONS, HISTORY_TIPS

MAC = sys.platform == "darwin"
_CONFIG_DIR = Path.home() / "Library" / "Application Support" if MAC else Path(os.environ.get("APPDATA", Path.home()))
SETTINGS_FILE = _CONFIG_DIR / "Snippy" / "settings.json"
FORMATS = ("png", "jpg")
ADDED_AFTER_0_1 = ("spotlight", "redact", "save_as")  # Dateien ohne "known" stammen aus 0.1 und kennen diese noch nicht


def defaults() -> dict:
    pictures = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
    return {
        # Mac: F-Tasten steuern dort meist Helligkeit und Ton, Cmd+Shift+3/4/5 sind macOS' eigene Bildschirmfotos
        "hotkey": "Cmd+Shift+2" if MAC else "F10",
        "quick_hotkey": "",  # Schnellkopie: markieren und sofort kopieren; leer = aus
        "save_dir": str(Path(pictures) / "Snippy"),
        "format": "png",
        "save_as_dir": "",  # zuletzt bei „Speichern unter“ gewählt; leer = Speicherordner
        "pin_shadow": True,
        "language": "auto",  # "auto" = Windows-Sprache
        "tools": list(annotations.TOOLS),  # in der Leiste sichtbare Werkzeuge
        "actions": list(ACTIONS),  # in der Leiste sichtbare Knöpfe rechts davon
        # Elemente, die es beim Speichern gab: was danach dazukommt, landet nach einem Update in der Leiste
        "known": [*annotations.TOOLS, *ACTIONS],
        "toolbar_expanded": False,  # True: Werkzeuge gleich nach dem Markieren zeigen, ohne „Bearbeiten“
        "redact": list(redact.CATEGORIES),  # was „Sensibles abdecken“ sucht
        "redact_custom": [],  # eigene Muster: {"name": …, "pattern": regulärer Ausdruck, "enabled": true}
        "redact_style": "black",
        "redact_auto": False,  # nach dem Markieren gleich abdecken
        # zuletzt gewählt in der Leiste
        "color": "#FF3B30",
        "size": annotations.DEFAULT_SIZE,
        "filled": False,
    }


def load() -> dict:
    """Liest die Einstellungen. Wirft ValueError bei kaputter Datei."""
    settings = defaults()
    settings["known"] = [name for name in settings["known"] if name not in ADDED_AFTER_0_1]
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
        "tools": _known_once(settings["tools"], annotations.TOOLS),
        "actions": _known_once(settings["actions"], ACTIONS),
        "redact": _known_once(settings["redact"], redact.CATEGORIES),
        "redact_style": settings["redact_style"] in redact.STYLES,
        "redact_custom": _valid_custom(settings["redact_custom"]),
        "size": annotations.MIN_SIZE <= settings["size"] <= annotations.MAX_SIZE,
        "color": QColor.isValidColorName(settings["color"]),
    }
    for key, ok in valid.items():
        if not ok:
            raise ValueError(t("{file}: ungültiger Wert für '{key}'").format(file=SETTINGS_FILE, key=key))
    for key, names in (("tools", annotations.TOOLS), ("actions", ACTIONS)):
        chosen = settings[key]
        for name in names:
            if name not in settings["known"] and name not in chosen:  # hinter den Vorgänger aus der Standardfolge
                before = [n for n in names[: names.index(name)] if n in chosen]
                chosen.insert(chosen.index(before[-1]) + 1 if before else 0, name)
    settings["known"] = defaults()["known"]
    return settings


def _known_once(names: list, allowed) -> bool:
    """Listen wie die Leisten-Reihenfolge: nur bekannte Namen, jeder höchstens einmal."""
    return set(names) <= set(allowed) and len(set(names)) == len(names)


def _valid_custom(items: list) -> bool:
    """Jedes eigene Muster vollständig und als regulärer Ausdruck gültig, auch die ausgeschalteten."""
    fields = {"name": str, "pattern": str, "enabled": bool}
    if not all(type(item) is dict and item.keys() == fields.keys()
               and all(type(item[key]) is kind for key, kind in fields.items()) for item in items):
        return False
    try:
        redact.custom_patterns([{**item, "enabled": True} for item in items])
    except re.error:
        return False
    return True


def save(settings: dict):
    """Schreibt die Einstellungen; erst in eine Hilfsdatei, damit ein Absturz die alte nicht zerstört."""
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = SETTINGS_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(settings, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(SETTINGS_FILE)
