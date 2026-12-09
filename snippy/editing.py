"""Zeichnen und Text markieren auf einem Bild, gemeinsam für die Aufnahme und angeheftete Bilder.

Mixin für ein QWidget. Gerechnet wird in Bildkoordinaten (logische Pixel). Der Host stellt bereit:
  image, dpr          Rohbild ohne Zeichnungen (echte Pixel) und echte Pixel pro logischem Pixel
  drag, drag_start    laufende Mausaktion und ihr Startpunkt (in Bildkoordinaten)
  edit_area()         Bereich, in dem gezeichnet und Text erkannt wird
  run_action(name)    Toolbar-Aktionen außer Rückgängig/Wiederholen ("copy", "save", "save_as", "pin", "close")
  _place_toolbar()    Toolbar neu ausrichten (die Optionszeile ändert ihre Höhe)
Hosts mit Zoom oder Rand setzen zoom und margin, damit das Textfeld an der richtigen Stelle sitzt.
"""

import math
from dataclasses import replace
from functools import lru_cache

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QKeySequence, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QFrame, QPlainTextEdit, QToolButton, QToolTip

from . import annotations, geometry, ocr, redact, style
from .annotations import Shape
from .i18n import t
from .log import log
from .toolbar import Toolbar


def is_save_as(event) -> bool:
    """Strg+Shift+S (Mac: Cmd+Shift+S; Qt meldet Cmd dort als Control). QKeySequence.SaveAs ist unter Windows leer."""
    return event.key() == Qt.Key_S and event.modifiers() == Qt.ControlModifier | Qt.ShiftModifier


