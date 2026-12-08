"""Was Qt am Mac nicht von selbst erledigt: Dock-Symbol, Recht „Bildschirmaufnahme“, Overlay über der Menüleiste.

Nur unter macOS importieren (braucht pyobjc).
"""

import objc
from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSMainMenuWindowLevel,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
)
from Quartz import CGPreflightScreenCaptureAccess, CGRequestScreenCaptureAccess


def hide_dock_icon():
    """Nur das Symbol in der Menüleiste, wie ein Tray-Programm unter Windows (gebaute App: LSUIElement)."""
    NSApplication.sharedApplication().setActivationPolicy_(NSApplicationActivationPolicyAccessory)


def screen_capture_allowed() -> bool:
    """Ohne das Recht liefert macOS nur den Schreibtisch-Hintergrund. Fragt beim ersten Mal selbst nach."""
    if CGPreflightScreenCaptureAccess():
        return True
    CGRequestScreenCaptureAccess()  # zeigt die Systemabfrage nur einmal; danach nur noch in den Einstellungen
    return False


def float_overlay(widget):
    """Overlay über Menüleiste und Dock, auch über Vollbild-Apps, und Snippy nach vorn holen (für Tastatur)."""
    window = objc.objc_object(c_void_p=int(widget.winId())).window()  # winId ist am Mac eine NSView
    # über der Menüleiste, aber unter Menüs und Tooltips (die Qt für die Leiste öffnet)
    window.setLevel_(NSMainMenuWindowLevel + 1)
    window.setCollectionBehavior_(NSWindowCollectionBehaviorCanJoinAllSpaces
                                  | NSWindowCollectionBehaviorFullScreenAuxiliary)
    NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
