"""Smoke-Test mit echten Monitoren: Aufnahme, Auswahl, Kopieren, Anheften und Zoom, ohne Maus.

Aufruf: python scripts/smoke_test.py   (Fenster blitzen kurz auf)
"""

import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QKeyEvent, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit

from snippy import geometry, hotkey, ocr, output, style
from snippy.annotations import Shape
from snippy.app import SnippyApp
from snippy.capture import CaptureSession
from snippy.pin import PinWindow

app = QApplication(sys.argv)
snippy_app = SnippyApp(app)  # Tray, Einstellungen, Hotkey aufbauen
print("Tray sichtbar:", snippy_app.tray.isVisible())
snippy_app.hotkey.unregister()
results = {}
session = CaptureSession(
    on_copy=output.copy_to_clipboard,
    on_save=lambda p: None,
    on_pin=lambda p, pos, shapes: results.update(pin=(p, pos, shapes)),
    on_done=lambda: None,
)

for overlay in session.overlays:
    g = overlay.screen_ref.geometry()
    print(f"{overlay.screen_ref.name():14} logisch {g.width()}x{g.height()} @ {g.x()},{g.y()}  "
          f"Bild {overlay.pixmap.width()}x{overlay.pixmap.height()}  dpr {overlay.dpr:.2f}  "
          f"Fenster {overlay.geometry().x()},{overlay.geometry().y()} {overlay.width()}x{overlay.height()}")
    assert overlay.geometry() == g, "Overlay deckt den Monitor nicht genau ab"
    assert abs(overlay.pixmap.width() / overlay.dpr - g.width()) < 1

# Kopieren auf jedem Monitor: Größe in der Zwischenablage muss den echten Pixeln entsprechen
for overlay in session.overlays:
    overlay.sel = QRect(10, 20, 300, 200)
    expected = geometry.to_device(overlay.sel, overlay.dpr).size()
    output.copy_to_clipboard(overlay.cropped())
    got = QGuiApplication.clipboard().image().size()
    assert got == expected, (got, expected)
print("Kopieren: Größen stimmen auf allen Monitoren")

# Lupe zeichnen: beim Farbwählen, am Bildrand und beim Aufziehen einer Auswahl (darf nicht abstürzen)
probe = session.overlays[0]
for sel, cursor in ((None, QPoint(200, 200)), (None, QPoint(0, 0)),
                    (None, QPoint(probe.width() - 1, probe.height() - 1)), (QRect(10, 10, 50, 50), QPoint(60, 60))):
    probe.sel, probe.drag, probe.cursor_pos = sel, ("new" if sel else None), cursor
    probe.grab()
    box = probe._magnifier_rect()
    assert box is not None and probe.rect().contains(box), (cursor, box)
probe.sel, probe.drag = QRect(10, 10, 50, 50), None
assert probe._magnifier_rect() is None, "nach der Auswahl keine Lupe"
print("Lupe: ok")

# Anheften vom letzten Monitor aus
last = session.overlays[-1]
last.sel = QRect(10, 20, 300, 200)
last.shapes = [Shape("rect", (QPoint(30, 40), QPoint(80, 90)), QColor("red"), 4)]
last.finish("pin")
pixmap, top_left, pinned_shapes = results["pin"]
assert pinned_shapes[0].points == (QPoint(20, 20), QPoint(70, 70)), "Zeichnungen kommen bearbeitbar mit"
assert pixmap.toImage() == last.pixmap.copy(QRect(10, 20, 300, 200)).toImage(), "Bild ohne Zeichnungen"
assert top_left == last.screen_ref.geometry().topLeft() + QPoint(10, 20), top_left
for shadow in (True, False):
    pin = PinWindow(pixmap, top_left, output.copy_to_clipboard, lambda p: None, shadow)
    pin.show()
    assert pin.image_pos() == top_left, "Bild muss genau dort liegen, wo die Auswahl war"
    anchor = QPointF(pin.image_pos()) + QPointF(100, 50)
    pin.set_zoom(2.0, anchor)
    assert pin.image_rect().size() == QSize(600, 400), pin.image_rect()
    # Punkt unter der Maus bleibt stehen
    assert (QPointF(pin.image_pos()) + QPointF(200, 100) - anchor).manhattanLength() <= 1
    before = pin.image_pos()
    pin.set_shadow(not shadow)
    assert pin.image_pos() == before, "Schatten umschalten darf das Bild nicht verschieben"
    pin._hover = True
    rendered, image = pin.grab().toImage(), pin.image_rect()
    assert rendered.pixelColor(image.center().x(), image.bottom()) == style.ACCENT, "Rahmen auf letzter Bildzeile"
    if pin.margin:  # Schatten muss direkt unter dem Bild beginnen, keine Lücke
        assert rendered.pixelColor(image.center().x(), image.bottom() + 1).alpha() > 0
    pin.close()
