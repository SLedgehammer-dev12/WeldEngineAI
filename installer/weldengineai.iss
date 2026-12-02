#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

[Setup]
AppId={{6A9B3E21-8C4D-4F12-B8E5-3D91F0C4A210}
AppName=WeldEngineAI
AppVersion={#MyAppVersion}
AppVerName=WeldEngineAI v{#MyAppVersion}
AppPublisher=WeldEngineAI — pWPS / PQR / WPS Audit Platform
DefaultDirName={autopf}\WeldEngineAI
DefaultGroupName=WeldEngineAI
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
CloseApplications=force
OutputDir=..\release
OutputBaseFilename=WeldEngineAI-v{#MyAppVersion}-Windows-x64-Setup
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\assets\icons\WeldEngineAI.ico
UninstallDisplayIcon={app}\WeldEngineAI.exe
#if VER >= EncodeVer(6,3,0)
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
#else
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
#endif

[Languages]
#if FileExists(AddBackslash(CompilerPath) + "Languages\Turkish.isl")
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
#endif
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\WeldEngineAI\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\WeldEngineAI"; Filename: "{app}\WeldEngineAI.exe"
Name: "{autodesktop}\WeldEngineAI"; Filename: "{app}\WeldEngineAI.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\WeldEngineAI.exe"; Description: "{cm:LaunchProgram,WeldEngineAI}"; Flags: nowait postinstall skipifsilent

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  Result := '';
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM WeldEngineAI.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM "WeldEngineAI-v*.exe"', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;
