"""Aufnahme: friert jeden Monitor ein, lässt einen Bereich auswählen und darauf zeichnen."""

import sys

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QCursor, QGuiApplication, QKeySequence, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from . import geometry, magnifier, redact, style, windows
from .editing import Editing, is_save_as
from .toolbar import Toolbar

if sys.platform == "darwin":
    from . import macos

_CURSORS = {
    "tl": Qt.SizeFDiagCursor, "br": Qt.SizeFDiagCursor, "tr": Qt.SizeBDiagCursor, "bl": Qt.SizeBDiagCursor,
    "t": Qt.SizeVerCursor, "b": Qt.SizeVerCursor, "l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor,
    "move": Qt.SizeAllCursor,
}
_RESIZE = frozenset(_CURSORS) - {"move"}


class CaptureSession:
    """Ein Overlay pro Monitor. Es gibt immer höchstens eine Auswahl."""

    # shortcut: eine Auswahl bleibt auf einem Monitor (robust bei gemischter Skalierung),
    # monitorübergreifend erst, wenn es wirklich gebraucht wird

    def __init__(self, on_copy, on_save, on_pin, on_done, quick: bool = False):
        self._on_copy, self._on_save, self._on_pin, self._on_done = on_copy, on_save, on_pin, on_done
        self.quick = quick  # Schnellkopie: ohne Leiste, Loslassen der Maus kopiert sofort
        # erst alle Monitore aufnehmen, dann Overlays zeigen, sonst wären sie selbst im Bild
        shots = [(screen, screen.grabWindow(0)) for screen in QGuiApplication.screens()]
        self.windows = windows.snapshot()  # Fenster passend zum eingefrorenen Bild
        self.overlays = [Overlay(self, screen, pixmap) for screen, pixmap in shots]
        for overlay in self.overlays:
            overlay.show()
            if sys.platform == "darwin":
                macos.float_overlay(overlay)  # nach show(): Qt setzt die Fensterebene beim Anzeigen
        active = QGuiApplication.screenAt(QCursor.pos())
        for overlay in self.overlays:
            if overlay.screen_ref is active:
                overlay.activateWindow()
                overlay.raise_()

    def selection_started(self, owner):
        for overlay in self.overlays:
            if overlay is not owner:
                overlay.clear_selection()

    def finish(self, action=None, pixmap=None, global_pos=None, shapes=()):
        for overlay in self.overlays:
            overlay.close()
        self.overlays.clear()
        try:
            if action == "copy":
                self._on_copy(pixmap)
            elif action in ("save", "save_as"):
                self._on_save(pixmap, ask=action == "save_as")  # Dialog erst nach dem Schließen der Overlays
            elif action == "pin":
                self._on_pin(pixmap, global_pos, shapes)
        finally:
            self._on_done()  # sonst blockiert ein Fehler alle weiteren Aufnahmen


