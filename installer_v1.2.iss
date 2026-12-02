[Setup]
AppId={{01234567-89AB-CDEF-0123-456789ABCDEF}
AppName=Capcraft
AppVersion=1.3.1
AppVerName=Capcraft 1.3.1
AppPublisher=JBH
DefaultDirName={autopf}\Capcraft
DefaultGroupName=Capcraft
OutputDir=dist-dev\Installer
OutputBaseFilename=Capcraft_Setup_v1.3.1
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
AppPublisherURL=https://github.com/myflair77/Capcraft
AppUpdatesURL=https://github.com/myflair77/Capcraft/releases
Compression=lzma2/normal
SolidCompression=yes
SetupIconFile=build\release-resources\icon.ico
LicenseFile=LICENSE
UninstallDisplayIcon={app}\Capcraft v1.3.1.exe
CloseApplications=yes

[Files]
Source: "dist-dev\Capcraft v1.3.1\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "build\release-resources\icon.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Capcraft"; Filename: "{app}\Capcraft v1.3.1.exe"; IconFilename: "{app}\icon.ico"; AppUserModelID: "JBH.Capcraft"
Name: "{autodesktop}\Capcraft"; Filename: "{app}\Capcraft v1.3.1.exe"; Tasks: desktopicon; IconFilename: "{app}\icon.ico"; AppUserModelID: "JBH.Capcraft"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Remove loose guide files, older executables, and older versioned shortcuts left by previous installations.
Type: files; Name: "{app}\guide.html"
Type: files; Name: "{app}\_internal\guide.html"
Type: files; Name: "{app}\Capcraft v*.exe"
Type: files; Name: "{userdesktop}\Capcraft v*.lnk"
Type: files; Name: "{commondesktop}\Capcraft v*.lnk"
Type: files; Name: "{userdesktop}\Capcraft 1.*.lnk"
Type: files; Name: "{commondesktop}\Capcraft 1.*.lnk"
Type: files; Name: "{userprograms}\Capcraft\Capcraft v*.lnk"
Type: files; Name: "{commonprograms}\Capcraft\Capcraft v*.lnk"
Type: files; Name: "{group}\Capcraft v*.lnk"

[Run]
Filename: "{app}\Capcraft v1.3.1.exe"; Description: "{cm:LaunchProgram,Capcraft}"; Flags: nowait postinstall skipifsilent