@lru_cache(maxsize=64)
def stroke_cursor(tool: str, color: str, size: int, zoom: float, dpr: float) -> QCursor:
    """Punkt in Farbe und Breite der Linie, die das Werkzeug zeichnet (statt Fadenkreuz)."""
    diameter = min(Shape(tool, (QPoint(),), QColor(color), size).width() * zoom, 200)
    side = math.ceil(diameter) + 6  # Platz für den Rand
    pixmap = QPixmap(round(side * dpr), round(side * dpr))
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.Antialiasing)
    dot = QRectF(0, 0, diameter, diameter)
    dot.moveCenter(QPointF(side / 2, side / 2))
    fill = QColor(color)
    if tool == "marker":
        fill.setAlpha(annotations.MARKER_ALPHA)
    p.setBrush(fill)
    p.setPen(QPen(QColor(0, 0, 0, 170), 1))  # hell-dunkler Rand: auf jedem Hintergrund sichtbar
    p.drawEllipse(dot.adjusted(-0.5, -0.5, 0.5, 0.5))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(255, 255, 255, 190), 1))
    p.drawEllipse(dot.adjusted(-1.5, -1.5, 1.5, 1.5))
    if diameter >= 12:  # bei großen Punkten die genaue Mitte zeigen
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 170))
        p.drawEllipse(QPointF(side / 2, side / 2), 1, 1)
    p.end()
    return QCursor(pixmap, side // 2, side // 2)


class TextEditor(QPlainTextEdit):
    """Eingabefeld für das Text-Werkzeug. Enter übernimmt, Shift+Enter macht eine neue Zeile."""

    def __init__(self, host: "Editing", draft: Shape):
        super().__init__(host)
        self.host, self.draft = host, draft
        font = draft.font()
        font.setPixelSize(max(1, round(draft.font_px() * host.zoom)))
        self.setFont(font)
        self.setFrameStyle(QFrame.NoFrame)
        self.document().setDocumentMargin(0)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.setStyleSheet(f"background: transparent; color: {draft.color.name()};"
                           f"border: 1px dashed {style.ACCENT.name()};")
        self.move(host.to_widget(draft.points[0]) - QPoint(1, 1))  # 1 px Rahmen: Text steht genau auf dem Punkt
        self.textChanged.connect(self._fit)
        self._fit()
        self.show()
        self.setFocus()

    def _fit(self):
        size = Shape("text", self.draft.points, self.draft.color, self.draft.size, self.toPlainText()).text_rect()
        self.resize(round(size.width() * self.host.zoom) + 12, round(size.height() * self.host.zoom) + 4)

    def keyPressEvent(self, event):
        enter = event.key() in (Qt.Key_Return, Qt.Key_Enter) and not event.modifiers() & Qt.ShiftModifier
        if enter or event.key() == Qt.Key_Escape:
            self.host.commit_text()
        else:
            super().keyPressEvent(event)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.host.commit_text()


class Editing:
    zoom = 1.0  # Bildkoordinaten -> Fensterkoordinaten: margin + punkt * zoom
    margin = 0

    def _init_editing(self, toolbar: Toolbar, shapes=()):
        self.toolbar = toolbar
        # self.shapes ist immer eine eigene Kopie, history hält die Stände für Rückgängig
        self.shapes: list[Shape] = list(shapes)
        self.history: list[list[Shape]] = [list(shapes)]
        self.history_index = 0
        self.draft: Shape | None = None  # wird gerade gezeichnet
        self.picked: int | None = None  # markierte Zeichnung (verschieben, Entf, Mausrad)
        self.drag_shape: Shape | None = None
        self.wheel_merge: int | None = None  # Rad-Schritte an derselben Zeichnung = ein Rückgängig-Schritt
        self.text_edit: TextEditor | None = None
        # Textmodus: erkannte Wörter in Bildkoordinaten; None = aus. Markiert ist ocr_anchor..ocr_end.
        self.ocr_words: list[ocr.Word] | None = None
        self.ocr_anchor: int | None = None
        self.ocr_end: int | None = None
        toolbar.tool_changed.connect(self._tool_changed)
        toolbar.action.connect(self._toolbar_action)
        toolbar.ocr_toggled.connect(self._ocr_toggled)
        toolbar.expanded.connect(self._place_toolbar)  # Leiste ist breiter geworden

    def to_widget(self, point: QPoint) -> QPoint:
        return (QPointF(self.margin, self.margin) + QPointF(point) * self.zoom).toPoint()

    # ---------- Toolbar ----------
    def _tool_changed(self, tool: str):
        self.commit_text()
        self.picked = None
        if tool:
            self.exit_text_mode()  # Zeichnen und Text markieren schließen sich aus
        self._place_toolbar()
        self.update()

    def _toolbar_action(self, name: str):
        if name == "copy" and self.ocr_words is not None:
            self.copy_ocr_text()
        elif name == "undo":
            self.undo()
        elif name == "redo":
            self.redo()
        elif name == "redact":
            self.redact_sensitive()
        else:
            self.run_action(name)

    # ---------- Zeichnungen und Verlauf ----------
    def _commit(self, shapes: list[Shape]):
        self.wheel_merge = None
        self.history = self.history[: self.history_index + 1] + [list(shapes)]
        self.history_index += 1
        self.shapes = list(shapes)
        self._history_changed()

    def undo(self):
        if self.history_index > 0:
            self.history_index -= 1
            self.picked = self.wheel_merge = None  # Index zeigt in der alten Liste evtl. auf eine andere Zeichnung
            self._history_changed()

    def redo(self):
        if self.history_index < len(self.history) - 1:
            self.history_index += 1
            self.picked = self.wheel_merge = None
            self._history_changed()

    def reset_edits(self):
        """Zeichnungen, Verlauf, Textfeld und Textmodus verwerfen."""
        self.exit_text_mode()
        if self.text_edit:
            self.text_edit.deleteLater()
            self.text_edit = None
        self.draft = self.picked = None
        self.history, self.history_index = [[]], 0
        self.toolbar.clear_tool()
        self._history_changed()

    def resize_picked(self, steps: int):
        """Mausrad: markierte Zeichnung dicker/dünner (Linie, Schrift, Punkt, Mosaik-Raster …)."""
        if self.picked is None or steps == 0:
            return
        shape = self.shapes[self.picked]
        resized = shape.resized(steps)
        if resized.size == shape.size:
            return
        shapes = list(self.shapes)
        shapes[self.picked] = resized
        if self.wheel_merge == self.picked:  # weiterdrehen ersetzt den letzten Stand statt neue anzuhängen
            self.history[self.history_index] = list(shapes)
            self._history_changed()
        else:
            self._commit(shapes)
            self.wheel_merge = self.picked

    def _edit_wheel(self, steps: int) -> bool:
        """Mausrad: mit Werkzeug dessen Größe (und die der gerade gezeichneten Form), sonst die markierte Form.

        False: nichts davon, der Host entscheidet (Fenster-Ebene oder Zoom).
        """
        tool = self.toolbar.tool
        if tool and tool not in annotations.NO_OPTIONS:
            if self.picked is not None:  # frisch gezeichnet: Form und Werkzeug wachsen gemeinsam
                self.resize_picked(steps)
                level = self.shapes[self.picked].size
            else:
                level = min(max(Toolbar.size_level + steps, annotations.MIN_SIZE), annotations.MAX_SIZE)
            Toolbar.size_level = level
            return True
        if self.picked is not None:
            self.resize_picked(steps)
            return True
        return False

    def delete_picked(self):
        self._commit(self.shapes[: self.picked] + self.shapes[self.picked + 1:])
        self.picked = None

    def _history_changed(self):
        self.shapes = list(self.history[self.history_index])
        if self.picked is not None and self.picked >= len(self.shapes):
            self.picked = None
        self.toolbar.set_history(self.history_index > 0, self.history_index < len(self.history) - 1)
        self.update()

    def _erase_at(self, pos: QPoint):
        i = annotations.top_hit(self.shapes, pos)
        if i is not None:
            self._commit(self.shapes[:i] + self.shapes[i + 1:])

    def commit_text(self):
        editor, self.text_edit = self.text_edit, None
        if editor is None:  # schon übernommen (focusOut kommt nach Enter noch einmal)
            return
        text = editor.toPlainText().strip("\n")
        if text.strip():
            draft = editor.draft
            self._commit([*self.shapes, Shape("text", draft.points, draft.color, draft.size, text)])
            self.picked = len(self.shapes) - 1
        editor.deleteLater()
        self.setFocus()

    def _render(self, base: QPixmap, offset: QPoint) -> QPixmap:
        """base (echte Pixel, Bildausschnitt ab offset) mit allen Zeichnungen."""
        image = base.copy()
        image.setDevicePixelRatio(self.dpr)
        if self.shapes:
            p = QPainter(image)
            p.translate(-offset)
            annotations.paint_all(p, self.shapes, self.image, self.dpr, self.edit_area())
            p.end()
        return image

    # ---------- Text erkennen und markieren ----------
    def _recognize(self) -> tuple[list[ocr.Word], str]:
        """Text im Bereich erkennen (ohne Zeichnungen), Wörter in Bildkoordinaten; ohne Wörter auch der Grund."""
        area = self.edit_area()
        raw = self.image.copy(geometry.to_device(area, self.dpr))
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            words = ocr.recognize(raw)
        except (OSError, RuntimeError) as e:  # WinRT-Fehler kommen als OSError
            log.warning("Texterkennung fehlgeschlagen", exc_info=True)
            return [], t("Texterkennung fehlgeschlagen: {error}").format(error=e)
        finally:
            QApplication.restoreOverrideCursor()
        # echte Pixel des Ausschnitts -> Bildkoordinaten
        origin = area.topLeft()
        return [
            replace(w, rect=QRect(origin + QPoint(round(w.rect.x() / self.dpr), round(w.rect.y() / self.dpr)),
                                  origin + QPoint(round((w.rect.x() + w.rect.width()) / self.dpr) - 1,
                                                  round((w.rect.y() + w.rect.height()) / self.dpr) - 1)))
            for w in words
        ], t("Kein Text erkannt")

    def _ocr_toggled(self, on: bool):
        if not on:
            self.exit_text_mode()
            return
        self.commit_text()
        self.toolbar.clear_tool()
        words, problem = self._recognize()
        if not words:
            self.toolbar.set_ocr_checked(False)
            self._hint(self.toolbar.ocr_button, problem)
            return
        self.ocr_words = words
        self.ocr_anchor = self.ocr_end = None
        self.picked = None
        self.update()

    def redact_sensitive(self):
        """Sensibles per Texterkennung suchen und mit normalen Zeichnungen abdecken; ein Schritt für Rückgängig."""
        self.commit_text()
        self.exit_text_mode()
        self.toolbar.clear_tool()
        button = self.toolbar.findChild(QToolButton, "redact")
        if not redact.Options.categories and not redact.Options.custom:
            self._hint(button, t("Nichts zum Abdecken ausgewählt (Einstellungen → Sensibles)"))
            return
        words, problem = self._recognize()
        found = redact.find(words, redact.Options.categories, redact.Options.custom)
        covers = [redact.cover(rect, redact.Options.style) for rect in found]
        new = [c for c in covers if not any(s.kind == c.kind and s.points == c.points for s in self.shapes)]
        if new:
            self._commit([*self.shapes, *new])
            message = t("Abgedeckt: {count}").format(count=len(new))
        elif covers:
            message = t("Schon alles abgedeckt")
        else:
            message = t("Nichts Sensibles gefunden") if words else problem
        self._hint(button, message)

    def _hint(self, button: QToolButton, text: str):
        """Kurze Meldung unter dem Knopf, oder unter der Leiste, wenn der Knopf ausgeblendet ist."""
        anchor = button if button.isVisible() else self.toolbar
        QToolTip.showText(anchor.mapToGlobal(anchor.rect().bottomLeft()), text, anchor)

    def exit_text_mode(self):
        if self.ocr_words is None:
            return
        self.ocr_words = self.ocr_anchor = self.ocr_end = None
        self.toolbar.set_ocr_checked(False)
        self.update()

    def copy_ocr_text(self):
        """Markierte Wörter kopieren, ohne Markierung alles."""
        if self.ocr_end is None:
            text = ocr.selected_text(self.ocr_words, 0, len(self.ocr_words) - 1)
        else:
            text = ocr.selected_text(self.ocr_words, self.ocr_anchor, self.ocr_end)
        QGuiApplication.clipboard().setText(text)

    def _word_at(self, pos: QPoint) -> int | None:
        return next((i for i, w in enumerate(self.ocr_words) if w.rect.adjusted(-2, -2, 2, 2).contains(pos)), None)

    # ---------- Maus und Tastatur (der Host rechnet pos in Bildkoordinaten um) ----------
    def _edit_press(self, pos: QPoint) -> bool:
        """Linksklick im Bereich: Text markieren, Werkzeug benutzen oder Zeichnung greifen.

        False: nichts davon, der Host entscheidet (Auswahl oder Fenster verschieben).
        """
        if self.ocr_words is not None:
            # wie in einem Texteditor: Klick setzt den Anfang, erst Ziehen markiert
            self.ocr_anchor, self.ocr_end = ocr.nearest_word(self.ocr_words, pos), None
            self.drag = "ocr"
            return True
        tool = self.toolbar.tool
        if tool:
            self._start_tool(tool, pos)
            return True
        self.picked = annotations.top_hit(self.shapes, pos)
        if self.picked is None:
            return False
        self.drag, self.drag_shape = "shape", self.shapes[self.picked]
        return True

    def _start_tool(self, tool: str, pos: QPoint):
        if tool == "eraser":
            self.drag = "erase"
            self._erase_at(pos)
            return
        self.picked = None
        shape = annotations.make(tool, pos, Toolbar.color, Toolbar.size_level, self.shapes, Toolbar.filled)
        if tool == "counter":
            self._commit([*self.shapes, shape])
            self.picked = len(self.shapes) - 1
        elif tool == "text":
            self.text_edit = TextEditor(self, shape)
        else:
            self.drag, self.draft = "draw", shape

    def _edit_move(self, pos: QPoint) -> bool:
        """Ziehen beim Zeichnen, Verschieben, Radieren oder Markieren. False: keine dieser Aktionen."""
        if self.drag == "draw":
            self.draft = annotations.extend(self.draft, pos)
        elif self.drag == "shape":
            delta = pos - self.drag_start
            self.shapes[self.picked] = self.drag_shape.translated(delta.x(), delta.y())
        elif self.drag == "erase":
            self._erase_at(pos)
        elif self.drag == "ocr":
            self.ocr_end = ocr.nearest_word(self.ocr_words, pos)
        else:
            return False
        return True

    def _edit_release(self, drag: str):
        if drag == "draw":
            if not self.draft.is_trivial():
                self._commit([*self.shapes, self.draft])
                self.picked = len(self.shapes) - 1  # gleich markiert: Mausrad passt die Größe an
            self.draft = None
        elif drag == "shape" and self.shapes[self.picked] is not self.drag_shape:  # wirklich verschoben
            self._commit(self.shapes)

    def _edit_double_click(self, pos: QPoint) -> bool:
        """Im Textmodus markiert ein Doppelklick ein Wort."""
        if self.ocr_words is None:
            return False
        word = self._word_at(pos)
        if word is not None:
            self.ocr_anchor = self.ocr_end = word
            self.update()
        return True

    def _edit_cursor(self, pos: QPoint):
        """Mauszeiger im Bereich; None: Host entscheidet."""
        if self.ocr_words is not None:
            return Qt.IBeamCursor
        tool = self.toolbar.tool
        if tool in annotations.STROKE_TOOLS:
            return stroke_cursor(tool, Toolbar.color.name(QColor.HexArgb), Toolbar.size_level, self.zoom,
                                 self.devicePixelRatioF())
        if tool:
            return Qt.IBeamCursor if tool == "text" else Qt.CrossCursor
        if annotations.top_hit(self.shapes, pos) is not None:
            return Qt.PointingHandCursor
        return None

    def _edit_key(self, event) -> bool:
        """Tasten für Textmodus, Rückgängig/Wiederholen und Löschen. False: Host entscheidet."""
        key = event.key()
        if self.ocr_words is not None:
            if key == Qt.Key_Escape:
                self.exit_text_mode()
            elif event.matches(QKeySequence.SelectAll):
                self.ocr_anchor, self.ocr_end = 0, len(self.ocr_words) - 1
                self.update()
            elif key in (Qt.Key_Return, Qt.Key_Enter) or event.matches(QKeySequence.Copy):
                self.copy_ocr_text()
            else:
                return False
        elif event.matches(QKeySequence.Undo):
            self.undo()
        elif event.matches(QKeySequence.Redo):
            self.redo()
        elif key in (Qt.Key_Delete, Qt.Key_Backspace) and self.picked is not None:
            self.delete_picked()
        else:
            return False
        return True

    # ---------- Zeichnen (der Host setzt Ausschnitt und Umrechnung auf dem Painter) ----------
    def _paint_edits(self, p: QPainter):
        annotations.paint_all(p, [*self.shapes, *([self.draft] if self.draft else [])], self.image, self.dpr,
                              self.edit_area())
        if self.picked is not None:
            p.setPen(QPen(style.ACCENT, 1, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(self.shapes[self.picked].bounds())
        if self.ocr_words is not None:
            self._paint_words(p)

    def _paint_words(self, p: QPainter):
        """Erkannte Wörter dezent hinterlegen, markierte kräftig."""
        if self.ocr_end is None:
            lo, hi = 0, -1
        else:
            lo, hi = sorted((self.ocr_anchor, self.ocr_end))
        found = QColor(style.ACCENT)
        found.setAlpha(45)
        marked = QColor(style.ACCENT)
        marked.setAlpha(120)
        p.setPen(Qt.NoPen)
        for i, word in enumerate(self.ocr_words):
            p.setBrush(marked if lo <= i <= hi else found)
            p.drawRoundedRect(word.rect.adjusted(-2, -1, 2, 1), 2, 2)
