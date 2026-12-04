"""Werkzeugleiste anpassen wie die Firefox-Symbolleiste.

Oben die Leiste, wie sie aufgeklappt erscheint (Werkzeuge | Rückgängig/Wiederholen | Aktionen), darunter die weiteren
Elemente. Rückgängig/Wiederholen stehen fest und lassen sich nicht verschieben.
Beim Ziehen rücken die anderen Elemente auseinander, ein gestrichelter Platzhalter zeigt, wo das Element landet.
Werkzeuge und Aktionen bleiben getrennt: ein Werkzeug lässt sich nicht zu den Aktionen ziehen und umgekehrt.
Ein Klick entfernt ein Element aus der Leiste bzw. fügt es hinten an.
"""

from PySide6.QtCore import QMimeData, QPoint, QSize, Qt
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from . import annotations, style
from .i18n import t
from .toolbar import ACTION_TIPS, ACTIONS, HISTORY_TIPS, TOOL_TIPS, _separator, button_icon

CELL = 34  # Kantenlänge eines Elements, wie in der echten Leiste
MIME = "application/x-snippy-toolbar-item"


class ItemButton(QToolButton):
    """Ein Element; Ziehen startet Drag & Drop, ein Klick ohne Ziehen schiebt es in die andere Reihe."""

    def __init__(self, name: str, tip: str):
        super().__init__(toolTip=t(tip))
        self.name = name
        self.setIcon(button_icon(name))
        self.setIconSize(QSize(20, 20))
        self.setFixedSize(CELL, CELL)
        self.setFocusPolicy(Qt.NoFocus)  # keine Fokus-Markierung
        self.setCursor(Qt.OpenHandCursor)
        self._press: QPoint | None = None

    def row(self) -> "ItemRow":
        return self.parentWidget()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press = event.position().toPoint()

    def mouseMoveEvent(self, event):
        if self._press is not None and \
                (event.position().toPoint() - self._press).manhattanLength() >= QApplication.startDragDistance():
            self._press = None
            self.row().drag(self)

    def mouseReleaseEvent(self, event):
        if self._press is not None:
            self._press = None
            self.row().partner.place(self, None)


class ItemRow(QFrame):
    """Eine Reihe Elemente einer Art; nimmt beim Ziehen nur Elemente aus sich selbst oder dem Partner an."""

    def __init__(self, names: list[str], tips: dict, in_toolbar: bool):
        super().__init__(objectName="row")
        self.partner: ItemRow | None = None
        self.setAcceptDrops(True)
        self.setMinimumSize(CELL + 8, CELL + 8)
        if in_toolbar:
            self.setStyleSheet(f"QFrame#row {{ background: {style.PANEL.name()}; }}" + style.TOOLBAR_CSS)
        else:
            self.setStyleSheet("QFrame#row { background: #3A3D41; border: 1px dashed #6A6D72; border-radius: 4px; }"
                               + style.TOOLBAR_CSS)
        self.layout_ = QHBoxLayout(self)
        self.layout_.setContentsMargins(4, 4, 4, 4)
        self.layout_.setSpacing(2)
        if not in_toolbar:
            self.layout_.addStretch()  # Elemente links, freie Fläche rechts zum Ablegen
        self.placeholder = QFrame(self)
        self.placeholder.setFixedSize(CELL, CELL)
        self.placeholder.setStyleSheet("border: 1px dashed #A0A4AA; border-radius: 4px;"
                                       " background: rgba(255, 255, 255, 18);")
        self.placeholder.hide()
        for name in names:
            self.place(ItemButton(name, tips[name]), None)

    def buttons(self) -> list[ItemButton]:
        widgets = (self.layout_.itemAt(i).widget() for i in range(self.layout_.count()))
        return [w for w in widgets if isinstance(w, ItemButton)]

    def names(self) -> list[str]:
        return [button.name for button in self.buttons()]

    def place(self, button: ItemButton, index: int | None):
        """Element an Position index dieser Reihe setzen (None: ans Ende); aus seiner alten Reihe nimmt es Qt."""
        if button.parentWidget() is not None:
            button.row().layout_.removeWidget(button)
        button.setParent(self)
        self.layout_.insertWidget(len(self.buttons()) if index is None else index, button)
        button.show()

    def drag(self, button: ItemButton):
        index = self.layout_.indexOf(button)
        drag = QDrag(button)
        drag.setMimeData(QMimeData())
        drag.mimeData().setData(MIME, b"")
        drag.setPixmap(button.grab())
        drag.setHotSpot(button.rect().center())
        button.hide()  # an seiner Stelle steht jetzt der Platzhalter
        self._show_placeholder(index)
        if drag.exec(Qt.MoveAction) != Qt.MoveAction:
            button.show()  # irgendwo anders losgelassen: bleibt, wo es war
        self._hide_placeholder()
        self.partner._hide_placeholder()

    def _accepts(self, event) -> bool:
        source = event.source()
        return isinstance(source, ItemButton) and source.row() in (self, self.partner)

    def dragEnterEvent(self, event):
        if self._accepts(event):
            event.acceptProposedAction()
            self._follow(event.position().toPoint().x())
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if self._accepts(event):
            event.acceptProposedAction()
            self._follow(event.position().toPoint().x())
        else:
            event.ignore()

    def dragLeaveEvent(self, _event):
        self._hide_placeholder()

    def dropEvent(self, event):
        if not self._accepts(event):
            event.ignore()
            return
        button = event.source()
        button.row().layout_.removeWidget(button)  # zuerst raus, damit der Index des Platzhalters stimmt
        index = self.layout_.indexOf(self.placeholder)
        self._hide_placeholder()
        self.place(button, index)
        event.setDropAction(Qt.MoveAction)
        event.accept()

    def _follow(self, x: int):
        """Platzhalter vor das erste sichtbare Element setzen, dessen Mitte (wie gerade angezeigt) rechts vom Mauszeiger
        liegt.

        Der Platzhalter springt also erst, wenn das gezogene Element den Nachbarn ganz überdeckt: nach rechts, wenn
        seine rechte Kante die rechte Kante des Nachbarn erreicht, nach links entsprechend mit der linken.
        """
        visible = [b for b in self.buttons() if not b.isHidden()]
        before = next((b for b in visible if x < b.geometry().center().x()), None)
        self.layout_.removeWidget(self.placeholder)
        if before is not None:
            index = self.layout_.indexOf(before)
        else:
            index = self.layout_.indexOf(visible[-1]) + 1 if visible else 0
        self._show_placeholder(index)

    def _show_placeholder(self, index: int):
        self.layout_.removeWidget(self.placeholder)
        self.layout_.insertWidget(index, self.placeholder)
        self.placeholder.show()

    def _hide_placeholder(self):
        self.layout_.removeWidget(self.placeholder)
        self.placeholder.hide()


