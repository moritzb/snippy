import sys
from datetime import datetime
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QToolButton, QWidget

from snippy import autostart, hotkey, output, settings
from snippy.app import SnippyApp
from snippy.output import unique_path
from snippy.settings_window import SettingsWindow
from snippy.toolbar import Toolbar
from snippy.toolbar_editor import ToolbarEditor


def defaults() -> dict:
    """Standardwerte wie unter Windows (Aufnahme mit F10), damit die Tests auch am Mac dasselbe prüfen."""
    return {**settings.defaults(), "hotkey": "F10"}


@pytest.fixture
def settings_file(tmp_path, monkeypatch):
    file = tmp_path / "Snippy" / "settings.json"
    monkeypatch.setattr(settings, "SETTINGS_FILE", file)
    return file


@pytest.mark.parametrize("content", ['{"format": "gif"}', '{"tools": ["laser"]}', '{"size": 99}',
                                     '{"color": "nope"}', '{"tools": "rect"}',
                                     '{"actions": ["laser"]}', '{"language": "fr"}',
                                     '{"redact_custom": [{"name": "Kunde", "pattern": "KD-(", "enabled": true}]}',
                                     '{"redact_custom": [{"name": "Kunde", "pattern": "KD"}]}'])
def test_settings_rejects_bad_values(settings_file, content):
    settings_file.parent.mkdir()
    settings_file.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        settings.load()


def test_settings_save_and_load_roundtrip(settings_file):
    changed = {**settings.defaults(), "language": "en", "format": "jpg", "tools": ["rect", "arrow"],
               "color": "#34C759", "size": 9,
               "redact_custom": [{"name": "Kunde", "pattern": r"KD-\d+", "enabled": False}]}
    settings.save(changed)
    assert settings.load() == changed
    assert not settings_file.with_suffix(".tmp").exists()


def test_save_as_jpg(qapp, tmp_path):
    pixmap = QPixmap(20, 10)
    pixmap.fill(QColor("red"))
    path = output.save(pixmap, str(tmp_path), "jpg")
    assert path.suffix == ".jpg" and path.stat().st_size > 0
    assert unique_path(tmp_path, datetime(2026, 1, 2, 3, 4, 5), "jpg").name == "Snippy_2026-01-02_03-04-05.jpg"


def save_as_app(tmp_path, monkeypatch, answer):
    """App mit „Speichern unter“-Dialog, der answer zurückgibt (Dateiname, gewählter Filter)."""
    app = SimpleNamespace(settings={**defaults(), "save_dir": str(tmp_path / "Standard")}, settings_broken=False,
                          notices=[])
    app.notify = lambda text, error=False: app.notices.append((text, error))
    app._ask_target = lambda: SnippyApp._ask_target(app)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *_args: answer))
    return app


def test_save_as_uses_chosen_place_and_remembers_folder(qapp, tmp_path, settings_file, monkeypatch):
    app = save_as_app(tmp_path, monkeypatch, (str(tmp_path / "Ablage" / "Bericht"), "JPG (*.jpg *.jpeg)"))
    pixmap = QPixmap(20, 10)
    pixmap.fill(QColor("red"))
    SnippyApp.save(app, pixmap, ask=True)
    assert (tmp_path / "Ablage" / "Bericht.jpg").stat().st_size > 0, "Endung des gewählten Formats ergänzt"
    assert settings.load()["save_as_dir"] == str(tmp_path / "Ablage"), "nächstes Mal startet der Dialog dort"
    assert not (tmp_path / "Standard").exists(), "Speicherordner bleibt unberührt"


def test_save_as_cancelled_saves_nothing(qapp, tmp_path, settings_file, monkeypatch):
    app = save_as_app(tmp_path, monkeypatch, ("", ""))
    SnippyApp.save(app, QPixmap(20, 10), ask=True)
    assert app.notices == [] and not list(tmp_path.rglob("*.png"))


def test_custom_patterns_in_window(qapp, free_keys):
    applied = []
    window = SettingsWindow(defaults(), False, lambda new, start: applied.append(new))
    table = window.redact_custom.table
    window.redact_custom._add_new()
    table.item(0, 0).setText("Kunde")
    table.item(0, 1).setText("KD-(")
    assert table.item(0, 1).toolTip(), "ungültig: gleich markiert, mit Grund"
    window._apply()
    assert applied == [] and "Zeile 1" in window.error.text()
    table.item(0, 1).setText(r"KD-\d+")
    table.item(0, 0).setCheckState(Qt.Unchecked)
    window._apply()
    assert applied[0]["redact_custom"] == [{"name": "Kunde", "pattern": r"KD-\d+", "enabled": False}]
    window.close()


