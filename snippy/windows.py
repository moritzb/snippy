"""Fenster und Bedienelemente unter der Maus, über die Win32-API (ctypes, ohne Zusatzpakete).

Beim Start einer Aufnahme wird einmal ein Schnappschuss aller sichtbaren Fenster in Z-Reihenfolge
gemacht (oberstes zuerst), samt Kind-Fenstern. Koordinaten sind echte Bildschirmpixel.
"""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass, field

from PySide6.QtCore import QPoint, QRect

# shortcut: nur echte Win32-Kindfenster; Inhalte von Browsern, Electron, WPF und UWP (ohne eigene HWNDs)
# erscheinen nur als ganzes Fenster. Bei Bedarf auf UI Automation umsteigen.

user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi

GW_HWNDNEXT, GW_CHILD = 2, 5
GWL_EXSTYLE = -20
WS_EX_TRANSPARENT, WS_EX_LAYERED = 0x20, 0x80000
DWMWA_EXTENDED_FRAME_BOUNDS, DWMWA_CLOAKED = 9, 14
MAX_DEPTH, MAX_NODES = 8, 4000  # Schutz gegen Programme mit zehntausenden Kindfenstern

user32.GetWindow.restype = wintypes.HWND
user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetTopWindow.restype = wintypes.HWND
user32.GetTopWindow.argtypes = [wintypes.HWND]
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]


@dataclass
class Node:
    rect: QRect
    children: list["Node"] = field(default_factory=list)


def _rect(r: wintypes.RECT) -> QRect:
    return QRect(r.left, r.top, r.right - r.left, r.bottom - r.top)


def _frame_rect(hwnd) -> QRect:
    """Sichtbarer Rahmen ohne den unsichtbaren Schatten-Rand, den Windows 10/11 um Fenster legt."""
    r = wintypes.RECT()
    if dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(r), ctypes.sizeof(r)) != 0:
        user32.GetWindowRect(hwnd, ctypes.byref(r))
    return _rect(r)


def _is_candidate(hwnd) -> bool:
    if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
        return False
    cloaked = wintypes.DWORD()
    dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
    if cloaked.value:  # z. B. Fenster auf anderen virtuellen Desktops oder versteckte UWP-Apps
        return False
    ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    # durchklickbare Overlays (Grafiktreiber, Teams-Rahmen …) liegen oft über dem ganzen Bildschirm
    return not (ex & WS_EX_TRANSPARENT and ex & WS_EX_LAYERED)


def _children(hwnd, depth: int, budget: list[int]) -> list[Node]:
    nodes = []
    if depth > MAX_DEPTH:
        return nodes
    child = user32.GetWindow(hwnd, GW_CHILD)
    while child and budget[0] > 0:
        budget[0] -= 1
        if user32.IsWindowVisible(child):
            r = wintypes.RECT()
            user32.GetWindowRect(child, ctypes.byref(r))
            rect = _rect(r)
            if not rect.isEmpty():
                nodes.append(Node(rect, _children(child, depth + 1, budget)))
        child = user32.GetWindow(child, GW_HWNDNEXT)
    return nodes


def snapshot() -> list[Node]:
    """Alle sichtbaren Top-Level-Fenster, oberstes zuerst."""
    budget = [MAX_NODES]
    nodes = []
    hwnd = user32.GetTopWindow(None)
    while hwnd and budget[0] > 0:
        budget[0] -= 1
        if _is_candidate(hwnd):
            rect = _frame_rect(hwnd)
            if rect.width() > 1 and rect.height() > 1:
                nodes.append(Node(rect, _children(hwnd, 1, budget)))
        hwnd = user32.GetWindow(hwnd, GW_HWNDNEXT)
    return nodes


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
