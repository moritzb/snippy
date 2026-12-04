import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QColor

from snippy import annotations
from snippy.annotations import Shape, segment_distance
from snippy.editing import stroke_cursor

RED = QColor("#FF0000")


@pytest.mark.parametrize("p, expected", [
    (QPoint(5, 3), 3.0),     # senkrecht über der Strecke
    (QPoint(-4, 3), 5.0),    # vor dem Anfang: Abstand zum Anfangspunkt
    (QPoint(13, 4), 5.0),    # hinter dem Ende: Abstand zum Endpunkt
])
def test_segment_distance(p, expected):
    assert segment_distance(p, QPoint(0, 0), QPoint(10, 0)) == pytest.approx(expected)


def test_segment_distance_zero_length():
    assert segment_distance(QPoint(3, 4), QPoint(0, 0), QPoint(0, 0)) == pytest.approx(5.0)


def test_counter_numbers_continue_after_highest():
    shapes = []
    for _ in range(3):
        shapes.append(annotations.make("counter", QPoint(0, 0), RED, 1, shapes))
    assert [s.number for s in shapes] == [1, 2, 3]
    del shapes[1]  # Nr. 2 gelöscht -> nächste ist 4, nicht doppelt 3
    assert annotations.make("counter", QPoint(0, 0), RED, 1, shapes).number == 4


def test_make_copies_color():
    color = QColor(RED)
    shape = annotations.make("rect", QPoint(0, 0), color, 1, [])
    color.setRed(0)  # Toolbar ändert ihre Farbe später -> fertige Shape bleibt rot
    assert shape.color == RED


def test_extend_freehand_collects_points_and_skips_duplicates():
    shape = annotations.make("pen", QPoint(0, 0), RED, 1, [])
    shape = annotations.extend(shape, QPoint(5, 5))
    shape = annotations.extend(shape, QPoint(5, 5))
    shape = annotations.extend(shape, QPoint(9, 2))
    assert shape.points == (QPoint(0, 0), QPoint(5, 5), QPoint(9, 2))


def test_extend_rect_moves_end_point():
    shape = annotations.extend(annotations.make("rect", QPoint(10, 10), RED, 1, []), QPoint(50, 30))
    assert shape.rect() == QRect(10, 10, 40, 20)


@pytest.mark.parametrize("kind, end, trivial", [
    ("rect", QPoint(1, 1), True), ("rect", QPoint(20, 1), False),
    ("arrow", QPoint(2, 2), True), ("counter", QPoint(0, 0), False),
])
def test_is_trivial(kind, end, trivial):
    shape = annotations.extend(annotations.make(kind, QPoint(0, 0), RED, 1, []), end)
    assert shape.is_trivial() is trivial


def test_hit_line_uses_distance_not_bounding_box():
    line = Shape("line", (QPoint(0, 0), QPoint(100, 100)), RED, 1)
    assert line.hit(QPoint(50, 52))
    assert not line.hit(QPoint(90, 10))  # in der Umrandung, aber weit weg von der Linie


def test_presets_keep_previous_sizes():
    # Stufen 2/4/7 = klein/mittel/groß wie vor der stufenlosen Größe
    sizes = [(s.stroke(), s.width(), s.font_px(), s.counter_radius(), s.block())
             for s in (Shape(kind, (QPoint(0, 0),), RED, level) for kind in ("pen",) for level in (2, 4, 7))]
    assert [x[0] for x in sizes] == [2, 4, 7]
    assert [x[2] for x in sizes] == [14, 20, 29]
    assert [x[3] for x in sizes] == [10, 13, 18]
    assert [x[4] for x in sizes] == [6, 10, 16]
    assert Shape("marker", (QPoint(0, 0),), RED, 4).width() == 18


def test_resized_clamps():
    shape = Shape("line", (QPoint(0, 0), QPoint(9, 9)), RED, 3)
    assert shape.resized(2).size == 5
    assert shape.resized(-10).size == annotations.MIN_SIZE
    assert shape.resized(100).size == annotations.MAX_SIZE


def test_filled_only_for_rect_and_ellipse():
    assert annotations.make("rect", QPoint(0, 0), RED, 2, [], filled=True).filled
    assert not annotations.make("line", QPoint(0, 0), RED, 2, [], filled=True).filled


def test_filled_rect_paints_inside(qapp):
    from PySide6.QtGui import QImage, QPainter
    image = QImage(60, 60, QImage.Format_ARGB32)
    image.fill(0)
    for filled, inside_alpha in ((False, 0), (True, 255)):
        image.fill(0)
        p = QPainter(image)
        Shape("rect", (QPoint(10, 10), QPoint(50, 50)), RED, 2, filled=filled).paint(p, image, 1.0)
        p.end()
        assert image.pixelColor(30, 30).alpha() == inside_alpha


def test_top_hit_prefers_topmost_and_translated_moves():
    below = Shape("rect", (QPoint(0, 0), QPoint(50, 50)), RED, 1)
    above = Shape("rect", (QPoint(20, 20), QPoint(80, 80)), RED, 1)
    assert annotations.top_hit([below, above], QPoint(30, 30)) == 1
    assert annotations.top_hit([below, above], QPoint(200, 200)) is None
    moved = above.translated(5, -5)
    assert moved.points == (QPoint(25, 15), QPoint(85, 75)) and above.points[0] == QPoint(20, 20)


def test_stroke_cursor_shows_color_and_width(qapp):
    thin = stroke_cursor("line", "#ff34c759", 2, 1.0, 1.0)
    thick = stroke_cursor("line", "#ff34c759", 20, 1.0, 1.0)
    marker = stroke_cursor("marker", "#ff34c759", 2, 1.0, 1.0)
    zoomed = stroke_cursor("line", "#ff34c759", 20, 2.0, 1.0)
    sizes = [c.pixmap().width() for c in (thin, thick, marker, zoomed)]
    assert sizes == [8, 26, 18, 46], sizes  # Breite + 6 px Rand; Marker ist breiter; Zoom vergrößert
    image = thick.pixmap().toImage()
    assert image.pixelColor(6, 13) == QColor("#34C759"), "Farbe des Werkzeugs"
    assert thick.hotSpot() == QPoint(13, 13), "Mitte zeigt auf den Zeichenpunkt"
    assert stroke_cursor("line", "#ff34c759", 20, 1.0, 1.0) is thick, "nicht bei jeder Mausbewegung neu malen"
