import sys
from datetime import datetime

import pytest
from PySide6.QtCore import QPoint, QRect, QSize
from PySide6.QtGui import QColor, QFont, QFontMetrics

from snippy import geometry, hotkey, i18n, magnifier, settings
from snippy.hotkey import MOD_ALT, MOD_CONTROL, MOD_SHIFT, parse_hotkey
from snippy.output import unique_path

BOUNDS = QRect(0, 0, 1000, 800)
WINDOWS_NAMES = pytest.mark.skipif(sys.platform == "darwin", reason="am Mac heißen Alt und Win Option und Cmd")


@pytest.mark.parametrize("text, expected", [
    ("F1", (0, 0x70)),
    ("f12", (0, 0x7B)),
    ("Ctrl+Shift+A", (MOD_CONTROL | MOD_SHIFT, ord("A"))),
    ("alt + 1", (MOD_ALT, ord("1"))),
    ("Strg+Umschalt+A", (MOD_CONTROL | MOD_SHIFT, ord("A"))),  # alte Schreibweise aus settings.json
    ("Print", (0, 0x2C)),
])
def test_parse_hotkey(text, expected):
    assert parse_hotkey(text) == expected


@pytest.mark.parametrize("text", ["", "Ctrl+", "Hyper+A", "F25", "Ctrl+Ä", "Ctrl+Foo"])
def test_parse_hotkey_rejects(text):
    with pytest.raises(ValueError):
        parse_hotkey(text)


def test_from_points_any_direction():
    assert geometry.from_points(QPoint(50, 40), QPoint(10, 20)) == QRect(10, 20, 40, 20)


@pytest.mark.parametrize("pos, expected", [
    (QPoint(100, 100), "tl"), (QPoint(300, 300), "br"), (QPoint(200, 101), "t"),
    (QPoint(299, 200), "r"), (QPoint(200, 200), "move"), (QPoint(500, 500), None),
])
def test_hit_test(pos, expected):
    assert geometry.hit_test(QRect(100, 100, 200, 200), pos) == expected


def test_resize_edge_and_flip():
    r = QRect(100, 100, 200, 200)
    assert geometry.resize(r, "r", QPoint(400, 0), BOUNDS) == QRect(100, 100, 300, 200)
    # linke Kante über die rechte hinaus ziehen -> gespiegelt statt negativ
    assert geometry.resize(r, "l", QPoint(350, 0), BOUNDS) == QRect(300, 100, 50, 200)


def test_resize_clamped_to_bounds():
    assert geometry.resize(QRect(100, 100, 200, 200), "br", QPoint(5000, 5000), BOUNDS) == QRect(100, 100, 900, 700)


def test_move_stays_inside():
    assert geometry.move(QRect(900, 700, 200, 200), 50, 50, BOUNDS) == QRect(800, 600, 200, 200)
    assert geometry.move(QRect(10, 10, 50, 50), -100, 5, BOUNDS) == QRect(0, 15, 50, 50)


@pytest.mark.parametrize("dpr, expected", [
    (1.0, QRect(10, 20, 30, 40)),
    (1.5, QRect(15, 30, 45, 60)),
    (1.25, QRect(12, 25, 38, 50)),  # Kanten 12.5->12, 50->50: Breite aus den Kanten, nicht 30*1.25
])
def test_to_device(dpr, expected):
    assert geometry.to_device(QRect(10, 20, 30, 40), dpr) == expected


@pytest.mark.parametrize("pos, expected", [
    (QPoint(100, 100), QPoint(120, 120)),  # Platz rechts unten
    (QPoint(950, 100), QPoint(780, 120)),  # rechter Rand: nach links kippen
    (QPoint(100, 780), QPoint(120, 610)),  # unterer Rand: nach oben kippen
    (QPoint(5, 5), QPoint(25, 25)),
])
def test_place_beside(pos, expected):
    assert geometry.place_beside(pos, QSize(150, 150), BOUNDS, 20) == expected


def test_place_beside_never_leaves_bounds():
    # Box größer als der Platz auf beiden Seiten: an den Rand klemmen statt negativ
    assert geometry.place_beside(QPoint(50, 50), QSize(150, 150), QRect(0, 0, 200, 200), 20) == QPoint(0, 0)


def test_color_text():
    color = QColor(12, 34, 56)
    assert magnifier.color_text(color, hex_format=True) == "#0C2238"
    assert magnifier.color_text(color, hex_format=False) == "rgb(12, 34, 56)"


def test_magnifier_hint_fits(qapp):
    """Der Hinweis unter der Farbe darf nicht abgeschnitten werden (Overlay zeichnet mit der Standardschrift)."""
    width = magnifier.box_size(True).width() - 16
    metrics = QFontMetrics(QFont())
    for language in ("de", "en"):
        i18n.set_language(language)
        for line in map(i18n.t, magnifier.HINT_LINES):
            assert metrics.horizontalAdvance(line) <= width, line
    assert metrics.horizontalAdvance("rgb(255, 255, 255)") <= width - 16  # neben dem Farbquadrat


