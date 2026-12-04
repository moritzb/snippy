import pytest
from PySide6.QtWidgets import QApplication

from snippy import i18n


@pytest.fixture(scope="session")
def qapp():
    """Für Tests, die zeichnen oder Schriften messen (braucht eine QApplication)."""
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def german():
    """Die Tests prüfen deutsche Texte, unabhängig von der Sprache des Rechners; Sprachtests stellen selbst um."""
    i18n.set_language("de")
