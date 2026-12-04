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
    """Speichert als PNG oder JPG. Wirft OSError, wenn es nicht klappt."""
    target = Path(folder)
    target.mkdir(parents=True, exist_ok=True)
    path = unique_path(target, datetime.now(), fmt)
    if not pixmap.save(str(path), fmt.upper(), 92 if fmt == "jpg" else -1):
        raise OSError(t("Konnte {path} nicht schreiben").format(path=path))
    return path
