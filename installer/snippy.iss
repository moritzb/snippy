; Inno-Setup-Skript für Snippy. Wird von scripts/build.py aufgerufen, das AppVersion, SourceExe und IconFile setzt.
; Installiert ohne Adminrechte für den aktuellen Benutzer nach %LOCALAPPDATA%\Programs\Snippy.

#ifndef AppVersion
  #error "AppVersion fehlt: bitte über scripts/build.py bauen"
#endif

[Setup]
; Feste ID: daran erkennt Windows bei Updates und beim Deinstallieren dieselbe App. Nie ändern.
AppId={{5B7E2A41-9C3D-4F8E-A6B1-2D0C7E94F3A5}
AppName=Snippy
AppVersion={#AppVersion}
AppPublisher=Snippy
DefaultDirName={autopf}\Snippy
DefaultGroupName=Snippy
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputBaseFilename=Snippy-Setup-{#AppVersion}
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\Snippy.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Läuft Snippy beim Update oder Deinstallieren noch, wird es beendet (sonst ist die .exe gesperrt)
CloseApplications=force
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
de.AutostartTask=Mit Windows starten
en.AutostartTask=Start with Windows

[Tasks]
Name: "autostart"; Description: "{cm:AutostartTask}"
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "{#SourceExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Snippy"; Filename: "{app}\Snippy.exe"
Name: "{autodesktop}\Snippy"; Filename: "{app}\Snippy.exe"; Tasks: desktopicon

[Registry]
; Gleicher Eintrag wie „Mit Windows starten“ in den Einstellungen (snippy/autostart.py), also dort weiter umschaltbar
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Snippy"; \
  ValueData: """{app}\Snippy.exe"""; Tasks: autostart; Flags: uninsdeletevalue
; Beim Deinstallieren auch einen später in den Einstellungen gesetzten Autostart entfernen
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "Snippy"; \
  ValueType: none; Flags: uninsdeletevalue dontcreatekey

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/im Snippy.exe /f"; Flags: runhidden; RunOnceId: "StopSnippy"

[Run]
Filename: "{app}\Snippy.exe"; Description: "{cm:LaunchProgram,Snippy}"; Flags: nowait postinstall skipifsilent
