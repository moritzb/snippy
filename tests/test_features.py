"""Sensibles abdecken, Spotlight, Deckkraft angehefteter Bilder, ausgeklappte Leiste, Version, Migration."""

import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QMouseEvent, QPainter, QPixmap, QWheelEvent

from snippy import about, annotations, ocr, redact, settings, windows
from snippy.annotations import Shape
from snippy.app import tray_icon
from snippy.capture import Overlay
from snippy.pin import MIN_OPACITY, PinWindow
from snippy.toolbar import Toolbar


def words(*lines: str) -> list[ocr.Word]:
    """Wörter wie von der Texterkennung, je Zeile 20 px hoch, je Zeichen 8 px breit."""
    found = []
    for line, text in enumerate(lines):
        x = 0
        for word in text.split():
            found.append(ocr.Word(line, word, QRect(x, line * 20, len(word) * 8, 14)))
            x += (len(word) + 1) * 8
    return found


def covered(lines: list[str], categories=redact.CATEGORIES) -> list[str]:
    """Die abgedeckten Wörter, als Text."""
    all_words = words(*lines)
    rects = redact.find(all_words, categories)
    return [" ".join(w.text for w in all_words if rect.contains(w.rect)) for rect in rects]


@pytest.mark.parametrize("line, expected", [
    ("Mail an max.muster@example.com bitte", "max.muster@example.com"),
    ("Tel. +49 241 123456 tagsüber", "+49 241 123456"),
    ("Mobil 0170/1234567", "0170/1234567"),
    ("IBAN DE89 3704 0044 0532 0130 00 lautet", "DE89 3704 0044 0532 0130 00"),
    ("Karte 4111 1111 1111 1111 gültig", "4111 1111 1111 1111"),
    ("Passwort: kL9#mP2$xQ7!", "kL9#mP2$xQ7!"),
    ("token ghp_8fKx2LqP9vZ3mN7wR4tY", "ghp_8fKx2LqP9vZ3mN7wR4tY"),
])
def test_finds_sensitive_data(line, expected):
    assert covered([line]) == [expected]


@pytest.mark.parametrize("line", [
    "Rechnung 1234 5678 9012 3456 vom 03.12.2026",  # Luhn-Prüfziffer passt nicht
    "Statusbericht2026.docx für Meilenstein3",
    "Projekt2026 kostet 1.234,56 € in 52062 Aachen",
    "https://example.com/docs/page2",
    "Snippy-Setup-0.1.0.exe und Bericht_v2.3-final.docx",
    "erstellt 2026-12-04T10:15:00Z",
])
def test_ignores_ordinary_text(line):
    assert covered([line]) == []


def test_only_chosen_categories():
    lines = ["max@example.com und kL9#mP2$xQ7!"]
    assert covered(lines, ("secret",)) == ["kL9#mP2$xQ7!"]
    assert covered(lines, ()) == []


def test_cover_styles_are_normal_shapes():
    rect = QRect(10, 10, 50, 12)
    black = redact.cover(rect, "black")
    assert (black.kind, black.filled, black.color) == ("rect", True, QColor("black"))
    assert black.rect().contains(rect)  # mit Rand, damit nichts herausschaut
    assert redact.cover(rect, "mosaic").kind == "mosaic"


@pytest.fixture
def pin(qapp, monkeypatch):
    pixmap = QPixmap(300, 60)
    pixmap.fill(Qt.white)
    window = PinWindow(pixmap, QPoint(0, 0), lambda _p: None, lambda _p: None, shadow=False)
    monkeypatch.setattr(ocr, "recognize", lambda _image: words("Mail max@example.com", "nur Text"))
    monkeypatch.setattr(redact.Options, "categories", redact.CATEGORIES)
    monkeypatch.setattr(redact.Options, "style", "black")
    yield window
    window.close()


def test_redact_adds_covers_as_one_undo_step(pin):
    pin.redact_sensitive()
    assert [s.kind for s in pin.shapes] == ["rect"]
    pin.redact_sensitive()  # zweiter Klick legt nichts doppelt an
    assert len(pin.shapes) == 1
    pin.undo()
    assert pin.shapes == []


def test_redact_without_categories_does_not_run_ocr(pin, monkeypatch):
    monkeypatch.setattr(redact.Options, "categories", ())
    monkeypatch.setattr(ocr, "recognize", lambda _image: pytest.fail("Texterkennung ohne Kategorie"))
    pin.redact_sensitive()
    assert pin.shapes == []


@pytest.fixture
def capture(qapp, monkeypatch):
    """Aufnahme auf einem weißen Bild; die Texterkennung findet eine E-Mail nur, wenn der Bereich breiter als 300 px ist."""
    monkeypatch.setattr(ocr, "recognize", lambda image: words("max@example.com") if image.width() > 300 else [])
    monkeypatch.setattr(redact.Options, "auto", True)
    monkeypatch.setattr(redact.Options, "categories", redact.CATEGORIES)
    screen = QGuiApplication.primaryScreen()
    pixmap = QPixmap(screen.geometry().size())  # ein Bildpixel je logischem Pixel
    pixmap.fill(Qt.white)
    finished = []
    session = SimpleNamespace(quick=False, windows=[], overlays=[], selection_started=lambda _o: None,
                              finish=lambda *_a, **_k: finished.append(list(overlay.shapes)))
    overlay = Overlay(session, screen, pixmap)
    overlay.finished = finished
    yield overlay
    overlay.close()


