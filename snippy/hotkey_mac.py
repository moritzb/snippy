"""Systemweite Hotkeys unter macOS (Carbon RegisterEventHotKey über quickmachotkey) und Aufnahme einer Kombination.

Nur über snippy.hotkey importieren; dieses Modul nutzt dessen Werte und Funktionen.
Carbon-Hotkeys brauchen kein Recht unter Bedienungshilfen, anders als ein systemweiter Tastatur-Hook.
"""

import weakref

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Qt, QTimer
from quickmachotkey import constants as kc
from quickmachotkey import mask, quickHotKey

from .hotkey import MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, parse_hotkey

_MODIFIERS = {MOD_CONTROL: kc.controlKey, MOD_ALT: kc.optionKey, MOD_SHIFT: kc.shiftKey, MOD_WIN: kc.cmdKey}
# Snippys Tastencodes (Windows-Virtual-Keys) -> Mac-Tastencodes; Druck, Pause, Einfg gibt es am Mac nicht
_KEYS = {
    **{ord(c): getattr(kc, f"kVK_ANSI_{c}") for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"},
    **{0x6F + n: getattr(kc, f"kVK_F{n}") for n in range(1, 21)},
    0x20: kc.kVK_Space,
}
_VK_OF = {mac: vk for vk, mac in _KEYS.items()}
# Qt tauscht am Mac: ControlModifier ist die Cmd-Taste, MetaModifier die Control-Taste
_QT_MODIFIERS = {Qt.ControlModifier: MOD_WIN, Qt.MetaModifier: MOD_CONTROL, Qt.AltModifier: MOD_ALT,
                 Qt.ShiftModifier: MOD_SHIFT}
_MODIFIER_OF = {Qt.Key_Control: MOD_WIN, Qt.Key_Meta: MOD_CONTROL, Qt.Key_Alt: MOD_ALT, Qt.Key_Shift: MOD_SHIFT}
_live: "weakref.WeakSet[GlobalHotkey]" = weakref.WeakSet()


def _modifier_bits(qt_modifiers) -> int:
    return sum(bit for qt_bit, bit in _QT_MODIFIERS.items() if qt_modifiers & qt_bit)


def is_free(_text: str) -> bool:
    # shortcut: quickmachotkey meldet nicht, ob RegisterEventHotKey scheitert; bekannte Belegungen stehen in
    # hotkey._KNOWN_MAC. Wenn nötig, den Rückgabewert über pyobjc-framework-Carbon selbst prüfen.
    return True


class GlobalHotkey:
    def __init__(self, callback, hotkey_id: int = 1):
        self._callback = callback
        self._handler = None  # von quickHotKey, mit register()/unregister()
        _live.add(self)

    def register(self, text: str) -> bool:
        """False, wenn es die Taste am Mac nicht gibt. Leerer Text = aus."""
        self.unregister()
        if not text:
            return True
        modifiers, vk = parse_hotkey(text)
        if vk not in _KEYS:
            return False
        # shortcut: quickmachotkey merkt sich jeden Handler für immer; nur ein paar Byte je Hotkey-Wechsel
        self._handler = quickHotKey(virtualKey=_KEYS[vk],
                                    modifierMask=mask(*(m for bit, m in _MODIFIERS.items() if modifiers & bit)))(
            lambda: QTimer.singleShot(0, self._callback))  # nicht mitten im Carbon-Ereignis Fenster öffnen
        return True

    def unregister(self):
        if self._handler is not None:
            self._handler.unregister()
            self._handler = None


_paused = []  # abgemeldete Handler während einer Aufnahme


def _pause_hotkeys(paused: bool):
    """Während der Aufnahme im Einstellungsfenster: sonst schluckt Carbon die eigenen Hotkeys, bevor Qt sie sieht.

    Wieder an kommen nur die pausierten Handler, die noch gelten: „Übernehmen“ während der Aufnahme registriert
    schon neue, die nicht doppelt angemeldet werden dürfen.
    """
    if paused:
        _paused[:] = [hotkey._handler for hotkey in _live if hotkey._handler is not None]
        for handler in _paused:
            handler.unregister()
        return
    for hotkey in list(_live):
        if hotkey._handler is not None and any(hotkey._handler is handler for handler in _paused):
            hotkey._handler.register()
    _paused.clear()


class KeyRecorder(QObject):
    """Nimmt die nächste Tastenkombination im Einstellungsfenster auf (Qt-Tastenereignisse, kein systemweiter Hook).

    on_result(modifiers, vk) bei Erfolg, on_result(None, None) bei Esc oder nach TIMEOUT_MS. vk = 0 für Tasten,
    die Snippy nicht kennt; das Fenster meldet sie dann als nicht unterstützt. Systemkürzel wie Cmd+Tab oder
    Cmd+Leertaste und Hotkeys anderer Programme kommen bei Qt gar nicht an, nur ihre Zusatztasten: Werden die
    losgelassen (oder läuft die Zeit ab), ohne dass eine Taste kam, meldet on_result(modifiers, None) das.
    """

    TIMEOUT_MS = 10000
    _MODIFIER_KEYS = (Qt.Key_Control, Qt.Key_Meta, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_CapsLock)

    def __init__(self, on_result):
        super().__init__()
        self._on_result = on_result
        self.active = False
        self._timer = QTimer(singleShot=True, interval=self.TIMEOUT_MS)
        self._timer.timeout.connect(self._timed_out)
        self._held = 0  # Zusatztasten, die seit dem Start gedrückt waren

    def start(self):
        if self.active:
            return
        self.active = True
        self._held = 0
        _pause_hotkeys(True)
        QCoreApplication.instance().installEventFilter(self)
        self._timer.start()

    def stop(self):
        self._timer.stop()
        if self.active:
            QCoreApplication.instance().removeEventFilter(self)
            _pause_hotkeys(False)
            self.active = False

    def cancel(self):
        if self.active:
            self.stop()
            self._on_result(None, None)

    def _timed_out(self):
        if self._held:
            self._swallowed()
        else:
            self.cancel()

    def _swallowed(self):
        """Nur Zusatztasten kamen an: die Kombination hat vermutlich ein anderes Programm abgefangen."""
        held = self._held
        self.stop()
        self._on_result(held, None)

    def eventFilter(self, _obj, event):
        if event.type() == QEvent.ShortcutOverride:
            event.accept()  # angenommen = kein Fensterkürzel auslösen, sondern als Tastendruck zustellen
            return True
        if event.type() in (QEvent.KeyPress, QEvent.KeyRelease) and event.key() in self._MODIFIER_KEYS:
            # modifiers() zeigt bei Zusatztasten den Stand vor dem Ereignis: die Taste selbst ergänzen bzw. abziehen
            own = _MODIFIER_OF.get(event.key(), 0)
            if event.type() == QEvent.KeyPress:
                self._held |= _modifier_bits(event.modifiers()) | own
            elif self._held and not _modifier_bits(event.modifiers()) & ~own:
                self._swallowed()  # alle losgelassen, ohne dass eine Taste ankam
            return False
        if event.type() != QEvent.KeyPress or event.isAutoRepeat():
            return False
        self.stop()
        if event.key() == Qt.Key_Escape and not event.modifiers() & ~Qt.KeypadModifier:
            self._on_result(None, None)
        else:
            # Mac-Tastencode statt event.key(): mit Option liefert key() sonst Sonderzeichen wie „å“
            self._on_result(_modifier_bits(event.modifiers()), _VK_OF.get(event.nativeVirtualKey(), 0))
        return True
