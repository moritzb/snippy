from PySide6.QtCore import QPoint, QRect

from snippy.ocr import Word, nearest_word, selected_text
from snippy.windows import Node, chain_at

# Fenster A (oben) mit Kindern; Fenster B liegt darunter und überlappt
WINDOW_A = Node(QRect(100, 100, 400, 300), [
    Node(QRect(100, 100, 400, 300), [  # füllt das Fenster: soll keine eigene Ebene sein
        Node(QRect(120, 120, 100, 40)),
        Node(QRect(450, 350, 200, 200)),  # ragt über das Fenster hinaus -> wird begrenzt
    ]),
])
WINDOW_B = Node(QRect(0, 0, 1000, 800))


def test_chain_topmost_window_first():
    assert chain_at([WINDOW_A, WINDOW_B], QPoint(300, 300)) == [QRect(100, 100, 400, 300)]
    assert chain_at([WINDOW_A, WINDOW_B], QPoint(700, 700)) == [QRect(0, 0, 1000, 800)]
    assert chain_at([WINDOW_A, WINDOW_B], QPoint(2000, 2000)) == []


def test_chain_skips_same_size_levels_and_clips_children():
    assert chain_at([WINDOW_A], QPoint(130, 130)) == [QRect(100, 100, 400, 300), QRect(120, 120, 100, 40)]
    assert chain_at([WINDOW_A], QPoint(460, 360)) == [QRect(100, 100, 400, 300), QRect(450, 350, 50, 50)]


WORDS = [
    Word(0, "Rechnung", QRect(10, 10, 60, 14)), Word(0, "Nr.", QRect(75, 10, 20, 14)),
    Word(0, "4711", QRect(100, 10, 30, 14)), Word(1, "Grüße", QRect(10, 30, 40, 14)),
    Word(1, "aus", QRect(55, 30, 20, 14)), Word(1, "Köln", QRect(80, 30, 30, 14)),
]


def test_nearest_word():
    assert nearest_word(WORDS, QPoint(80, 15)) == 1  # direkt drauf
    assert nearest_word(WORDS, QPoint(200, 16)) == 2  # rechts neben der Zeile: letztes Wort der Zeile
    assert nearest_word(WORDS, QPoint(60, 28)) == 4  # zwischen den Zeilen, näher an Zeile 2
    assert nearest_word([], QPoint(0, 0)) is None


def test_selected_text_any_direction_with_line_breaks():
    assert selected_text(WORDS, 1, 4) == "Nr. 4711\nGrüße aus"
    assert selected_text(WORDS, 4, 1) == "Nr. 4711\nGrüße aus"
    assert selected_text(WORDS, 5, 5) == "Köln"
