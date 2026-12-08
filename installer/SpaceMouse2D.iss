; Inno Setup script for the SpaceMouse2D Fusion add-in.
; Built automatically by .github/workflows/release.yml:
;   ISCC /DAppVersion=1.2.3 installer\SpaceMouse2D.iss
; Expects hidapi.dll and LICENSE-hidapi.txt in build\ (the workflow downloads them).

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6F1C2B9E-4A7D-4C1E-9B3A-2D8E5F7A1C40}
AppName=SpaceMouse2D for Fusion Electronics
AppVersion={#AppVersion}
AppPublisher=cbaugher
AppPublisherURL=https://github.com/cbaugher/FusionElectronics-SpaceMouse2D
AppSupportURL=https://github.com/cbaugher/FusionElectronics-SpaceMouse2D/issues
; Fusion loads add-ins from the user's own AppData, so install there, no admin needed.
PrivilegesRequired=lowest
DefaultDirName={userappdata}\Autodesk\Autodesk Fusion\API\AddIns\SpaceMouse2D
DisableDirPage=yes
DisableProgramGroupPage=yes
UsePreviousAppDir=no
ArchitecturesAllowed=x64
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=SpaceMouse2D-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
LicenseFile=..\LICENSE
UninstallDisplayName=SpaceMouse2D for Fusion Electronics
CloseApplications=no

[Messages]
WelcomeLabel2=This will install the SpaceMouse2D add-in, which lets a 3Dconnexion Space Explorer pan and zoom Fusion Electronics' 2D board and schematic editors.%n%nYour 3DxWare driver isn't changed; it keeps working for 3D.%n%nPlease close Fusion before continuing.
FinishedLabel=SpaceMouse2D is installed.%n%nStart Fusion, open an electronics design and switch to the 2D board or schematic. The add-in starts automatically.%n%nIf it doesn't, open Utilities > Add-Ins > Scripts and Add-Ins, select SpaceMouse2D on the Add-Ins tab and click Run.

[Files]
Source: "..\SpaceMouse2D\SpaceMouse2D.py";       DestDir: "{app}"; Flags: ignoreversion
Source: "..\SpaceMouse2D\SpaceMouse2D.manifest"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\SpaceMouse2D\hid_reader.py";         DestDir: "{app}"; Flags: ignoreversion
Source: "..\SpaceMouse2D\mouse_inject.py";       DestDir: "{app}"; Flags: ignoreversion
Source: "..\SpaceMouse2D\navigator.py";          DestDir: "{app}"; Flags: ignoreversion
Source: "..\SpaceMouse2D\README.md";             DestDir: "{app}"; Flags: ignoreversion
Source: "..\build\hidapi.dll";                   DestDir: "{app}"; Flags: ignoreversion
Source: "..\build\LICENSE-hidapi.txt";           DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE";                            DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
; Keep the user's tuned settings when upgrading. Settings missing from an
; older file simply use the add-in's built-in defaults.
Source: "..\SpaceMouse2D\config.json";           DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
; A copy of the default settings, so users can always look up or restore them.
Source: "..\SpaceMouse2D\config.json";           DestDir: "{app}"; DestName: "config.default.json"; Flags: ignoreversion

[UninstallDelete]
Type: filesandordirs; Name: "{app}\__pycache__"
Type: files;          Name: "{app}\SpaceMouse2D.log"

[Code]
function FusionIsRunning(): Boolean;
var
  ResultCode: Integer;
begin
  // tasklist exits 0 whether or not it finds a match, so check its output via find.
  Result := Exec(ExpandConstant('{cmd}'),
    '/C tasklist /FI "IMAGENAME eq Fusion360.exe" /NH | find /I "Fusion360.exe" >nul',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode) and (ResultCode = 0);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = wpReady then
    while FusionIsRunning() do
      if MsgBox('Fusion is running. Please save your work and close Fusion, then click OK.' + #13#10#13#10 +
                'Click Cancel to install anyway (restart Fusion afterwards to load the add-in).',
                mbInformation, MB_OKCANCEL) = IDCANCEL then
        Break;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    if MsgBox('Also delete your SpaceMouse2D settings (config.json)?', mbConfirmation, MB_YESNO) = IDYES then
    begin
      DeleteFile(ExpandConstant('{app}\config.json'));
      RemoveDir(ExpandConstant('{app}'));
    end;
end;