print("Anheften + Zoom + Schatten: ok")

# Texterkennung gegen die echte Windows-OCR (kleine UI-Schrift mit Umlauten)
sample = QImage(420, 60, QImage.Format_RGB32)
sample.fill(Qt.white)
painter = QPainter(sample)
font = QFont("Segoe UI")
font.setPixelSize(13)
painter.setFont(font)
painter.drawText(QRect(8, 8, 400, 50), Qt.AlignLeft, "Rechnung Nr. 4711\nGrüße aus Köln")
painter.end()
words = ocr.recognize(sample)
text = ocr.selected_text(words, 0, len(words) - 1)
assert "Rechnung" in text and "Köln" in text, repr(text)
print("Texterkennung:", repr(text))

# Farbwähler: C kopiert die Farbe unter der Maus und beendet die Aufnahme
done = []
# Nach den Bild-Kopien oben legt auf diesem Rechner ein anderes Programm das Bild verzögert erneut in die
# Zwischenablage (beobachtet: Text wird kurz nach setText wieder durch das Bild ersetzt). Erst abwarten.
QTest.qWait(1500)
session = CaptureSession(output.copy_to_clipboard, lambda p: None, lambda p, pos: None, lambda: done.append(1))
overlay = session.overlays[0]
# Event direkt zustellen, ohne Event-Loop: sonst setzen echte Maus-Events (Enter/Leave) cursor_pos um
overlay.cursor_pos = QPoint(123, 77)
expected = overlay.image.pixelColor(overlay._device_point()).name().upper()
overlay.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_C, Qt.NoModifier, "c"))
# Direkt nach setText liefert Windows beim Zurücklesen manchmal "" (Ursache ungeklärt, evtl. ein
# anderes Programm, das die Zwischenablage beobachtet). Bis zu 2 s auf den Text warten.
for _ in range(20):
    if QGuiApplication.clipboard().text() == expected:
        break
    QTest.qWait(100)
assert QGuiApplication.clipboard().text() == expected, (QGuiApplication.clipboard().text(), expected)
assert done and not session.overlays
print(f"Farbwähler: {expected} kopiert")

# Tastenkombination aufnehmen: echter Tastatur-Hook, Tasten per SendInput simuliert


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("padding", ctypes.c_byte * 32)]
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


def send_keys(*events):
    inputs = (INPUT * len(events))()
    for item, (vk, up) in zip(inputs, events, strict=True):
        item.type = 1  # INPUT_KEYBOARD
        item.u.ki = KEYBDINPUT(vk, 0, 2 if up else 0, 0, 0)
    assert ctypes.windll.user32.SendInput(len(events), inputs, ctypes.sizeof(INPUT)) == len(events)


typed = QLineEdit()
typed.show()
typed.activateWindow()
typed.setFocus()
QTest.qWait(200)
recorded = []
recorder = hotkey.KeyRecorder(lambda mods, vk: recorded.append((mods, vk)))
recorder.start()
send_keys((0xA2, False), (ord("K"), False), (ord("K"), True), (0xA2, True))  # Strg+K
for _ in range(30):
    QTest.qWait(50)
    if recorded and not recorder.active:
        break
assert recorded == [(hotkey.MOD_CONTROL, ord("K"))], recorded
assert not recorder.active, "Hook ist nach dem Loslassen wieder weg"
assert typed.text() == "", "Tasten wurden geschluckt, kein Programm hat sie bekommen"
recorder.start()
send_keys((0x1B, False), (0x1B, True))  # Esc bricht ab
for _ in range(30):
    QTest.qWait(50)
    if not recorder.active:
        break
assert recorded[-1] == (None, None) and not recorder.active
send_keys((ord("X"), False), (ord("X"), True))  # danach kommt die Tastatur wieder normal an
QTest.qWait(200)
assert typed.text() == "x", repr(typed.text())
typed.close()
print("Tastenaufnahme mit Tastatur-Sperre: ok")
