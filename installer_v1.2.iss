[Setup]
AppId={{01234567-89AB-CDEF-0123-456789ABCDEF}
AppName=Capcraft
AppVersion=1.3.2
AppVerName=Capcraft 1.3.2
AppPublisher=JBH
DefaultDirName={autopf}\Capcraft
DefaultGroupName=Capcraft
OutputDir=dist-dev\Installer
OutputBaseFilename=Capcraft_Setup_v1.3.2
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
AppPublisherURL=https://github.com/myflair77/Capcraft
AppUpdatesURL=https://github.com/myflair77/Capcraft/releases
Compression=lzma2/normal
SolidCompression=yes
SetupIconFile=build\release-resources\icon.ico
LicenseFile=LICENSE
UninstallDisplayIcon={app}\Capcraft.exe
CloseApplications=yes

[Files]
Source: "dist-dev\Capcraft\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "build\release-resources\icon.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Capcraft"; Filename: "{app}\Capcraft.exe"; IconFilename: "{app}\icon.ico"; AppUserModelID: "JBH.Capcraft"
Name: "{autodesktop}\Capcraft"; Filename: "{app}\Capcraft.exe"; Tasks: desktopicon; IconFilename: "{app}\icon.ico"; AppUserModelID: "JBH.Capcraft"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Remove loose guide files and older versioned executables left by previous installations.
Type: files; Name: "{app}\guide.html"
Type: files; Name: "{app}\_internal\guide.html"
Type: files; Name: "{app}\Capcraft v*.exe"

[Run]
Filename: "{app}\Capcraft.exe"; Description: "{cm:LaunchProgram,Capcraft}"; Flags: nowait postinstall skipifsilent

[Code]
procedure RetargetShortcutsInDir(const DirPath, NewExe, AppDir, IconPath: string);
var
  FindRec: TFindRec;
  Shell, Shortcut: Variant;
  LnkPath, CurTarget: string;
begin
  if not DirExists(DirPath) then Exit;
  if FindFirst(AddBackslash(DirPath) + '*.lnk', FindRec) then
  begin
    try
      Shell := CreateOleObject('WScript.Shell');
      repeat
        if (FindRec.Attributes and FILE_ATTRIBUTE_DIRECTORY) = 0 then
        begin
          LnkPath := AddBackslash(DirPath) + FindRec.Name;
          try
            Shortcut := Shell.CreateShortcut(LnkPath);
            CurTarget := Shortcut.TargetPath;
            CurTarget := LowerCase(CurTarget);
            if (Pos('capcraft', CurTarget) > 0) and (CurTarget <> LowerCase(NewExe)) then
            begin
              Shortcut.TargetPath := NewExe;
              Shortcut.WorkingDirectory := AppDir;
              Shortcut.IconLocation := IconPath + ',0';
              Shortcut.Save;
            end;
          except
          end;
        end;
      until not FindNext(FindRec);
    finally
      FindClose(FindRec);
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  NewExe, AppDir, IconPath, UserAppData: string;
begin
  if CurStep = ssPostInstall then
  begin
    AppDir := ExpandConstant('{app}');
    NewExe := ExpandConstant('{app}\Capcraft.exe');
    IconPath := ExpandConstant('{app}\icon.ico');
    UserAppData := ExpandConstant('{userappdata}');
    RetargetShortcutsInDir(ExpandConstant('{userdesktop}'), NewExe, AppDir, IconPath);
    RetargetShortcutsInDir(ExpandConstant('{commondesktop}'), NewExe, AppDir, IconPath);
    RetargetShortcutsInDir(ExpandConstant('{group}'), NewExe, AppDir, IconPath);
    RetargetShortcutsInDir(UserAppData + '\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar', NewExe, AppDir, IconPath);
    RetargetShortcutsInDir(UserAppData + '\Microsoft\Internet Explorer\Quick Launch\User Pinned\StartMenu', NewExe, AppDir, IconPath);
  end;
end;