def drag(overlay, start: QPoint, end: QPoint):
    for kind, pos, buttons in ((QEvent.MouseButtonPress, start, Qt.LeftButton), (QEvent.MouseMove, end, Qt.LeftButton),
                               (QEvent.MouseButtonRelease, end, Qt.NoButton)):
        event = QMouseEvent(kind, QPointF(pos), QPointF(overlay.mapToGlobal(pos)), Qt.LeftButton, buttons,
                            Qt.NoModifier)
        {QEvent.MouseButtonPress: overlay.mousePressEvent, QEvent.MouseMove: overlay.mouseMoveEvent,
         QEvent.MouseButtonRelease: overlay.mouseReleaseEvent}[kind](event)


def test_auto_redact_also_after_enlarging_selection(capture):
    drag(capture, QPoint(10, 10), QPoint(210, 110))
    assert capture.shapes == [], "schmaler Bereich: nichts erkannt"
    drag(capture, QPoint(210, 60), QPoint(410, 60))  # rechten Rand nach rechts ziehen
    assert capture.sel.width() > 300
    assert [s.kind for s in capture.shapes] == ["rect"]


def test_auto_redact_before_quick_copy(capture):
    capture.session.quick = True
    drag(capture, QPoint(10, 10), QPoint(410, 110))
    assert [[s.kind for s in shapes] for shapes in capture.finished] == [["rect"]], "kopiert erst nach dem Abdecken"


def test_window_frame_in_points_ignores_pixel_ratio(capture, monkeypatch):
    """macOS liefert Fensterrechtecke in Punkten wie Qt: auf Retina (2 Pixel je Punkt) nicht umrechnen."""
    monkeypatch.setattr(windows, "PHYSICAL_PIXELS", False)
    capture.dpr = 2.0
    origin = capture.screen_ref.geometry().topLeft()
    frame = QRect(origin + QPoint(50, 40), QSize(300, 200))
    capture.session.windows = [windows.Node(frame)]
    capture._update_hover(QPoint(100, 100))
    assert capture.hover_rect() == QRect(50, 40, 300, 200)


def test_spotlight_dims_only_outside(qapp):
    image = QImage(100, 100, QImage.Format_ARGB32)
    image.fill(Qt.white)
    spotlight = Shape("spotlight", (QPoint(20, 20), QPoint(60, 60)), QColor("red"), 4)
    p = QPainter(image)
    annotations.paint_all(p, [spotlight], image, 1.0, QRect(0, 0, 100, 100))
    p.end()
    assert image.pixelColor(40, 40) == QColor(Qt.white)
    assert image.pixelColor(5, 5).lightness() < 200


def test_menu_bar_icon_is_one_color_with_cut_out_corners(qapp):
    icon = tray_icon(64, template=True)
    image = icon.pixmap(64, 64).toImage()
    assert icon.isMask()
    assert image.pixelColor(32, 32) == QColor("black"), "Fläche einfarbig"
    assert image.pixelColor(22, 16).alpha() == 0, "Auswahl-Ecke durchsichtig"
    assert image.pixelColor(0, 0).alpha() == 0
    assert not tray_icon(64).isMask(), "Windows und App-Icon bleiben blau"


def wheel(window, steps: int, modifiers=Qt.NoModifier):
    pos = QPointF(10, 10)
    window.wheelEvent(QWheelEvent(pos, pos, QPoint(), QPoint(0, 120 * steps), Qt.NoButton, modifiers,
                                  Qt.NoScrollPhase, False))


def test_ctrl_wheel_changes_opacity_and_keeps_zoom(pin):
    wheel(pin, -3, Qt.ControlModifier)
    assert pin.opacity == pytest.approx(0.7)
    assert pin.zoom == 1.0
    wheel(pin, -20, Qt.ControlModifier)
    assert pin.opacity == MIN_OPACITY  # nie ganz unsichtbar
    wheel(pin, 1)
    assert pin.zoom > 1.0 and pin.opacity == MIN_OPACITY


def test_toolbar_can_start_expanded(qapp, monkeypatch):
    monkeypatch.setattr(Toolbar, "start_expanded", True)
    bar = Toolbar(None)
    assert bar.edit_button.isHidden()
    assert not bar.tools.buttons()[0].isHidden()


def test_settings_from_0_1_get_new_buttons_once(tmp_path, monkeypatch):
    file = tmp_path / "settings.json"
    monkeypatch.setattr(settings, "SETTINGS_FILE", file)
    file.write_text('{"tools": ["rect", "blur", "eraser"], "actions": ["ocr", "copy"]}', encoding="utf-8")
    loaded = settings.load()
    assert loaded["tools"] == ["rect", "blur", "spotlight", "eraser"]
    assert loaded["actions"] == ["ocr", "redact", "copy"]
    loaded["actions"].remove("redact")  # danach selbst entfernt: bleibt weg
    settings.save(loaded)
    assert settings.load()["actions"] == ["ocr", "copy"]


def test_about_shows_project_version():
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    assert about.version() == tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["version"]