@pytest.mark.skipif(sys.platform != "win32", reason="Registry gibt es nur unter Windows")
def test_autostart_entry(monkeypatch):
    import winreg

    from snippy import autostart_win

    test_key = r"Software\SnippyTest\Run"  # nicht den echten Autostart anfassen
    winreg.CreateKey(winreg.HKEY_CURRENT_USER, test_key).Close()
    monkeypatch.setattr(autostart_win, "RUN_KEY", test_key)
    try:
        assert not autostart_win.is_enabled()
        autostart_win.set_enabled(True)
        assert autostart_win.is_enabled()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, test_key) as key:
            value = winreg.QueryValueEx(key, autostart_win.NAME)[0]
        assert value.endswith('pythonw.exe" -m snippy'), value
        autostart_win.set_enabled(False)
        autostart_win.set_enabled(False)  # zweimal aus ist kein Fehler
        assert not autostart_win.is_enabled()
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, test_key)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\SnippyTest")


@pytest.fixture
def free_keys(monkeypatch):
    """Belegung steuerbar statt vom echten System abhängig."""
    taken = set()
    monkeypatch.setattr(hotkey, "is_free", lambda text: hotkey.parse_hotkey(text) not in taken)
    monkeypatch.setattr(hotkey, "_KNOWN", hotkey._KNOWN_WIN)  # bekannte Belegungen wie unter Windows, auch am Mac
    return taken


def test_window_records_hotkey_and_applies(qapp, free_keys):
    applied = []
    window = SettingsWindow(defaults(), False, lambda new, start: applied.append((new, start)))
    window.hotkey._recorded(hotkey.MOD_CONTROL | hotkey.MOD_SHIFT, ord("Q"))
    window.quick_hotkey._recorded(0, 0x7A)  # F11
    assert window.hotkey.button.text() == "Strg+Shift+Q"
    assert "Vollbild" in window.quick_hotkey.note.text(), "bekannte Belegung als Warnung"
    click(window.toolbar_editor.tools[0], "blur")  # Klick verschiebt nach „Nicht verwendet“
    click(window.toolbar_editor.actions[0], "copy")
    window.autostart.setChecked(True)
    window._apply()
    new, start = applied[0]
    assert (new["hotkey"], new["quick_hotkey"]) == ("Strg+Shift+Q", "F11")
    assert "blur" not in new["tools"] and start
    assert new["actions"] == ["ocr", "redact", "pin", "save", "save_as", "close"]
    window.close()


def test_capture_hotkey_can_be_switched_off(qapp, free_keys):
    """Wer nur die Schnellkopie nutzt, schaltet den Aufnahme-Hotkey aus; aufnehmen geht weiter per Tray-Icon."""
    applied = []
    window = SettingsWindow(defaults(), False, lambda new, start: applied.append(new))
    window.hotkey.findChild(QToolButton).click()  # ×
    window.quick_hotkey._recorded(hotkey.MOD_CONTROL | hotkey.MOD_SHIFT, ord("Q"))
    window._apply()
    assert window.error.isHidden()
    assert (applied[0]["hotkey"], applied[0]["quick_hotkey"]) == ("", "Strg+Shift+Q")
    window.close()


def click(row, name):
    QTest.mouseClick(next(b for b in row.buttons() if b.name == name), Qt.LeftButton)


def test_toolbar_editor_keeps_order_and_kinds_apart(qapp):
    editor = ToolbarEditor(["arrow", "rect"], ["pin"])
    used_tools, spare_tools = editor.tools
    assert editor.values() == (["arrow", "rect"], ["pin"]), "Reihenfolge aus den Einstellungen"
    assert "ellipse" in spare_tools.names() and "copy" in editor.actions[1].names()
    click(spare_tools, "ellipse")  # hinzufügen: hinten an die Leiste
    click(used_tools, "arrow")  # entfernen
    assert editor.values() == (["rect", "ellipse"], ["pin"])
    assert used_tools.partner is spare_tools and editor.actions[0].partner is editor.actions[1]
    used_tools.place(used_tools.buttons()[1], 0)  # so landet ein Ablegen vor dem ersten Element
    assert editor.values()[0] == ["ellipse", "rect"]
    assert not any(b.hasFocus() or b.focusPolicy() != Qt.NoFocus for b in used_tools.buttons()), "keine Markierung"


