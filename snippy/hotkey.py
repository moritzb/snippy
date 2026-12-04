"""Systemweite Hotkeys (Windows-API RegisterHotKey) und Aufnahme einer Tastenkombination fürs Einstellungsfenster."""

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QTimer

from .i18n import t

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
WM_HOTKEY = 0x0312
_PROBE_ID = 0xBFFF  # nur kurz für is_free

_MODIFIERS = {"ctrl": MOD_CONTROL, "strg": MOD_CONTROL, "alt": MOD_ALT, "shift": MOD_SHIFT, "umschalt": MOD_SHIFT,
              "win": MOD_WIN}
_NAMED_KEYS = {"print": 0x2C, "druck": 0x2C, "space": 0x20, "leertaste": 0x20, "pause": 0x13, "insert": 0x2D,
               "einfg": 0x2D}
_DISPLAY = ((MOD_CONTROL, "Strg"), (MOD_ALT, "Alt"), (MOD_SHIFT, "Shift"), (MOD_WIN, "Win"))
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
    return "+".join([t(name) for bit, name in _DISPLAY if modifiers & bit] + [key])


def display(text: str) -> str:
    """Gespeicherte Kombination in der aktuellen Sprache, z. B. 'Strg+S' als 'Ctrl+S'; Unlesbares bleibt, wie es ist."""
    try:
        return hotkey_text(*parse_hotkey(text))
    except ValueError:
        return text


# Bekannte Belegungen: Windows verrät nicht, welches Programm einen Hotkey registriert hat, und
# Programm-Shortcuts wie Strg+C sind gar nicht registriert. Für die häufigsten sagen wir es selbst.
_KNOWN = {parse_hotkey(text): meaning for text, meaning in {
    "Strg+C": "Kopieren", "Strg+V": "Einfügen", "Strg+X": "Ausschneiden", "Strg+Z": "Rückgängig",
    "Strg+Y": "Wiederholen", "Strg+A": "Alles markieren", "Strg+S": "Speichern", "Strg+F": "Suchen",
    "Strg+P": "Drucken", "Strg+N": "Neu", "Strg+O": "Öffnen", "Strg+W": "Tab/Fenster schließen",
    "Strg+T": "Neuer Tab", "Alt+F4": "Fenster schließen", "F1": "Hilfe", "F2": "Umbenennen (Explorer)",
    "F5": "Aktualisieren", "F11": "Vollbild", "F12": "Entwicklertools (Browser)",
    "Druck": "Windows: Bildschirmfoto bzw. Snipping Tool", "Alt+Druck": "Windows: Foto des aktiven Fensters",
    "Win+Druck": "Windows: Bildschirmfoto speichern", "Win+Shift+S": "Windows: Snipping Tool",
}.items()}


def is_free(text: str) -> bool:
    """Probeweise registrieren: False, wenn Windows oder ein anderes Programm die Kombination belegt hat."""
    modifiers, vk = parse_hotkey(text)
    user32 = ctypes.windll.user32
    if not user32.RegisterHotKey(None, _PROBE_ID, modifiers | MOD_NOREPEAT, vk):
        return False
    user32.UnregisterHotKey(None, _PROBE_ID)
    return True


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
    return None


class GlobalHotkey(QAbstractNativeEventFilter):
    def __init__(self, callback, hotkey_id: int = 1):
        super().__init__()
        self._callback, self._id = callback, hotkey_id
        self._registered = False
        QCoreApplication.instance().installNativeEventFilter(self)

    def register(self, text: str) -> bool:
        """False, wenn ein anderes Programm die Taste schon belegt. Leerer Text = aus."""
        self.unregister()
        if not text:
            return True
        modifiers, vk = parse_hotkey(text)
        self._registered = bool(ctypes.windll.user32.RegisterHotKey(None, self._id, modifiers | MOD_NOREPEAT, vk))
        return self._registered

    def unregister(self):
        if self._registered:
            ctypes.windll.user32.UnregisterHotKey(None, self._id)
            self._registered = False

    def nativeEventFilter(self, event_type, message):
        if event_type == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == self._id:
                QTimer.singleShot(0, self._callback)  # nicht mitten im Native-Event Fenster öffnen
                return True, 0
        return False, 0


