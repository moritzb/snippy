"""Toolbar an der Auswahl: Werkzeuge | Rückgängig/Wiederholen | Aktionen; darunter Farbe und Größe.

Anfangs eingeklappt (einstellbar): nur der Bearbeiten-Knopf und die Aktionen. Ein Klick auf Bearbeiten blendet Werkzeuge und
Rückgängig/Wiederholen ein und verschwindet; wieder einklappen geht nicht, damit die Leiste nicht wächst.
"""

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QToolButton, QVBoxLayout, QWidget

from . import annotations, style
from .i18n import t

if style.MAC:
    from . import macos

SWATCH = 22  # Kantenlänge der Farbfelder
COLORS = ("#FF3B30", "#FF9500", "#FFCC00", "#34C759", "#1A9FFF", "#AF52DE", "#000000", "#FFFFFF")
TOOL_TIPS = {
    "rect": "Rechteck", "ellipse": "Ellipse", "line": "Linie", "arrow": "Pfeil", "pen": "Stift",
    "marker": "Marker", "text": "Text", "mosaic": "Verpixeln", "blur": "Weichzeichnen",
    "spotlight": "Spotlight: alles außerhalb abdunkeln",
    "counter": "Nummerierte Punkte", "eraser": "Radiergummi (Zeichnung anklicken)",
}
ICON_UNDO, ICON_REDO = "", ""
ICON_EDIT = ""  # Stift aus Segoe Fluent Icons
if style.MAC:  # wie in style.py
    ICON_UNDO, ICON_REDO, ICON_EDIT = "↶", "↷", "✎"
HISTORY_TIPS = {"undo": "Rückgängig (Strg+Z)", "redo": "Wiederholen (Strg+Y)"}  # immer bei den Werkzeugen
# Knöpfe rechts davon, in dieser Reihenfolge; im Einstellungsfenster einzeln abwählbar
ACTION_TIPS = {
    "ocr": "Text erkennen: Wörter markieren und kopieren",
    "redact": "Sensibles abdecken (E-Mails, Passwörter …, einstellbar)",
    "pin": "Anheften (F3)", "save": "Speichern (Strg+S)", "save_as": "Speichern unter … (Strg+Shift+S)",
    "close": "Abbrechen (Esc)", "copy": "Kopieren (Enter / Strg+C)",
}
ACTIONS = tuple(ACTION_TIPS)
ACTION_GLYPHS = {"undo": ICON_UNDO, "redo": ICON_REDO, "pin": style.ICON_PIN, "save": style.ICON_SAVE,
                 "save_as": style.ICON_SAVE_AS,
                 "close": style.ICON_CLOSE, "copy": style.ICON_COPY}  # "ocr" und "redact" sind gezeichnet
# Mac: Systemsymbole statt der Zeichen oben (die gibt es nur als Ersatz, falls ein Symbol fehlt)
SF_SYMBOLS = {"edit": "pencil", "undo": "arrow.uturn.backward", "redo": "arrow.uturn.forward", "pin": "pin",
              "save": "square.and.arrow.down", "save_as": "square.and.arrow.down.on.square", "copy": "doc.on.doc",
              "close": "xmark"}


def _mac_icon(name: str) -> QIcon | None:
    if not style.MAC or name not in SF_SYMBOLS:
        return None
    return macos.symbol_icon(SF_SYMBOLS[name], style.PANEL_TEXT.name())


def _ordered(names: tuple[str, ...], chosen: tuple[str, ...]) -> list[str]:
    return [*chosen, *(name for name in names if name not in chosen)]


def button_icon(name: str) -> QIcon:
    """Icon eines Leisten-Knopfs als Bild, für den Leisten-Editor im Einstellungsfenster."""
    if name not in ACTION_GLYPHS:
        return tool_icon(name)
    if (icon := _mac_icon(name)) is not None:
        return icon
    pixmap = QPixmap(40, 40)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.transparent)
    p = QPainter(pixmap)
    p.setFont(style.icon_font())
    p.setPen(style.PANEL_TEXT)
    p.drawText(QRectF(0, 0, 20, 20), Qt.AlignCenter, ACTION_GLYPHS[name])
    p.end()
    return QIcon(pixmap)


