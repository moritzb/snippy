"""Systemweite Hotkeys unter Windows (RegisterHotKey) und Aufnahme einer Kombination per Tastatur-Hook.

Nur über snippy.hotkey importieren; dieses Modul nutzt dessen Werte und Funktionen.
"""

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QTimer

from .hotkey import ComboTracker, parse_hotkey
from .log import log

MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
_PROBE_ID = 0xBFFF  # nur kurz für is_free
WH_KEYBOARD_LL, HC_ACTION = 13, 0
WM_KEYDOWN, WM_SYSKEYDOWN = 0x100, 0x104
VK_ESCAPE = 0x1B


def is_free(text: str) -> bool:
    """Probeweise registrieren: False, wenn Windows oder ein anderes Programm die Kombination belegt hat."""
    modifiers, vk = parse_hotkey(text)
    user32 = ctypes.windll.user32
    if not user32.RegisterHotKey(None, _PROBE_ID, modifiers | MOD_NOREPEAT, vk):
        return False
    user32.UnregisterHotKey(None, _PROBE_ID)
    return True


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
            log.exception("Tastenaufnahme abgebrochen")
            QTimer.singleShot(0, self.cancel)
            return _user32.CallNextHookEx(None, n_code, w_param, l_param)
        return 1  # Taste schlucken
