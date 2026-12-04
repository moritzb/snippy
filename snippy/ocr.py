"""Texterkennung mit der eingebauten Windows-OCR (Windows.Media.Ocr): offline, ohne KI.

Liefert einzelne Wörter mit Position, damit man im Overlay Text markieren und kopieren kann.
"""

import asyncio
import math
from dataclasses import dataclass

from PySide6.QtCore import QBuffer, QIODevice, QPoint, QRect, Qt
from PySide6.QtGui import QImage
from winrt.windows.graphics.imaging import BitmapDecoder
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

from .i18n import t


@dataclass(frozen=True)
class Word:
    line: int  # Zeilennummer, für Zeilenumbrüche beim Kopieren
    text: str
    rect: QRect  # in Pixeln des übergebenen Bildes


def _engine() -> OcrEngine:
    """Sprache aus dem Windows-Profil, sonst die erste installierte OCR-Sprache."""
    engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        languages = list(OcrEngine.available_recognizer_languages)
        if not languages:
            raise RuntimeError(t("Keine OCR-Sprache installiert (Windows-Einstellungen → Sprache)."))
        engine = OcrEngine.try_create_from_language(languages[0])
    return engine


def _png_bytes(image: QImage) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


async def _recognize(image: QImage, scale: float) -> list[Word]:
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    writer.write_bytes(_png_bytes(image))
    await writer.store_async()
    stream.seek(0)
    bitmap = await (await BitmapDecoder.create_async(stream)).get_software_bitmap_async()
    result = await _engine().recognize_async(bitmap)
    words = []
    for line_no, line in enumerate(result.lines):
        for word in line.words:
            r = word.bounding_rect  # zurückrechnen auf das Originalbild
            words.append(Word(line_no, word.text, QRect(round(r.x / scale), round(r.y / scale),
                                                        round(r.width / scale), round(r.height / scale))))
    return words


def recognize(image: QImage) -> list[Word]:
    """Erkannte Wörter in Lesereihenfolge; leer, wenn nichts gefunden."""
    limit, longest = OcrEngine.max_image_dimension, max(image.width(), image.height())
    scale = 1.0
    if longest <= 1200:
        # kleine Ausschnitte mit UI-Schrift werden doppelt so groß deutlich zuverlässiger erkannt;
        # bei großen Bereichen kostet das nur Zeit (Vollbild: ~0,7 s statt ~0,3 s)
        scale = 2.0
    elif longest > limit:
        scale = limit / longest
    if scale != 1.0:
        image = image.scaled(round(image.width() * scale), round(image.height() * scale),
                             Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return asyncio.run(_recognize(image, scale))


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
