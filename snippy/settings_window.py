"""Einstellungsfenster (Tray → Einstellungen)."""

import re

from PySide6.QtCore import QDir, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import hotkey, redact
from .hotkey import MAC
from .i18n import LANGUAGES, t
from .settings import FORMATS
from .toolbar_editor import ToolbarEditor

NOTE_COLORS = {"error": "#C42B1C", "warning": "#B36B00"}
UNSUPPORTED_WIN = ("Diese Taste geht nicht als Hotkey. Möglich: A–Z, 0–9, F1–F24, Druck, Leertaste, Pause, Einfg, "
                   "jeweils auch mit Strg, Alt, Shift, Win.")
UNSUPPORTED_MAC = ("Diese Taste geht nicht als Hotkey. Möglich: A–Z, 0–9, F1–F20, Leertaste, "
                   "jeweils auch mit Strg, Option, Shift, Cmd.")
UNSUPPORTED = UNSUPPORTED_MAC if MAC else UNSUPPORTED_WIN
SWALLOWED = ("Es kamen nur {mods} an, keine Taste dazu. Die Kombination ist vermutlich schon von einem anderen "
             "Programm belegt (macOS verrät nicht, welches). Bitte eine andere wählen.")


class HotkeyField(QWidget):
    """Klick aufs Feld, dann die Kombination drücken. Darunter steht, wofür sie schon benutzt wird."""

    def __init__(self, text: str):
        super().__init__()
        self.text = text
        self.check = lambda _text: None  # setzt das Fenster, weil es die anderen Felder kennt
        self.recorder = hotkey.KeyRecorder(self._recorded)
        self.button = QPushButton(toolTip=t("Klicken und die neue Tastenkombination drücken"))
        self.button.clicked.connect(self._toggle)
        self.note = QLabel(wordWrap=True)
        self.note.hide()
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.button, 1)
        clear = QToolButton(text="×", toolTip=t("Ausschalten"))
        clear.clicked.connect(lambda: self.set_text(""))
        row.addWidget(clear)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(row)
        layout.addWidget(self.note)
        self._show_text()

    def _toggle(self):
        if self.recorder.active:
            self.recorder.cancel()
            return
        self.recorder.start()
        self.button.setText(t("Tastenkombination drücken …  (Esc: abbrechen)"))

    def _recorded(self, modifiers, vk):
        if modifiers is not None and vk is None:  # nur am Mac: Zusatztasten ohne Taste
            self._show_text()
            self._show_note(("error", t(SWALLOWED).format(mods=hotkey.modifier_text(modifiers))))
            return
        text = hotkey.hotkey_text(modifiers, vk) if modifiers is not None else None
        if text is not None:
            self.set_text(text)
        else:
            self._show_text()
            if modifiers is not None:
                self._show_note(("error", t(UNSUPPORTED)))

    def set_text(self, text: str):
        self.text = text
        self._show_text()
        self._show_note(self.check(text) if text else None)

    def _show_text(self):
        self.button.setText(hotkey.display(self.text) or t("Aus"))

    def _show_note(self, note):
        self.note.setVisible(note is not None)
        if note is not None:
            level, message = note
            self.note.setStyleSheet(f"color: {NOTE_COLORS[level]};")
            self.note.setText(message)


class PatternTable(QWidget):
    """Eigene Muster für „Sensibles abdecken“: Name mit Häkchen (an/aus) und regulärer Ausdruck, beliebig viele."""

    def __init__(self, items: list[dict]):
        super().__init__()
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([t("Name"), t("Regulärer Ausdruck")])
        self.table.setColumnWidth(0, 180)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.verticalHeader().hide()
        self.table.setMinimumHeight(130)
        self.table.itemChanged.connect(self._mark)
        for item in items:
            self._add_row(item["name"], item["pattern"], item["enabled"])
        add = QPushButton(t("Hinzufügen"))
        add.clicked.connect(self._add_new)
        remove = QPushButton(t("Entfernen"))
        remove.clicked.connect(lambda: self.table.removeRow(self.table.currentRow()))
        buttons = QHBoxLayout()
        buttons.addWidget(add)
        buttons.addWidget(remove)
        buttons.addStretch()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.table)
        layout.addLayout(buttons)

    def _add_row(self, name: str, pattern: str, enabled: bool):
        row = self.table.rowCount()
        self.table.insertRow(row)
        name_item = QTableWidgetItem(name)
        name_item.setCheckState(Qt.Checked if enabled else Qt.Unchecked)
        self.table.setItem(row, 0, name_item)
        self.table.setItem(row, 1, QTableWidgetItem(pattern))

    def _add_new(self):
        self._add_row(t("Eigenes Muster"), "", True)
        self.table.setCurrentCell(self.table.rowCount() - 1, 1)
        self.table.editItem(self.table.currentItem())

    def _mark(self, item: QTableWidgetItem):
        """Ungültige Ausdrücke gleich beim Eingeben rot, mit dem Grund als Tooltip."""
        if item.column() != 1:
            return
        problem = _pattern_problem(item.text())
        item.setData(Qt.BackgroundRole, QColor("#FDE7E9") if problem else None)
        item.setToolTip(problem or "")

    def values(self) -> list[dict]:
        return [{"name": self.table.item(row, 0).text().strip(), "pattern": self.table.item(row, 1).text(),
                 "enabled": self.table.item(row, 0).checkState() == Qt.Checked}
                for row in range(self.table.rowCount())]

    def problem(self) -> str | None:
        """Erste unvollständige oder ungültige Zeile, als Meldung fürs Fenster."""
        for row, item in enumerate(self.values(), 1):
            problem = t("Name fehlt") if not item["name"] else _pattern_problem(item["pattern"])
            if problem:
                return t("Eigenes Muster in Zeile {row}: {problem}").format(row=row, problem=problem)
        return None


