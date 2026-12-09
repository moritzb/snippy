"""Systemweite Hotkeys und Aufnahme einer Tastenkombination fürs Einstellungsfenster.

Gespeichert wird Text wie „Strg+Shift+A“. Intern gelten Windows' Modifier-Bits und Virtual-Key-Codes, auf dem Mac
übersetzt hotkey_mac sie. GlobalHotkey, KeyRecorder und is_free kommen aus hotkey_win bzw. hotkey_mac (Dateiende).
"""

import sys

from .i18n import t

MAC = sys.platform == "darwin"
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN = 0x1, 0x2, 0x4, 0x8  # Win = Cmd auf dem Mac, Alt = Option

_MODIFIERS = {"ctrl": MOD_CONTROL, "strg": MOD_CONTROL, "alt": MOD_ALT, "shift": MOD_SHIFT, "umschalt": MOD_SHIFT,
              "win": MOD_WIN, "cmd": MOD_WIN, "option": MOD_ALT}
_NAMED_KEYS = {"print": 0x2C, "druck": 0x2C, "space": 0x20, "leertaste": 0x20, "pause": 0x13, "insert": 0x2D,
               "einfg": 0x2D}
# Reihenfolge wie bei macOS (⌃⌥⇧⌘) und Windows (Strg+Alt+Shift+Win)
_DISPLAY = ((MOD_CONTROL, "Strg"), (MOD_ALT, "Option" if MAC else "Alt"), (MOD_SHIFT, "Shift"),
            (MOD_WIN, "Cmd" if MAC else "Win"))
_KEY_NAMES = {0x2C: "Druck", 0x20: "Leertaste", 0x13: "Pause", 0x2D: "Einfg"}


def parse_hotkey(text: str) -> tuple[int, int]:
    """'Ctrl+Shift+A' -> (Modifier-Bits, Virtual-Key-Code)."""
    *mods, key = [part.strip().lower() for part in text.split("+")]
    modifiers = 0
    for mod in mods:
        if mod not in _MODIFIERS:
            raise ValueError(t("Unbekannte Zusatztaste '{mod}' in '{text}'").format(mod=mod, text=text))
        modifiers |= _MODIFIERS[mod]
    if len(key) == 1 and key.isascii() and key.isalnum():
        return modifiers, ord(key.upper())
    if key[:1] == "f" and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        return modifiers, 0x6F + int(key[1:])  # VK_F1 = 0x70
    if key in _NAMED_KEYS:
        return modifiers, _NAMED_KEYS[key]
    raise ValueError(t("Unbekannte Taste '{key}' in '{text}'").format(key=key, text=text))


def hotkey_text(modifiers: int, vk: int) -> str | None:
    """(Modifier-Bits, Virtual-Key-Code) -> 'Strg+Shift+A' bzw. 'Ctrl+Shift+A'; None, wenn parse_hotkey die Taste nicht
    kennt."""
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        key = chr(vk)
    elif 0x70 <= vk <= 0x87:
        key = f"F{vk - 0x6F}"
    elif vk in _KEY_NAMES:
        key = t(_KEY_NAMES[vk])
    else:
        return None
    return "+".join(filter(None, [modifier_text(modifiers), key]))


def modifier_text(modifiers: int) -> str:
    """Modifier-Bits -> 'Shift+Cmd' in der Reihenfolge und Sprache wie hotkey_text."""
    return "+".join(t(name) for bit, name in _DISPLAY if modifiers & bit)


def display(text: str) -> str:
    """Gespeicherte Kombination in der aktuellen Sprache, z. B. 'Strg+S' als 'Ctrl+S'; Unlesbares bleibt, wie es ist."""
    try:
        return hotkey_text(*parse_hotkey(text))
    except ValueError:
        return text