class Overlay(Editing, QWidget):
    hex_format = True  # Klassenattribut: Shift-Wahl gilt für alle Monitore und bleibt bis zum Beenden

    def __init__(self, session: CaptureSession, screen, pixmap):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setAttribute(Qt.WA_MacAlwaysShowToolWindow)  # Mac: Tool-Fenster sonst unsichtbar, solange Snippy hinten
        self.session, self.screen_ref = session, screen
        self.pixmap = pixmap
        # echte Pixel pro logischem Pixel; aus der Bildgröße, damit es auch bei 125 %/150 % stimmt
        self.dpr = pixmap.width() / screen.geometry().width()
        pixmap.setDevicePixelRatio(self.dpr)
        self.image = pixmap.toImage()  # für Pixelfarben, Lupe und Mosaik
        self.sel: QRect | None = None
        # "new", "move", Handle-Name oder eine Zeichen-Aktion ("draw", "shape", "erase", "ocr")
        self.drag: str | None = None
        self.drag_start, self.drag_rect = QPoint(), QRect()

        # Fenster-Erkennung vor der Auswahl: Kette vom Fenster bis zum kleinsten Element unter der Maus
        self.hover_chain: list[QRect] = []
        self.hover_level = 0  # 0 = ganzes Fenster; Mausrad nach unten = kleinere Elemente

        self.winId()  # natives Fenster anlegen, damit setScreen vor dem Anzeigen greift
        self.windowHandle().setScreen(screen)
        self.setGeometry(screen.geometry())
        local = self.mapFromGlobal(QCursor.pos())
        self.cursor_pos: QPoint | None = local if self.rect().contains(local) else None
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)

        self._init_editing(Toolbar(self))
        self.toolbar.hide()
        self._update_hover(self.cursor_pos)

    # ---------- Toolbar ----------
    def _place_toolbar(self):
        if self.session.quick or self.sel is None or self.drag == "new" or self.drag == "move" or self.drag in _RESIZE:
            self.toolbar.hide()
            return
        self.toolbar.adjustSize()
        size, gap = self.toolbar.size(), 6
        x = min(max(self.sel.x() + self.sel.width() - size.width(), 0), self.width() - size.width())
        y = self.sel.y() + self.sel.height() + gap
        if y + size.height() > self.height():  # kein Platz unten: über die Auswahl, notfalls hinein
            y = self.sel.y() - gap - size.height()
            if y < 0:
                y = self.sel.y() + self.sel.height() - size.height() - gap
        self.toolbar.move(x, y)
        self.toolbar.show()
        self.toolbar.raise_()

    def edit_area(self) -> QRect:
        return self.sel

    def run_action(self, name: str):
        if name == "close":
            self.session.finish()
        else:
            self.finish(name)

    def copy_ocr_text(self):
        super().copy_ocr_text()
        self.session.finish()  # Aufnahme ist damit fertig (beim angehefteten Bild geht es weiter)

    # ---------- Fenster-Erkennung ----------
    def _native_scale(self) -> float:
        """Faktor zwischen Overlay-Punkten und den Koordinaten von windows.snapshot()."""
        return self.dpr if windows.PHYSICAL_PIXELS else 1.0

    def hover_rect(self) -> QRect | None:
        """Markiertes Fenster/Element in Overlay-Koordinaten (nur vor der Auswahl)."""
        if self.sel is not None or not self.hover_chain:
            return None
        native = self.hover_chain[min(self.hover_level, len(self.hover_chain) - 1)]
        # Windows liefert echte Pixel; Annahme: Qt behält den Monitor-Ursprung in echten Pixeln bei.
        # macOS liefert Punkte wie Qt, dann ist der Faktor 1.
        origin, scale = self.screen_ref.geometry().topLeft(), self._native_scale()
        x0, y0 = (native.x() - origin.x()) / scale, (native.y() - origin.y()) / scale
        x1 = (native.x() + native.width() - origin.x()) / scale
        y1 = (native.y() + native.height() - origin.y()) / scale
        local = QRect(round(x0), round(y0), round(x1) - round(x0), round(y1) - round(y0))
        return local.intersected(self.rect())

    def _update_hover(self, pos: QPoint | None):
        old = self.hover_rect()
        if pos is None:
            self.hover_chain = []
        else:
            origin, scale = self.screen_ref.geometry().topLeft(), self._native_scale()
            native = QPoint(origin.x() + round(pos.x() * scale), origin.y() + round(pos.y() * scale))
            chain = windows.chain_at(self.session.windows, native)
            if not chain or not self.hover_chain or chain[0] != self.hover_chain[0]:
                self.hover_level = 0  # anderes Fenster: wieder beim ganzen Fenster anfangen
            self.hover_chain = chain
        new = self.hover_rect()
        if old != new:
            # Abdunklung hat ein Loch an der Markierung: alten und neuen Bereich neu zeichnen
            for rect in (old, new):
                if rect is not None:
                    self.update(rect.adjusted(-3, -30, 3, 3))  # inkl. Rahmen und Größenanzeige darüber

    # ---------- Zustand ----------
    def clear_selection(self):
        self.reset_edits()
        self.sel, self.drag = None, None
        self._place_toolbar()
        self.update()

    def raw_crop(self):
        """Ausgewählter Bereich ohne Zeichnungen, in echten Pixeln."""
        image = self.pixmap.copy(geometry.to_device(self.sel, self.dpr))
        image.setDevicePixelRatio(self.dpr)
        return image

    def cropped(self):
        """Ausgewählter Bereich mit allen Zeichnungen, in echten Pixeln."""
        return self._render(self.raw_crop(), self.sel.topLeft())

    def finish(self, action: str):
        self.commit_text()
        if self.sel is None or self.sel.isEmpty():
            return
        top_left = self.mapToGlobal(self.sel.topLeft())
        if action == "pin":  # angeheftetes Bild bekommt die Zeichnungen einzeln, damit man weiter bearbeiten kann
            offset = self.sel.topLeft()
            shapes = [shape.translated(-offset.x(), -offset.y()) for shape in self.shapes]
            self.session.finish(action, self.raw_crop(), top_left, shapes)
        else:
            self.session.finish(action, self.cropped(), top_left)

    # ---------- Maus ----------
    def mousePressEvent(self, event):
        pos = event.position().toPoint()
        self.commit_text()  # Klick neben das Textfeld beendet die Eingabe
        self.drag_start = pos
        self.wheel_merge = None
        if self.ocr_words is not None:
            if event.button() == Qt.RightButton:
                self.exit_text_mode()
            elif event.button() == Qt.LeftButton and self.sel.contains(pos):
                self._edit_press(pos)
                self.update()
            return
        if event.button() == Qt.RightButton:
            # schrittweise: erst Werkzeug abwählen, dann Auswahl verwerfen, dann ganz abbrechen
            if self.toolbar.tool:
                self.toolbar.clear_tool()
            elif self.sel:
                self.clear_selection()
            else:
                self.session.finish()
            return
        if event.button() != Qt.LeftButton:
            return
        self.activateWindow()
        hit = geometry.hit_test(self.sel, pos) if self.sel else None
        if hit in _RESIZE:
            self.drag, self.drag_rect = hit, QRect(self.sel)
        elif hit == "move":
            if not self._edit_press(pos):
                self.drag, self.drag_rect = "move", QRect(self.sel)
        elif self.toolbar.tool or self.shapes:
            return  # außerhalb nichts tun, sonst gingen die Zeichnungen mit einer neuen Auswahl verloren
        else:
            self.session.selection_started(self)
            self.drag, self.sel = "new", QRect(pos, pos)
        self._place_toolbar()
        self.update()

    def mouseMoveEvent(self, event):
        # beim Ziehen kommt die Maus auch von anderen Monitoren, also auf diesen begrenzen
        pos = geometry.clamp_point(event.position().toPoint(), self.rect())
        old_magnifier = self._magnifier_rect()
        self.cursor_pos = pos
        delta = pos - self.drag_start
        if self.drag == "new":
            self.sel = geometry.from_points(self.drag_start, pos)
        elif self.drag == "move":
            self.sel = geometry.move(self.drag_rect, delta.x(), delta.y(), self.rect())
        elif self.drag in _RESIZE:
            self.sel = geometry.resize(self.drag_rect, self.drag, pos, self.rect())
        elif self.drag and self._edit_move(pos):
            pass
        else:
            self.setCursor(self._idle_cursor(pos))
            if self.sel is None:
                self._update_hover(pos)
            self._update_magnifier(old_magnifier)
            return
        self.update()

    def _idle_cursor(self, pos: QPoint):
        if self.ocr_words is not None:
            return Qt.IBeamCursor if self.sel.contains(pos) else Qt.ArrowCursor
        hit = geometry.hit_test(self.sel, pos) if self.sel else None
        cursor = self._edit_cursor(pos) if hit == "move" else None
        return cursor if cursor is not None else _CURSORS.get(hit, Qt.CrossCursor)

    def enterEvent(self, _event):
        # Vor der Auswahl gehen die Tasten (Shift, C) an den Monitor unter der Maus. Danach bleiben sie
        # beim Monitor mit der Auswahl, sonst beendet z. B. ein "c" auf dem Nachbarmonitor die Aufnahme.
        if not any(overlay.sel for overlay in self.session.overlays):
            self.activateWindow()

    def leaveEvent(self, _event):
        old_magnifier = self._magnifier_rect()
        self.cursor_pos = None  # Maus ist auf einem anderen Monitor
        self._update_magnifier(old_magnifier)
        self._update_hover(None)

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or not self.drag:
            return
        drag, self.drag = self.drag, None
        self._edit_release(drag)
        if drag == "new" and (self.sel.width() < 3 or self.sel.height() < 3):
            # Klick statt Ziehen: markiertes Fenster/Element übernehmen
            self.sel = None
            hover = self.hover_rect()
            self.sel = hover if hover is not None and not hover.isEmpty() else None
        if drag == "new" and self.session.quick and self.sel is not None:
            if redact.Options.auto:  # auch bei Schnellkopie: das Kopierte soll schon abgedeckt sein
                self.redact_sensitive()
            self.finish("copy")
            return
        self._place_toolbar()
        # auch nach Vergrößern/Verschieben, sonst bliebe der neu dazugekommene Teil offen; doppelt wird nichts angelegt
        if drag in ("new", "move", *_RESIZE) and self.sel is not None and redact.Options.auto:
            self.redact_sensitive()
        self.update()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        # Touchpads liefern kleine Werte; jede Bewegung zählt mindestens als ein Schritt
        steps = round(delta / 120) or (delta > 0) - (delta < 0)
        if self._edit_wheel(steps):
            self.setCursor(self._idle_cursor(event.position().toPoint()))  # Punkt zeigt gleich die neue Größe
        elif self.sel is None and self.hover_chain:
            # vor der Auswahl: nach unten drehen = kleineres Element, nach oben = größeres
            old = self.hover_rect()
            level = min(self.hover_level, len(self.hover_chain) - 1)
            self.hover_level = min(max(level - steps, 0), len(self.hover_chain) - 1)
            if self.hover_rect() != old:
                self.update()

    def mouseDoubleClickEvent(self, event):
        pos = event.position().toPoint()
        if self._edit_double_click(pos):
            return
        if not self.toolbar.tool and self.sel and self.sel.contains(pos):
            self.finish("copy")

    # ---------- Tastatur ----------
    def keyPressEvent(self, event):
        key = event.key()
        picking = self._picking()
        text_mode = self.ocr_words is not None
        if self._edit_key(event):
            pass
        elif key == Qt.Key_Escape:
            self.session.finish()
        elif picking and key == Qt.Key_Shift:
            Overlay.hex_format = not Overlay.hex_format
            self._update_magnifier(self._magnifier_rect())
        elif picking and key == Qt.Key_C and not event.modifiers() & Qt.ControlModifier:
            QGuiApplication.clipboard().setText(magnifier.color_text(self._pixel_color(), Overlay.hex_format))
            self.session.finish()
        elif key in (Qt.Key_Return, Qt.Key_Enter) or event.matches(QKeySequence.Copy):
            self.finish("copy")
        elif is_save_as(event):
            self.finish("save_as")
        elif event.matches(QKeySequence.Save):
            self.finish("save")
        elif key == Qt.Key_F3:
            self.finish("pin")
        elif self.sel and not text_mode and key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            dx = {Qt.Key_Left: -1, Qt.Key_Right: 1}.get(key, 0)
            dy = {Qt.Key_Up: -1, Qt.Key_Down: 1}.get(key, 0)
            if event.modifiers() & Qt.ShiftModifier:  # Shift: rechte/untere Kante bewegen
                corner = self.sel.bottomRight() + QPoint(1 + dx, 1 + dy)
                self.sel = geometry.resize(self.sel, "br", corner, self.rect())
            else:
                self.sel = geometry.move(self.sel, dx, dy, self.rect())
            self._place_toolbar()
            self.update()

    # ---------- Lupe ----------
    def _picking(self) -> bool:
        """Farbwähler ist nur aktiv, solange noch nichts ausgewählt wird."""
        return self.sel is None and self.cursor_pos is not None

    def _device_point(self) -> QPoint:
        x = min(int(self.cursor_pos.x() * self.dpr), self.image.width() - 1)
        y = min(int(self.cursor_pos.y() * self.dpr), self.image.height() - 1)
        return QPoint(x, y)

    def _pixel_color(self):
        return self.image.pixelColor(self._device_point())

    def _magnifier_rect(self) -> QRect | None:
        """Wo die Lupe gerade steht; nur vor der Auswahl, beim Aufziehen und beim Ändern der Größe."""
        if self.cursor_pos is None:
            return None
        if self.sel is not None and self.drag != "new" and self.drag not in _RESIZE:
            return None
        size = magnifier.box_size(self._picking())
        return QRect(geometry.place_beside(self.cursor_pos, size, self.rect()), size)

    def _update_magnifier(self, old: QRect | None):
        # nur die Lupe neu zeichnen statt des ganzen Monitors, sonst ruckelt es bei jeder Mausbewegung
        for rect in (old, self._magnifier_rect()):
            if rect is not None:
                self.update(rect.adjusted(-1, -1, 1, 1))

    # ---------- Zeichnen ----------
    def paintEvent(self, _event):
        p = QPainter(self)
        p.drawPixmap(self.rect(), self.pixmap)
        dim = QPainterPath()
        dim.addRect(self.rect())
        hover = self.hover_rect()
        if self.sel or hover:
            hole = QPainterPath()
            hole.addRect(self.sel or hover)
            dim = dim.subtracted(hole)
        p.fillPath(dim, style.DIM)

        if hover is not None:
            p.setPen(QPen(style.ACCENT, 2))
            p.setBrush(Qt.NoBrush)
            p.drawRect(hover.adjusted(1, 1, -1, -1))
            self._draw_size_label(p, hover)

        if self.sel:
            p.save()
            p.setClipRect(self.sel)
            self._paint_edits(p)
            p.restore()

            p.save()
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(style.ACCENT, 1))
            p.drawRect(self.sel.adjusted(0, 0, -1, -1))
            if self.drag != "new":
                p.setBrush(Qt.white)
                p.setPen(QPen(style.ACCENT, 1.5))
                for point in geometry.handle_points(self.sel).values():
                    p.drawEllipse(point, 3.5, 3.5)
            p.restore()
            self._draw_size_label(p, self.sel)

        box = self._magnifier_rect()
        if box is not None:
            magnifier.draw(p, self.image, self._device_point(), box.topLeft(), self._picking(), Overlay.hex_format)

    def _draw_size_label(self, p: QPainter, rect: QRect):
        real = geometry.to_device(rect, self.dpr)
        text = f"{real.width()} × {real.height()}"
        p.setFont(self.font())
        box = p.fontMetrics().boundingRect(text).adjusted(-6, -3, 6, 3)
        y = rect.y() - box.height() - 4
        box.moveTopLeft(QPoint(rect.x(), y if y >= 0 else rect.y() + 4))
        p.setPen(Qt.NoPen)
        p.setBrush(style.PANEL)
        p.drawRoundedRect(box, 4, 4)
        p.setPen(style.PANEL_TEXT)
        p.drawText(box, Qt.AlignCenter, text)
