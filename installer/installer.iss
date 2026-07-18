; Inno Setup installer script for orbshacker
; Generates a professional Windows installer (.exe)
;
; Build:
;   1. Build the .exe first:  pyinstaller orbshacker.spec
;   2. Run:  iscc installer\installer.iss
;   Or let GitHub Actions handle it.

#define MyAppName "Orbshacker"
#define MyAppVersion "2.1.1"
#define MyAppPublisher "Ethan Tang"
#define MyAppURL "https://github.com/blossom-games/orbshacker"
#define MyAppExeName "orbshacker.exe"

[Setup]
AppId={{B8F7A3D1-5E2C-4A9F-8D6B-1C3E5F7A9B0D}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=Orbshacker-{#MyAppVersion}-Setup
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
DisableProgramGroupPage=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional icons:"; Flags: checkedonce

[Files]
Source: "..\dist\orbshacker\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\settings.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\orbshacker\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
Name: "{app}"; Permissions: everyone-modify

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Clean up any fake executables left on Desktop
Filename: "{cmd}"; Parameters: "/c if exist ""%USERPROFILE%\Desktop\Win64"" rmdir /s /q ""%USERPROFILE%\Desktop\Win64"""; Flags: runhidden
