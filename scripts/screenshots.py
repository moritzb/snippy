"""Erzeugt die Bilder für die README in docs/images – auf einem erfundenen Desktop, nie vom echten Bildschirm.

Aufruf: python scripts/screenshots.py
"""

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QLinearGradient, QMouseEvent, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QTabWidget

from snippy import i18n, settings
from snippy.app import tray_icon
from snippy.capture import Overlay
from snippy.pin import PinWindow
from snippy.settings_window import SettingsWindow

OUT = Path(__file__).resolve().parents[1] / "docs" / "images"
OUT.mkdir(parents=True, exist_ok=True)
app = QApplication(sys.argv)
screen = QGuiApplication.primaryScreen()
dpr = screen.devicePixelRatio()
size = screen.geometry().size()

WINDOW = QRect(160, 110, 1000, 600)  # das erfundene Programmfenster
TEXT = ("Projekt Möwe – Statusbericht", "Meilenstein 3 ist abgeschlossen, alle Tests laufen.",
        "Nächster Schritt: Beta für 40 Testpersonen.", "Kontakt: Team Nord, Raum 2.14",
        "Konto: DE00 1234 5678 9012 3456 78")
BARS = (("Jan", 42, "#1A9FFF"), ("Feb", 55, "#1A9FFF"), ("Mär", 48, "#1A9FFF"), ("Apr", 71, "#34C759"),
        ("Mai", 64, "#1A9FFF"), ("Jun", 88, "#34C759"))


def desktop() -> QPixmap:
    pixmap = QPixmap(size * dpr)
    pixmap.setDevicePixelRatio(dpr)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.Antialiasing)
    gradient = QLinearGradient(0, 0, size.width(), size.height())
    gradient.setColorAt(0, QColor("#1D3557"))
    gradient.setColorAt(1, QColor("#457B9D"))
    p.fillRect(QRect(QPoint(), size), gradient)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 60))
    p.drawRoundedRect(QRectF(WINDOW).translated(0, 6), 10, 10)  # Fensterschatten
    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(QRectF(WINDOW), 8, 8)
    p.setBrush(QColor("#F1F3F5"))
    p.drawRoundedRect(QRectF(WINDOW.x(), WINDOW.y(), WINDOW.width(), 40), 8, 8)
    p.fillRect(QRect(WINDOW.x(), WINDOW.y() + 30, WINDOW.width(), 10), QColor("#F1F3F5"))
    font = QFont("Segoe UI")
    font.setPixelSize(14)
    p.setFont(font)
    p.setPen(QColor("#333333"))
    p.drawText(QRect(WINDOW.x() + 16, WINDOW.y(), 600, 40), Qt.AlignVCenter, "Statusbericht.docx – Editor")
    left = WINDOW.x() + 40
    for i, line in enumerate(TEXT):
        font.setPixelSize(26 if i == 0 else 17)
        font.setBold(i == 0)
        p.setFont(font)
        p.setPen(QColor("#1D1D1F" if i == 0 else "#3A3A3C"))
        p.drawText(QPoint(left, WINDOW.y() + 100 + i * 44 + (10 if i else 0)), line)
    chart = QRect(WINDOW.x() + 560, WINDOW.y() + 300, 400, 260)
    p.setPen(QColor("#D0D4D8"))
    p.drawLine(chart.bottomLeft(), chart.bottomRight())
    font.setPixelSize(13)
    font.setBold(False)
    p.setFont(font)
    for i, (month, value, color) in enumerate(BARS):
        bar = QRect(chart.x() + 20 + i * 64, chart.bottom() - value * 2.4, 40, value * 2.4)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(bar), 4, 4)
        p.setPen(QColor("#6B7280"))
        p.drawText(QRect(bar.x() - 10, chart.bottom() + 6, 60, 20), Qt.AlignHCenter, month)
    p.end()
    return pixmap


session = SimpleNamespace(quick=False, windows=[], selection_started=lambda owner: None,
                          finish=lambda *a, **k: None)


def overlay() -> Overlay:
    o = Overlay(session, screen, desktop())
    o.resize(size)
    return o


