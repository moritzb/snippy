"""Texterkennung unter macOS: Apple Vision (VNRecognizeTextRequest), offline, eingebaut ab macOS 10.15.

Nur über snippy.ocr importieren; dieses Modul nutzt dessen Word und png_bytes.
Vision liefert Zeilen; die Wörter schneiden wir per boundingBoxForRange aus der Zeile heraus.
"""

import re

import Vision
from Foundation import NSData
from PySide6.QtCore import QRect
from PySide6.QtGui import QImage

from .ocr import Word, png_bytes


def recognize(image: QImage) -> list[Word]:
    """Erkannte Wörter, Zeile für Zeile in der Reihenfolge von Vision; leer, wenn nichts gefunden."""
    data = png_bytes(image)
    handler = Vision.VNImageRequestHandler.alloc().initWithData_options_(
        NSData.dataWithBytes_length_(data, len(data)), None)
    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    request.setUsesLanguageCorrection_(True)
    if hasattr(request, "setAutomaticallyDetectsLanguage_"):  # ab macOS 13; sonst nur Englisch
        request.setAutomaticallyDetectsLanguage_(True)
    ok, error = handler.performRequests_error_([request], None)
    if not ok:
        raise RuntimeError(str(error))
    width, height = image.width(), image.height()
    words = []
    for line_no, observation in enumerate(request.results() or []):
        candidates = observation.topCandidates_(1)
        if not candidates:
            continue
        line = candidates[0]
        # shortcut: Python-Indizes = UTF-16-Indizes von NSString nur ohne Emoji o. Ä.; bei Bedarf umrechnen
        for match in re.finditer(r"\S+", line.string()):
            box, _error = line.boundingBoxForRange_error_((match.start(), match.end() - match.start()), None)
            if box is None:
                continue
            r = box.boundingBox()  # 0…1, Ursprung unten links
            x, y = r.origin.x * width, (1 - r.origin.y - r.size.height) * height
            words.append(Word(line_no, match.group(), QRect(round(x), round(y), round(r.size.width * width),
                                                            round(r.size.height * height))))
    return words
