"""Sensibles im Screenshot finden und abdecken: E-Mail-Adressen, Telefonnummern, IBANs, Kreditkarten, Passwörter.

Arbeitet auf den Wörtern der Texterkennung. Gesucht wird zeilenweise im zusammengesetzten Text, damit auch Angaben mit
Leerzeichen (IBAN in Vierergruppen, Telefonnummern) gefunden werden; abgedeckt werden die Wörter, die der Treffer
berührt. Die Regeln sind bewusst eher großzügig: lieber ein Wort zu viel abdecken als ein Passwort übersehen.
"""

import itertools
import re
from dataclasses import dataclass

from PySide6.QtCore import QRect
from PySide6.QtGui import QColor

from .annotations import Shape

CATEGORIES = ("email", "phone", "iban", "card", "secret")  # Werte in settings.json
LABELS = {  # deutsch, Anzeige über t()
    "email": "E-Mail-Adressen",
    "phone": "Telefonnummern",
    "iban": "IBANs",
    "card": "Kreditkartennummern",
    "secret": "Passwörter und Schlüssel (z. B. generierte Passwörter, API-Schlüssel)",
}
STYLES = ("black", "mosaic", "blur")
STYLE_LABELS = {"black": "Schwarzer Balken", "mosaic": "Verpixeln", "blur": "Weichzeichnen"}
COVER_SIZE = 6  # Stufe für Verpixeln/Weichzeichnen: grob genug, dass Text unlesbar wird
PADDING = 2


class Options:
    """Von der App aus den Einstellungen gesetzt, gilt für alle Aufnahmen und angehefteten Bilder."""
    categories: tuple[str, ...] = CATEGORIES
    custom: tuple[re.Pattern, ...] = ()  # eigene Muster aus den Einstellungen, nur die eingeschalteten
    style = "black"
    auto = False  # nach dem Markieren gleich abdecken


_PATTERNS = {
    "email": re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    # Ländercode, Prüfziffern, dann Blöcke zu vier Zeichen (mit oder ohne Leerzeichen), am Ende ein kürzerer Rest
    "iban": re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b"),
    "card": re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)"),
    # beginnt mit + oder 0, zwischen den Ziffern höchstens zwei Trennzeichen wie in „+49 (0) 241-123 45“
    "phone": re.compile(r"(?<![\w+])(?:\+|0)\d(?:[ /()\-]{0,2}\d){5,16}(?!\w)"),
}
_EDGE_PUNCTUATION = "\"'„“”‚‘’()[]{}<>,;:.!?"
# Dateinamen (…-0.1.0.exe) und Zeitstempel (2026-12-04T10:15) wechseln die Zeichenart auch oft
_NOT_SECRET = re.compile(r"\.[A-Za-z]{2,4}$|^\d{4}-\d\d-\d\d")


@dataclass(frozen=True)
class _Line:
    text: str
    owners: list[int]  # Wort-Index je Zeichen in text (-1 für die Leerzeichen dazwischen)


def custom_patterns(items: list[dict]) -> tuple[re.Pattern, ...]:
    """Eigene Muster wie in settings.json ({"name", "pattern", "enabled"}), nur die eingeschalteten. Wirft re.error."""
    return tuple(re.compile(item["pattern"]) for item in items if item["enabled"])


def find(words, categories, custom=()) -> list[QRect]:
    """Bereiche (Bildkoordinaten der Wörter) mit sensiblen Angaben. words: ocr.Word mit line, text, rect.

    custom: eigene reguläre Ausdrücke, gesucht wie die eingebauten zeilenweise im erkannten Text.
    """
    patterns = [(category, _PATTERNS[category]) for category in categories if category in _PATTERNS]
    patterns += [("custom", pattern) for pattern in custom]
    hits: list[list[int]] = []
    for line in _lines(words):
        for category, pattern in patterns:
            for match in pattern.finditer(line.text):
                if category == "card" and not _luhn(match.group()):
                    continue
                if category == "phone" and not 7 <= sum(c.isdigit() for c in match.group()) <= 15:
                    continue
                indices = sorted({i for i in line.owners[match.start():match.end()] if i >= 0})
                if indices:  # leere Treffer (z. B. eigenes Muster „a*“) oder nur ein Leerzeichen: nichts abzudecken
                    hits.append(indices)
    if "secret" in categories:
        hits += [[i] for i, word in enumerate(words) if is_secret(word.text)]
    rects = []
    for indices in hits:
        rect = QRect()
        for i in indices:
            rect = rect.united(words[i].rect)
        if rect not in rects:
            rects.append(rect)
    # z. B. Ziffern einer IBAN, die auch als Telefonnummer passen: nur die große Abdeckung
    return [rect for rect in rects if not any(other != rect and other.contains(rect) for other in rects)]


def is_secret(text: str) -> bool:
    """Sieht das Wort wie ein generiertes Passwort oder ein Schlüssel aus?

    Erkennungszeichen: Buchstaben und Ziffern gemischt, und die Zeichenart (klein, groß, Ziffer, Sonderzeichen) wechselt
    oft. In „Meilenstein3“ oder „Bericht2026.docx“ wechselt sie selten, in „kL9#mP2$xQ7!“ ständig.
    """
    word = text.strip(_EDGE_PUNCTUATION)
    if len(word) < 10 or "@" in word or "://" in word or "\\" in word or _NOT_SECRET.search(word):
        return False
    kinds = [_kind(c) for c in word]
    if ("lower" not in kinds and "upper" not in kinds) or "digit" not in kinds:
        return False
    changes = sum(a != b for a, b in itertools.pairwise(kinds))
    return changes >= 5 and (len(set(kinds)) >= 3 or len(word) >= 20)


def cover(rect: QRect, style: str) -> Shape:
    """Abdeckung als normale Zeichnung: lässt sich verschieben, löschen und rückgängig machen."""
    rect = rect.adjusted(-PADDING, -PADDING, PADDING, PADDING)
    points = (rect.topLeft(), rect.bottomRight())
    if style == "black":
        return Shape("rect", points, QColor("black"), 1, filled=True)
    return Shape(style, points, QColor("black"), COVER_SIZE)


def _lines(words) -> list[_Line]:
    lines: dict[int, _Line] = {}
    for i, word in enumerate(words):
        line = lines.get(word.line)
        if line is None:
            lines[word.line] = _Line(word.text, [i] * len(word.text))
        else:
            lines[word.line] = _Line(f"{line.text} {word.text}", [*line.owners, -1, *[i] * len(word.text)])
    return list(lines.values())


def _kind(c: str) -> str:
    if c.isdigit():
        return "digit"
    if c.isupper():
        return "upper"
    if c.islower():
        return "lower"
    return "symbol"


def _luhn(number: str) -> bool:
    """Prüfziffer von Kreditkartennummern; filtert lange Zahlen wie Rechnungsnummern heraus."""
    digits = [int(c) for c in number if c.isdigit()]
    total = 0
    for i, digit in enumerate(reversed(digits)):
        if i % 2:
            digit = digit * 2 - 9 if digit > 4 else digit * 2
        total += digit
    return total % 10 == 0
