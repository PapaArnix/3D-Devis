[Setup]
AppId={{8E7B9C12-4D3A-4E2B-9A11-3D10DE715001}
AppName=3D Devis
AppVersion=1.2.10
AppPublisher=PapaArnix
AppPublisherURL=https://github.com/PapaArnix/3D-Devis
DefaultDirName={autopf}\3D Devis
DefaultGroupName=3D Devis
AllowNoIcons=yes
OutputDir=dist
OutputBaseFilename=3D_Devis_Setup_v1.2.10
SetupIconFile=app\ui\icon.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
CloseApplications=force
RestartApplications=no

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "dist\3D_Devis.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\3D Devis"; Filename: "{app}\3D_Devis.exe"
Name: "{autodesktop}\3D Devis"; Filename: "{app}\3D_Devis.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\3D_Devis.exe"; Description: "{cm:LaunchProgram,3D Devis}"; Flags: nowait postinstall skipifsilent

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  Exec('taskkill.exe', '/F /IM 3D_Devis.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Sleep(400);
  Result := '';
end;
