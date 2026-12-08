"""Mac-Teil: läuft nur unter macOS (lokal und im CI-Job auf macos-latest), echte Apple-Schnittstellen."""

import plistlib
import sys
from types import SimpleNamespace

import pytest

if sys.platform != "darwin":
    pytest.skip("nur unter macOS", allow_module_level=True)

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QColor, QFont, QImage, QKeyEvent, QPainter
from quickmachotkey import constants as kc

from snippy import autostart_mac, hotkey, ocr, settings, windows
from snippy.hotkey import MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN


def test_vision_finds_words_with_positions(qapp):
    image = QImage(900, 120, QImage.Format_RGB32)
    image.fill(QColor("white"))
    p = QPainter(image)
    p.setFont(QFont("Helvetica", 48))
    p.setPen(QColor("black"))
    p.drawText(20, 80, "Rechnung 4711 bezahlt")
    p.end()
    words = ocr.recognize(image)
    assert [w.text for w in words] == ["Rechnung", "4711", "bezahlt"]
    assert words[0].rect.left() < words[1].rect.left() < words[2].rect.left(), "je Wort ein eigenes Rechteck"
    assert all(0 <= w.rect.top() < 120 and w.rect.height() > 10 for w in words), "Ursprung oben links, in Pixeln"


def test_window_snapshot_in_points():
    nodes = windows.snapshot()  # auf dem CI-Runner evtl. leer; es geht um Aufruf und Form
    assert all(n.rect.width() > 1 and not n.children for n in nodes)
    assert windows.PHYSICAL_PIXELS is False


def test_mac_names_and_default():
    assert hotkey.hotkey_text(MOD_WIN | MOD_SHIFT, ord("2")) == "Shift+Cmd+2"
    assert hotkey.parse_hotkey("Option+Cmd+K") == (MOD_ALT | MOD_WIN, ord("K"))
    assert settings.defaults()["hotkey"] == "Cmd+Shift+2"
    assert "Library/Application Support/Snippy" in settings.SETTINGS_FILE.as_posix()
    assert hotkey.check("Cmd+Shift+3", set(), {})[0] == "warning", "macOS-Bildschirmfoto wird gemeldet"


def test_global_hotkey_registers_and_rejects_missing_keys(qapp):
    from snippy.hotkey_mac import GlobalHotkey

    key = GlobalHotkey(lambda: None)
    assert key.register("Ctrl+Option+Shift+F19")  # selten belegt
    key.unregister()
    assert not key.register("Druck"), "gibt es am Mac nicht"
    assert key.register("")


def test_recording_pauses_hotkeys_without_double_registration(qapp, monkeypatch):
    from snippy import hotkey_mac

    calls = []

    def fake_quick_hotkey(**_keys):
        def wrap(callback):
            handler = SimpleNamespace(register=lambda: calls.append(("on", handler)),
                                      unregister=lambda: calls.append(("off", handler)))
            handler.register()
            return handler
        return wrap

    monkeypatch.setattr(hotkey_mac, "quickHotKey", fake_quick_hotkey)
    key = hotkey_mac.GlobalHotkey(lambda: None)
    key.register("F9")
    old = key._handler
    recorder = hotkey_mac.KeyRecorder(lambda *_r: None)
    recorder.start()
    assert calls[-1] == ("off", old), "während der Aufnahme abgemeldet"
    key.register("F8")  # „Übernehmen“ während der Aufnahme
    new = key._handler
    recorder.cancel()
    assert [c for c in calls if c[1] is new] == [("on", new)], "neuer Handler nicht doppelt angemeldet"
    assert ("on", old) not in calls[1:], "alter Handler bleibt aus"
    key.unregister()


def key_event(key, modifiers, mac_key):
    return QKeyEvent(QEvent.KeyPress, key, modifiers, 0, mac_key, 0, "")