def _pattern_problem(pattern: str) -> str | None:
    if not pattern:
        return t("Ausdruck fehlt")
    try:
        re.compile(pattern)
    except re.error as e:
        return t("ungültiger Ausdruck ({error})").format(error=e)
    return None


def _form(*rows: tuple[str, QWidget]) -> QWidget:
    page = QWidget()
    form = QFormLayout(page)
    form.setVerticalSpacing(12)
    for label, widget in rows:
        if label:
            form.addRow(label, widget)
        else:
            form.addRow(widget)
    return page


class SettingsWindow(QDialog):
    """on_apply(neue Einstellungen, autostart) gibt eine Fehlermeldung zurück oder None, wenn alles geklappt hat."""

    def __init__(self, settings: dict, autostart: bool, on_apply):
        super().__init__(None, Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle(t("Snippy – Einstellungen"))
        self._on_apply = on_apply

        # beide abschaltbar, z. B. für nur Schnellkopie; aufnehmen geht immer auch per Tray-Icon
        self.hotkey = HotkeyField(settings["hotkey"])
        self.quick_hotkey = HotkeyField(settings["quick_hotkey"])
        # Snippys eigene, gerade registrierte Hotkeys gelten nicht als „belegt“; nach Übernehmen sind es die neuen
        self.owned = {settings["hotkey"], settings["quick_hotkey"]}
        self.hotkey.check = lambda text: hotkey.check(text, self.owned, {t("Schnellkopie"): self.quick_hotkey.text})
        self.quick_hotkey.check = lambda text: hotkey.check(text, self.owned, {t("Aufnahme"): self.hotkey.text})
        # immer nur ein Feld nimmt auf, sonst landet die nächste Kombination in beiden
        self.hotkey.button.clicked.connect(self.quick_hotkey.recorder.cancel)
        self.quick_hotkey.button.clicked.connect(self.hotkey.recorder.cancel)
        self.pin_shadow = QCheckBox(t("Schatten bei angehefteten Bildern"), checked=settings["pin_shadow"])
        self.autostart = QCheckBox(t("Bei der Anmeldung starten") if MAC else t("Mit Windows starten"),
                                  checked=autostart)
        self.language = QComboBox()
        automatic = t("Automatisch (Systemsprache)") if MAC else t("Automatisch (Windows-Sprache)")
        self.language.addItems([automatic, "Deutsch", "English"])  # wie LANGUAGES
        self.language.setCurrentIndex(LANGUAGES.index(settings["language"]))
        general = _form((t("Hotkey für Aufnahme"), self.hotkey),
                        (t("Hotkey für Schnellkopie\n(markieren = sofort kopiert)"), self.quick_hotkey),
                        (t("Sprache"), self.language),
                        ("", self.pin_shadow), ("", self.autostart))

        self.save_dir = QLineEdit(settings["save_dir"])
        browse = QToolButton(text="…", toolTip=t("Ordner wählen"))
        browse.clicked.connect(self._browse)
        folder = QWidget()
        folder_row = QHBoxLayout(folder)
        folder_row.setContentsMargins(0, 0, 0, 0)
        folder_row.addWidget(self.save_dir)
        folder_row.addWidget(browse)
        self.format = QComboBox()
        self.format.addItems([f.upper() for f in FORMATS])
        self.format.setCurrentIndex(FORMATS.index(settings["format"]))
        saving = _form((t("Speicherordner"), folder), (t("Dateiformat"), self.format))

        self.toolbar_editor = ToolbarEditor(settings["tools"], settings["actions"])
        self.toolbar_expanded = QCheckBox(t("Werkzeuge gleich nach dem Markieren zeigen (ohne „Bearbeiten“)"),
                                          checked=settings["toolbar_expanded"])
        bar = QWidget()
        bar_layout = QVBoxLayout(bar)
        bar_layout.addWidget(self.toolbar_editor)
        bar_layout.addWidget(self.toolbar_expanded)

        self.redact = {name: QCheckBox(t(label), checked=name in settings["redact"])
                       for name, label in redact.LABELS.items()}
        self.redact_style = QComboBox()
        self.redact_style.addItems([t(redact.STYLE_LABELS[name]) for name in redact.STYLES])
        self.redact_style.setCurrentIndex(redact.STYLES.index(settings["redact_style"]))
        self.redact_auto = QCheckBox(t("Nach dem Markieren automatisch abdecken"), checked=settings["redact_auto"])
        sensitive = QWidget()
        sensitive_layout = QVBoxLayout(sensitive)
        sensitive_layout.addWidget(QLabel(t("„Sensibles abdecken“ sucht per Texterkennung nach:")))
        for box in self.redact.values():
            sensitive_layout.addWidget(box)
        sensitive_layout.addSpacing(6)
        sensitive_layout.addWidget(QLabel(t(r"Eigene Muster (reguläre Ausdrücke, z. B. KD-\d+ für Kundennummern):")))
        self.redact_custom = PatternTable(settings["redact_custom"])
        sensitive_layout.addWidget(self.redact_custom)
        sensitive_layout.addSpacing(10)
        cover = _form((t("Abdecken mit"), self.redact_style), ("", self.redact_auto))
        cover.layout().setContentsMargins(0, 0, 0, 0)  # bündig mit den Kästchen darüber
        sensitive_layout.addWidget(cover)
        sensitive_layout.addWidget(QLabel(
            t("Abdeckungen sind normale Zeichnungen: verschieben, löschen und rückgängig machen wie gewohnt. "
              "Die Erkennung kann etwas übersehen, deshalb vor dem Teilen kurz prüfen. Eigene Muster suchen "
              "zeilenweise im erkannten Text und unterscheiden Groß- und Kleinschreibung; (?i) am Anfang schaltet "
              "das ab."),
            wordWrap=True, styleSheet="color: #707070;"))
        sensitive_layout.addStretch()

        self.tabs = tabs = QTabWidget()
        tabs.addTab(general, t("Allgemein"))
        tabs.addTab(saving, t("Speichern"))
        tabs.addTab(bar, t("Leiste"))
        tabs.addTab(sensitive, t("Sensibles"))

        self.error = QLabel(styleSheet="color: #C42B1C;", wordWrap=True)
        self.error.hide()
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel | QDialogButtonBox.Apply)
        buttons.button(QDialogButtonBox.Cancel).setText(t("Abbrechen"))
        buttons.button(QDialogButtonBox.Apply).setText(t("Übernehmen"))
        buttons.accepted.connect(self._apply)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.Apply).clicked.connect(lambda: self._apply(close=False))
        layout = QVBoxLayout(self)
        layout.addWidget(tabs)
        layout.addWidget(self.error)
        layout.addWidget(buttons)

    def _browse(self):
        folder = QFileDialog.getExistingDirectory(self, t("Speicherordner"), self.save_dir.text())
        if folder:
            self.save_dir.setText(QDir.toNativeSeparators(folder))  # am Mac bleiben es „/“

    def values(self) -> dict:
        """Nur die Felder dieses Fensters; die zuletzt gewählte Farbe usw. ergänzt die App."""
        return {
            "hotkey": self.hotkey.text,
            "quick_hotkey": self.quick_hotkey.text,
            "save_dir": self.save_dir.text().strip(),
            "format": FORMATS[self.format.currentIndex()],
            "pin_shadow": self.pin_shadow.isChecked(),
            "language": LANGUAGES[self.language.currentIndex()],
            "tools": self.toolbar_editor.values()[0],
            "actions": self.toolbar_editor.values()[1],
            "toolbar_expanded": self.toolbar_expanded.isChecked(),
            "redact": [name for name, box in self.redact.items() if box.isChecked()],
            "redact_custom": self.redact_custom.values(),
            "redact_style": redact.STYLES[self.redact_style.currentIndex()],
            "redact_auto": self.redact_auto.isChecked(),
        }

    def _apply(self, close: bool = True):
        """OK: übernehmen und schließen. Übernehmen: nur übernehmen, das Fenster bleibt offen."""
        new = self.values()
        problem = None
        for field in (self.hotkey, self.quick_hotkey):
            note = field.check(field.text) if field.text else None
            if note is not None and note[0] == "error":
                problem = note[1]
        if not new["save_dir"]:
            problem = t("Bitte einen Speicherordner angeben.")
        problem = problem or self.redact_custom.problem()
        problem = problem or self._on_apply(new, self.autostart.isChecked())
        if problem:
            self.error.setText(problem)
            self.error.show()
            return
        self.error.hide()
        self.owned = {new["hotkey"], new["quick_hotkey"]}
        if close:
            self.accept()

    def done(self, result):
        for field in (self.hotkey, self.quick_hotkey):
            field.recorder.cancel()  # Tastatur nie gesperrt zurücklassen
        super().done(result)
