"""Zeichnungen auf dem Screenshot: eine Shape-Klasse für alle Werkzeuge.

Shapes sind unveränderlich; Verschieben erzeugt eine neue Shape. So reicht für Rückgängig/Wiederholen
eine Liste von Listen.
"""

import math
from dataclasses import dataclass, replace

from PySide6.QtCore import QLineF, QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPainterPath, QPen, QPolygonF

from . import geometry, style

TOOLS = ("rect", "ellipse", "line", "arrow", "pen", "marker", "text", "mosaic", "blur", "spotlight", "counter", "eraser")

FILLABLE = ("rect", "ellipse")
NO_OPTIONS = ("eraser", "spotlight")  # ohne Farbe und Größe: keine Optionszeile
SPOTLIGHT_DIM = QColor(0, 0, 0, 150)
MIN_SIZE, MAX_SIZE = 1, 30
DEFAULT_SIZE = 4  # Strichstärke beim ersten Start; danach per Mausrad
STROKE_TOOLS = ("line", "arrow", "pen", "marker")  # zeichnen eine Linie: Mauszeiger zeigt deren Breite
MARKER_ALPHA = 90


@dataclass(frozen=True, eq=False)
class Shape:
    kind: str
    points: tuple[QPoint, ...]
    color: QColor
    size: int  # Stufe 1–30; Strichstärke = size, alles andere daraus abgeleitet
    text: str = ""
    number: int = 0
    filled: bool = False

    # Aus der einen Stufe abgeleitet; bei den Presets 2/4/7 entspricht das den früheren festen Werten
    def stroke(self) -> int:
        return self.size

    def width(self) -> int:
        """Breite der Linie, die man sieht (Marker ist deutlich breiter)."""
        return 6 + 3 * self.size if self.kind == "marker" else self.size

    def font_px(self) -> int:
        return 8 + 3 * self.size

    def counter_radius(self) -> int:
        return round(7 + 1.5 * self.size)

    def block(self) -> int:
        return 2 + 2 * self.size

    def resized(self, steps: int) -> "Shape":
        return replace(self, size=min(max(self.size + steps, MIN_SIZE), MAX_SIZE))

    def translated(self, dx: int, dy: int) -> "Shape":
        return replace(self, points=tuple(p + QPoint(dx, dy) for p in self.points))

    def rect(self) -> QRect:
        return geometry.from_points(self.points[0], self.points[-1])

    def is_trivial(self) -> bool:
        """Versehentlicher Klick statt Zeichnung."""
        if self.kind in ("pen", "marker"):
            return len(self.points) < 2
        if self.kind in ("text", "counter"):
            return False
        a, b = self.points[0], self.points[-1]
        return abs(a.x() - b.x()) < 3 and abs(a.y() - b.y()) < 3

    # ---------- Treffer ----------
    def font(self) -> QFont:
        font = QFont(style.UI_FONT)
        font.setPixelSize(self.font_px())
        return font

    def text_rect(self) -> QRect:
        flags = Qt.AlignLeft | Qt.AlignTop
        size = QFontMetrics(self.font()).boundingRect(QRect(0, 0, 10000, 10000), flags, self.text or " ").size()
        return QRect(self.points[0], size)

    def bounds(self) -> QRect:
        """Umrandung für Treffer und Markierung."""
        if self.kind == "text":
            return self.text_rect()
        if self.kind == "counter":
            r = self.counter_radius()
            return QRect(self.points[0] - QPoint(r, r), QSize(2 * r, 2 * r))
        xs, ys = [p.x() for p in self.points], [p.y() for p in self.points]
        pad = self.width() // 2 + 2
        return QRect(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)).adjusted(-pad, -pad, pad, pad)

    def hit(self, pos: QPoint) -> bool:
        if self.kind in ("line", "arrow", "pen", "marker"):
            reach = self.width() / 2 + 4
            if len(self.points) == 1:
                return _dist(pos, self.points[0]) <= reach
            return any(segment_distance(pos, a, b) <= reach for a, b in zip(self.points, self.points[1:]))
        return self.bounds().adjusted(-3, -3, 3, 3).contains(pos)

    # ---------- Zeichnen ----------
    def paint(self, p: QPainter, image: QImage, dpr: float):
        """image/dpr: der eingefrorene Screenshot, für Mosaik und Weichzeichnen. Spotlights malt paint_all."""
        if self.kind == "spotlight":
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        stroke = self.stroke()
        pen = QPen(self.color, stroke, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(self.color if self.filled and self.kind in FILLABLE else Qt.NoBrush)
        a, b = self.points[0], self.points[-1]
        if self.kind == "rect":
            p.setPen(QPen(self.color, stroke, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
            p.drawRect(self.rect())
        elif self.kind == "ellipse":
            p.drawEllipse(self.rect())
        elif self.kind == "line":
            p.drawLine(a, b)
        elif self.kind == "arrow":
            _paint_arrow(p, QPointF(a), QPointF(b), self.color, stroke)
        elif self.kind in ("pen", "marker"):
            if self.kind == "marker":
                color = QColor(self.color)
                color.setAlpha(MARKER_ALPHA)
                p.setPen(QPen(color, self.width(), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            path = QPainterPath(QPointF(a))
            for point in self.points[1:]:
                path.lineTo(QPointF(point))
            p.drawPath(path)  # ein Pfad statt Einzellinien: Marker wird an Überschneidungen nicht dunkler
        elif self.kind in ("mosaic", "blur"):
            _paint_obscured(p, image, dpr, self.rect(), self.block(), smooth=self.kind == "blur")
        elif self.kind == "counter":
            _paint_counter(p, a, self.counter_radius(), self.color, self.number)
        elif self.kind == "text":
            p.setFont(self.font())
            p.drawText(self.text_rect(), Qt.AlignLeft | Qt.AlignTop, self.text)
        p.restore()


def paint_all(p: QPainter, shapes: list[Shape], image: QImage, dpr: float, area: QRect):
    """Alle Zeichnungen, danach außerhalb der Spotlights abdunkeln (auch Zeichnungen dort)."""
    for shape in shapes:
        shape.paint(p, image, dpr)
    lights = [shape.rect() for shape in shapes if shape.kind == "spotlight"]
    if lights:
        dimmed = QPainterPath()
        dimmed.addRect(QRectF(area))
        holes = QPainterPath()
        for light in lights:
            holes.addRect(QRectF(light))
        p.fillPath(dimmed.subtracted(holes), SPOTLIGHT_DIM)


def make(tool: str, start: QPoint, color: QColor, size: int, shapes: list[Shape], filled: bool = False) -> Shape:
    """Neue Shape beim Mausdruck. Nummern zählen ab der höchsten vorhandenen weiter."""
    number = max((s.number for s in shapes if s.kind == "counter"), default=0) + 1 if tool == "counter" else 0
    points = (start,) if tool in ("pen", "marker", "counter", "text") else (start, start)
    return Shape(tool, points, QColor(color), size, number=number, filled=filled and tool in FILLABLE)


def extend(shape: Shape, pos: QPoint) -> Shape:
    """Mausbewegung beim Zeichnen: Freihand sammelt Punkte, alles andere zieht den Endpunkt."""
    if shape.kind in ("pen", "marker"):
        if pos == shape.points[-1]:
            return shape
        return replace(shape, points=(*shape.points, pos))
    return replace(shape, points=(shape.points[0], pos))


def top_hit(shapes: list[Shape], pos: QPoint) -> int | None:
    """Index der obersten Shape unter pos."""
    for i in range(len(shapes) - 1, -1, -1):
        if shapes[i].hit(pos):
            return i
    return None


def segment_distance(p: QPoint, a: QPoint, b: QPoint) -> float:
    dx, dy = b.x() - a.x(), b.y() - a.y()
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return _dist(p, a)
    t = max(0.0, min(1.0, ((p.x() - a.x()) * dx + (p.y() - a.y()) * dy) / length_sq))
    return math.hypot(p.x() - (a.x() + t * dx), p.y() - (a.y() + t * dy))


def _dist(p: QPoint, q: QPoint) -> float:
    return math.hypot(p.x() - q.x(), p.y() - q.y())


def _paint_arrow(p: QPainter, a: QPointF, b: QPointF, color: QColor, stroke: int):
    line = QLineF(a, b)
    if line.length() < 1:
        return
    head = min(4 * stroke + 8, line.length())
    angle = math.radians(line.angle())  # Qt: Grad gegen den Uhrzeigersinn, y nach unten
    ux, uy = math.cos(angle), -math.sin(angle)  # Einheitsvektor a -> b
    base = b - QPointF(ux, uy) * head
    side = QPointF(-uy, ux) * head * 0.45
    p.drawLine(a, base + QPointF(ux, uy) * 1)  # Schaft endet in der Spitze, ragt nicht heraus
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawPolygon(QPolygonF([b, base + side, base - side]))


def _paint_counter(p: QPainter, center: QPoint, r: int, color: QColor, number: int):
    p.setPen(QPen(Qt.white, 2))
    p.setBrush(color)
    p.drawEllipse(center, r, r)
    font = QFont(style.UI_FONT)
    font.setBold(True)
    font.setPixelSize(int(r * 1.1))
    p.setFont(font)
    light = color.lightnessF() > 0.7  # auf Gelb/Weiß dunkle Schrift
    p.setPen(Qt.black if light else Qt.white)
    p.drawText(QRect(center - QPoint(r, r), QSize(2 * r, 2 * r)), Qt.AlignCenter, str(number))


def _paint_obscured(p: QPainter, image: QImage, dpr: float, rect: QRect, block: int, smooth: bool):
    """Mosaik: verkleinern und hart vergrößern. Weichzeichnen: dasselbe mit weicher Vergrößerung."""
    source = geometry.to_device(rect, dpr).intersected(image.rect())
    if source.isEmpty():
        return
    small = image.copy(source).scaled(
        max(1, source.width() // block), max(1, source.height() // block),
        Qt.IgnoreAspectRatio, Qt.SmoothTransformation,
    )
    if smooth:  # zweimal glätten, sonst bleiben Blockkanten sichtbar
        small = small.scaled(max(1, small.width() // 2), max(1, small.height() // 2),
                             Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    p.setRenderHint(QPainter.SmoothPixmapTransform, smooth)
    target = QRect(round(source.x() / dpr), round(source.y() / dpr),
                   round(source.width() / dpr), round(source.height() / dpr))
    p.drawImage(target, small)
