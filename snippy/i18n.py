"""Sprache der Oberfläche: Deutsch oder Englisch.

Die deutschen Texte stehen im Code und sind zugleich die Schlüssel für die englische Übersetzung in EN.
t() wird erst beim Anzeigen aufgerufen, damit ein Sprachwechsel ohne Neustart für alles gilt, was danach aufgeht.
"""

from PySide6.QtCore import QLocale

LANGUAGES = ("auto", "de", "en")  # Wert in settings.json
_english = False


def set_language(choice: str):
    """"auto": Deutsch bei deutschem Windows, sonst Englisch."""
    global _english
    if choice == "auto":
        choice = "de" if QLocale.system().language() == QLocale.Language.German else "en"
    _english = choice == "en"


def t(text: str) -> str:
    return EN.get(text, text) if _english else text


EN = {
    # Tray und Meldungen
    "Aufnehmen": "Capture",
    "Schnellkopie": "Quick copy",
    "Einstellungen": "Settings",
    "Beenden": "Quit",
    "{error}\nEs gelten die Standardeinstellungen.": "{error}\nUsing the default settings.",
    "Hotkey {key} ist schon von einem anderen Programm belegt.":
        "Hotkey {key} is already used by another program.",
    "Aufnahme per Tray-Icon, Hotkey in den Einstellungen ändern.":
        "Capture via the tray icon, or change the hotkey in the settings.",
    "Einstellungen nicht gespeichert: {error}": "Settings not saved: {error}",
    "Konnte nicht gespeichert werden: {error}": "Could not be saved: {error}",
    "Speichern fehlgeschlagen: {error}": "Saving failed: {error}",
    "Gespeichert: {name}": "Saved: {name}",
    "Konnte {path} nicht schreiben": "Could not write {path}",
    "{file} ist nicht lesbar: {error}": "{file} cannot be read: {error}",
    "{file}: '{key}' hat den falschen Typ": "{file}: '{key}' has the wrong type",
    "{file}: ungültiger Wert für '{key}'": "{file}: invalid value for '{key}'",
    # Texterkennung
    "Texterkennung fehlgeschlagen: {error}": "Text recognition failed: {error}",
    "Kein Text erkannt": "No text recognized",
    "Keine OCR-Sprache installiert (Windows-Einstellungen → Sprache).":
        "No OCR language installed (Windows Settings → Language).",
    # Lupe
    "Shift: Format wechseln": "Shift: switch format",
    "C: Farbe kopieren": "C: copy color",
    # Werkzeugleiste
    "Rechteck": "Rectangle",
    "Ellipse": "Ellipse",
    "Linie": "Line",
    "Pfeil": "Arrow",
    "Stift": "Pen",
    "Marker": "Highlighter",
    "Text": "Text",
    "Verpixeln": "Pixelate",
    "Weichzeichnen": "Blur",
    "Spotlight: alles außerhalb abdunkeln": "Spotlight: dim everything outside",
    "Nummerierte Punkte": "Numbered markers",
    "Radiergummi (Zeichnung anklicken)": "Eraser (click a drawing)",
    "Rückgängig (Strg+Z)": "Undo (Ctrl+Z)",
    "Wiederholen (Strg+Y)": "Redo (Ctrl+Y)",
    "Text erkennen: Wörter markieren und kopieren": "Recognize text: select and copy words",
    "Sensibles abdecken (E-Mails, Passwörter …, einstellbar)": "Cover sensitive data (emails, passwords …, adjustable)",
    "Anheften (F3)": "Pin (F3)",
    "Speichern (Strg+S)": "Save (Ctrl+S)",
    "Abbrechen (Esc)": "Cancel (Esc)",
    "Kopieren (Enter / Strg+C)": "Copy (Enter / Ctrl+C)",
    "Bearbeiten: Werkzeuge einblenden": "Edit: show drawing tools",
    "Gefüllt": "Filled",
    # Angeheftetes Bild
    "Bearbeiten": "Edit",
    "Kopieren": "Copy",
    "Speichern": "Save",
    "Schatten": "Shadow",
    "Originalgröße": "Original size",
    "Deckkraft (Strg+Mausrad)": "Opacity (Ctrl+mouse wheel)",
    "Bearbeiten beenden (Esc)": "Stop editing (Esc)",
    "Schließen": "Close",
    # Einstellungsfenster
    "Snippy – Einstellungen": "Snippy – Settings",
    "Allgemein": "General",
    "Leiste": "Toolbar",
    "Sprache": "Language",
    "Automatisch (Windows-Sprache)": "Automatic (Windows language)",
    "Hotkey für Aufnahme": "Capture hotkey",
    "Hotkey für Schnellkopie\n(markieren = sofort kopiert)": "Quick copy hotkey\n(select = copied instantly)",
    "Schatten bei angehefteten Bildern": "Shadow on pinned images",
    "Mit Windows starten": "Start with Windows",
    "Bei der Anmeldung starten": "Start at login",
    "Automatisch (Systemsprache)": "Automatic (system language)",
    "Speicherordner": "Save folder",
    "Ordner wählen": "Choose folder",
    "Dateiformat": "File format",
    "Abbrechen": "Cancel",
    "Übernehmen": "Apply",
    "Bitte einen Speicherordner angeben.": "Please enter a save folder.",
    "Klicken und die neue Tastenkombination drücken": "Click, then press the new key combination",
    "Tastenkombination drücken …  (Esc: abbrechen)": "Press a key combination …  (Esc: cancel)",
    "Ausschalten": "Turn off",
    "Aus": "Off",
    "Aufnahme": "Capture",
    "Diese Taste geht nicht als Hotkey. Möglich: A–Z, 0–9, F1–F24, Druck, Leertaste, Pause, Einfg, "
    "jeweils auch mit Strg, Alt, Shift, Win.":
        "This key cannot be used as a hotkey. Possible: A–Z, 0–9, F1–F24, Print, Space, Pause, Insert, "
        "each also with Ctrl, Alt, Shift, Win.",
    # Leiste anpassen
    "<b>Werkzeugleiste</b>": "<b>Toolbar</b>",
    "<b>Weitere Elemente</b>": "<b>More items</b>",
    "Werkzeuge": "Tools",
    "Aktionen": "Actions",
    "{tip}, immer dabei": "{tip}, always included",
    "Elemente in die Werkzeugleiste ziehen, um sie hinzuzufügen, oder heraus, um sie zu entfernen. "
    "Innerhalb der Leiste ändert Ziehen die Reihenfolge. Ein Klick fügt ein Element hinzu bzw. entfernt es. "
    "Tastenkürzel wie Enter, Strg+S, Strg+Z, F3 und Esc funktionieren auch ohne Schaltfläche.":
        "Drag items into the toolbar to add them, or out of it to remove them. Dragging within the toolbar changes "
        "the order. A click adds or removes an item. Shortcuts such as Enter, Ctrl+S, Ctrl+Z, F3 and Esc work "
        "even without a button.",
    "Werkzeuge gleich nach dem Markieren zeigen (ohne „Bearbeiten“)":
        "Show the drawing tools right after selecting (without “Edit”)",
    # Sensibles abdecken
    "Sensibles": "Sensitive data",
    "„Sensibles abdecken“ sucht per Texterkennung nach:": "“Cover sensitive data” uses text recognition to find:",
    "E-Mail-Adressen": "Email addresses",
    "Telefonnummern": "Phone numbers",
    "IBANs": "IBANs",
    "Kreditkartennummern": "Credit card numbers",
    "Passwörter und Schlüssel (z. B. generierte Passwörter, API-Schlüssel)":
        "Passwords and keys (e.g. generated passwords, API keys)",
    "Abdecken mit": "Cover with",
    "Schwarzer Balken": "Black bar",
    "Nach dem Markieren automatisch abdecken": "Cover automatically after selecting",
    "Abdeckungen sind normale Zeichnungen: verschieben, löschen und rückgängig machen wie gewohnt. "
    "Die Erkennung kann etwas übersehen, deshalb vor dem Teilen kurz prüfen. Eigene Muster suchen zeilenweise im "
    "erkannten Text und unterscheiden Groß- und Kleinschreibung; (?i) am Anfang schaltet das ab.":
        "Covers are normal drawings: move, delete and undo them as usual. Recognition can miss something, "
        "so take a quick look before sharing. Custom patterns search the recognized text line by line and are "
        "case-sensitive; start with (?i) to ignore case.",
    "Abgedeckt: {count}": "Covered: {count}",
    "Schon alles abgedeckt": "Everything is already covered",
    "Nichts Sensibles gefunden": "No sensitive data found",
    "Nichts zum Abdecken ausgewählt (Einstellungen → Sensibles)":
        "Nothing selected to cover (Settings → Sensitive data)",
    # Über Snippy
    "Über Snippy": "About Snippy",
    "Schlankes Screenshot-Tool: markieren, beschriften, anheften, Text erkennen.":
        "Lightweight screenshot tool: select, annotate, pin, recognize text.",
    "MIT-Lizenz": "MIT License",
    "Mit Qt für Python (PySide6 {version}, LGPLv3)": "Built with Qt for Python (PySide6 {version}, LGPLv3)",
    # Hotkeys: Tastennamen
    "Strg": "Ctrl",
    "Druck": "Print",
    "Leertaste": "Space",
    "Einfg": "Insert",
    # Hotkeys: Hinweise
    "Unbekannte Zusatztaste '{mod}' in '{text}'": "Unknown modifier '{mod}' in '{text}'",
    "Unbekannte Taste '{key}' in '{text}'": "Unknown key '{key}' in '{text}'",
    "Schon für „{name}“ in Snippy vergeben.": "Already used for “{name}” in Snippy.",
    "{text} ist schon belegt durch „{known}“.": "{text} is already taken by “{known}”.",
    "{text} ist schon belegt durch Windows oder ein anderes Programm (Windows verrät nicht, welches).":
        "{text} is already taken by Windows or another program (Windows does not say which).",
    "Achtung: {text} ist normalerweise „{known}“. Snippy fängt die Kombination dann überall ab.":
        "Note: {text} is normally “{known}”. Snippy will then intercept this combination everywhere.",
    "Achtung: Solange Snippy läuft, lässt sich {text} dann nirgends mehr tippen.":
        "Note: while Snippy is running, {text} can then no longer be typed anywhere.",
    # Hotkeys: bekannte Belegungen
    "Einfügen": "Paste",
    "Ausschneiden": "Cut",
    "Rückgängig": "Undo",
    "Wiederholen": "Redo",
    "Alles markieren": "Select all",
    "Suchen": "Find",
    "Drucken": "Print",
    "Neu": "New",
    "Öffnen": "Open",
    "Tab/Fenster schließen": "Close tab/window",
    "Neuer Tab": "New tab",
    "Fenster schließen": "Close window",
    "Hilfe": "Help",
    "Umbenennen (Explorer)": "Rename (Explorer)",
    "Aktualisieren": "Refresh",
    "Vollbild": "Full screen",
    "Entwicklertools (Browser)": "Developer tools (browser)",
    "Windows: Bildschirmfoto bzw. Snipping Tool": "Windows: screenshot or Snipping Tool",
    "Windows: Foto des aktiven Fensters": "Windows: screenshot of the active window",
    "Windows: Bildschirmfoto speichern": "Windows: save screenshot",
    "Windows: Snipping Tool": "Windows: Snipping Tool",
    "Programm beenden": "Quit app",
    "Programm ausblenden": "Hide app",
    "Fenster minimieren": "Minimize window",
    "macOS: Spotlight-Suche": "macOS: Spotlight search",
    "macOS: Bildschirmfoto": "macOS: screenshot",
    "macOS: Bildschirmfoto eines Bereichs": "macOS: screenshot of an area",
    "macOS: Bildschirmfoto-Werkzeuge": "macOS: screenshot tools",
    # macOS
    "Bitte Snippy unter Systemeinstellungen → Datenschutz & Sicherheit → Bildschirmaufnahme erlauben und Snippy neu "
    "starten.": "Please allow Snippy under System Settings → Privacy & Security → Screen Recording, then restart Snippy.",
    "Diese Taste geht nicht als Hotkey. Möglich: A–Z, 0–9, F1–F20, Leertaste, jeweils auch mit Strg, Option, Shift, "
    "Cmd.": "This key cannot be used as a hotkey. Possible: A–Z, 0–9, F1–F20, Space, each also with Ctrl, Option, "
            "Shift, Cmd.",
    "Es kamen nur {mods} an, keine Taste dazu. Die Kombination ist vermutlich schon von einem anderen Programm belegt "
    "(macOS verrät nicht, welches). Bitte eine andere wählen.":
        "Only {mods} arrived, no key with it. The combination is probably already taken by another app (macOS does "
        "not say which). Please choose another one.",
    # Logging, Speichern unter
    "Log-Ordner öffnen": "Open log folder",
    "Speichern unter …": "Save as …",
    "Speichern unter": "Save as",
    "Speichern unter … (Strg+Shift+S)": "Save as … (Ctrl+Shift+S)",
    # Eigene Muster bei Sensibles
    r"Eigene Muster (reguläre Ausdrücke, z. B. KD-\d+ für Kundennummern):":
        r"Custom patterns (regular expressions, e.g. KD-\d+ for customer numbers):",
    "Name": "Name",
    "Regulärer Ausdruck": "Regular expression",
    "Hinzufügen": "Add",
    "Entfernen": "Remove",
    "Eigenes Muster": "Custom pattern",
    "Name fehlt": "name is missing",
    "Ausdruck fehlt": "expression is missing",
    "ungültiger Ausdruck ({error})": "invalid expression ({error})",
    "Eigenes Muster in Zeile {row}: {problem}": "Custom pattern in row {row}: {problem}",
}

set_language("auto")  # bis die Einstellungen gelesen sind, z. B. für deren Fehlermeldung
