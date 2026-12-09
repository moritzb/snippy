"""Angeheftetes Bild: rahmenlos, immer im Vordergrund, Mausrad zoomt, Strg+Mausrad ändert die Deckkraft.

Per Rechtsklick → Bearbeiten erscheint dieselbe Toolbar wie bei der Aufnahme: weiter zeichnen oder Text
markieren und kopieren, beliebig oft, ohne dass das Bild verschwindet.
"""

from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QColor, QGuiApplication, QKeySequence, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QMenu, QToolButton, QWidget

from . import style
from .editing import Editing, is_save_as
from .i18n import t
from .toolbar import Toolbar

MIN_ZOOM, MAX_ZOOM = 0.1, 8.0
SHADOW = 10  # Breite des Schattens in Pixeln
MIN_OPACITY = 0.2  # ganz durchsichtig wäre das Bild nicht mehr zu finden
OPACITY_STEP = 0.1
OPACITY_CHOICES = (100, 80, 60, 40)  # Prozent im Rechtsklick-Menü


class PinWindow(Editing, QWidget):
    def __init__(self, pixmap: QPixmap, top_left: QPoint, on_copy, on_save, shadow: bool = True, shapes=()):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setAttribute(Qt.WA_MacAlwaysShowToolWindow)  # Mac: sonst weg, wenn Snippy nicht vorn ist
        self.setAttribute(Qt.WA_TranslucentBackground)  # Schattenrand durchsichtig
        self.pixmap, self._on_copy, self._on_save = pixmap, on_copy, on_save  # pixmap: ohne Zeichnungen
        self.image, self.dpr = pixmap.toImage(), pixmap.devicePixelRatio()
        self.base_size = pixmap.deviceIndependentSize()
        self.zoom = 1.0
        self.opacity = 1.0  # eigener Wert, windowOpacity() liefert gerundete Zwischenstufen
        self.margin = SHADOW if shadow else 0
        self.drag: str | None = None  # Zeichen-Aktion beim Bearbeiten
        self.drag_start = QPoint()
        self._drag_offset: QPoint | None = None  # Fenster verschieben
        self._hover = False
        self.editing = False
        self.setMouseTracking(True)

        # eigene kleine Fenster-Leiste unter dem Bild, die den Fokus beim Bild lässt (Strg+C, Esc)
        toolbar = Toolbar(self)
        toolbar.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                               | Qt.WindowDoesNotAcceptFocus)
        toolbar.setAttribute(Qt.WA_MacAlwaysShowToolWindow)
        toolbar.hide_action("pin")
        toolbar.expand()  # „Bearbeiten“ ist hier schon gewählt
        toolbar.findChild(QToolButton, "close").setToolTip(t("Bearbeiten beenden (Esc)"))
        self._init_editing(toolbar, shapes)
        self._layout(top_left)

    # Das Fenster ist um den Schattenrand größer als das Bild; gerechnet wird mit der Bildposition.
    def image_pos(self) -> QPoint:
        return self.pos() + QPoint(self.margin, self.margin)

    def image_rect(self) -> QRect:
        return QRect(QPoint(self.margin, self.margin), (self.base_size * self.zoom).toSize())

    def edit_area(self) -> QRect:
        return QRect(QPoint(0, 0), self.base_size.toSize())

    def rendered(self) -> QPixmap:
        """Bild mit Zeichnungen, in echten Pixeln."""
        return self._render(self.pixmap, QPoint())

    def _layout(self, image_top_left: QPoint):
        size = (self.base_size * self.zoom).toSize()
        self.resize(size.width() + 2 * self.margin, size.height() + 2 * self.margin)
        self.move(image_top_left - QPoint(self.margin, self.margin))
        self._place_toolbar()
        self.update()

    def set_shadow(self, on: bool):
        image_top_left = self.image_pos()  # Bild bleibt stehen, nur der Rand ändert sich
        self.margin = SHADOW if on else 0
        self._layout(image_top_left)

    def set_zoom(self, zoom: float, anchor_global: QPointF):
        """Zoomt so, dass der Punkt unter der Maus an derselben Stelle bleibt."""
        zoom = min(max(zoom, MIN_ZOOM), MAX_ZOOM)
        rel = (anchor_global - QPointF(self.image_pos())) / self.zoom  # Punkt in Bildkoordinaten
        self.zoom = zoom
        self.commit_text()  # das Textfeld würde sonst nicht mitwandern
        self._layout((anchor_global - rel * zoom).toPoint())

    def set_opacity(self, opacity: float):
        self.opacity = round(min(max(opacity, MIN_OPACITY), 1.0), 2)
        self.setWindowOpacity(self.opacity)

    # ---------- Bearbeiten ----------
    def set_editing(self, on: bool):
        if not on:
            self.commit_text()
            self.exit_text_mode()
            self.toolbar.clear_tool()
            self.picked = None
        self.editing = on
        self._place_toolbar()
        if on:
            self.activateWindow()
            self.setFocus()
        self.update()

    def _place_toolbar(self):
        if not self.editing:
            self.toolbar.hide()
            return
        self.toolbar.adjustSize()
        size, gap = self.toolbar.size(), 6
        image = self.image_rect().translated(self.pos())
        screen = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        x = min(max(image.right() + 1 - size.width(), screen.left()), screen.right() + 1 - size.width())
        y = image.bottom() + 1 + gap
        if y + size.height() > screen.bottom() + 1:  # kein Platz unten: über das Bild
            y = max(image.top() - gap - size.height(), screen.top())
        self.toolbar.move(x, y)
        self.toolbar.show()
        self.toolbar.raise_()

    def run_action(self, name: str):
        if name == "copy":
            self._on_copy(self.rendered())
        elif name in ("save", "save_as"):
            self._on_save(self.rendered(), ask=name == "save_as")
        elif name == "close":
            self.set_editing(False)

    def _to_image(self, pos: QPointF) -> QPoint:
        return ((pos - QPointF(self.margin, self.margin)) / self.zoom).toPoint()

    # ---------- Maus und Tastatur ----------
    def moveEvent(self, _event):
        self._place_toolbar()

    def wheelEvent(self, event):
        steps = event.angleDelta().y() / 120
        if event.modifiers() & Qt.ControlModifier:
            self.set_opacity(self.opacity + OPACITY_STEP * steps)
        elif self.editing and self._edit_wheel(round(steps) or (steps > 0) - (steps < 0)):
            self._update_cursor(event.position())  # Punkt zeigt gleich die neue Größe
        else:
            self.set_zoom(self.zoom * 1.1**steps, event.globalPosition())

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        if self.editing:
            self.commit_text()
            pos = self._to_image(event.position())
            self.drag_start, self.wheel_merge = pos, None
            if self.edit_area().contains(pos) and self._edit_press(pos):
                self.update()
                return
        self._drag_offset = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self.drag:
            pos = self._to_image(event.position())
            area = self.edit_area()
            self._edit_move(QPoint(min(max(pos.x(), 0), area.width()), min(max(pos.y(), 0), area.height())))
            self.update()
        elif self._drag_offset is not None:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
        elif self.editing:
            self._update_cursor(event.position())

    def _update_cursor(self, widget_pos: QPointF):
        pos = self._to_image(widget_pos)
        cursor = self._edit_cursor(pos) if self.edit_area().contains(pos) else None
        self.setCursor(cursor if cursor is not None else Qt.ArrowCursor)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        if event.button() == Qt.LeftButton and self.drag:
            drag, self.drag = self.drag, None
            self._edit_release(drag)
            self.update()

    def mouseDoubleClickEvent(self, event):
        if self.editing:  # beim Bearbeiten schließt ein Doppelklick nicht, er markiert höchstens ein Wort
            self._edit_double_click(self._to_image(event.position()))
        else:
            self.close()

    def keyPressEvent(self, event):
        if not self.editing:
            if event.key() == Qt.Key_Escape:
                self.close()
        elif self._edit_key(event):
            pass
        elif event.key() == Qt.Key_Escape:  # erst Werkzeug abwählen, dann Bearbeiten beenden
            if self.toolbar.tool:
                self.toolbar.clear_tool()
            else:
                self.set_editing(False)
        elif event.matches(QKeySequence.Copy):
            self.run_action("copy")
        elif is_save_as(event):
            self.run_action("save_as")
        elif event.matches(QKeySequence.Save):
            self.run_action("save")

    def enterEvent(self, _event):
        self._hover = True
        self.update()

    def leaveEvent(self, _event):
        self._hover = False
        self.update()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        edit = menu.addAction(t("Bearbeiten"))
        edit.setCheckable(True)
        edit.setChecked(self.editing)
        edit.toggled.connect(self.set_editing)
        menu.addSeparator()
        menu.addAction(t("Kopieren"), lambda: self.run_action("copy"))
        menu.addAction(t("Speichern"), lambda: self.run_action("save"))
        menu.addAction(t("Speichern unter …"), lambda: self.run_action("save_as"))
        shadow = menu.addAction(t("Schatten"))
        shadow.setCheckable(True)
        shadow.setChecked(self.margin > 0)
        shadow.toggled.connect(self.set_shadow)
        menu.addAction(t("Originalgröße"), lambda: self.set_zoom(1.0, QPointF(self.image_pos())))
        opacity = menu.addMenu(t("Deckkraft (Strg+Mausrad)"))
        for percent in OPACITY_CHOICES:
            choice = opacity.addAction(f"{percent} %", lambda p=percent: self.set_opacity(p / 100))
            choice.setCheckable(True)
            choice.setChecked(round(self.opacity * 100) == percent)
        menu.addSeparator()
        menu.addAction(t("Schließen"), self.close)
        menu.exec(event.globalPos())

    def paintEvent(self, _event):
        p = QPainter(self)
        image = self.image_rect()
        if self.margin:
            # weicher Schatten aus immer blasseren Rahmen direkt ums Bild (nicht versetzt, sonst Lücke unten)
            for i in range(self.margin):
                alpha = int(60 * (1 - i / self.margin) ** 2)
                p.setPen(QColor(0, 0, 0, alpha))
                p.drawRect(image.adjusted(-i - 1, -i - 1, i, i))
        p.save()
        p.setClipRect(image)
        p.translate(self.margin, self.margin)
        p.scale(self.zoom, self.zoom)
        p.setRenderHint(QPainter.SmoothPixmapTransform, self.zoom != 1.0)
        p.drawPixmap(QPointF(0, 0), self.pixmap)
        self._paint_edits(p)
        p.restore()
        if self._hover or self.editing:
            p.setPen(QPen(style.ACCENT, 1))
            p.drawRect(image.adjusted(0, 0, -1, -1))
