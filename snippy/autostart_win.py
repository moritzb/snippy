r"""Mit Windows starten: Eintrag unter HKCU\...\Run (nur für diesen Benutzer, keine Adminrechte)."""

import sys
import winreg
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "Snippy"


def command() -> str:
    if getattr(sys, "frozen", False):  # als Snippy.exe gebaut: die .exe selbst starten
        return f'"{sys.executable}"'
    exe = Path(sys.executable)
    if exe.name.lower() == "python.exe":  # ohne Konsolenfenster starten
        exe = exe.with_name("pythonw.exe")
    return f'"{exe}" -m snippy'


def is_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, NAME)
    except FileNotFoundError:
        return False
    return True


def set_enabled(on: bool):
    """Wirft OSError, wenn die Registry nicht beschreibbar ist."""
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if on:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, command())
        elif is_enabled():
            winreg.DeleteValue(key, NAME)
