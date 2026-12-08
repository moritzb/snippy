"""Texterkennung unter Windows: eingebaute Windows-OCR (Windows.Media.Ocr), offline, ohne KI.

Nur über snippy.ocr importieren; dieses Modul nutzt dessen Word und png_bytes.
"""

import asyncio

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage
from winrt.windows.graphics.imaging import BitmapDecoder
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

from .i18n import t
from .ocr import Word, png_bytes


def _engine() -> OcrEngine:
    """Sprache aus dem Windows-Profil, sonst die erste installierte OCR-Sprache."""
    engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        languages = list(OcrEngine.available_recognizer_languages)
        if not languages:
            raise RuntimeError(t("Keine OCR-Sprache installiert (Windows-Einstellungen → Sprache)."))
        engine = OcrEngine.try_create_from_language(languages[0])
    return engine


async def _recognize(image: QImage, scale: float) -> list[Word]:
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    writer.write_bytes(png_bytes(image))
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
