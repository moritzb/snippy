"""Farben und Icons im schlichten, dunklen Stil."""

import sys

from PySide6.QtGui import QColor, QFont

MAC = sys.platform == "darwin"
UI_FONT = "Helvetica Neue" if MAC else "Segoe UI"  # Leiste, Text-Werkzeug, Nummern

ACCENT = QColor("#1A9FFF")
DIM = QColor(0, 0, 0, 110)
PANEL = QColor("#2B2D30")
PANEL_TEXT = QColor("#E8E8E8")


def icon_font() -> QFont:
    if MAC:
        return QFont(UI_FONT, 15)
    # Windows-11-Symbolschrift (auf Windows 10 heißt sie Segoe MDL2 Assets, gleiche Codepunkte)
    return QFont(["Segoe Fluent Icons", "Segoe MDL2 Assets"], 13)


ICON_SAVE_AS = ""  # Diskette mit Stift
ICON_PIN, ICON_SAVE, ICON_COPY, ICON_CLOSE = "", "", "", ""
if MAC:  # die Segoe-Symbole gibt es am Mac nicht; Unicode-Zeichen aus den Systemschriften
    ICON_PIN, ICON_SAVE, ICON_COPY, ICON_CLOSE = "📌", "⤓", "⧉", "✕"
    ICON_SAVE_AS = "⤓…"

TOOLBAR_CSS = f"""
QFrame#toolbar {{ background: {PANEL.name()}; border-radius: 6px; }}
QToolButton {{ color: {PANEL_TEXT.name()}; background: transparent; border: none;
               border-radius: 4px; padding: 5px; }}
QToolButton:hover {{ background: #45484D; }}
QToolButton:checked {{ background: #3B6FA0; }}
QToolButton:disabled {{ color: #6A6D72; }}
QToolButton#close:hover {{ background: #C42B1C; }}
"""
