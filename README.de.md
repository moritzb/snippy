<div align="center">

<img src="docs/images/logo.png" width="104" alt="Snippy-Logo">

# Snippy

[English](README.md) · **Deutsch**

**Markieren. Zeichnen. Anheften.**<br>
Das schlanke Screenshot-Tool für Windows und macOS. Alles läuft lokal, nichts wird hochgeladen.

![Windows 10 | 11](https://img.shields.io/badge/Windows-10%20%7C%2011-1A9FFF?style=flat-square)
![macOS 14+](https://img.shields.io/badge/macOS-14%2B%20%C2%B7%20Apple%20Silicon-1A9FFF?style=flat-square)
![Lizenz MIT](https://img.shields.io/badge/Lizenz-MIT-34C759?style=flat-square)
![Offline](https://img.shields.io/badge/100%25-offline-AF52DE?style=flat-square)

<a href="../../releases/latest"><img src="https://img.shields.io/badge/Download-f%C3%BCr%20Windows-1A9FFF?style=for-the-badge" alt="Download für Windows"></a>
<a href="../../releases/latest"><img src="https://img.shields.io/badge/Download-f%C3%BCr%20macOS-1A9FFF?style=for-the-badge" alt="Download für macOS"></a>

<br>

<img src="docs/images/edit.png" width="860" alt="Bereich markieren und direkt darauf zeichnen">

</div>

> [!IMPORTANT]
> **Snippy ist noch nicht signiert**, deshalb warnen beide Systeme beim ersten Öffnen. Das ist erwartet:
> - **Windows:** SmartScreen → „Weitere Informationen“ → „Trotzdem ausführen“.
> - **macOS:** Snippy einmal öffnen, dann *Systemeinstellungen → Datenschutz & Sicherheit* → „Dennoch öffnen“.
>   Snippy braucht außerdem das Recht *Bildschirmaufnahme*, und macOS fragt danach nach jedem Update neu.
>
> Details unter [Installation](#installation).

## So einfach geht's

<kbd>F10</kbd> drücken (macOS: <kbd>⌘</kbd><kbd>⇧</kbd><kbd>2</kbd>) → Bereich aufziehen oder Fenster anklicken →
<kbd>Enter</kbd> kopiert, <kbd>Strg</kbd>+<kbd>S</kbd> speichert, <kbd>F3</kbd> heftet das Bild an.
Am Mac steht überall <kbd>⌘</kbd> statt <kbd>Strg</kbd>.

## Funktionen

<table>
<tr>
<td width="33%" valign="top">

### 🎯 Präzise Aufnahme
Über alle Monitore, auch bei unterschiedlicher Skalierung. Fenster werden automatisch erkannt, unter Windows auch
Elemente darin; das Mausrad wechselt dort zu kleineren Elementen.

</td>
<td width="33%" valign="top">

### ✏️ Direkt zeichnen
Rechteck, Ellipse, Linie, Pfeil, Stift, Marker, Text, Verpixeln, Weichzeichnen, Spotlight, nummerierte Punkte,
Radiergummi.
Größe per Mausrad.

</td>
<td width="33%" valign="top">

### 📌 Anheften
Der Ausschnitt schwebt über allen Fenstern, mit Zoom, Schatten und einstellbarer Deckkraft. Per Rechtsklick lässt er
sich weiter bemalen.

</td>
</tr>
<tr>
<td valign="top">

### 🔤 Texterkennung
Text im Bild markieren und als Text kopieren. Ein Klick deckt auch Sensibles wie E-Mail-Adressen, IBANs und
generierte Passwörter ab. Mit der Texterkennung des Systems (Windows-OCR, Apple Vision), offline.

</td>
<td valign="top">

### 🎨 Lupe und Farbwähler
Pixelgenaue Lupe mit Koordinaten. <kbd>Shift</kbd> wechselt HEX ↔ RGB, <kbd>C</kbd> kopiert den Farbwert.

</td>
<td valign="top">

### ⚡ Schnellkopie
Eigener Hotkey: markieren, und der Ausschnitt ist sofort in der Zwischenablage, ganz ohne Leiste.

</td>
</tr>
<tr>
<td valign="top">

### 🧰 Aufgeräumte Leiste
Nach dem Markieren nur die Aktionen. Ein Klick auf den Stift blendet die Werkzeuge ein, auf Wunsch sind sie gleich
da.

</td>
<td valign="top">

### 🧩 Nach Wunsch
Werkzeugleiste per Drag & Drop zusammenstellen, Hotkeys frei wählen. Oberfläche auf Deutsch oder Englisch.

</td>
<td valign="top">

### 🔒 Privat
Keine Konten, keine Cloud, keine Telemetrie. Speichern als PNG oder JPG, auf Wunsch Start bei der Anmeldung.

</td>
</tr>
</table>

<table>
<tr>
<td align="center" width="33%"><img src="docs/images/color-picker.png" alt="Lupe mit Farbwert"><br><sub><b>Farbwähler</b></sub></td>
<td align="center" width="33%"><img src="docs/images/text-recognition.png" alt="Erkannter Text zum Markieren"><br><sub><b>Texterkennung</b></sub></td>
<td align="center" width="33%"><img src="docs/images/pin.png" alt="Schwebendes Bild mit Schatten"><br><sub><b>Angeheftetes Bild</b></sub></td>
</tr>
</table>

## Installation

### Windows

1. **`Snippy-Setup-<Version>.exe`** von der [Releases-Seite](../../releases/latest) herunterladen und starten.
   Snippy installiert sich ohne Adminrechte für den aktuellen Benutzer und erscheint im Startmenü.
2. Die Setup-Datei ist nicht signiert, deshalb warnt Windows SmartScreen beim ersten Start:
   „Weitere Informationen“ → „Trotzdem ausführen“.
3. Snippy läuft im Infobereich der Taskleiste. Aufnahme mit <kbd>F10</kbd> oder per Linksklick aufs Tray-Icon.

Deinstallieren geht über *Einstellungen → Apps*.

**Voraussetzung:** Windows 10 oder 11 (64 Bit). Für die Texterkennung braucht Windows ein Sprachpaket mit
Texterkennung; bei deutschem oder englischem Windows ist das normalerweise schon installiert.

### macOS

1. **`Snippy-<Version>-macOS.dmg`** von der [Releases-Seite](../../releases/latest) herunterladen, öffnen und Snippy
   in *Programme* ziehen.
2. Snippy öffnen. Weil die App nicht signiert ist, blockiert macOS den ersten Start. Unter
   *Systemeinstellungen → Datenschutz & Sicherheit* beim Hinweis zu Snippy auf „Dennoch öffnen“ klicken und bestätigen.
3. Snippy läuft in der Menüleiste, nicht im Dock. Bei der ersten Aufnahme mit <kbd>⌘</kbd><kbd>⇧</kbd><kbd>2</kbd>
   fragt macOS nach dem Recht *Bildschirmaufnahme*. Snippy unter *Systemeinstellungen → Datenschutz & Sicherheit →
   Bildschirmaufnahme* erlauben, dann Snippy über das Menüleisten-Symbol beenden und neu öffnen.

> [!NOTE]
> Nach einem Update erkennt macOS die unsignierte App möglicherweise nicht mehr als die erlaubte. Zeigt die Aufnahme nur den
> Schreibtisch-Hintergrund, obwohl Snippy erlaubt ist, hilft Aus- und Einschalten nicht: Snippy in der Liste
> *Bildschirmaufnahme* auswählen, mit „–“ entfernen, Snippy beenden und neu öffnen und das Recht erneut erteilen,
> wenn macOS fragt.

Deinstallieren: Snippy aus *Programme* in den Papierkorb ziehen.

**Voraussetzung:** macOS 14 Sonoma oder neuer auf einem Mac mit Apple Silicon (M1 oder neuer).

## Bedienung

<details>
<summary><b>In der Aufnahme</b></summary>

| Eingabe | Wirkung |
|---|---|
| Maus bewegen | Lupe mit Koordinaten und Farbwert folgt, Fenster unter der Maus wird umrahmt |
| Mausrad (vor der Auswahl) | nach unten: kleineres Element im Fenster, nach oben: wieder größer |
| Klick (vor der Auswahl) | umrahmtes Fenster/Element als Auswahl übernehmen |
| <kbd>Shift</kbd> (vor der Auswahl) | Farbformat HEX ↔ RGB |
| <kbd>C</kbd> (vor der Auswahl) | Farbwert kopieren und beenden |
| Ziehen | Bereich auswählen, danach Anfasser zum Ändern und Verschieben |
| <kbd>←</kbd><kbd>→</kbd><kbd>↑</kbd><kbd>↓</kbd> / mit <kbd>Shift</kbd> | Auswahl 1 px verschieben / Größe ändern |
| <kbd>Enter</kbd>, <kbd>Strg</kbd>+<kbd>C</kbd>, Doppelklick | kopieren |
| <kbd>Strg</kbd>+<kbd>S</kbd> | in den Speicherordner speichern |
| <kbd>Strg</kbd>+<kbd>Shift</kbd>+<kbd>S</kbd> | speichern unter: Ordner, Name und Format wählen |
| <kbd>F3</kbd> | anheften |
| „Bearbeiten“ (Stift-Symbol) | blendet Werkzeuge und Rückgängig/Wiederholen ein |
| Werkzeug in der Leiste | in der Auswahl zeichnen; erneut klicken wählt es ab |
| Mausrad mit Werkzeug | Strichstärke bzw. Größe vor dem Zeichnen (und die der gerade gezeichneten Form) |
| Zeichnung anklicken (ohne Werkzeug) | verschieben; Mausrad ändert ihre Größe, <kbd>Entf</kbd> löscht sie |
| „Gefüllt“ (Rechteck/Ellipse) | ausgefüllt statt nur Rahmen |
| „Sensibles abdecken“ | erkennt Text und deckt ab, was in den Einstellungen gewählt ist; die Abdeckungen sind normale Zeichnungen (verschieben, löschen, rückgängig) |
| Spotlight | dunkelt alles außerhalb der gezogenen Rechtecke ab |
| „Text erkennen“ | erkannte Wörter werden hinterlegt; Ziehen oder Doppelklick markiert, <kbd>Strg</kbd>+<kbd>A</kbd> alles, <kbd>Enter</kbd> kopiert |
| <kbd>Strg</kbd>+<kbd>Z</kbd> / <kbd>Strg</kbd>+<kbd>Y</kbd> | rückgängig / wiederholen |
| Text-Werkzeug | <kbd>Enter</kbd> übernimmt, <kbd>Shift</kbd>+<kbd>Enter</kbd> macht eine neue Zeile |
| Rechtsklick | Werkzeug abwählen, dann Auswahl verwerfen, ohne Auswahl abbrechen |
| <kbd>Esc</kbd> | abbrechen |

</details>

<details>
<summary><b>Angeheftetes Bild</b></summary>

| Eingabe | Wirkung |
|---|---|
| Mausrad | zoomen |
| <kbd>Strg</kbd>+Mausrad | Deckkraft (20–100 %) |
| Ziehen | verschieben |
| Rechtsklick | Bearbeiten, Kopieren, Speichern, Speichern unter, Schatten an/aus, Originalgröße, Deckkraft, Schließen |
| Doppelklick / <kbd>Esc</kbd> | schließen |
| Rechtsklick → Bearbeiten | dieselbe Leiste wie bei der Aufnahme, gleich aufgeklappt; Zeichnungen aus der Aufnahme bleiben bearbeitbar |
| Beim Bearbeiten | <kbd>Strg</kbd>+<kbd>C</kbd> kopiert Bild bzw. markierten Text (das Bild bleibt offen); <kbd>Esc</kbd> beendet erst Textmodus/Werkzeug, dann das Bearbeiten |

</details>

## Einstellungen

Tray-Icon → Rechtsklick (macOS: Menüleisten-Symbol → Klick) → **Einstellungen**

- **Allgemein:** Hotkeys für Aufnahme und Schnellkopie. Feld anklicken und die Kombination drücken; ist sie schon
  belegt, steht darunter, wofür. × schaltet einen Hotkey ab, z. B. wenn man nur die Schnellkopie will; das Tray-Icon
  geht immer. Außerdem die Sprache (automatisch wie das System, oder Deutsch/Englisch), Schatten bei
  angehefteten Bildern und „Mit Windows starten“ (macOS: „Bei der Anmeldung starten“).
- **Speichern:** Ordner (Standard `Bilder/Snippy`) und Format (PNG/JPG).
- **Leiste:** Elemente per Drag & Drop hinzufügen, entfernen und anordnen; ein Platzhalter zeigt, wo sie landen.
  Rückgängig/Wiederholen sind immer dabei, Tastenkürzel funktionieren auch ohne Schaltfläche. Auf Wunsch erscheinen
  die Werkzeuge gleich nach dem Markieren, ohne „Bearbeiten“.
- **Sensibles:** wonach „Sensibles abdecken“ sucht (E-Mail-Adressen, Telefonnummern, IBANs, Kreditkartennummern,
  Passwörter und Schlüssel, jeweils einzeln), womit abgedeckt wird (schwarzer Balken, Verpixeln, Weichzeichnen) und ob
  gleich nach dem Markieren automatisch abgedeckt wird. Dazu eigene Muster als reguläre Ausdrücke mit Namen, z. B.
  `KD-\d{6}` für Kundennummern; jedes lässt sich einzeln ein- und ausschalten.

<p align="center"><img src="docs/images/settings-toolbar.png" width="620" alt="Werkzeugleiste anpassen per Drag & Drop"></p>

Version und Lizenzen: im selben Menü → **Über Snippy**. Wenn etwas nicht klappt, zeigt **Log-Ordner öffnen** im
selben Menü die Datei `snippy.log` mit Fehlern und Warnungen (nie Bildinhalte oder erkannten Text).

Die Einstellungen liegen in `%APPDATA%\Snippy\settings.json` (macOS:
`~/Library/Application Support/Snippy/settings.json`) und bleiben bei Updates erhalten.

## Lizenz

[MIT](LICENSE) · Snippy nutzt [PySide6](https://doc.qt.io/qtforpython-6/) (Qt for Python, LGPL-3.0).
