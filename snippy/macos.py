"""Was Qt am Mac nicht von selbst erledigt: Dock-Symbol, Recht „Bildschirmaufnahme“, Overlay über der Menüleiste,
Systemsymbole (SF Symbols) für die Leiste.

Nur unter macOS importieren (braucht pyobjc).
"""

from functools import cache

import objc
from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSBitmapImageFileTypePNG,
    NSBitmapImageRep,
    NSCursor,
    NSDeviceRGBColorSpace,
    NSFontWeightRegular,
    NSGraphicsContext,
    NSImage,
    NSImageSymbolConfiguration,
    NSMainMenuWindowLevel,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
)
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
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
    # Qt setzt den Cursor erst, wenn die Maus das Fenster betritt; das Overlay liegt aber schon unter ihr
    NSCursor.crosshairCursor().set()


@cache
def symbol_icon(name: str, color: str, size: int = 20) -> QIcon | None:
    """SF Symbol des Systems (ab macOS 11) als einfarbiges Icon; None, wenn es das Symbol nicht gibt."""
    image = NSImage.imageWithSystemSymbolName_accessibilityDescription_(name, None)
    if image is None:
        return None
    image = image.imageWithSymbolConfiguration_(
        NSImageSymbolConfiguration.configurationWithPointSize_weight_(size * 0.75, NSFontWeightRegular))
    width, height = image.size()
    scale = 2  # Retina-scharf; Qt verkleinert für normale Bildschirme
    rep = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, round(width * scale), round(height * scale), 8, 4, True, False, NSDeviceRGBColorSpace, 0, 0)
    rep.setSize_((width, height))
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.setCurrentContext_(NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep))
    image.drawInRect_(((0, 0), (width, height)))
    NSGraphicsContext.restoreGraphicsState()
    symbol = QImage.fromData(bytes(rep.representationUsingType_properties_(NSBitmapImageFileTypePNG, {})))

    pixmap = QPixmap(size * scale, size * scale)
    pixmap.setDevicePixelRatio(scale)
    pixmap.fill(Qt.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    fit = min(1.0, size / max(width, height))  # Symbol mittig, höchstens so groß wie das Icon
    w, h = width * fit, height * fit
    p.drawImage(QRectF((size - w) / 2, (size - h) / 2, w, h), symbol)
    p.setCompositionMode(QPainter.CompositionMode_SourceIn)  # Vorlage ist schwarz: in der Textfarbe einfärben
    p.fillRect(QRectF(0, 0, size, size), QColor(color))
    p.end()
    return QIcon(pixmap)
