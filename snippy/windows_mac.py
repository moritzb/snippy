"""Fenster unter der Maus (macOS), über CGWindowListCopyWindowInfo aus Quartz.

Nur über snippy.windows importieren; dieses Modul nutzt dessen Node.
Die Position der Fenster gibt es auch ohne das Recht „Bildschirmaufnahme“ (nur Titel fehlen dann).
"""

from PySide6.QtCore import QRect
from Quartz import (
    CGWindowListCopyWindowInfo,
    kCGNullWindowID,
    kCGWindowListExcludeDesktopElements,
    kCGWindowListOptionOnScreenOnly,
)

from .windows import Node

# shortcut: nur ganze Fenster; Bedienelemente darin gäbe es nur über die Bedienungshilfen-API (eigenes Recht)

# Ebenen ab dem Dock (20) sind Dock, Menüleiste, Menüs und Overlays; normale Fenster liegen auf 0,
# schwebende Paletten und Snippys angeheftete Bilder (immer im Vordergrund) knapp darüber
MAX_LAYER = 19
PHYSICAL_PIXELS = False  # Quartz und Qt rechnen beide in Punkten, Ursprung oben links am Hauptbildschirm


def snapshot() -> list[Node]:
    """Alle sichtbaren Fenster, oberstes zuerst."""
    infos = CGWindowListCopyWindowInfo(kCGWindowListOptionOnScreenOnly | kCGWindowListExcludeDesktopElements,
                                       kCGNullWindowID) or []
    nodes = []
    for info in infos:
        if info.get("kCGWindowLayer", 0) > MAX_LAYER or info.get("kCGWindowAlpha", 1) == 0:
            continue
        bounds = info["kCGWindowBounds"]
        rect = QRect(round(bounds["X"]), round(bounds["Y"]), round(bounds["Width"]), round(bounds["Height"]))
        if rect.width() > 1 and rect.height() > 1:
            nodes.append(Node(rect))
    return nodes
