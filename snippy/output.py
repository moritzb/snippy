"""Bild in die Zwischenablage kopieren oder als Datei speichern."""

from datetime import datetime
from pathlib import Path

from PySide6.QtGui import QGuiApplication, QPixmap

from .i18n import t


def copy_to_clipboard(pixmap: QPixmap):
    QGuiApplication.clipboard().setImage(pixmap.toImage())


def unique_path(folder: Path, now: datetime, ext: str = "png") -> Path:
    """Snippy_2026-12-03_14-05-09.png, bei Kollision mit _2, _3 … (nie überschreiben)."""
    stem = f"Snippy_{now:%Y-%m-%d_%H-%M-%S}"
    path, n = folder / f"{stem}.{ext}", 2
    while path.exists():
        path, n = folder / f"{stem}_{n}.{ext}", n + 1
    return path


def save(pixmap: QPixmap, folder: str, fmt: str = "png") -> Path:
    """Speichert als PNG oder JPG unter neuem Namen im Ordner. Wirft OSError, wenn es nicht klappt."""
    return save_to(pixmap, unique_path(Path(folder), datetime.now(), fmt))


def save_to(pixmap: QPixmap, path: Path) -> Path:
    """Speichert genau unter path (überschreibt), JPG bei .jpg/.jpeg, sonst PNG. Wirft OSError."""
    jpg = path.suffix.lower() in (".jpg", ".jpeg")
    path.parent.mkdir(parents=True, exist_ok=True)
    if not pixmap.save(str(path), "JPG" if jpg else "PNG", 92 if jpg else -1):
        raise OSError(t("Konnte {path} nicht schreiben").format(path=path))
    return path


def with_extension(path: Path, fmt: str) -> Path:
    """Dateiname aus dem Dialog: ohne .png/.jpg/.jpeg die Endung des gewählten Formats anhängen."""
    return path if path.suffix.lower() in (".png", ".jpg", ".jpeg") else path.with_name(f"{path.name}.{fmt}")