def tool_icon(kind: str) -> QIcon:
    """Schlichte Linien-Icons, selbst gezeichnet (doppelte Auflösung für scharfe Kanten)."""
    pixmap = QPixmap(40, 40)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(style.PANEL_TEXT, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if kind == "rect":
        p.drawRect(QRectF(3.5, 5.5, 13, 9))
    elif kind == "ellipse":
        p.drawEllipse(QRectF(3, 5, 14, 10))
    elif kind == "line":
        p.drawLine(QPointF(4, 16), QPointF(16, 4))
    elif kind == "arrow":
        p.drawLine(QPointF(4, 16), QPointF(14, 6))
        p.setBrush(style.PANEL_TEXT)
        p.drawPolygon(QPolygonF([QPointF(16.5, 3.5), QPointF(10, 5.5), QPointF(14.5, 10)]))
    elif kind == "pen":
        path = QPainterPath(QPointF(3, 14))
        path.cubicTo(QPointF(6, 4), QPointF(9, 18), QPointF(12, 9))
        path.cubicTo(QPointF(13.5, 5), QPointF(15, 8), QPointF(17, 6))
        p.drawPath(path)
    elif kind == "marker":
        p.setPen(QPen(QColor(232, 232, 232, 120), 5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(4, 13), QPointF(16, 7))
    elif kind == "text":
        font = QFont(style.UI_FONT)
        font.setPixelSize(15)
        p.setFont(font)
        p.drawText(QRectF(0, 0, 20, 20), Qt.AlignCenter, "T")
    elif kind in ("mosaic", "blur"):
        p.setPen(Qt.NoPen)
        for row in range(3):
            for col in range(3):
                shade = 232 if (row + col) % 2 == 0 else 120
                alpha = 255 if kind == "mosaic" else 140
                p.setBrush(QColor(shade, shade, shade, alpha))
                if kind == "mosaic":
                    p.drawRect(QRectF(4 + col * 4, 4 + row * 4, 4, 4))
                else:
                    p.drawEllipse(QRectF(4 + col * 4, 4 + row * 4, 4, 4))
    elif kind == "counter":
        p.drawEllipse(QRectF(3.5, 3.5, 13, 13))
        font = QFont(style.UI_FONT)
        font.setPixelSize(10)
        font.setBold(True)
        p.setFont(font)
        p.drawText(QRectF(3.5, 3.5, 13, 13), Qt.AlignCenter, "1")
    elif kind == "fill":
        p.setBrush(style.PANEL_TEXT)
        p.drawRoundedRect(QRectF(4.5, 5.5, 11, 9), 1.5, 1.5)
    elif kind == "ocr":  # Auswahlecken mit "T": Text aus dem Bild
        for x, y, dx, dy in ((3, 3, 1, 1), (17, 3, -1, 1), (3, 17, 1, -1), (17, 17, -1, -1)):
            p.drawLine(QPointF(x, y), QPointF(x + 4 * dx, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + 4 * dy))
        p.drawLine(QPointF(7, 7.5), QPointF(13, 7.5))
        p.drawLine(QPointF(10, 7.5), QPointF(10, 13.5))
    elif kind == "spotlight":  # Rahmen hell, ringsum abgedunkelt
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(232, 232, 232, 110))
        dimmed = QPainterPath()
        dimmed.addRect(QRectF(2, 3, 16, 14))
        dimmed.addRect(QRectF(6, 7, 8, 6))  # zweites Rechteck: Loch (Füllregel OddEven)
        p.drawPath(dimmed)
        p.setPen(QPen(style.PANEL_TEXT, 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(6, 7, 8, 6))
    elif kind == "redact":  # Textzeilen, eine davon geschwärzt
        p.drawLine(QPointF(3, 5), QPointF(17, 5))
        p.drawLine(QPointF(3, 15), QPointF(12, 15))
        p.setBrush(style.PANEL_TEXT)
        p.drawRoundedRect(QRectF(3, 8, 14, 4), 1, 1)
    elif kind == "eraser":
        p.drawPolygon(QPolygonF([QPointF(9, 4), QPointF(17, 12), QPointF(12, 17), QPointF(4, 9)]))
        p.drawLine(QPointF(6.5, 6.5), QPointF(14.5, 14.5))
        p.drawLine(QPointF(8, 17.5), QPointF(17, 17.5))
    p.end()
    return QIcon(pixmap)


class Toolbar(QFrame):
    """Sendet tool_changed(name oder "") und action(name)."""

    tool_changed = Signal(str)
    action = Signal(str)
    ocr_toggled = Signal(bool)
    expanded = Signal()

    # Klassenattribute für alle Leisten; die App lädt sie aus den Einstellungen und speichert sie wieder
    color = QColor(COLORS[0])
    size_level = annotations.DEFAULT_SIZE  # Größe stellt das Mausrad ein; nicht "size": das würde QWidget.size() verdecken
    filled = False
    visible_tools: tuple[str, ...] = annotations.TOOLS
    visible_actions: tuple[str, ...] = ACTIONS
    start_expanded = False  # Einstellung: Werkzeuge gleich zeigen statt erst nach „Bearbeiten“

    def __init__(self, parent: QWidget):
        super().__init__(parent, objectName="toolbar")
        self.setStyleSheet(style.TOOLBAR_CSS)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(4)

        row = QHBoxLayout()
        row.setSpacing(2)
        outer.addLayout(row)
        self.row = row
        self.edit_button = self._button(row, "Bearbeiten: Werkzeuge einblenden", glyph=ICON_EDIT, name="edit",
                                        slot=self.expand)
        # Gewählte Knöpfe in der eingestellten Reihenfolge. Die übrigen gibt es auch (unsichtbar), damit Code und
        # Tasten (Strg+Z, Enter …) unabhängig von der Auswahl funktionieren.
        self.tools = QButtonGroup(self)
        self.tools.setExclusive(False)  # damit ein zweiter Klick das Werkzeug wieder abwählt
        for name in _ordered(annotations.TOOLS, Toolbar.visible_tools):
            button = self._button(row, tip=TOOL_TIPS[name], icon=tool_icon(name), checkable=True)
            button.setProperty("tool", name)
            self.tools.addButton(button)
        self.tools.buttonToggled.connect(self._tool_toggled)
        row.addWidget(_separator())
        self.history = [self._button(row, tip, glyph=ACTION_GLYPHS[name], name=name,
                                     slot=lambda _=False, n=name: self.action.emit(n))
                        for name, tip in HISTORY_TIPS.items()]
        self.undo_button, self.redo_button = self.history
        row.addWidget(_separator())
        for name in _ordered(ACTIONS, Toolbar.visible_actions):
            if name == "ocr":
                button = self._button(row, ACTION_TIPS[name], icon=tool_icon("ocr"), name=name, checkable=True)
            elif name == "redact":
                button = self._button(row, ACTION_TIPS[name], icon=tool_icon("redact"), name=name,
                                      slot=lambda _=False: self.action.emit("redact"))
            else:
                button = self._button(row, ACTION_TIPS[name], glyph=ACTION_GLYPHS[name], name=name,
                                      slot=lambda _=False, n=name: self.action.emit(n))
            button.setVisible(name in Toolbar.visible_actions)
        self.ocr_button = self.findChild(QToolButton, "ocr")
        self.ocr_button.toggled.connect(self.ocr_toggled.emit)
        self._show_tools(Toolbar.start_expanded)

        self.options = QWidget(self)
        options = QHBoxLayout(self.options)
        options.setContentsMargins(0, 0, 0, 0)
        options.setSpacing(2)
        self.fill_button = self._button(options, "Gefüllt", icon=tool_icon("fill"), checkable=True)
        self.fill_button.setFixedSize(SWATCH, SWATCH)  # so hoch wie die Farben: Zeile gleich hoch wie ohne Knopf
        self.fill_button.setIconSize(QSize(16, 16))
        self.fill_button.setStyleSheet("padding: 0;")
        self.fill_button.setChecked(Toolbar.filled)
        self.fill_button.toggled.connect(self._fill_toggled)
        self.fill_separator = _separator()
        options.addWidget(self.fill_separator)
        self.swatches = QButtonGroup(self)
        for hex_color in COLORS:
            button = QToolButton(self.options, checkable=True, toolTip=hex_color, objectName="swatch")
            button.setFixedSize(SWATCH, SWATCH)
            button.setCursor(Qt.ArrowCursor)
            button.setStyleSheet(f"QToolButton#swatch {{ background: {hex_color}; border: 2px solid #55585D; }}"
                                 f"QToolButton#swatch:checked {{ border: 2px solid white; }}")
            button.setChecked(QColor(hex_color) == Toolbar.color)
            button.setProperty("color", hex_color)
            self.swatches.addButton(button)
            options.addWidget(button)
        self.swatches.buttonClicked.connect(self._color_clicked)
        options.addStretch()
        outer.addWidget(self.options)
        self.options.hide()
        self.set_history(False, False)

    def _button(self, layout, tip, glyph="", icon=None, checkable=False, name="", slot=None) -> QToolButton:
        button = QToolButton(self, toolTip=t(tip), checkable=checkable, objectName=name)
        if icon is None:
            icon = _mac_icon(name)
        if icon is not None:
            button.setIcon(icon)
            button.setIconSize(QSize(20, 20))
        else:
            button.setText(glyph)
            button.setFont(style.icon_font())
        button.setCursor(Qt.ArrowCursor)
        if slot:
            button.clicked.connect(slot)
        layout.addWidget(button)
        return button

    def expand(self):
        """Werkzeuge und Rückgängig/Wiederholen einblenden; der Besitzer richtet die Leiste über expanded neu aus."""
        self._show_tools(True)
        self.adjustSize()
        self.expanded.emit()

    def _show_tools(self, shown: bool):
        for button in self.tools.buttons():
            button.setVisible(shown and button.property("tool") in Toolbar.visible_tools)
        for button in self.history:
            button.setVisible(shown and bool(Toolbar.visible_tools))
        self.edit_button.setVisible(not shown and bool(Toolbar.visible_tools))  # ohne Werkzeuge nichts aufzuklappen
        _hide_lonely_separators(self.row)

    def hide_action(self, name: str):
        """Knopf fest ausblenden (z. B. Anheften am angehefteten Bild), Trennstriche passend nachziehen."""
        self.findChild(QToolButton, name).hide()
        _hide_lonely_separators(self.row)

    @property
    def tool(self) -> str:
        checked = self.tools.checkedButton()
        return checked.property("tool") if checked else ""

    def clear_tool(self):
        for button in self.tools.buttons():
            button.setChecked(False)

    def set_ocr_checked(self, checked: bool):
        self.ocr_button.blockSignals(True)
        self.ocr_button.setChecked(checked)
        self.ocr_button.blockSignals(False)

    def set_history(self, can_undo: bool, can_redo: bool):
        self.undo_button.setEnabled(can_undo)
        self.redo_button.setEnabled(can_redo)

    def _tool_toggled(self, button, checked):
        if checked:  # nur ein Werkzeug gleichzeitig
            for other in self.tools.buttons():
                if other is not button:
                    other.blockSignals(True)
                    other.setChecked(False)
                    other.blockSignals(False)
        self.options.setVisible(bool(self.tool) and self.tool not in annotations.NO_OPTIONS)
        self.fill_button.setVisible(self.tool in annotations.FILLABLE)
        self.fill_separator.setVisible(self.tool in annotations.FILLABLE)
        self.adjustSize()
        self.tool_changed.emit(self.tool)

    def _fill_toggled(self, checked: bool):
        Toolbar.filled = checked

    def _color_clicked(self, button):
        Toolbar.color = QColor(button.property("color"))


def _hide_lonely_separators(row: QHBoxLayout):
    """Trennstrich nur zwischen zwei sichtbaren Knopfgruppen, nicht am Rand und nicht doppelt."""
    groups, separators = [[]], []
    for i in range(row.count()):
        widget = row.itemAt(i).widget()
        if isinstance(widget, QToolButton):
            groups[-1].append(widget)
        else:
            separators.append(widget)
            groups.append([])
    shown = [any(not button.isHidden() for button in group) for group in groups]
    for i, separator in enumerate(separators):  # liegt zwischen groups[i] und groups[i + 1]
        separator.setVisible(shown[i + 1] and any(shown[:i + 1]))


def _separator() -> QFrame:
    line = QFrame()
    line.setFixedSize(1, 20)
    line.setStyleSheet("background: #4A4D52;")
    return line
