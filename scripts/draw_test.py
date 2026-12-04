"""Zeichen-Test auf einem echten Overlay: alle Werkzeuge per simulierten Maus-Events.

Aufruf: python scripts/draw_test.py [ausgabeordner]
Speichert draw_result.png (Ergebnis mit Zeichnungen) und draw_overlay.png (Overlay mit Toolbar), standardmäßig
im Temp-Ordner: Die Bilder zeigen den echten Bildschirm und gehören nicht ins Projekt.
"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPixmap, QWheelEvent
from PySide6.QtWidgets import QApplication, QToolButton

from snippy import ocr, output, windows
from snippy.annotations import Shape
from snippy.capture import CaptureSession
from snippy.pin import PinWindow
from snippy.toolbar import Toolbar

out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir())
app = QApplication(sys.argv)
session = CaptureSession(output.copy_to_clipboard, lambda p: None, lambda p, pos: None, lambda: None)
overlay = session.overlays[0]
overlay.sel = QRect(200, 150, 700, 450)
overlay._place_toolbar()
collapsed = overlay.toolbar.geometry()
assert overlay.toolbar.edit_button.isVisible() and not overlay.toolbar.undo_button.isVisible(), "anfangs eingeklappt"
overlay.toolbar.edit_button.click()
assert overlay.toolbar.width() > collapsed.width() and overlay.toolbar.geometry().right() == collapsed.right(),     "aufgeklappt: wächst nach links, Aktionen bleiben an ihrer Stelle"


def mouse(kind, pos, button=Qt.LeftButton):
    # Events direkt zustellen (ohne Event-Loop), damit echte Mausbewegungen nicht dazwischenfunken
    event = QMouseEvent(kind, QPointF(pos), QPointF(overlay.mapToGlobal(pos)), button,
                        button if kind != QEvent.MouseButtonRelease else Qt.NoButton, Qt.NoModifier)
    {QEvent.MouseButtonPress: overlay.mousePressEvent, QEvent.MouseMove: overlay.mouseMoveEvent,
     QEvent.MouseButtonRelease: overlay.mouseReleaseEvent}[kind](event)


def drag(*points):
    mouse(QEvent.MouseButtonPress, points[0])
    for point in points[1:]:
        mouse(QEvent.MouseMove, point)
    mouse(QEvent.MouseButtonRelease, points[-1])


def use(tool):
    for button in overlay.toolbar.tools.buttons():
        if button.property("tool") == tool:
            button.setChecked(True)
    assert overlay.toolbar.tool == tool, overlay.toolbar.tool


use("rect")
drag(QPoint(230, 180), QPoint(420, 300))
use("ellipse")
drag(QPoint(450, 180), QPoint(600, 280))
use("arrow")
drag(QPoint(650, 350), QPoint(800, 200))
use("line")
drag(QPoint(230, 330), QPoint(400, 330))
use("pen")
drag(*[QPoint(230 + i * 6, 380 + (i % 4) * 8) for i in range(30)])
use("marker")
drag(QPoint(230, 450), QPoint(450, 450))
assert overlay._edit_cursor(QPoint(300, 300)).pixmap().width() == 24, "Marker-Punkt statt Fadenkreuz"
# Mausrad mit Werkzeug, aber ohne markierte Form: Werkzeug wird größer, Punkt sofort mit
overlay.picked = None
level = Toolbar.size_level
for _ in range(2):
    overlay.wheelEvent(QWheelEvent(QPointF(300, 300), QPointF(300, 300), QPoint(), QPoint(0, 120),
                                   Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
assert Toolbar.size_level == level + 2
assert overlay.cursor().pixmap().width() == 30, overlay.cursor().pixmap().width()
drag(QPoint(230, 470), QPoint(400, 470))
assert overlay.shapes[-1].size == level + 2, "gezeichnet wird in der eingestellten Größe"
overlay.undo()
Toolbar.size_level = level
use("mosaic")
drag(QPoint(480, 320), QPoint(620, 420))
use("blur")
drag(QPoint(480, 440), QPoint(620, 540))
use("counter")
for x in (680, 730, 780):
    drag(QPoint(x, 450))
use("text")
drag(QPoint(650, 500))
assert overlay.text_edit is not None
overlay.text_edit.setPlainText("Hallo Snippy\nzweite Zeile")
overlay.commit_text()

kinds = [s.kind for s in overlay.shapes]
print("gezeichnet:", kinds)
assert kinds == ["rect", "ellipse", "arrow", "line", "pen", "marker", "mosaic", "blur",
                 "counter", "counter", "counter", "text"], kinds
assert [s.number for s in overlay.shapes if s.kind == "counter"] == [1, 2, 3]

# Klick ohne Bewegung zeichnet nichts
use("rect")
drag(QPoint(300, 500))
assert len(overlay.shapes) == 12

# Rückgängig / Wiederholen
overlay.undo()
overlay.undo()
assert len(overlay.shapes) == 10
overlay.redo()
assert len(overlay.shapes) == 11
overlay.redo()
assert len(overlay.shapes) == 12 and overlay.shapes[-1].kind == "text"

# Werkzeug abwählen (Rechtsklick), Zeichnung anklicken und verschieben, dann Entf
mouse(QEvent.MouseButtonPress, QPoint(500, 500), Qt.RightButton)
assert overlay.toolbar.tool == "" and overlay.sel is not None, "Rechtsklick wählt erst nur das Werkzeug ab"
before = overlay.shapes[8].points[0]
drag(QPoint(680, 450), QPoint(690, 470))
assert overlay.shapes[8].points[0] == before + QPoint(10, 20), overlay.shapes[8].points
assert overlay.picked == 8
overlay.undo()
assert overlay.shapes[8].points[0] == before, "Verschieben lässt sich rückgängig machen"
overlay.redo()
assert overlay.picked is None, "nach Rückgängig/Wiederholen ist nichts mehr markiert"
drag(QPoint(690, 470))  # erneut anklicken
overlay.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Delete, Qt.NoModifier))
assert len(overlay.shapes) == 11 and all(s.number != 1 for s in overlay.shapes), "genau Punkt 1 gelöscht"

# Mit Auswahl holt sich kein anderer Monitor die Tastatur (Maus rutscht beim Tippen rüber)
if len(session.overlays) > 1:
    other = session.overlays[1]
    activated = []
    other.activateWindow = lambda: activated.append(1)
    other.enterEvent(None)
    assert not activated

# Radiergummi entfernt die Linie
use("eraser")
drag(QPoint(300, 330))
assert "line" not in [s.kind for s in overlay.shapes]

# Klick außerhalb der Auswahl darf die Zeichnungen nicht verwerfen
overlay.toolbar.clear_tool()
drag(QPoint(50, 50), QPoint(120, 120))
assert overlay.sel == QRect(200, 150, 700, 450) and len(overlay.shapes) == 10

# Gefülltes Rechteck; danach ist es markiert und das Mausrad macht den Rahmen dicker
use("rect")
overlay.toolbar.fill_button.setChecked(True)
assert overlay.toolbar.fill_button.isVisible() or not overlay.toolbar.isVisible()
drag(QPoint(760, 520), QPoint(860, 580))
filled_index = len(overlay.shapes) - 1
assert overlay.shapes[filled_index].filled and overlay.picked == filled_index
size_before, history_before = overlay.shapes[filled_index].size, overlay.history_index
for _ in range(3):
    overlay.wheelEvent(QWheelEvent(QPointF(800, 550), QPointF(800, 550), QPoint(), QPoint(0, 120),
                                   Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
assert overlay.shapes[filled_index].size == size_before + 3
assert overlay.history_index == history_before + 1, "drei Rad-Schritte = ein Rückgängig-Schritt"
overlay.undo()
assert overlay.shapes[filled_index].size == size_before
overlay.redo()
overlay.toolbar.fill_button.setChecked(False)

result = overlay.cropped()
assert result.size() == overlay.sel.size() * overlay.dpr
result.save(str(out_dir / "draw_result.png"))
use("rect")  # Optionszeile sichtbar fürs Bild
overlay.grab(QRect(150, 100, 1100, 650)).save(str(out_dir / "draw_overlay.png"))
print("Bilder gespeichert in", out_dir)
print("Zeichnen, Mausrad, Füllen: ok")

# Fenster-Erkennung vor der Auswahl: Fenster mit Kind-Element (in echten Bildschirmpixeln)
overlay.toolbar.clear_tool()
selection = overlay.sel
overlay.clear_selection()  # wie Rechtsklick: Auswahl samt Zeichnungen weg
origin = overlay.screen_ref.geometry().topLeft()


def native(r):
    return QRect(origin + QPoint(round(r.x() * overlay.dpr), round(r.y() * overlay.dpr)),
                 QSize(round(r.width() * overlay.dpr), round(r.height() * overlay.dpr)))


session.windows = [windows.Node(native(QRect(100, 100, 600, 400)), [windows.Node(native(QRect(150, 150, 200, 100)))])]
overlay._update_hover(QPoint(200, 200))
assert overlay.hover_rect() == QRect(100, 100, 600, 400), overlay.hover_rect()


def wheel(dy):
    overlay.wheelEvent(QWheelEvent(QPointF(200, 200), QPointF(200, 200), QPoint(), QPoint(0, dy),
                                   Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))


wheel(-120)  # nach unten: kleineres Element
assert overlay.hover_rect() == QRect(150, 150, 200, 100), overlay.hover_rect()
wheel(-120)  # kleiner geht nicht
assert overlay.hover_rect() == QRect(150, 150, 200, 100)
wheel(120)
assert overlay.hover_rect() == QRect(100, 100, 600, 400)
wheel(-120)
drag(QPoint(200, 200))  # Klick ohne Ziehen übernimmt das markierte Element
assert overlay.sel == QRect(150, 150, 200, 100), overlay.sel
assert overlay.hover_rect() is None, "mit Auswahl keine Fenster-Markierung mehr"
print("Fenster-Erkennung: ok")

# Textmodus: erkannte Wörter (hier vorgegeben, echte Erkennung prüft der Smoke-Test)
overlay.clear_selection()
overlay.sel = selection
overlay._place_toolbar()
words = ["Rechnung", "Nr.", "4711", "Grüße", "aus", "Köln"]
overlay.ocr_words = [ocr.Word(i // 3, text, QRect(250 + (i % 3) * 120, 200 + (i // 3) * 40, 100, 20))
                     for i, text in enumerate(words)]
overlay.toolbar.set_ocr_checked(True)
drag(QPoint(380, 210), QPoint(400, 250))  # von "Nr." bis "aus"
assert ocr.selected_text(overlay.ocr_words, overlay.ocr_anchor, overlay.ocr_end) == "Nr. 4711\nGrüße aus"
overlay.grab(QRect(150, 100, 1100, 650)).save(str(out_dir / "draw_text_mode.png"))
overlay.mouseDoubleClickEvent(QMouseEvent(QEvent.MouseButtonDblClick, QPointF(500, 250),
                                          QPointF(overlay.mapToGlobal(QPoint(500, 250))),
                                          Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
assert (overlay.ocr_anchor, overlay.ocr_end) == (5, 5), "Doppelklick markiert genau ein Wort"
overlay.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_A, Qt.ControlModifier))
assert (overlay.ocr_anchor, overlay.ocr_end) == (0, 5), "Strg+A markiert alles"
overlay.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Right, Qt.NoModifier))
assert overlay.sel == selection, "Pfeiltasten verschieben im Textmodus nichts"
mouse(QEvent.MouseButtonPress, QPoint(500, 500), Qt.RightButton)
assert overlay.ocr_words is None and not overlay.toolbar.ocr_button.isChecked(), "Rechtsklick beendet den Textmodus"
assert overlay.sel == selection, "Auswahl bleibt"
overlay.ocr_words = [ocr.Word(0, "Köln", QRect(250, 200, 100, 20))]
overlay.copy_ocr_text()  # ohne Markierung: alles; beendet die Aufnahme
assert QApplication.clipboard().text() == "Köln", QApplication.clipboard().text()
print("Textmodus: ok")

# Angeheftetes Bild bearbeiten: vorhandene Zeichnung bleibt, Zeichnen bei Zoom 2, Text mehrfach kopieren
raw = QPixmap(300, 200)
raw.fill(Qt.white)
existing = Shape("rect", (QPoint(10, 10), QPoint(60, 40)), QColor("#FF3B30"), 4)
pin = PinWindow(raw, QPoint(300, 300), output.copy_to_clipboard, lambda p: None, True, [existing])
pin.show()
pin.set_editing(True)
assert pin.toolbar.isVisible() and not pin.toolbar.findChild(QToolButton, "pin").isVisible()
assert pin.toolbar.undo_button.isVisible() and not pin.toolbar.edit_button.isVisible(), "gleich aufgeklappt"
assert pin.toolbar.y() > pin.image_rect().translated(pin.pos()).bottom(), "Leiste unter dem Bild"
pin.set_zoom(2.0, QPointF(pin.image_pos()))


def pin_mouse(kind, image_point, button=Qt.LeftButton):
    pos = QPointF(pin.margin, pin.margin) + QPointF(image_point) * pin.zoom
    event = QMouseEvent(kind, pos, QPointF(pin.mapToGlobal(pos)), button,
                        button if kind != QEvent.MouseButtonRelease else Qt.NoButton, Qt.NoModifier)
    {QEvent.MouseButtonPress: pin.mousePressEvent, QEvent.MouseMove: pin.mouseMoveEvent,
     QEvent.MouseButtonRelease: pin.mouseReleaseEvent, QEvent.MouseButtonDblClick: pin.mouseDoubleClickEvent}[kind](event)


for button in pin.toolbar.tools.buttons():
    button.setChecked(button.property("tool") == "line")
pin_mouse(QEvent.MouseButtonPress, QPoint(100, 100))
pin_mouse(QEvent.MouseMove, QPoint(200, 150))
pin_mouse(QEvent.MouseButtonRelease, QPoint(200, 150))
assert [s.kind for s in pin.shapes] == ["rect", "line"], pin.shapes
assert pin.shapes[1].points[0] == QPoint(100, 100) and pin.shapes[1].points[-1] == QPoint(200, 150), "Bildkoordinaten"
result = pin.rendered().toImage()
assert result.size() == raw.size() and result.pixelColor(150, 125) != QColor(Qt.white), "Linie im Ergebnis"
assert result.pixelColor(10, 25) != QColor(Qt.white), "alte Zeichnung im Ergebnis"
pin.undo()
assert len(pin.shapes) == 1, "Rückgängig im angehefteten Bild"
pin.toolbar.clear_tool()

pin.ocr_words = [ocr.Word(0, "Kunde", QRect(20, 80, 60, 15)), ocr.Word(0, "4711", QRect(90, 80, 40, 15)),
                 ocr.Word(1, "Köln", QRect(20, 110, 50, 15))]
pin_mouse(QEvent.MouseButtonDblClick, QPoint(100, 85))
pin.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_C, Qt.ControlModifier))
assert QApplication.clipboard().text() == "4711" and pin.isVisible(), "kopieren lässt das Bild offen"
pin_mouse(QEvent.MouseButtonPress, QPoint(30, 85))
pin_mouse(QEvent.MouseMove, QPoint(40, 115))
pin_mouse(QEvent.MouseButtonRelease, QPoint(40, 115))
pin.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_C, Qt.ControlModifier))
assert QApplication.clipboard().text() == "Kunde 4711\nKöln", QApplication.clipboard().text()
pin.grab().save(str(out_dir / "draw_pin.png"))
pin.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
assert pin.ocr_words is None and pin.editing, "Esc beendet erst den Textmodus"
pin.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
assert not pin.editing and not pin.toolbar.isVisible() and pin.isVisible(), "dann das Bearbeiten, Bild bleibt"
assert len(pin.shapes) == 1
pin.close()
print("Angeheftetes Bild bearbeiten: ok")

# Schnellkopie: keine Leiste, Loslassen kopiert sofort; Klick übernimmt das Fenster unter der Maus
for how in ("drag", "click"):
    copied = []
    quick = CaptureSession(copied.append, lambda p: None, lambda p, pos, shapes: None, lambda: None, quick=True)
    overlay = quick.overlays[0]
    if how == "drag":
        mouse(QEvent.MouseButtonPress, QPoint(100, 100))
        mouse(QEvent.MouseMove, QPoint(250, 180))
        assert not overlay.toolbar.isVisible()
        mouse(QEvent.MouseButtonRelease, QPoint(250, 180))
        expected = QSize(150, 80) * overlay.dpr
    else:
        quick.windows = [windows.Node(QRect(overlay.screen_ref.geometry().topLeft() + QPoint(40, 50),
                                            QSize(round(300 * overlay.dpr), round(200 * overlay.dpr))))]
        overlay._update_hover(QPoint(100, 100))
        drag(QPoint(100, 100))
        expected = QSize(round(300 * overlay.dpr), round(200 * overlay.dpr))
    assert len(copied) == 1 and copied[0].size() == expected, (how, copied and copied[0].size())
    assert not quick.overlays, "Aufnahme ist danach zu Ende"
print("Schnellkopie: ok")