# ---------- Tastenkombination aufnehmen ----------
WH_KEYBOARD_LL, HC_ACTION = 13, 0
WM_KEYDOWN, WM_SYSKEYDOWN = 0x100, 0x104
VK_ESCAPE = 0x1B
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


class _KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


_HOOKPROC = ctypes.WINFUNCTYPE(wintypes.LPARAM, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
_user32 = ctypes.windll.user32
_user32.SetWindowsHookExW.restype = ctypes.c_void_p
_user32.SetWindowsHookExW.argtypes = [ctypes.c_int, _HOOKPROC, ctypes.c_void_p, wintypes.DWORD]
_user32.CallNextHookEx.restype = wintypes.LPARAM
_user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
_user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
ctypes.windll.kernel32.GetModuleHandleW.restype = ctypes.c_void_p


class KeyRecorder:
    """Nimmt die nächste Tastenkombination auf und schluckt solange systemweit alle Tasten.

    So lösen beim Eintippen weder fremde Shortcuts (z. B. Win+Shift+S) noch Snippys eigene Hotkeys aus.
    on_result(modifiers, vk) bei Erfolg, on_result(None, None) bei Esc oder nach TIMEOUT_MS.
    Sicherung gegen eine "tote" Tastatur: Zeitlimit, Ende beim Loslassen aller Tasten, und Windows
    entfernt einen Hook ohnehin, wenn er hängt. Strg+Alt+Entf und Win+L lassen sich nie abfangen.
    """

    TIMEOUT_MS = 10000

    def __init__(self, on_result):
        self._on_result = on_result
        self._handle = None
        self._proc = _HOOKPROC(self._hook)  # Referenz halten, sonst räumt Python den Callback weg
        self._timer = QTimer(singleShot=True, interval=self.TIMEOUT_MS)
        self._timer.timeout.connect(self.cancel)

    @property
    def active(self) -> bool:
        return self._handle is not None

    def start(self):
        if self.active:
            return
        self._tracker = ComboTracker()
        self._delivered = False
        self._handle = _user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc,
                                                 ctypes.windll.kernel32.GetModuleHandleW(None), 0)
        if not self._handle:
            raise OSError("Tastatur-Hook ließ sich nicht einrichten")
        self._timer.start()

    def stop(self):
        self._timer.stop()
        if self._handle is not None:
            _user32.UnhookWindowsHookEx(self._handle)
            self._handle = None

    def cancel(self):
        if self.active:
            self.stop()
            if not self._delivered:
                self._on_result(None, None)

    def _deliver(self, combo):
        if combo == (0, VK_ESCAPE):
            self._on_result(None, None)
        else:
            self._on_result(*combo)

    def _hook(self, n_code, w_param, l_param):
        if n_code != HC_ACTION or self._handle is None:
            return _user32.CallNextHookEx(None, n_code, w_param, l_param)
        try:
            key = _KBDLLHOOKSTRUCT.from_address(l_param)
            combo = self._tracker.feed(key.vkCode, w_param in (WM_KEYDOWN, WM_SYSKEYDOWN))
            if combo is not None:
                self._delivered = True
                QTimer.singleShot(0, lambda: self._deliver(combo))  # Hook muss schnell zurückkehren
            if self._tracker.result is not None and not self._tracker.held:
                QTimer.singleShot(0, self.stop)  # erst wenn alles losgelassen ist, sonst landen Reste bei Programmen
        except Exception:  # noqa: BLE001 - im Hook nie hängen bleiben, lieber die Aufnahme beenden
            QTimer.singleShot(0, self.cancel)
            return _user32.CallNextHookEx(None, n_code, w_param, l_param)
        return 1  # Taste schlucken
