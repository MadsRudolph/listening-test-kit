; Windows installer for the app (Inno Setup 6). app/build.py runs it:
;   iscc /DAppVersion=1.0.0 /DSourceDir=dist\ListeningTestKit /DOutDir=dist /DOutName=... app\installer.iss
; Installs for the current user only: no administrator rights, nothing outside the user's own folders.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{6C3F7B0E-2B8D-4E51-9A3C-5D1E7F4A9B21}
AppName=Listening Test Kit
AppVersion={#AppVersion}
AppPublisher=listening-test-kit contributors
AppPublisherURL=https://github.com/MadsRudolph/listening-test-kit
AppSupportURL=https://github.com/MadsRudolph/listening-test-kit/issues
DefaultDirName={localappdata}\Programs\Listening Test Kit
DefaultGroupName=Listening Test Kit
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
OutputDir={#OutDir}
OutputBaseFilename={#OutName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\ListeningTestKit.exe
UninstallDisplayName=Listening Test Kit
LicenseFile={#SourceDir}\_internal\LICENSE
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "A shortcut on the desktop"; GroupDescription: "Shortcuts:"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; an update replaces the app's own files completely (your test and settings are in Documents and stay)
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{group}\Listening Test Kit"; Filename: "{app}\ListeningTestKit.exe"
Name: "{group}\Listening Test Kit (silent rehearsal)"; Filename: "{app}\ListeningTestKit.exe"; Parameters: "--test"
Name: "{group}\Uninstall Listening Test Kit"; Filename: "{uninstallexe}"
Name: "{userdesktop}\Listening Test Kit"; Filename: "{app}\ListeningTestKit.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ListeningTestKit.exe"; Description: "Start Listening Test Kit now"; Flags: nowait postinstall skipifsilent