def test_clamp_point_keeps_selection_on_screen():
    # Maus beim Ziehen schon auf dem Nachbarmonitor -> Ecke bleibt am Rand (inkl. letztem Pixel)
    assert geometry.clamp_point(QPoint(1500, -40), BOUNDS) == QPoint(1000, 0)
    assert geometry.clamp_point(QPoint(300, 400), BOUNDS) == QPoint(300, 400)


@pytest.mark.parametrize("content", ['{"hotkey": 112}', '{"pin_shadow": 1}', "{kaputt", "5"])
def test_settings_rejects_bad_file(tmp_path, monkeypatch, content):
    file = tmp_path / "settings.json"
    file.write_text(content, encoding="utf-8")
    monkeypatch.setattr(settings, "SETTINGS_FILE", file)
    with pytest.raises(ValueError):
        settings.load()


def test_settings_defaults_without_file(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "SETTINGS_FILE", tmp_path / "fehlt.json")
    loaded = settings.load()
    assert loaded["hotkey"] == ("Cmd+Shift+2" if sys.platform == "darwin" else "F10")
    assert loaded["pin_shadow"] is True


def test_unique_path_never_overwrites(tmp_path):
    now = datetime(2026, 12, 3, 14, 5, 9)
    first = unique_path(tmp_path, now)
    assert first.name == "Snippy_2026-12-03_14-05-09.png"
    first.touch()
    second = unique_path(tmp_path, now)
    assert second.name == "Snippy_2026-12-03_14-05-09_2.png"


@pytest.mark.parametrize("mods, vk, text", [
    (hotkey.MOD_CONTROL | hotkey.MOD_SHIFT, ord("A"), "Strg+Shift+A"),
    (0, 0x79, "F10"), pytest.param(hotkey.MOD_ALT, 0x2C, "Alt+Druck", marks=WINDOWS_NAMES),
    pytest.param(hotkey.MOD_WIN, ord("5"), "Win+5", marks=WINDOWS_NAMES),
])
def test_hotkey_text_roundtrip(mods, vk, text):
    assert hotkey.hotkey_text(mods, vk) == text
    assert hotkey.parse_hotkey(text) == (mods, vk)


def test_hotkey_text_rejects_unknown_key():
    assert hotkey.hotkey_text(0, 0x24) is None  # Pos1


def test_combo_tracker():
    tracker = hotkey.ComboTracker()
    assert tracker.feed(0xA2, True) is None  # linke Strg
    assert tracker.feed(0xA0, True) is None  # linke Shift-Taste
    assert tracker.feed(ord("S"), True) == (hotkey.MOD_CONTROL | hotkey.MOD_SHIFT, ord("S"))
    assert tracker.feed(ord("S"), True) is None, "Tastenwiederholung zählt nicht neu"
    for vk in (ord("S"), 0xA0, 0xA2):
        tracker.feed(vk, False)
    assert not tracker.held


def test_check_hotkey(monkeypatch):
    monkeypatch.setattr(hotkey, "is_free", lambda text: text != "Strg+K")
    monkeypatch.setattr(hotkey, "_KNOWN", hotkey._KNOWN_WIN)
    owned = {"F10", "Strg+K"}  # Strg+K hält Snippy selbst (Schnellkopie): Tauschen muss gehen
    assert hotkey.check("F9", owned, {"Schnellkopie": ""}) is None
    assert hotkey.check("Strg+K", owned, {"Schnellkopie": "F10"}) is None
    assert hotkey.check("Strg+K", {"F10"}, {})[0] == "error", "fremd belegt"
    assert hotkey.check("F9", owned, {"Schnellkopie": "F9"})[0] == "error"
    level, message = hotkey.check("Strg+C", owned, {})
    assert level == "warning" and "Kopieren" in message


@pytest.mark.parametrize("text", ["Shift+2", "A", "Leertaste"])
def test_check_warns_when_key_could_no_longer_be_typed(monkeypatch, text):
    monkeypatch.setattr(hotkey, "_KNOWN", {})
    level, message = hotkey.check(text, set(), {})
    assert level == "warning" and "tippen" in message


@pytest.mark.parametrize("text", ["F10", "Shift+F9", "Strg+Shift+2", "Alt+A", "Win+Shift+2"])
def test_check_accepts_keys_that_stay_typeable(monkeypatch, text):
    monkeypatch.setattr(hotkey, "_KNOWN", {})
    monkeypatch.setattr(hotkey, "is_free", lambda _text: True)
    assert hotkey.check(text, set(), {}) is None
