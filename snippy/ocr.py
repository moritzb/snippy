"""Texterkennung: einzelne Wörter mit Position, damit man im Overlay Text markieren und kopieren kann.

recognize() kommt aus ocr_win (Windows-OCR) bzw. ocr_mac (Apple Vision), siehe Dateiende.
"""

import math
import sys
from dataclasses import dataclass

from PySide6.QtCore import QBuffer, QIODevice, QPoint, QRect
from PySide6.QtGui import QImage


@dataclass(frozen=True)
class Word:
    line: int  # Zeilennummer, für Zeilenumbrüche beim Kopieren
    text: str
    rect: QRect  # in Pixeln des übergebenen Bildes


def png_bytes(image: QImage) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


def nearest_word(words: list[Word], pos: QPoint) -> int | None:
    """Wort unter pos, sonst das nächstgelegene (wie bei Textauswahl, die zwischen Wörtern weiterläuft)."""
    if not words:
        return None

    def distance(word: Word) -> float:
        r = word.rect
        dx = max(r.left() - pos.x(), 0, pos.x() - (r.x() + r.width()))
        dy = max(r.top() - pos.y(), 0, pos.y() - (r.y() + r.height()))
        return math.hypot(dx, dy * 2)  # vertikaler Abstand zählt doppelt: lieber in der Zeile bleiben

    return min(range(len(words)), key=lambda i: distance(words[i]))


def selected_text(words: list[Word], a: int, b: int) -> str:
    """Wörter von a bis b (egal welche Richtung), Leerzeichen in der Zeile, Umbruch zwischen Zeilen."""
    lo, hi = sorted((a, b))
    parts = [words[lo].text]
    for i in range(lo + 1, hi + 1):
        parts.append(("\n" if words[i].line != words[i - 1].line else " ") + words[i].text)
    return "".join(parts)


# Plattformteil zuletzt: er importiert Word und png_bytes von oben
if sys.platform == "darwin":
    from .ocr_mac import recognize
else:
    from .ocr_win import recognize

__all__ = ["Word", "nearest_word", "png_bytes", "recognize", "selected_text"]
