#ifndef AppVersion
  #error AppVersion is required
#endif
#define AppName "WalkSim Mobility"
#define Runtime "_runtime_" + AppVersion
#define ExeHash GetSHA256OfFile(SourcePath + "..\..\dist\WalkSim\WalkSim.exe")

[Setup]
AppId={{5747A1D2-BB21-43D9-A66D-B773F41F4E2A}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Héctor Alonso Benítez García
AppPublisherURL=https://github.com/VanLinux/walksim-mobility
AppSupportURL=mailto:prof.benitezgh@gmail.com
DefaultDirName={localappdata}\Programs\WalkSim Mobility
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\..\dist\installer
OutputBaseFilename=WalkSim-Mobility-{#AppVersion}-Windows-x64-Setup
SetupIconFile=..\..\build\windows\WalkSim.ico
UninstallDisplayIcon={app}\WalkSim.exe
LicenseFile=..\..\LICENSE
InfoAfterFile=LEEME.txt
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
SetupMutex=VanLinux.WalkSimMobility.Setup
UsePreviousAppDir=yes
RestartApplications=no
UninstallDisplayName={#AppName} (incluye SUMO)

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Files]
; Se instala primero un runtime independiente del que usa el ejecutable antiguo.
Source: "..\..\build\windows\runtime-manifest.txt"; Flags: dontcopy
Source: "..\..\dist\WalkSim\{#Runtime}\*"; DestDir: "{app}\{#Runtime}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\dist\WalkSim\WalkSim.exe"; DestDir: "{app}\{#Runtime}"; DestName: "activate.exe"; Flags: ignoreversion
; Los ejemplos editados por el estudiante no se reemplazan.
Source: "..\..\dist\WalkSim\{#Runtime}\examples\*"; DestDir: "{app}\examples"; Flags: onlyifdoesntexist recursesubdirs createallsubdirs

[UninstallDelete]
Type: files; Name: "{app}\WalkSim.exe"

[Icons]
Name: "{group}\WalkSim Mobility"; Filename: "{app}\WalkSim.exe"; WorkingDir: "{userdocs}"; AppUserModelID: "VanLinux.WalkSimMobility"
Name: "{autodesktop}\WalkSim Mobility"; Filename: "{app}\WalkSim.exe"; WorkingDir: "{userdocs}"; AppUserModelID: "VanLinux.WalkSimMobility"
Name: "{group}\Desinstalar WalkSim Mobility"; Filename: "{uninstallexe}"
Name: "{group}\Ejemplos y plantillas"; Filename: "{app}\examples"

[Run]
Filename: "{app}\WalkSim.exe"; Description: "Abrir WalkSim Mobility"; Flags: nowait postinstall skipifsilent; Check: IsActivated

[Code]
const
  InstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{5747A1D2-BB21-43D9-A66D-B773F41F4E2A}_is1';
  RuntimeName = '{#Runtime}';
  CurrentVersion = '{#AppVersion}';
var
  PreviousDir: String;
  Activated: Boolean;

function AtomicMove(ExistingName, NewName: String; Flags: Cardinal): Boolean;
  external 'MoveFileExW@kernel32.dll stdcall';
function OpenExclusive(Name: String; Access, Share: Cardinal; Security: Integer;
  Creation, Flags: Cardinal; Template: Integer): Integer;
  external 'CreateFileW@kernel32.dll stdcall';
function CloseNativeHandle(Handle: Integer): Boolean;
  external 'CloseHandle@kernel32.dll stdcall';

function IsActivated: Boolean;
begin
  Result := Activated;
end;

function VersionIsNewer(const Version: String): Boolean;
var
  Old, New: Int64;
begin
  if not StrToVersion(Version, Old) then
    RaiseException('No se pudo verificar la versión instalada: ' + Version);
  if not StrToVersion(CurrentVersion, New) then
    RaiseException('Versión incorrecta del instalador.');
  Result := ComparePackedVersion(Old, New) > 0;
end;

function CheckVersionAt(const Dir: String): String;
var
  Version, Exe: String;
begin
  Result := '';
  Exe := AddBackslash(Dir) + 'WalkSim.exe';
  if FileExists(Exe) then begin
    if not GetVersionNumbersString(Exe, Version) then
      Result := 'No se pudo comprobar el ejecutable de la instalación existente.'
    else if VersionIsNewer(Version) then
      Result := 'No se puede instalar una versión anterior a WalkSim ' + Version + '.';
  end;
end;

function InitializeSetup: Boolean;
var
  OldVersion, Problem: String;
begin
  Result := False;
  Activated := False;
  if RegKeyExists(HKCU64, InstallKey) then begin
    if not RegQueryStringValue(HKCU64, InstallKey, 'InstallLocation', PreviousDir) or
       (Trim(PreviousDir) = '') then begin
      SuppressibleMsgBox('No se encontró la ruta de la instalación registrada.',
        mbError, MB_OK, IDOK);
      Exit;
    end;
    PreviousDir := RemoveBackslashUnlessRoot(PreviousDir);
    if not RegQueryStringValue(HKCU64, InstallKey, 'DisplayVersion', OldVersion) then begin
      SuppressibleMsgBox('No se pudo verificar la versión instalada.', mbError, MB_OK, IDOK);
      Exit;
    end;
    if VersionIsNewer(OldVersion) then begin
      SuppressibleMsgBox('No se admite instalar una versión anterior a ' + OldVersion + '.',
        mbError, MB_OK, IDOK);
      Exit;
    end;
    Problem := CheckVersionAt(PreviousDir);
    if Problem <> '' then begin
      SuppressibleMsgBox(Problem, mbError, MB_OK, IDOK);
      Exit;
    end;
  end;
  Result := True;
end;

procedure InitializeWizard;
begin
  if PreviousDir <> '' then begin
    WizardForm.DirEdit.Text := PreviousDir;
    WizardForm.DirEdit.ReadOnly := True;
    WizardForm.DirBrowseButton.Enabled := False;
  end;
end;

function BusyReason(const Dir: String): String;
var
  Locator, Service, Processes, Item, Value: Variant;
  I, Handle: Integer;
  Root, Path, Exe: String;
begin
  Result := '';
  Root := Lowercase(AddBackslash(Dir));
  Exe := Root + 'walksim.exe';
  try
    Locator := CreateOleObject('WbemScripting.SWbemLocator');
    Service := Locator.ConnectServer('', 'root\CIMV2');
    Processes := Service.ExecQuery('SELECT ExecutablePath FROM Win32_Process');
    for I := 0 to Processes.Count - 1 do begin
      Item := Processes.ItemIndex(I);
      Value := Item.ExecutablePath;
      if not VarIsNull(Value) and not VarIsEmpty(Value) then begin
        Path := Value;
        Path := Lowercase(Path);
        { Exclusivamente procesos que pertenecen al directorio de WalkSim. }
        if (Path = Exe) or
           (Pos(Root + 'sumo\bin\', Path) = 1) or
           (Pos(Root + '_internal\', Path) = 1) or
           (Pos(Root + '_runtime_', Path) = 1) then begin
          Result := 'WalkSim o su motor están en ejecución. Guarde el estudio y cierre ' +
            'WalkSim normalmente antes de volver a ejecutar el instalador.';
          Exit;
        end;
      end;
    end;
  except
    Result := 'No se pudo verificar si WalkSim está en ejecución. Intente nuevamente.';
    Log(GetExceptionMessage);
    Exit;
  end;
  if FileExists(Exe) then begin
    Handle := OpenExclusive(Exe, $80000000, 0, 0, 3, $80, 0);
    if Handle = -1 then
      Result := 'El ejecutable de WalkSim está bloqueado. Cierre el programa y vuelva a intentar.'
    else
      CloseNativeHandle(Handle);
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Dir: String;
begin
  Dir := RemoveBackslashUnlessRoot(WizardDirValue);
  if (PreviousDir <> '') and not SameText(Dir, PreviousDir) then begin
    Result := 'La actualización debe conservar la ruta registrada: ' + PreviousDir;
    Exit;
  end;
  if (PreviousDir = '') and FileExists(AddBackslash(Dir) + 'WalkSim.exe') then begin
    Result := 'El directorio contiene un ejecutable sin instalación registrada. Elija otra ruta.';
    Exit;
  end;
  Result := CheckVersionAt(Dir);
  if Result = '' then Result := BusyReason(Dir);
  if Result <> '' then Exit;
  { El manifiesto proviene del instalador, no de la instalación anterior. }
  ExtractTemporaryFile('runtime-manifest.txt');
end;

procedure ValidateRuntime(const Dir: String);
var
  Lines: TArrayOfString;
  I: Integer;
  Name, Hash, RelativeName: String;
begin
  if not LoadStringsFromFile(ExpandConstant('{tmp}\runtime-manifest.txt'), Lines) then
    RaiseException('No se pudo leer el manifiesto del instalador.');
  if GetArrayLength(Lines) < 10 then
    RaiseException('Manifiesto de archivos incompleto.');
  for I := 0 to GetArrayLength(Lines) - 1 do begin
    if Lines[I] = '' then Continue;
    if Pos('|', Lines[I]) <> 65 then RaiseException('Manifiesto no válido.');
    Hash := Copy(Lines[I], 1, 64);
    RelativeName := Copy(Lines[I], 66, Length(Lines[I]));
    StringChangeEx(RelativeName, '/', '\', True);
    Name := AddBackslash(Dir) + RelativeName;
    if not FileExists(Name) then RaiseException('Falta un archivo del runtime: ' + RelativeName);
    if not SameText(GetSHA256OfFile(Name), Hash) then
      RaiseException('Archivo del runtime dañado: ' + RelativeName);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Dir, RuntimeDir, Incoming, Exe, Problem, Version: String;
begin
  if CurStep = ssPostInstall then begin
    Dir := ExpandConstant('{app}');
    RuntimeDir := AddBackslash(Dir) + RuntimeName;
    Incoming := AddBackslash(RuntimeDir) + 'activate.exe';
    Exe := AddBackslash(Dir) + 'WalkSim.exe';
    WizardForm.StatusLabel.Caption := 'Validando y activando WalkSim…';
    ValidateRuntime(RuntimeDir);
    if not SameText(GetSHA256OfFile(Incoming), '{#ExeHash}') then
      RaiseException('El ejecutable no coincide con la suma SHA256.');
    if not GetVersionNumbersString(Incoming, Version) then
      RaiseException('No se pudo comprobar la versión del nuevo ejecutable.');
    if Version <> CurrentVersion + '.0' then
      RaiseException('La versión del ejecutable no coincide.');
    Problem := BusyReason(Dir);
    if Problem <> '' then RaiseException(Problem);
    { Commit point: atomic same-volume replacement; no historic runtime was touched. }
    if not AtomicMove(Incoming, Exe, $1 or $8) then
      RaiseException('No se pudo activar el ejecutable. Cierre WalkSim y repita la instalación.');
    Activated := True;
    Log('WalkSim ' + CurrentVersion + ' activado; runtime verificado.');
  end;
end;
