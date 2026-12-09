"""Fenster (und unter Windows Bedienelemente) unter der Maus.

Beim Start einer Aufnahme wird einmal ein Schnappschuss aller sichtbaren Fenster in Z-Reihenfolge gemacht
(oberstes zuerst). snapshot() und PHYSICAL_PIXELS kommen aus windows_win bzw. windows_mac, siehe Dateiende.
"""

import sys
from dataclasses import dataclass, field

from PySide6.QtCore import QPoint, QRect


@dataclass
class Node:
    rect: QRect
    children: list["Node"] = field(default_factory=list)


def chain_at(nodes: list[Node], point: QPoint) -> list[QRect]:
    """Rechtecke unter point vom Fenster bis zum kleinsten Element, jeweils auf das übergeordnete begrenzt.

    Gleich große Ebenen (Kind füllt das Eltern-Fenster) werden zusammengefasst, damit jeder Mausrad-Schritt
    sichtbar etwas ändert.
    """
    chain: list[QRect] = []
    level = nodes
    while True:
        node = next((n for n in level if n.rect.contains(point)), None)  # oberstes zuerst
        if node is None:
            return chain
        rect = node.rect if not chain else node.rect.intersected(chain[-1])
        if not chain or rect != chain[-1]:
            chain.append(rect)
        level = node.children


# Plattformteil zuletzt: er importiert Node von oben
if sys.platform == "darwin":
    from .windows_mac import PHYSICAL_PIXELS, snapshot
else:
    from .windows_win import PHYSICAL_PIXELS, snapshot

__all__ = ["PHYSICAL_PIXELS", "Node", "chain_at", "snapshot"]
