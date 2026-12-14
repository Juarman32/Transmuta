; Instalador de Transmuta (Inno Setup 6 o posterior).
; Lo compila build_release.py con: ISCC /DAppVersion=… /DSourceDir=… /DOutputDir=… /DIconFile=…
;   [/DChineseIsl=ruta\ChineseSimplified.isl] [/DTest]
; Por usuario, sin administrador: %LOCALAPPDATA%\Programs\Transmuta, menú Inicio y, si se elige,
; escritorio e inicio con Windows. Los ajustes del usuario van aparte (%LOCALAPPDATA%\Transmuta).
; /DTest genera una variante con otro AppId y otros nombres de acceso, para probar la instalación
; sin tocar una copia instalada de verdad.

#ifndef AppVersion
  #error Falta /DAppVersion
#endif
#ifdef Test
  #define TheAppId "Juarman.Transmuta.Prueba"
  #define TheAppName "Transmuta prueba"
#else
  #define TheAppId "Juarman.Transmuta"
  #define TheAppName "Transmuta"
#endif

[Setup]
AppId={#TheAppId}
AppName={#TheAppName}
AppVersion={#AppVersion}
AppVerName={#TheAppName} {#AppVersion}
AppPublisher=Juarman
AppPublisherURL=https://github.com/Juarman32/Transmuta
AppSupportURL=https://github.com/Juarman32/Transmuta/issues
AppUpdatesURL=https://github.com/Juarman32/Transmuta/releases
AppCopyright=Copyright (c) Juarman
VersionInfoVersion={#AppVersion}
VersionInfoCompany=Juarman
VersionInfoDescription=Instalador de Transmuta
VersionInfoProductName=Transmuta
VersionInfoProductVersion={#AppVersion}
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#TheAppName}
DisableProgramGroupPage=yes
OutputDir={#OutputDir}
#ifdef Test
OutputBaseFilename=Transmuta-Setup-prueba
#else
OutputBaseFilename=Transmuta-Setup
#endif
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\Transmuta.exe
UninstallDisplayName={#TheAppName}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
ShowLanguageDialog=auto

[Languages]
; Inglés primero: es el idioma si Windows no está en español ni en chino.
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
#ifdef ChineseIsl
Name: "chinesesimplified"; MessagesFile: "{#ChineseIsl}"
#endif

[CustomMessages]
spanish.TaskDesktop=Crear un acceso en el escritorio
english.TaskDesktop=Create a desktop shortcut
spanish.TaskStartup=Iniciar el watcher con Windows (aplica tu estilo a las apps que ancles)
english.TaskStartup=Start the watcher with Windows (applies your style to the apps you pin)
spanish.LaunchApp=Abrir Transmuta
english.LaunchApp=Open Transmuta
spanish.AppComment=Transmuta los iconos de tu barra de tareas
english.AppComment=Transmutes your taskbar icons
spanish.WatcherComment=Transmuta: aplica el pack elegido a los nuevos anclajes
english.WatcherComment=Transmuta: applies the chosen pack to new pins
spanish.DeleteData=¿Borrar también tus ajustes, estilos propios e iconos generados?%n%nSi los borras, los anclajes vuelven a su icono original. Si los conservas, la barra se queda como está y Transmuta los recuperará si lo vuelves a instalar.
english.DeleteData=Also delete your settings, custom styles and generated icons?%n%nIf you delete them, your pins go back to their original icons. If you keep them, the taskbar stays as it is and Transmuta will pick them up if you install it again.
#ifdef ChineseIsl
chinesesimplified.TaskDesktop=创建桌面快捷方式
chinesesimplified.TaskStartup=随 Windows 启动监视器（将你的样式应用到新固定的应用）
chinesesimplified.LaunchApp=打开 Transmuta
chinesesimplified.AppComment=转换任务栏图标
chinesesimplified.WatcherComment=Transmuta：将所选图标包应用到新的固定项
chinesesimplified.DeleteData=是否同时删除你的设置、自定义样式和生成的图标？%n%n删除后，固定项将恢复原始图标。保留则任务栏保持不变，重新安装 Transmuta 时会继续使用它们。
#endif

[Tasks]
Name: "desktopicon"; Description: "{cm:TaskDesktop}"; Flags: unchecked
Name: "startup"; Description: "{cm:TaskStartup}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Mismo AppUserModelID que fija el programa: así la ventana se agrupa con su anclaje.
Name: "{autoprograms}\{#TheAppName}"; Filename: "{app}\Transmuta.exe"; WorkingDir: "{app}"; Comment: "{cm:AppComment}"; AppUserModelID: "{#TheAppId}"
Name: "{autodesktop}\{#TheAppName}"; Filename: "{app}\Transmuta.exe"; WorkingDir: "{app}"; Comment: "{cm:AppComment}"; AppUserModelID: "{#TheAppId}"; Tasks: desktopicon
Name: "{userstartup}\{#TheAppName} Watcher"; Filename: "{app}\Transmuta.exe"; Parameters: "--watch"; WorkingDir: "{app}"; Comment: "{cm:WatcherComment}"; AppUserModelID: "{#TheAppId}"; Flags: runminimized; Tasks: startup

[Run]
Filename: "{app}\Transmuta.exe"; Parameters: "--watch"; Flags: nowait; Tasks: startup
Filename: "{app}\Transmuta.exe"; Description: "{cm:LaunchApp}"; Flags: nowait postinstall skipifsilent

[Code]
const
  OldUninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\Transmuta';

procedure StopTransmuta(const Folder, Extra: String);
var
  ResultCode: Integer;
begin
  { El propio Transmuta para su watcher (de forma limpia) y cierra sus ventanas de esa carpeta. }
  if FileExists(AddBackslash(Folder) + 'Transmuta.exe') then
    Exec(AddBackslash(Folder) + 'Transmuta.exe', '--stop-all' + Extra, Folder, SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopTransmuta(WizardDirValue, '');
  Result := '';
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  OldLocation: String;
begin
  { Las versiones 0.5.x se instalaban con su propio instalador: se quita su entrada en
    "Aplicaciones instaladas" si apuntaba a esta misma carpeta, para no verla dos veces. }
  if CurStep = ssPostInstall then
    if RegQueryStringValue(HKCU, OldUninstallKey, 'InstallLocation', OldLocation) then
      if CompareText(RemoveBackslash(OldLocation), RemoveBackslash(ExpandConstant('{app}'))) = 0 then
        RegDeleteKeyIncludingSubkeys(HKCU, OldUninstallKey);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Extra: String;
begin
  if CurUninstallStep = usUninstall then
  begin
    Extra := '';
    if (not UninstallSilent) and (MsgBox(CustomMessage('DeleteData'), mbConfirmation, MB_YESNO) = IDYES) then
      Extra := ' --delete-data';
    StopTransmuta(ExpandConstant('{app}'), Extra);
  end;
end;
