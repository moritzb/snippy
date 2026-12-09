<div align="center">

<img src="docs/images/logo.png" width="104" alt="Snippy logo">

# Snippy

**English** · [Deutsch](README.de.md)

**Select. Annotate. Pin.**<br>
The lightweight screenshot tool for Windows and macOS. Everything runs locally, nothing is uploaded.

![Windows 10 | 11](https://img.shields.io/badge/Windows-10%20%7C%2011-1A9FFF?style=flat-square)
![macOS 14+](https://img.shields.io/badge/macOS-14%2B%20%C2%B7%20Apple%20Silicon-1A9FFF?style=flat-square)
![License MIT](https://img.shields.io/badge/License-MIT-34C759?style=flat-square)
![Offline](https://img.shields.io/badge/100%25-offline-AF52DE?style=flat-square)

<a href="../../releases/latest"><img src="https://img.shields.io/badge/Download-for%20Windows-1A9FFF?style=for-the-badge" alt="Download for Windows"></a>
<a href="../../releases/latest"><img src="https://img.shields.io/badge/Download-for%20macOS-1A9FFF?style=for-the-badge" alt="Download for macOS"></a>

<br>

<img src="docs/images/edit.png" width="860" alt="Select an area and draw on it right away">

</div>

> [!IMPORTANT]
> **Snippy is not signed yet**, so both systems warn the first time you open it. That is expected:
> - **Windows:** SmartScreen → "More info" → "Run anyway".
> - **macOS:** open Snippy once, then *System Settings → Privacy & Security* → "Open Anyway". Snippy also needs
>   *Screen Recording* permission, and macOS asks for it again after each update.
>
> Details under [Installation](#installation).

## How it works

Press <kbd>F10</kbd> (macOS: <kbd>⌘</kbd><kbd>⇧</kbd><kbd>2</kbd>) → drag an area or click a window →
<kbd>Enter</kbd> copies, <kbd>Ctrl</kbd>+<kbd>S</kbd> saves, <kbd>F3</kbd> pins the image to the screen.
On macOS, <kbd>⌘</kbd> takes the place of <kbd>Ctrl</kbd> everywhere.

## Features

<table>
<tr>
<td width="33%" valign="top">

### 🎯 Precise capture
Across all monitors, even with different scaling. Windows are detected automatically; on Windows also the elements
inside them, and the mouse wheel steps down to smaller elements.

</td>
<td width="33%" valign="top">

### ✏️ Draw right away
Rectangle, ellipse, line, arrow, pen, highlighter, text, pixelate, blur, spotlight, numbered markers, eraser.
Size via mouse wheel.

</td>
<td width="33%" valign="top">

### 📌 Pin to screen
The snippet floats above all windows, with zoom, shadow and adjustable opacity. Right-click to keep drawing on it.

</td>
</tr>
<tr>
<td valign="top">

### 🔤 Text recognition
Select text in the image and copy it as text. One click also covers sensitive data such as email addresses,
IBANs and generated passwords. Uses the text recognition built into the system (Windows OCR, Apple Vision), offline.

</td>
<td valign="top">

### 🎨 Magnifier and color picker
Pixel-precise magnifier with coordinates. <kbd>Shift</kbd> toggles HEX ↔ RGB, <kbd>C</kbd> copies the color value.

</td>
<td valign="top">

### ⚡ Quick copy
A separate hotkey: select, and the snippet is on the clipboard instantly, no toolbar involved.

</td>
</tr>
<tr>
<td valign="top">

### 🧰 Tidy toolbar
After selecting, only the actions show up. One click on the pen reveals the drawing tools, or show them right
away.

</td>
<td valign="top">

### 🧩 Your way
Arrange the toolbar via drag and drop, pick your own hotkeys. English or German interface.

</td>
<td valign="top">

### 🔒 Private
No accounts, no cloud, no telemetry. Saves as PNG or JPG, starts at login if you like.

</td>
</tr>
</table>

<table>
<tr>
<td align="center" width="33%"><img src="docs/images/color-picker-en.png" alt="Magnifier with color value"><br><sub><b>Color picker</b></sub></td>
<td align="center" width="33%"><img src="docs/images/text-recognition.png" alt="Recognized text ready to select"><br><sub><b>Text recognition</b></sub></td>
<td align="center" width="33%"><img src="docs/images/pin.png" alt="Floating image with shadow"><br><sub><b>Pinned image</b></sub></td>
</tr>
</table>

## Installation

### Windows

1. Download **`Snippy-Setup-<version>.exe`** from the [releases page](../../releases/latest) and run it.
   Snippy installs for the current user without admin rights and shows up in the Start menu.
2. The installer is not signed, so Windows SmartScreen warns on first launch: "More info" → "Run anyway".
3. Snippy lives in the notification area of the taskbar. Capture with <kbd>F10</kbd> or a left click on the tray icon.

Uninstall via *Settings → Apps*.

**Requirements:** Windows 10 or 11 (64-bit). Text recognition needs a Windows language pack with OCR support; on
English or German Windows it is usually installed already.

### macOS

1. Download **`Snippy-<version>-macOS.dmg`** from the [releases page](../../releases/latest), open it and drag
   Snippy into *Applications*.
2. Open Snippy. Since the app is not signed, macOS blocks the first launch. Go to
   *System Settings → Privacy & Security*, click "Open Anyway" next to the note about Snippy and confirm.
3. Snippy lives in the menu bar, not in the Dock. On the first capture with <kbd>⌘</kbd><kbd>⇧</kbd><kbd>2</kbd>,
   macOS asks for *Screen Recording* permission. Allow Snippy under *System Settings → Privacy & Security →
   Screen Recording*, then quit Snippy from the menu bar icon and open it again.

> [!NOTE]
> After an update, macOS may no longer recognize the unsigned app as the one you allowed. If the capture only shows
> the desktop background even though Snippy is allowed, switching it off and on again does not help: select Snippy
> in the *Screen Recording* list, remove it with "–", quit and reopen Snippy, and allow it again when macOS asks.

Uninstall by moving Snippy from *Applications* to the Trash.

**Requirements:** macOS 14 Sonoma or later on a Mac with Apple Silicon (M1 or newer).

## Usage

<details>
<summary><b>While capturing</b></summary>

| Input | Effect |
|---|---|
| Move the mouse | Magnifier with coordinates and color value follows, the window under the cursor is outlined |
| Mouse wheel (before selecting) | down: smaller element inside the window, up: larger again |
| Click (before selecting) | take the outlined window/element as the selection |
| <kbd>Shift</kbd> (before selecting) | color format HEX ↔ RGB |
| <kbd>C</kbd> (before selecting) | copy the color value and exit |
| Drag | select an area, then use the handles to resize and move it |
| <kbd>←</kbd><kbd>→</kbd><kbd>↑</kbd><kbd>↓</kbd> / with <kbd>Shift</kbd> | move the selection by 1 px / resize it |
| <kbd>Enter</kbd>, <kbd>Ctrl</kbd>+<kbd>C</kbd>, double-click | copy |
| <kbd>Ctrl</kbd>+<kbd>S</kbd> | save to the save folder |
| <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>S</kbd> | save as: choose folder, name and format |
| <kbd>F3</kbd> | pin |
| "Edit" (pen icon) | reveals the drawing tools and undo/redo |
| Tool in the toolbar | draw inside the selection; click again to deselect it |
| Mouse wheel with a tool | stroke width or size before drawing (and of the shape just drawn) |
| Click a drawing (no tool) | move it; the mouse wheel resizes it, <kbd>Del</kbd> deletes it |
| "Filled" (rectangle/ellipse) | filled instead of outline only |
| "Cover sensitive data" | recognizes text and covers what is enabled in the settings; the covers are normal drawings (move, delete, undo) |
| Spotlight | dims everything outside the drawn rectangles |
| "Recognize text" | recognized words are highlighted; drag or double-click selects, <kbd>Ctrl</kbd>+<kbd>A</kbd> selects all, <kbd>Enter</kbd> copies |
| <kbd>Ctrl</kbd>+<kbd>Z</kbd> / <kbd>Ctrl</kbd>+<kbd>Y</kbd> | undo / redo |
| Text tool | <kbd>Enter</kbd> confirms, <kbd>Shift</kbd>+<kbd>Enter</kbd> adds a new line |
| Right-click | deselect the tool, then discard the selection, without a selection cancel |
| <kbd>Esc</kbd> | cancel |

</details>

<details>
<summary><b>Pinned image</b></summary>

| Input | Effect |
|---|---|
| Mouse wheel | zoom |
| <kbd>Ctrl</kbd>+mouse wheel | opacity (20–100 %) |
| Drag | move |
| Right-click | edit, copy, save, save as, shadow on/off, original size, opacity, close |
| Double-click / <kbd>Esc</kbd> | close |
| Right-click → Edit | the same toolbar as when capturing, already expanded; drawings from the capture stay editable |
| While editing | <kbd>Ctrl</kbd>+<kbd>C</kbd> copies the image or the selected text (the image stays open); <kbd>Esc</kbd> first leaves text mode/the tool, then editing |

</details>

## Settings

Tray icon → right-click (macOS: menu bar icon → click) → **Settings**

- **General:** hotkeys for capture and quick copy. Click the field and press the combination; if it is already
  taken, the field tells you by what. × switches a hotkey off, e.g. if you only want quick copy; the tray icon
  always works. Also the language (automatic follows the system, or English/German), the shadow for
  pinned images and "Start with Windows" (macOS: "Start at login").
- **Save:** folder (default `Pictures/Snippy`) and format (PNG/JPG).
- **Toolbar:** add, remove and reorder items via drag and drop; a placeholder shows where they will land.
  Undo/redo are always included, keyboard shortcuts work even without a button. Optionally the drawing tools show up
  right after selecting, without "Edit".
- **Sensitive data:** what "Cover sensitive data" looks for (email addresses, phone numbers, IBANs, credit card
  numbers, passwords and keys, each on its own), how it covers (black bar, pixelate, blur) and whether it covers
  automatically right after selecting. Add your own patterns as regular expressions with a name, e.g.
  `KD-\d{6}` for customer numbers; each can be switched on and off.

<p align="center"><img src="docs/images/settings-toolbar-en.png" width="620" alt="Customize the toolbar via drag and drop"></p>

Version and licenses: same menu → **About Snippy**. If something goes wrong, **Open log folder** in the same menu
shows `snippy.log` with errors and warnings (never image content or recognized text).

Settings are stored in `%APPDATA%\Snippy\settings.json` (macOS: `~/Library/Application Support/Snippy/settings.json`)
and are kept across updates.

## License

[MIT](LICENSE) · Snippy uses [PySide6](https://doc.qt.io/qtforpython-6/) (Qt for Python, LGPL-3.0).
