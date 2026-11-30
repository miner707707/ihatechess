; Windows installer for Ihatechess (Inno Setup 6). Built by the Website workflow after PyInstaller:
;   ISCC /DAppVersion=2.0.0 installer\Ihatechess.iss   ->  dist\Ihatechess-Setup.exe
; Per-user install (no admin rights), Start Menu and optional desktop shortcut, clean uninstall.
; Settings, games and reports live in the user's data folder and are kept on uninstall and update.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6F2B9C1E-4B7D-4E5A-9A3C-2D8E7F1B0C44}
AppName=Ihatechess
AppVersion={#AppVersion}
AppVerName=Ihatechess {#AppVersion}
AppPublisher=Ihatechess
AppPublisherURL=https://miner707707.github.io/ihatechess/
AppSupportURL=https://github.com/miner707707/ihatechess/issues
DefaultDirName={autopf}\Ihatechess
DefaultGroupName=Ihatechess
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Ihatechess-Setup
SetupIconFile=..\assets\app_icon.ico
UninstallDisplayIcon={app}\Ihatechess.exe
UninstallDisplayName=Ihatechess
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\Ihatechess.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Ihatechess"; Filename: "{app}\Ihatechess.exe"
Name: "{group}\Uninstall Ihatechess"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Ihatechess"; Filename: "{app}\Ihatechess.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Ihatechess.exe"; Description: "Start Ihatechess"; Flags: nowait postinstall skipifsilent
