"""Texterkennung: einzelne Wörter mit Position, damit man im Overlay Text markieren und kopieren kann.

recognize() kommt aus ocr_win (Windows-OCR) bzw. ocr_mac (Apple Vision), siehe Dateiende.
"""

import math
import sys
import threading
import time
from dataclasses import dataclass

from PySide6.QtCore import QBuffer, QIODevice, QPoint, QRect, Qt
from PySide6.QtGui import QFont, QImage, QPainter

from .log import log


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


def warm_up() -> threading.Thread:
    """Einmal im Hintergrund erkennen, gleich beim Start.

    Apple Vision bereitet sein Modell beim allerersten Mal bis zu einer Minute lang vor. Bei der ersten echten
    Erkennung stünde Snippy so lange still, mit dem Overlay über dem ganzen Bildschirm.
    """
    image = QImage(480, 80, QImage.Format_RGB32)  # hier gezeichnet, nicht im Hintergrund-Thread
    image.fill(Qt.white)
    p = QPainter(image)
    p.setFont(QFont("Helvetica", 36))
    p.drawText(16, 56, "Snippy 2026")  # mit Text, sonst lädt Vision das Erkennungsmodell evtl. gar nicht
    p.end()

    def run():
        start = time.monotonic()
        try:
            recognize(image)
        except (OSError, RuntimeError):
            log.warning("Texterkennung vorab nicht bereit", exc_info=True)
        else:
            log.info("Texterkennung bereit nach %.1f s", time.monotonic() - start)

    thread = threading.Thread(target=run, name="ocr-warm-up", daemon=True)
    thread.start()
    return thread


# Plattformteil zuletzt: er importiert Word und png_bytes von oben
if sys.platform == "darwin":
    from .ocr_mac import recognize
else:
    from .ocr_win import recognize

__all__ = ["Word", "nearest_word", "png_bytes", "recognize", "selected_text"]