def test_key_recorder_maps_qt_modifiers(qapp):
    from snippy.hotkey_mac import KeyRecorder

    results = []
    recorder = KeyRecorder(lambda mods, vk: results.append((mods, vk)))
    recorder.start()
    # Qt am Mac: ControlModifier = Cmd, MetaModifier = Control
    recorder.eventFilter(None, key_event(Qt.Key_K, Qt.ControlModifier | Qt.MetaModifier, kc.kVK_ANSI_K))
    assert results == [(MOD_WIN | MOD_CONTROL, ord("K"))] and not recorder.active
    recorder.start()
    recorder.eventFilter(None, key_event(Qt.Key_Escape, Qt.NoModifier, kc.kVK_Escape))
    assert results[-1] == (None, None)


def test_key_recorder_reports_combination_swallowed_by_another_app(qapp):
    from snippy.hotkey_mac import KeyRecorder

    results = []
    recorder = KeyRecorder(lambda mods, vk: results.append((mods, vk)))
    recorder.start()
    # anderes Programm hat Cmd+Shift+2: Qt sieht nur Cmd und Shift kommen und gehen
    shift_cmd = Qt.ControlModifier | Qt.ShiftModifier
    recorder.eventFilter(None, key_event(Qt.Key_Control, Qt.ControlModifier, kc.kVK_Command))
    recorder.eventFilter(None, key_event(Qt.Key_Shift, shift_cmd, kc.kVK_Shift))
    assert results == [] and recorder.active
    recorder.eventFilter(None, QKeyEvent(QEvent.KeyRelease, Qt.Key_Shift, shift_cmd, 0, kc.kVK_Shift, 0, ""))
    assert results == [] and recorder.active, "Cmd noch gedrückt"
    recorder.eventFilter(None, QKeyEvent(QEvent.KeyRelease, Qt.Key_Control, Qt.ControlModifier, 0, kc.kVK_Command, 0, ""))
    assert results == [(MOD_WIN | MOD_SHIFT, None)] and not recorder.active

    recorder.start()  # Zeit läuft ab, während die Zusatztasten noch gedrückt sind
    recorder.eventFilter(None, key_event(Qt.Key_Control, Qt.ControlModifier, kc.kVK_Command))
    recorder._timer.timeout.emit()
    assert results[-1] == (MOD_WIN, None) and not recorder.active
    recorder.start()  # ohne irgendeine Taste: wie Abbrechen
    recorder._timer.timeout.emit()
    assert results[-1] == (None, None)


def test_settings_field_explains_swallowed_combination(qapp):
    from snippy.settings_window import HotkeyField

    field = HotkeyField("Cmd+Shift+9")
    field._recorded(MOD_WIN | MOD_SHIFT, None)
    assert field.text == "Cmd+Shift+9", "alter Wert bleibt"
    assert field.note.isVisibleTo(field) and "Shift+Cmd" in field.note.text() and "anderen Programm" in field.note.text()


def test_autostart_plist(tmp_path, monkeypatch):
    monkeypatch.setattr(autostart_mac, "PLIST", tmp_path / "LaunchAgents" / "snippy.plist")
    assert not autostart_mac.is_enabled()
    autostart_mac.set_enabled(True)
    data = plistlib.loads(autostart_mac.PLIST.read_bytes())
    assert data["RunAtLoad"] and data["ProgramArguments"][-2:] == ["-m", "snippy"]
    autostart_mac.set_enabled(False)
    autostart_mac.set_enabled(False)  # zweimal aus ist kein Fehler
    assert not autostart_mac.is_enabled()


def test_toolbar_uses_system_symbols(qapp):
    from snippy import macos, toolbar

    for name, symbol in toolbar.SF_SYMBOLS.items():
        icon = macos.symbol_icon(symbol, "#E8E8E8")
        assert icon is not None, f"SF Symbol {symbol} für {name} fehlt"
        image = icon.pixmap(20, 20).toImage()
        assert any(image.pixelColor(x, y).alpha() > 0 for x in range(image.width()) for y in range(image.height()))
    assert macos.symbol_icon("gibt.es.nicht", "#E8E8E8") is None
    assert toolbar.button_icon("copy").cacheKey() == macos.symbol_icon("doc.on.doc", "#e8e8e8").cacheKey()