# Bekannte Belegungen: das System verrät nicht, welches Programm einen Hotkey registriert hat, und
# Programm-Shortcuts wie Strg+C sind gar nicht registriert. Für die häufigsten sagen wir es selbst.
_KNOWN_WIN = {parse_hotkey(text): meaning for text, meaning in {
    "Strg+C": "Kopieren", "Strg+V": "Einfügen", "Strg+X": "Ausschneiden", "Strg+Z": "Rückgängig",
    "Strg+Y": "Wiederholen", "Strg+A": "Alles markieren", "Strg+S": "Speichern", "Strg+F": "Suchen",
    "Strg+P": "Drucken", "Strg+N": "Neu", "Strg+O": "Öffnen", "Strg+W": "Tab/Fenster schließen",
    "Strg+T": "Neuer Tab", "Alt+F4": "Fenster schließen", "F1": "Hilfe", "F2": "Umbenennen (Explorer)",
    "F5": "Aktualisieren", "F11": "Vollbild", "F12": "Entwicklertools (Browser)",
    "Druck": "Windows: Bildschirmfoto bzw. Snipping Tool", "Alt+Druck": "Windows: Foto des aktiven Fensters",
    "Win+Druck": "Windows: Bildschirmfoto speichern", "Win+Shift+S": "Windows: Snipping Tool",
}.items()}
_KNOWN_MAC = {parse_hotkey(text): meaning for text, meaning in {
    "Cmd+C": "Kopieren", "Cmd+V": "Einfügen", "Cmd+X": "Ausschneiden", "Cmd+Z": "Rückgängig",
    "Cmd+Shift+Z": "Wiederholen", "Cmd+A": "Alles markieren", "Cmd+S": "Speichern", "Cmd+F": "Suchen",
    "Cmd+P": "Drucken", "Cmd+N": "Neu", "Cmd+O": "Öffnen", "Cmd+W": "Tab/Fenster schließen", "Cmd+T": "Neuer Tab",
    "Cmd+Q": "Programm beenden", "Cmd+H": "Programm ausblenden", "Cmd+M": "Fenster minimieren",
    "Cmd+Space": "macOS: Spotlight-Suche", "Cmd+Shift+3": "macOS: Bildschirmfoto",
    "Cmd+Shift+4": "macOS: Bildschirmfoto eines Bereichs", "Cmd+Shift+5": "macOS: Bildschirmfoto-Werkzeuge",
}.items()}
_KNOWN = _KNOWN_MAC if MAC else _KNOWN_WIN


def check(text: str, owned: set[str], others: dict[str, str]) -> tuple[str, str] | None:
    """Hinweis zu einer neuen Kombination: ("error" oder "warning", Text) oder None, wenn alles passt.

    owned: von Snippy gerade registrierte Hotkeys (gelten als frei, damit man sie tauschen kann).
    others: {Name: Hotkey} der anderen Snippy-Felder im Fenster.
    """
    combo = parse_hotkey(text)
    for name, other in others.items():
        if other and parse_hotkey(other) == combo:
            return "error", t("Schon für „{name}“ in Snippy vergeben.").format(name=name)
    known = _KNOWN.get(combo)
    if combo not in {parse_hotkey(key) for key in owned if key} and not is_free(text):
        if known:
            return "error", t("{text} ist schon belegt durch „{known}“.").format(text=display(text), known=t(known))
        return "error", t("{text} ist schon belegt durch Windows oder ein anderes Programm (Windows verrät nicht, "
                          "welches).").format(text=display(text))
    if known:
        return "warning", t("Achtung: {text} ist normalerweise „{known}“. Snippy fängt die Kombination dann überall "
                            "ab.").format(text=display(text), known=t(known))
    modifiers, vk = combo
    if not modifiers & ~MOD_SHIFT and (0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A or vk == 0x20):
        return "warning", t("Achtung: Solange Snippy läuft, lässt sich {text} dann nirgends mehr tippen.").format(
            text=display(text))
    return None


# ---------- Tastenkombination aufnehmen ----------
_MODIFIER_KEYS = {0x10: MOD_SHIFT, 0xA0: MOD_SHIFT, 0xA1: MOD_SHIFT, 0x11: MOD_CONTROL, 0xA2: MOD_CONTROL,
                  0xA3: MOD_CONTROL, 0x12: MOD_ALT, 0xA4: MOD_ALT, 0xA5: MOD_ALT, 0x5B: MOD_WIN, 0x5C: MOD_WIN}


class ComboTracker:
    """Merkt sich gedrückte Tasten; die erste Nicht-Zusatztaste ergibt die Kombination."""

    def __init__(self):
        self.held: set[int] = set()
        self.result: tuple[int, int] | None = None

    def feed(self, vk: int, down: bool) -> tuple[int, int] | None:
        """Gibt die Kombination (Modifier-Bits, Taste) einmalig zurück, sobald sie feststeht."""
        if not down:
            self.held.discard(vk)
            return None
        self.held.add(vk)
        if vk in _MODIFIER_KEYS or self.result is not None:
            return None
        modifiers = 0
        for key in self.held:
            modifiers |= _MODIFIER_KEYS.get(key, 0)
        self.result = (modifiers, vk)
        return self.result


# Plattformteil zuletzt: er importiert die Werte und Funktionen von oben
if MAC:
    from .hotkey_mac import GlobalHotkey, KeyRecorder, is_free
else:
    from .hotkey_win import GlobalHotkey, KeyRecorder, is_free

__all__ = ["GlobalHotkey", "KeyRecorder", "check", "display", "hotkey_text", "is_free", "parse_hotkey"]