def test_placeholder_moves_only_when_neighbour_is_covered(qapp):
    editor = ToolbarEditor([], ["ocr", "pin", "save"])
    row = editor.actions[0]
    editor.show()
    pin = row.buttons()[1]

    def order():
        qapp.processEvents()  # Layout neu berechnen wie zwischen zwei Mausbewegungen
        items = (row.layout_.itemAt(i).widget() for i in range(row.layout_.count()))
        return [w.name if w is not row.placeholder else "_" for w in items if not w.isHidden()]

    row._show_placeholder(1)
    assert order() == ["ocr", "_", "pin", "save"]
    center = pin.geometry().center().x()  # „Anheften“ steht rechts neben der Lücke
    row._follow(center - 10)  # gezogenes Element berührt „Anheften“ erst halb: Lücke bleibt
    assert order() == ["ocr", "_", "pin", "save"]
    row._follow(center + 1)  # rechte Kanten decken sich: Lücke springt hinter „Anheften“
    assert order() == ["ocr", "pin", "_", "save"]
    center = pin.geometry().center().x()
    row._follow(center + 10)  # zurück nach links, aber noch nicht weit genug
    assert order() == ["ocr", "pin", "_", "save"]
    row._follow(center - 1)
    assert order() == ["ocr", "_", "pin", "save"]
    row._follow(row.width())  # hinter das letzte Element
    assert order() == ["ocr", "pin", "save", "_"]
    editor.close()


def test_apply_button_keeps_window_open(qapp, free_keys):
    applied = []
    window = SettingsWindow(defaults(), False, lambda new, start: applied.append(new))
    window.hotkey._recorded(0, 0x78)  # F9
    window._apply(close=False)
    assert applied[-1]["hotkey"] == "F9" and window.result() == 0
    # F9 ist jetzt Snippys eigener Hotkey: beim erneuten Prüfen nicht „belegt“
    free_keys.add(hotkey.parse_hotkey("F9"))
    assert window.hotkey.check("F9") is None
    window.close()


def test_window_blocks_conflicts(qapp, free_keys):
    applied = []
    window = SettingsWindow(defaults(), False, lambda new, start: applied.append(new))
    window.quick_hotkey._recorded(0, 0x79)  # F10 = schon der Aufnahme-Hotkey
    assert "Aufnahme" in window.quick_hotkey.note.text()
    window._apply()
    assert not applied and "Aufnahme" in window.error.text()

    free_keys.add(hotkey.parse_hotkey("Strg+K"))
    window.quick_hotkey._recorded(hotkey.MOD_CONTROL, ord("K"))
    assert "anderes Programm" in window.quick_hotkey.note.text()
    window._apply()
    assert not applied

    window.quick_hotkey._recorded(0, 0x24)  # Pos1: nicht unterstützt, alter Wert bleibt
    assert window.quick_hotkey.text == "Strg+K" and "geht nicht" in window.quick_hotkey.note.text()
    window.quick_hotkey._recorded(None, None)  # Esc
    assert window.quick_hotkey.text == "Strg+K"
    window.quick_hotkey.set_text("")  # ×-Knopf: Schnellkopie aus
    assert window.quick_hotkey.button.text() == "Aus"
    window.hotkey.set_text("")  # beide aus ist erlaubt: aufnehmen geht per Tray-Icon
    window._apply()
    assert (applied[0]["hotkey"], applied[0]["quick_hotkey"]) == ("", "")
    window.close()


def test_window_shows_apply_problem(qapp, free_keys):
    window = SettingsWindow(defaults(), False, lambda new, start: "Hotkey F10 ist schon belegt.")
    window._apply()
    assert window.error.text() == "Hotkey F10 ist schon belegt." and not window.result()
    window.close()