def mouse(o, kind, pos):
    event = QMouseEvent(kind, QPointF(pos), QPointF(o.mapToGlobal(pos)), Qt.LeftButton,
                        Qt.LeftButton if kind != QEvent.MouseButtonRelease else Qt.NoButton, Qt.NoModifier)
    {QEvent.MouseButtonPress: o.mousePressEvent, QEvent.MouseMove: o.mouseMoveEvent,
     QEvent.MouseButtonRelease: o.mouseReleaseEvent}[kind](event)


def drag(o, *points):
    mouse(o, QEvent.MouseButtonPress, points[0])
    for point in points[1:]:
        mouse(o, QEvent.MouseMove, point)
    mouse(o, QEvent.MouseButtonRelease, points[-1])


def use(o, tool):
    for button in o.toolbar.tools.buttons():
        button.setChecked(button.property("tool") == tool)


def save(pixmap: QPixmap, name: str):
    assert pixmap.save(str(OUT / name)), name
    print("gespeichert:", OUT / name)


# 0) Logo für den Kopf der README
save(tray_icon(256).pixmap(256, 256), "logo.png")

# 1) Auswahl mit Zeichnungen und Leiste
i18n.set_language("de")  # nicht von der Windows-Sprache abhängig
o = overlay()
o.sel = QRect(180, 150, 960, 520)
o._place_toolbar()
o.toolbar.expand()  # Stift: Werkzeuge einblenden
use(o, "rect")
drag(o, QPoint(700, 395), QPoint(1130, 650))
use(o, "marker")
drag(o, QPoint(198, 256), QPoint(640, 256))
use(o, "blur")
drag(o, QPoint(195, 365), QPoint(520, 395))
use(o, "counter")
drag(o, QPoint(205, 230))
drag(o, QPoint(205, 322))
use(o, "text")
drag(o, QPoint(420, 540))
o.text_edit.setPlainText("Bestes Quartal!")
o.commit_text()
app.sendPostedEvents(None, QEvent.DeferredDelete)  # Eingabefeld wirklich entfernen
use(o, "arrow")  # zuletzt: Optionszeile mit Farben bleibt sichtbar
drag(o, QPoint(560, 560), QPoint(905, 450))
o.picked = None
save(o.grab(QRect(150, 110, 1020, 680)), "edit.png")

# 2) Lupe mit Farbwert vor der Auswahl; ihre Hinweise je Sprache, für README.md (englisch) und README.de.md
for language, suffix in (("de", ""), ("en", "-en")):
    i18n.set_language(language)
    o = overlay()
    o.cursor_pos = QPoint(1080, 600)  # im grünen Juni-Balken
    save(o.grab(QRect(880, 400, 420, 440)), f"color-picker{suffix}.png")
i18n.set_language("de")

# 3) Texterkennung: Wörter markieren und kopieren (echte Windows-OCR)
o = overlay()
o.sel = QRect(180, 160, 560, 260)
o._place_toolbar()
o.toolbar.ocr_button.setChecked(True)
first = o.ocr_words[4].rect.center()
last = o.ocr_words[16].rect.center() if len(o.ocr_words) > 16 else o.ocr_words[-1].rect.center()
drag(o, first, last)
save(o.grab(QRect(30, 130, 730, 360)), "text-recognition.png")

# 4) Angeheftetes Bild mit Schatten über dem Desktop
background = desktop()
chart = background.copy(QRect(QPoint(715, 395) * dpr, QPoint(1145, 700) * dpr))
chart.setDevicePixelRatio(dpr)
pin = PinWindow(chart, QPoint(0, 0), lambda p: None, lambda p: None, True)
pin._hover = True
scene = QPixmap(QRect(0, 0, 560, 380).size() * dpr)
scene.setDevicePixelRatio(dpr)
p = QPainter(scene)
p.drawPixmap(QPoint(0, 0), background, QRect(QPoint(1300, 60) * dpr, QPoint(1860, 440) * dpr))  # nur Hintergrund
p.drawPixmap(QPoint(55, 25), pin.grab())
p.end()
save(scene, "pin.png")

# 5) Einstellungen: Leiste anpassen, je Sprache
for language, suffix in (("de", ""), ("en", "-en")):
    i18n.set_language(language)
    window = SettingsWindow(settings.defaults(), False, lambda new, start: None)
    window.findChild(QTabWidget).setCurrentIndex(2)
    window.show()
    app.processEvents()
    save(window.grab(), f"settings-toolbar{suffix}.png")
    window.close()
