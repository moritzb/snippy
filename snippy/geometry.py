"""Reine Rechteck-Logik für die Auswahl (ohne Fenster, gut testbar)."""

from PySide6.QtCore import QPoint, QRect, QSize


def _edges(r: QRect) -> tuple[int, int, int, int]:
    # rechte/untere Kante exklusiv, um QRect.right() = x + w - 1 zu umgehen
    return r.x(), r.y(), r.x() + r.width(), r.y() + r.height()


def from_points(a: QPoint, b: QPoint) -> QRect:
    return QRect(min(a.x(), b.x()), min(a.y(), b.y()), abs(b.x() - a.x()), abs(b.y() - a.y()))


def clamp_point(pos: QPoint, bounds: QRect) -> QPoint:
    """Hält pos im Bereich; die rechte/untere Kante (exklusiv) ist erlaubt, damit das letzte Pixel mit drin ist."""
    bx0, by0, bx1, by1 = _edges(bounds)
    return QPoint(min(max(pos.x(), bx0), bx1), min(max(pos.y(), by0), by1))


def handle_points(r: QRect) -> dict[str, QPoint]:
    x0, y0, x1, y1 = _edges(r)
    xm, ym = (x0 + x1) // 2, (y0 + y1) // 2
    return {
        "tl": QPoint(x0, y0), "t": QPoint(xm, y0), "tr": QPoint(x1, y0), "r": QPoint(x1, ym),
        "br": QPoint(x1, y1), "b": QPoint(xm, y1), "bl": QPoint(x0, y1), "l": QPoint(x0, ym),
    }


def hit_test(r: QRect, pos: QPoint, grip: int = 6) -> str | None:
    """Welcher Anfasser liegt unter pos: Handle-Name, 'move' oder None."""
    x0, y0, x1, y1 = _edges(r)
    near_l, near_r = abs(pos.x() - x0) <= grip, abs(pos.x() - x1) <= grip
    near_t, near_b = abs(pos.y() - y0) <= grip, abs(pos.y() - y1) <= grip
    in_x, in_y = x0 - grip <= pos.x() <= x1 + grip, y0 - grip <= pos.y() <= y1 + grip
    vertical = "t" if near_t and in_x else "b" if near_b and in_x else ""
    horizontal = "l" if near_l and in_y else "r" if near_r and in_y else ""
    if vertical or horizontal:
        return vertical + horizontal
    if x0 < pos.x() < x1 and y0 < pos.y() < y1:
        return "move"
    return None


def resize(r: QRect, handle: str, pos: QPoint, bounds: QRect) -> QRect:
    """Zieht die Kanten des Handles auf pos; über die Gegenkante hinaus wird gespiegelt."""
    x0, y0, x1, y1 = _edges(r)
    clamped = clamp_point(pos, bounds)
    px, py = clamped.x(), clamped.y()
    if "l" in handle:
        x0 = px
    if "r" in handle:
        x1 = px
    if "t" in handle:
        y0 = py
    if "b" in handle:
        y1 = py
    return from_points(QPoint(x0, y0), QPoint(x1, y1))


def move(r: QRect, dx: int, dy: int, bounds: QRect) -> QRect:
    """Verschiebt r, bleibt aber komplett innerhalb von bounds."""
    bx0, by0, bx1, by1 = _edges(bounds)
    x = min(max(r.x() + dx, bx0), bx1 - r.width())
    y = min(max(r.y() + dy, by0), by1 - r.height())
    return QRect(x, y, r.width(), r.height())


def place_beside(pos: QPoint, size: QSize, bounds: QRect, offset: int = 20) -> QPoint:
    """Ecke für eine Box rechts unten neben pos; kippt nach links/oben, wenn kein Platz ist."""
    bx0, by0, bx1, by1 = _edges(bounds)
    x = pos.x() + offset
    if x + size.width() > bx1:
        x = pos.x() - offset - size.width()
    y = pos.y() + offset
    if y + size.height() > by1:
        y = pos.y() - offset - size.height()
    return QPoint(max(x, bx0), max(y, by0))


def to_device(r: QRect, dpr: float) -> QRect:
    """Logische Koordinaten -> echte Bildschirmpixel (Kanten einzeln runden, damit nichts verrutscht)."""
    x0, y0, x1, y1 = (round(v * dpr) for v in _edges(r))
    return QRect(x0, y0, x1 - x0, y1 - y0)