class FakeHotkey:
    """Wie GlobalHotkey: eine Taste kann nur einmal belegt sein (owners ist für alle gemeinsam)."""

    def __init__(self, owners: dict, blocked=()):
        self.owners, self.blocked, self.registered = owners, set(blocked), []

    def register(self, key):
        self.unregister()
        self.registered.append(key)
        if not key:
            return True
        if key in self.blocked or key in self.owners:
            return False
        self.owners[key] = self
        return True

    def unregister(self):
        for key in [k for k, owner in self.owners.items() if owner is self]:
            del self.owners[key]


def fake_app(blocked=()):
    owners = {}
    app = SimpleNamespace(settings=defaults(), settings_broken=True,
                          hotkey=FakeHotkey(owners, blocked), quick_hotkey=FakeHotkey(owners, blocked))
    app.hotkey.register("F10")
    return app


def test_apply_keeps_old_hotkey_if_taken(settings_file):
    app = fake_app(blocked={"Ctrl+Q"})
    problem = SnippyApp.apply_settings(app, {"hotkey": "Ctrl+Q"}, False)
    assert "Strg+Q" in problem and "belegt" in problem
    assert app.hotkey.registered[-1] == "F10" and app.settings["hotkey"] == "F10"
    assert not settings_file.exists()


def test_apply_can_swap_hotkeys(settings_file, monkeypatch):
    monkeypatch.setattr(autostart, "is_enabled", lambda: False)
    app = fake_app()
    app.settings["quick_hotkey"] = "F9"
    app.quick_hotkey.register("F9")
    assert SnippyApp.apply_settings(app, {"hotkey": "F9", "quick_hotkey": "F10"}, False) is None
    assert app.hotkey.owners == {"F9": app.hotkey, "F10": app.quick_hotkey}


def test_apply_saves_and_keeps_toolbar_choice(settings_file, monkeypatch):
    monkeypatch.setattr(autostart, "is_enabled", lambda: False)
    app = fake_app()
    app.settings["color"] = "#34C759"  # zuletzt in der Leiste gewählt, steht nicht im Fenster
    assert SnippyApp.apply_settings(app, {"hotkey": "Ctrl+Q", "tools": ["rect"]}, False) is None
    saved = settings.load()
    assert saved["hotkey"] == "Ctrl+Q" and saved["color"] == "#34C759" and saved["tools"] == ["rect"]
    assert Toolbar.visible_tools == ("rect",)


def test_toolbar_shows_only_chosen_tools(qapp, monkeypatch):
    monkeypatch.setattr(Toolbar, "visible_tools", ("rect", "text"))
    parent = QWidget()
    toolbar = Toolbar(parent)
    toolbar.expand()
    visible = [b.property("tool") for b in toolbar.tools.buttons() if not b.isHidden()]
    assert visible == ["rect", "text"]


def shown_row(toolbar):
    row = toolbar.row
    shown = [w for w in (row.itemAt(i).widget() for i in range(row.count())) if not w.isHidden()]
    return [w.property("tool") or w.objectName() or "|" for w in shown]


def test_toolbar_shows_only_chosen_actions(qapp, monkeypatch):
    monkeypatch.setattr(Toolbar, "visible_actions", ("pin",))  # z. B. nur Anheften
    parent = QWidget()
    toolbar = Toolbar(parent)
    toolbar.expand()
    assert shown_row(toolbar) == [*Toolbar.visible_tools, "|", "undo", "redo", "|", "pin"]
    toolbar.hide_action("pin")  # wie am angehefteten Bild
    assert shown_row(toolbar) == [*Toolbar.visible_tools, "|", "undo", "redo"], "kein Trennstrich am Ende"


def test_options_row_same_height_with_fill_button(qapp):
    parent = QWidget()
    toolbar = Toolbar(parent)
    heights = {}
    for tool in ("pen", "rect"):
        next(b for b in toolbar.tools.buttons() if b.property("tool") == tool).setChecked(True)
        heights[tool] = toolbar.options.sizeHint().height()
    assert toolbar.fill_button.isVisibleTo(toolbar)
    assert heights["rect"] == heights["pen"]


