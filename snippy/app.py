"""Einstiegspunkt: Tray-Icon, Hotkey und Verwaltung der angehefteten Bilder."""

import contextlib
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QMessageBox, QSystemTrayIcon

from . import autostart, i18n, ocr, output, redact, settings, style
from .about import about_box, version
from .capture import CaptureSession
from .hotkey import GlobalHotkey
from .hotkey import display as hotkey_display
from .i18n import t
from .log import LOG_DIR, log
from .log import setup as setup_log
from .pin import PinWindow
from .settings_window import SettingsWindow
from .toolbar import Toolbar

if sys.platform == "darwin":
    from . import macos


def tray_icon(size: int = 64, template: bool = False) -> QIcon:
    """template: einfarbig für die Mac-Menüleiste, Ecken durchsichtig; macOS färbt es passend zu hell/dunkel ein."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 64, size / 64)  # gezeichnet in 64er-Koordinaten
    p.setPen(Qt.NoPen)
    p.setBrush(Qt.black if template else style.ACCENT)
    p.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)
    if template:
        p.setCompositionMode(QPainter.CompositionMode_DestinationOut)  # Ecken ausstanzen statt weiß malen
    p.setPen(QPen(Qt.white, 6, Qt.SolidLine, Qt.RoundCap))
    for x, y, dx, dy in ((16, 16, 1, 1), (48, 16, -1, 1), (16, 48, 1, -1), (48, 48, -1, -1)):
        p.drawLine(x, y, x + 12 * dx, y)  # Auswahl-Ecken
        p.drawLine(x, y, x, y + 12 * dy)
    p.end()
    icon = QIcon(pixmap)
    icon.setIsMask(template)  # am Mac ein „Template“-Bild wie die Systemsymbole
    return icon


def register_hotkeys(app, values: dict) -> str | None:
    """Beide Hotkeys neu registrieren und den belegten zurückgeben. Erst beide frei machen, damit Tauschen geht."""
    pairs = ((app.hotkey, values["hotkey"]), (app.quick_hotkey, values["quick_hotkey"]))
    for hotkey, _key in pairs:
        hotkey.unregister()
    return next((key for hotkey, key in pairs if not hotkey.register(key)), None)


def apply_toolbar_settings(values: dict):
    """Einstellungen, die für jede neue Aufnahme und jedes angeheftete Bild gelten."""
    Toolbar.visible_tools = tuple(values["tools"])
    Toolbar.visible_actions = tuple(values["actions"])
    Toolbar.start_expanded = values["toolbar_expanded"]
    redact.Options.categories = tuple(values["redact"])
    redact.Options.custom = redact.custom_patterns(values["redact_custom"])  # geprüft beim Laden bzw. im Fenster
    redact.Options.style = values["redact_style"]
    redact.Options.auto = values["redact_auto"]


def remember(app, chosen: dict):
    """Zuletzt Gewähltes (Leisten-Farbe, Ordner von „Speichern unter“) in die Datei, ohne Einstellungsfenster."""
    if all(app.settings[key] == value for key, value in chosen.items()):
        return
    app.settings.update(chosen)
    if app.settings_broken:
        return
    try:
        settings.save(app.settings)
    except OSError as e:
        app.notify(t("Einstellungen nicht gespeichert: {error}").format(error=e), error=True)


class SnippyApp:
    def __init__(self, qt_app: QApplication):
        self.qt_app = qt_app
        self.session: CaptureSession | None = None
        self.pins: set[PinWindow] = set()
        self.settings_window: SettingsWindow | None = None
        self.about_window: QMessageBox | None = None

        self.tray = QSystemTrayIcon(tray_icon(template=sys.platform == "darwin"), qt_app)
        self.tray.setToolTip("Snippy")
        self.tray.activated.connect(self._tray_clicked)
        self.tray.show()

        self.settings_broken = False  # kaputte Datei nicht automatisch überschreiben, erst nach OK im Fenster
        try:
            self.settings = settings.load()
        except ValueError as e:
            self.settings, self.settings_broken = settings.defaults(), True
            self.notify(t("{error}\nEs gelten die Standardeinstellungen.").format(error=e), error=True)
        i18n.set_language(self.settings["language"])
        self._build_menu()
        Toolbar.color = QColor(self.settings["color"])
        Toolbar.size_level = self.settings["size"]
        Toolbar.filled = self.settings["filled"]
        apply_toolbar_settings(self.settings)
        qt_app.aboutToQuit.connect(self.remember_toolbar)

        self.hotkey = GlobalHotkey(self.capture, hotkey_id=1)
        self.quick_hotkey = GlobalHotkey(lambda: self.capture(quick=True), hotkey_id=2)
        for hotkey, name in ((self.hotkey, "hotkey"), (self.quick_hotkey, "quick_hotkey")):
            qt_app.aboutToQuit.connect(hotkey.unregister)
            key = self.settings[name]
            try:
                if not hotkey.register(key):
                    taken = t("Hotkey {key} ist schon von einem anderen Programm belegt.").format(key=hotkey_display(key))
                    self.notify(taken + "\n" + t("Aufnahme per Tray-Icon, Hotkey in den Einstellungen ändern."), error=True)
            except ValueError as e:
                self.notify(str(e), error=True)

    def _build_menu(self):
        """Tray-Menü in der aktuellen Sprache, neu nach einem Sprachwechsel."""
        self.menu = QMenu()
        self.menu.addAction(t("Aufnehmen"), self.capture)
        self.menu.addAction(t("Schnellkopie"), lambda: self.capture(quick=True))
        self.menu.addAction(t("Einstellungen"), self.open_settings)
        self.menu.addAction(t("Über Snippy"), self.open_about)
        self.menu.addAction(t("Log-Ordner öffnen"), self.open_logs)
        self.menu.addSeparator()
        self.menu.addAction(t("Beenden"), self.qt_app.quit)
        self.tray.setContextMenu(self.menu)

    def notify(self, text: str, error: bool = False):
        if error:
            log.warning(text)
        icon = QSystemTrayIcon.Warning if error else QSystemTrayIcon.Information
        self.tray.showMessage("Snippy", text, icon, 4000)

    def _tray_clicked(self, reason):
        # Mac: ein Klick öffnet dort immer das Menü; zusätzlich aufnehmen hieße Overlay unter offenem Menü
        if reason == QSystemTrayIcon.Trigger and sys.platform != "darwin":
            self.capture()

    def capture(self, quick: bool = False):
        if sys.platform == "darwin" and not macos.screen_capture_allowed():
            self.notify(t("Bitte Snippy unter Systemeinstellungen → Datenschutz & Sicherheit → Bildschirmaufnahme "
                          "erlauben und Snippy neu starten."), error=True)
            return
        if self.session is None:
            self.session = CaptureSession(output.copy_to_clipboard, self.save, self.pin, self._session_done, quick)

    def _session_done(self):
        self.session = None
        self.remember_toolbar()

    def remember_toolbar(self):
        """Farbe, Größe und Füllen aus der Leiste für den nächsten Start merken."""
        remember(self, {"color": Toolbar.color.name().upper(), "size": Toolbar.size_level, "filled": Toolbar.filled})

    def open_settings(self):
        if self.settings_window is None:
            window = SettingsWindow(self.settings, autostart.is_enabled(), self.apply_settings)
            # nur vergessen, wenn es noch das aktuelle ist: nach einem Sprachwechsel gibt es schon das neue
            window.destroyed.connect(lambda _=None, w=window: self.settings_window is w
                                     and setattr(self, "settings_window", None))
            self.settings_window = window
        self.settings_window.show()
        self.settings_window.raise_()
        self.settings_window.activateWindow()

    def open_about(self):
        if self.about_window is None:
            self.about_window = about_box(tray_icon())
            self.about_window.destroyed.connect(lambda _=None: setattr(self, "about_window", None))
        self.about_window.show()
        self.about_window.raise_()
        self.about_window.activateWindow()

    def open_logs(self):
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(LOG_DIR)))

    def _reopen_settings(self):
        """Nach einem Sprachwechsel per Übernehmen: das offene Fenster in der neuen Sprache neu aufbauen."""
        old = self.settings_window
        if old is None or not old.isVisible():  # mit OK geschlossen
            return
        tab, pos = old.tabs.currentIndex(), old.pos()
        self.settings_window = None
        old.close()
        self.open_settings()
        self.settings_window.tabs.setCurrentIndex(tab)
        self.settings_window.move(pos)

    def apply_settings(self, changes: dict, start_with_windows: bool) -> str | None:
        """Übernimmt neue Einstellungen. Gibt eine Fehlermeldung zurück, wenn etwas nicht geklappt hat."""
        new = {**self.settings, **changes}
        taken = register_hotkeys(self, new)  # Schreibweise hat das Fenster schon geprüft
        if taken:
            with contextlib.suppress(ValueError):  # alter Hotkey aus der Datei kann ungültig sein
                register_hotkeys(self, self.settings)
            return t("Hotkey {key} ist schon von einem anderen Programm belegt.").format(key=hotkey_display(taken))
        language_changed = new["language"] != self.settings["language"]
        self.settings = new  # Hotkey ist umgestellt, also gilt ab jetzt alles Neue, auch wenn Speichern scheitert
        if language_changed:
            i18n.set_language(new["language"])
            self._build_menu()
        apply_toolbar_settings(new)
        try:
            settings.save(new)
            self.settings_broken = False
            if start_with_windows != autostart.is_enabled():
                autostart.set_enabled(start_with_windows)
        except OSError as e:
            return t("Konnte nicht gespeichert werden: {error}").format(error=e)  # Fenster bleibt, mit Fehler
        if language_changed:
            QTimer.singleShot(0, self._reopen_settings)  # erst wenn das Fenster mit Übernehmen fertig ist
        return None

    def save(self, pixmap: QPixmap, ask: bool = False):
        """ask: „Speichern unter“ mit Dialog, sonst mit neuem Namen in den Speicherordner."""
        target = self._ask_target() if ask else None
        if ask and target is None:
            return  # Dialog abgebrochen
        try:
            if target is None:
                path = output.save(pixmap, self.settings["save_dir"], self.settings["format"])
            else:
                path = output.save_to(pixmap, target)
                remember(self, {"save_as_dir": str(path.parent)})
        except OSError as e:
            self.notify(t("Speichern fehlgeschlagen: {error}").format(error=e), error=True)
        else:
            self.notify(t("Gespeichert: {name}").format(name=path.name))

    def _ask_target(self) -> Path | None:
        """Ordner und Name im Dialog des Systems; startet im zuletzt gewählten Ordner, sonst im Speicherordner."""
        fmt = self.settings["format"]
        folder = Path(self.settings["save_as_dir"] or self.settings["save_dir"])
        filters = {"png": "PNG (*.png)", "jpg": "JPG (*.jpg *.jpeg)"}
        name, chosen = QFileDialog.getSaveFileName(None, t("Speichern unter"),
                                                   str(output.unique_path(folder, datetime.now(), fmt)),
                                                   ";;".join(filters.values()), filters[fmt])
        if not name:
            return None
        return output.with_extension(Path(name), "jpg" if chosen == filters["jpg"] else "png")

    def pin(self, pixmap: QPixmap, top_left, shapes):
        window = PinWindow(pixmap, top_left, output.copy_to_clipboard, self.save, self.settings["pin_shadow"], shapes)
        window.destroyed.connect(lambda: self.pins.discard(window))
        self.pins.add(window)
        window.show()


def main():
    qt_app = QApplication(sys.argv)
    qt_app.setApplicationName("Snippy")
    qt_app.setQuitOnLastWindowClosed(False)
    setup_log(version())
    if sys.platform == "darwin":
        macos.hide_dock_icon()
        ocr.warm_up()
    _app = SnippyApp(qt_app)  # Referenz halten, sonst räumt Python Tray und Hotkey weg
    sys.exit(qt_app.exec())


if __name__ == "__main__":
    main()
