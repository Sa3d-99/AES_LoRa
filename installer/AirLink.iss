[Setup]
AppId=AirLink-AES-NRF24
AppName=AirLink
AppVersion=3.0.0
DefaultDirName={localappdata}\Programs\AirLink
DefaultGroupName=AirLink
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=AirLink-Setup
Compression=lzma
SolidCompression=yes
UninstallDisplayIcon={app}\AirLink.exe
[Files]
Source: "..\dist\AirLink.exe"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{userdesktop}\AirLink"; Filename: "{app}\AirLink.exe"; WorkingDir: "{app}"
Name: "{userprograms}\AirLink\AirLink"; Filename: "{app}\AirLink.exe"; WorkingDir: "{app}"
Name: "{userprograms}\AirLink\Uninstall AirLink"; Filename: "{uninstallexe}"
[Run]
Filename: "{app}\AirLink.exe"; Description: "Launch AirLink"; Flags: nowait postinstall skipifsilent
[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then begin
    if MsgBox('Remove saved peer pairing identities? Both laptops may need to pair again.', mbConfirmation, MB_YESNO) = IDYES then
      DelTree(ExpandConstant('{app}\.airlink-pairings'), True, True, True);
    if MsgBox('Also permanently delete files in the default received folder?', mbConfirmation, MB_YESNO) = IDYES then
      DelTree(ExpandConstant('{app}\received'), True, True, True);
    RemoveDir(ExpandConstant('{app}'));
  end;
end;
