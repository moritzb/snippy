"""Lupe neben der Maus: vergrößerte Pixel, Koordinaten und (vor der Auswahl) Farbwert."""

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen

from . import style
from .i18n import t

CELLS_X, CELLS_Y, ZOOM = 15, 11, 11  # ungerade, damit es ein Mittelpixel gibt
LINE_H = 20
CROSSHAIR = QColor(style.ACCENT.red(), style.ACCENT.green(), style.ACCENT.blue(), 70)
HINT_LINES = ("Shift: Format wechseln", "C: Farbe kopieren")  # je Zeile, damit nichts abgeschnitten wird


def color_text(color: QColor, hex_format: bool) -> str:
    if hex_format:
        return color.name().upper()
    return f"rgb({color.red()}, {color.green()}, {color.blue()})"


def box_size(picking: bool) -> QSize:
    """Beim Farbwählen Koordinaten, Farbe und Hinweise, sonst nur die Koordinaten."""
    lines = 2 + len(HINT_LINES) if picking else 1
    return QSize(CELLS_X * ZOOM, CELLS_Y * ZOOM + lines * LINE_H + 6)


def draw(p: QPainter, image: QImage, center: QPoint, top_left: QPoint, picking: bool, hex_format: bool):
    """center in echten Bildpixeln; top_left ist die linke obere Ecke der Lupe im Overlay."""
    box = QRect(top_left, box_size(picking))
    zoom_rect = QRect(box.x(), box.y(), CELLS_X * ZOOM, CELLS_Y * ZOOM)
    source = QRect(center.x() - CELLS_X // 2, center.y() - CELLS_Y // 2, CELLS_X, CELLS_Y)

    p.save()
    p.setRenderHint(QPainter.Antialiasing, False)
    p.setRenderHint(QPainter.SmoothPixmapTransform, False)  # harte Pixelkanten
    p.fillRect(box, style.PANEL)
    p.drawImage(zoom_rect, image.copy(source))  # außerhalb des Bildes füllt copy() mit Schwarz

    cx = zoom_rect.x() + (CELLS_X // 2) * ZOOM
    cy = zoom_rect.y() + (CELLS_Y // 2) * ZOOM
    p.fillRect(QRect(zoom_rect.x(), cy, zoom_rect.width(), ZOOM), CROSSHAIR)
    p.fillRect(QRect(cx, zoom_rect.y(), ZOOM, zoom_rect.height()), CROSSHAIR)
    p.setPen(QPen(Qt.white, 1))
    p.setBrush(Qt.NoBrush)
    p.drawRect(cx, cy, ZOOM - 1, ZOOM - 1)
    p.setPen(QPen(style.PANEL, 1))
    p.drawRect(box.adjusted(0, 0, -1, -1))

    text_x, y = box.x() + 8, zoom_rect.bottom() + 4
    p.setPen(style.PANEL_TEXT)
    p.drawText(QRect(text_x, y, box.width() - 16, LINE_H), Qt.AlignVCenter, f"{center.x()}, {center.y()}")
    if picking:
        color = image.pixelColor(center)
        y += LINE_H
        p.fillRect(QRect(text_x, y + 4, 10, 10), color)
        p.setPen(QPen(style.PANEL_TEXT, 1))
        p.drawRect(text_x, y + 4, 9, 9)
        p.drawText(QRect(text_x + 16, y, box.width() - 32, LINE_H), Qt.AlignVCenter, color_text(color, hex_format))
        p.setPen(QColor("#B8B8B8"))
        for line in map(t, HINT_LINES):
            y += LINE_H
            p.drawText(QRect(text_x, y, box.width() - 16, LINE_H), Qt.AlignVCenter, line)
    p.restore()