def test_toolbar_starts_collapsed_and_expands_once(qapp, monkeypatch):
    monkeypatch.setattr(Toolbar, "visible_tools", ("rect", "arrow"))
    monkeypatch.setattr(Toolbar, "visible_actions", ("pin", "copy"))
    parent = QWidget()  # muss leben, sonst löscht Qt die Leiste mit
    toolbar = Toolbar(parent)
    expanded = []
    toolbar.expanded.connect(lambda: expanded.append(True))
    assert shown_row(toolbar) == ["edit", "|", "pin", "copy"], "nur Bearbeiten und Aktionen"
    width = toolbar.sizeHint().width()
    QTest.mouseClick(toolbar.edit_button, Qt.LeftButton)
    assert shown_row(toolbar) == ["rect", "arrow", "|", "undo", "redo", "|", "pin", "copy"],         "Bearbeiten weg, Werkzeuge und Rückgängig/Wiederholen mit Trennstrichen"
    assert expanded and toolbar.sizeHint().width() > width


def test_toolbar_without_tools_has_nothing_to_expand(qapp, monkeypatch):
    monkeypatch.setattr(Toolbar, "visible_tools", ())
    parent = QWidget()  # muss leben, sonst löscht Qt die Leiste mit
    toolbar = Toolbar(parent)
    assert shown_row(toolbar) == list(Toolbar.visible_actions)
    toolbar.expand()
    assert shown_row(toolbar) == list(Toolbar.visible_actions)


def test_old_settings_with_undo_redo_still_load(settings_file):
    settings_file.parent.mkdir()
    settings_file.write_text('{"actions": ["undo", "pin", "redo", "copy"]}', encoding="utf-8")
    assert settings.load()["actions"] == ["redact", "pin", "save_as", "copy"]  # beide kamen nach 0.1 dazu


def test_remember_toolbar_choice(settings_file, monkeypatch):
    app = SimpleNamespace(settings=defaults(), notify=lambda *a, **k: None, settings_broken=False)
    monkeypatch.setattr(Toolbar, "color", QColor("#AF52DE"))
    monkeypatch.setattr(Toolbar, "size_level", 7)
    monkeypatch.setattr(Toolbar, "filled", True)
    SnippyApp.remember_toolbar(app)
    saved = settings.load()
    assert (saved["color"], saved["size"], saved["filled"]) == ("#AF52DE", 7, True)


def test_broken_file_is_not_overwritten_automatically(settings_file, monkeypatch):
    settings_file.parent.mkdir()
    settings_file.write_text('{"format": "gif", "save_dir": "D:\\Eigene"}', encoding="utf-8")
    before = settings_file.read_text(encoding="utf-8")
    app = SimpleNamespace(settings=defaults(), notify=lambda *a, **k: None, settings_broken=True)
    monkeypatch.setattr(Toolbar, "color", QColor("#AF52DE"))
    SnippyApp.remember_toolbar(app)
    assert settings_file.read_text(encoding="utf-8") == before


def test_apply_survives_invalid_old_hotkey(settings_file):
    class TakenHotkey:
        def register(self, key):
            if key == "Hyper+X":
                raise ValueError("Unbekannte Zusatztaste")
            return not key

        def unregister(self):
            pass

    app = SimpleNamespace(settings={**settings.defaults(), "hotkey": "Hyper+X"}, hotkey=TakenHotkey(),
                          quick_hotkey=TakenHotkey())
    assert "belegt" in SnippyApp.apply_settings(app, {"hotkey": "F9"}, False)


def test_window_records_in_one_field_at_a_time(qapp, free_keys, monkeypatch):
    class FakeRecorder:  # kein echter Tastatur-Hook im Unit-Test
        def __init__(self, on_result):
            self.on_result, self.active = on_result, False

        def start(self):
            self.active = True

        def cancel(self):
            if self.active:
                self.active = False
                self.on_result(None, None)

    monkeypatch.setattr(hotkey, "KeyRecorder", FakeRecorder)
    window = SettingsWindow(defaults(), False, lambda new, start: None)
    window.hotkey.button.click()
    assert window.hotkey.recorder.active
    window.quick_hotkey.button.click()
    assert window.quick_hotkey.recorder.active and not window.hotkey.recorder.active
    assert window.hotkey.button.text() == "F10", "abgebrochenes Feld zeigt wieder seinen Wert"
    window.close()


@pytest.mark.skipif(sys.platform != "win32", reason="Registry-Befehl gibt es nur unter Windows")
def test_autostart_starts_the_exe_when_built(monkeypatch):
    from snippy import autostart_win

    monkeypatch.setattr("sys.frozen", True, raising=False)
    monkeypatch.setattr("sys.executable", r"C:\Tools\Snippy.exe")
    assert autostart_win.command() == r'"C:\Tools\Snippy.exe"'