class ToolbarEditor(QWidget):
    def __init__(self, tools: list[str], actions: list[str]):
        super().__init__()
        self.tools = _pair(annotations.TOOLS, tools, TOOL_TIPS)
        self.actions = _pair(ACTIONS, actions, ACTION_TIPS)

        preview = QFrame(objectName="toolbar")
        preview.setStyleSheet(f"QFrame#toolbar {{ background: {style.PANEL.name()}; border-radius: 6px; }}")
        row = QHBoxLayout(preview)
        row.setContentsMargins(2, 0, 2, 0)
        row.setSpacing(0)
        row.addWidget(self.tools[0])
        row.addWidget(_separator())
        for name, tip in HISTORY_TIPS.items():  # fest dabei: nur zur Anschauung, nicht ziehbar
            fixed = QLabel(pixmap=button_icon(name).pixmap(20, 20), toolTip=t("{tip}, immer dabei").format(tip=t(tip)),
                           alignment=Qt.AlignCenter)
            fixed.setFixedSize(CELL, CELL)
            row.addWidget(fixed)
        row.addWidget(_separator())
        row.addWidget(self.actions[0])
        top = QHBoxLayout()
        top.addWidget(preview)
        top.addStretch()

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(t("<b>Werkzeugleiste</b>")))
        layout.addLayout(top)
        layout.addSpacing(10)
        layout.addWidget(QLabel(t("<b>Weitere Elemente</b>")))
        for title, (_used, spare) in ((t("Werkzeuge"), self.tools), (t("Aktionen"), self.actions)):
            layout.addWidget(QLabel(title, styleSheet="color: #606060;"))
            layout.addWidget(spare)
        hint = QLabel(t("Elemente in die Werkzeugleiste ziehen, um sie hinzuzufügen, oder heraus, um sie zu entfernen. "
                      "Innerhalb der Leiste ändert Ziehen die Reihenfolge. Ein Klick fügt ein Element hinzu bzw. "
                      "entfernt es. Nach dem Markieren zeigt die Leiste nur die Aktionen; „Bearbeiten“ (Stift-Symbol) "
                      "blendet Werkzeuge und Rückgängig/Wiederholen ein. Tastenkürzel wie Enter, Strg+S, Strg+Z, F3 und Esc "
                      "funktionieren auch ohne Schaltfläche."),
                      wordWrap=True, styleSheet="color: #707070;")
        layout.addSpacing(6)
        layout.addWidget(hint)
        layout.addStretch()

    def values(self) -> tuple[list[str], list[str]]:
        """(Werkzeuge, Aktionen) in der Reihenfolge der Leiste."""
        return self.tools[0].names(), self.actions[0].names()


def _pair(all_names: tuple[str, ...], chosen: list[str], tips: dict) -> tuple[ItemRow, ItemRow]:
    used = ItemRow(chosen, tips, in_toolbar=True)
    spare = ItemRow([name for name in all_names if name not in chosen], tips, in_toolbar=False)
    used.partner, spare.partner = spare, used
    return used, spare
