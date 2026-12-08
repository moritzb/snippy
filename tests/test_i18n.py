import ast
import re
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QEvent, QLocale
from PySide6.QtWidgets import QAbstractButton, QApplication, QComboBox, QLabel, QTabWidget, QWidget

from snippy import autostart, hotkey, i18n, magnifier, redact, settings, settings_window, toolbar
from snippy.app import SnippyApp
from snippy.i18n import EN, t
from snippy.settings_window import SettingsWindow
from snippy.toolbar import Toolbar

SOURCES = Path(__file__).resolve().parents[1] / "snippy"


def texts_in_code() -> set[str]:
    """Alles, was die Oberfläche übersetzt anzeigt: t("…") im Code und die Texttabellen, die erst beim Anzeigen durch
    t() laufen."""
    found = set()
    for file in SOURCES.glob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8-sig"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "t" and node.args \
                    and isinstance(node.args[0], ast.Constant):
                found.add(node.args[0].value)
    tables = (toolbar.TOOL_TIPS, toolbar.HISTORY_TIPS, toolbar.ACTION_TIPS, redact.LABELS, redact.STYLE_LABELS)
    found |= {text for table in tables for text in table.values()}
    found |= set(hotkey._KNOWN_WIN.values()) | set(hotkey._KNOWN_MAC.values()) | set(magnifier.HINT_LINES)
    found |= {settings_window.UNSUPPORTED_WIN, settings_window.UNSUPPORTED_MAC}
    return found


def test_every_text_has_an_english_translation():
    texts = texts_in_code()
    assert len(texts) > 80, "Suche findet die Texte nicht mehr"
    assert sorted(texts - EN.keys()) == []


def test_translations_keep_placeholders():
    for german, english in EN.items():
        assert re.findall(r"{\w+}", german) == re.findall(r"{\w+}", english), german


def shown_texts(widget: QWidget) -> list[str]:
    texts = [widget.windowTitle()]
    for child in widget.findChildren(QWidget):
        texts.append(child.toolTip())
        if isinstance(child, (QLabel, QAbstractButton)):
            texts.append(child.text())
        if isinstance(child, QComboBox):
            texts += [child.itemText(i) for i in range(child.count())]
        if isinstance(child, QTabWidget):
            texts += [child.tabText(i) for i in range(child.count())]
    return [text for text in texts if text]


def assert_english(texts: list[str]):
    german = {key for key, value in EN.items() if key != value}
    leftovers = [text for text in texts if text in german or re.search("[äöüßÄÖÜ„]", text)]
    assert leftovers == []


def test_settings_window_in_english(qapp):
    i18n.set_language("en")
    window = SettingsWindow({**settings.defaults(), "hotkey": "Strg+Shift+Q"}, False, lambda new, start: None)
    assert window.windowTitle() == "Snippy – Settings"
    assert window.hotkey.button.text() == "Ctrl+Shift+Q", "gespeicherte deutsche Schreibweise englisch angezeigt"
    assert_english(shown_texts(window))
    window.deleteLater()


def test_toolbar_in_english(qapp):
    i18n.set_language("en")
    parent = QWidget()
    bar = Toolbar(parent)
    bar.expand()
    assert bar.findChild(QAbstractButton, "save").toolTip() == "Save (Ctrl+S)"
    assert_english(shown_texts(bar))


def test_hotkey_names_follow_language():
    combo = (hotkey.MOD_CONTROL | hotkey.MOD_SHIFT, 0x2C)
    assert hotkey.hotkey_text(*combo) == "Strg+Shift+Druck"
    i18n.set_language("en")
    assert hotkey.hotkey_text(*combo) == "Ctrl+Shift+Print"
    assert hotkey.parse_hotkey("Ctrl+Shift+Print") == combo, "englisch Gespeichertes lässt sich wieder lesen"
    assert hotkey.display("Strg+K") == "Ctrl+K"
    assert hotkey.display("Hyper+K") == "Hyper+K", "Unlesbares bleibt stehen"


class FrenchLocale(QLocale):
    @staticmethod
    def system():
        return QLocale(QLocale.Language.French)


class GermanLocale(QLocale):
    @staticmethod
    def system():
        return QLocale(QLocale.Language.German)


def test_auto_follows_windows_language(monkeypatch):
    monkeypatch.setattr(i18n, "QLocale", FrenchLocale)
    i18n.set_language("auto")
    assert t("Beenden") == "Quit", "nicht deutsches Windows: Englisch"
    monkeypatch.setattr(i18n, "QLocale", GermanLocale)
    i18n.set_language("auto")
    assert t("Beenden") == "Beenden"
    i18n.set_language("en")
    assert t("Beenden") == "Quit", "feste Wahl schlägt Windows-Sprache"


def test_apply_switches_language_and_menu(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "SETTINGS_FILE", tmp_path / "settings.json")
    monkeypatch.setattr(autostart, "is_enabled", lambda: False)
    menus, reopened = [], []
    app = SimpleNamespace(settings=settings.defaults(), settings_broken=False, hotkey=SimpleNamespace(),
                          quick_hotkey=SimpleNamespace(), _build_menu=lambda: menus.append(t("Beenden")),
                          _reopen_settings=lambda: reopened.append(1))
    monkeypatch.setattr("snippy.app.register_hotkeys", lambda app, values: None)
    assert SnippyApp.apply_settings(app, {"language": "en"}, False) is None
    QApplication.processEvents()
    assert menus == ["Quit"] and reopened == [1] and settings.load()["language"] == "en"
    assert SnippyApp.apply_settings(app, {"language": "en", "format": "jpg"}, False) is None
    QApplication.processEvents()
    assert menus == ["Quit"] and reopened == [1], "ohne Sprachwechsel kein neues Menü und Fenster"

    def disk_full(_values):
        raise OSError("Datenträger voll")

    monkeypatch.setattr(settings, "save", disk_full)
    problem = SnippyApp.apply_settings(app, {"language": "de"}, False)
    QApplication.processEvents()
    assert "Datenträger voll" in problem
    assert reopened == [1], "Fenster bleibt mit der Fehlermeldung stehen statt neu aufgebaut zu werden"


def test_apply_rebuilds_open_settings_window_in_new_language(qapp, monkeypatch):
    monkeypatch.setattr(autostart, "is_enabled", lambda: False)
    app = SimpleNamespace(settings=settings.defaults(), settings_window=None, apply_settings=lambda new, start: None)
    app.open_settings = lambda: SnippyApp.open_settings(app)
    app.open_settings()
    old = app.settings_window
    old.tabs.setCurrentIndex(2)
    i18n.set_language("en")
    SnippyApp._reopen_settings(app)
    new = app.settings_window
    assert new is not old and new.windowTitle() == "Snippy – Settings" and new.tabs.currentIndex() == 2
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)  # altes Fenster wirklich löschen
    assert app.settings_window is new, "Löschen des alten Fensters vergisst nicht das neue"
    new.close()
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    assert app.settings_window is None
