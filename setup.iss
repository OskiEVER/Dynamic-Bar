; DynamicBar - instalator Inno Setup (wymaga Inno Setup 6.3 lub nowszego)
;
; Kompilacja (dwa kroki, w katalogu projektu):
;   1) python -m PyInstaller build.spec --noconfirm --clean
;   2) ISCC.exe setup.iss
; Wynik: installer_output\DynamicBar_Setup.exe
;
; Wersja jest odczytywana automatycznie z APP_VERSION w config.py.
; Można ją nadpisać z wiersza poleceń: ISCC.exe /DMyAppVersion=1.2.0 setup.iss
;
; UWAGA: AppId NIGDY nie zmieniaj - dzięki niemu nowy instalator aktualizuje starą instalację.
;
; Co robi aktualizacja:
;   * zamyka działający DynamicBar.exe (najpierw łagodnie, potem wymuszenie) oraz
;     dołączony PresentMon; jeśli programu nie da się zamknąć, instalacja się nie zaczyna,
;   * czyści stary folder _internal (biblioteki PyInstallera) i kopiuje całą zawartość
;     dist\DynamicBar\ - czyli wszystkie moduły aplikacji zebrane przez build.spec,
;   * NIE dotyka %APPDATA%\DynamicBar (config.json, klucz API Gemini itd.),
;   * po zwykłej instalacji proponuje uruchomienie programu, po cichej uruchamia go
;     ponownie, jeśli wcześniej działał.

#if VER < EncodeVer(6, 3, 0)
  #error "Ten skrypt wymaga Inno Setup 6.3 lub nowszego."
#endif

#define MyAppName "DynamicBar"
#define MyAppPublisher "DynamicBar"
#define MyAppExeName "DynamicBar.exe"
#define ProjectDir AddBackslash(SourcePath)
#define DistDir ProjectDir + "dist\DynamicBar\"

; --- wersja programu: APP_VERSION = "x.y.z" z config.py ---
#ifndef MyAppVersion
  #if !FileExists(ProjectDir + "config.py")
    #error "Brak config.py obok setup.iss - nie można odczytać wersji (albo użyj /DMyAppVersion=x.y.z)."
  #endif
  #define public MyAppVersion ""
  #define public ConfigLine ""
  #define public ConfigFile 0
  #sub ReadConfigLine
    #define public ConfigLine FileRead(ConfigFile)
    #if Pos('APP_VERSION = "', ConfigLine) == 1
      #define public ConfigLine Copy(ConfigLine, Pos('"', ConfigLine) + 1)
      #define public MyAppVersion Copy(ConfigLine, 1, Pos('"', ConfigLine) - 1)
    #endif
  #endsub
  #for {ConfigFile = FileOpen(ProjectDir + "config.py"); ConfigFile && MyAppVersion == "" && !FileEof(ConfigFile); ""} ReadConfigLine
  #if ConfigFile
    #expr FileClose(ConfigFile)
  #endif
  #if MyAppVersion == ""
    #error Nie znaleziono linii APP_VERSION = "x.y.z" w config.py.
  #endif
#endif
#pragma message "DynamicBar - wersja instalatora: " + MyAppVersion

; --- kontrola przed kompilacją: czy PyInstaller zbudował kompletny program ---
#if !FileExists(DistDir + MyAppExeName)
  #error "Brak dist\DynamicBar\DynamicBar.exe - najpierw uruchom: python -m PyInstaller build.spec --noconfirm --clean"
#endif
#if !DirExists(DistDir + "_internal")
  #error "Brak dist\DynamicBar\_internal - zbuduj program ponownie (PyInstaller 6, tryb onedir)."
#endif

; --- PresentMon (opcjonalny, licznik FPS) ---
; PyInstaller 6 umieszcza go w _internal\tools. Instalator dodatkowo kopiuje go do {app}\tools,
; czyli do podfolderu "tools" w folderze programu.
#define PresentMonFind FindFirst(DistDir + "_internal\tools\PresentMon*.exe", 0)
#if PresentMonFind
  #define HasPresentMon
  #expr FindClose(PresentMonFind)
#else
  #pragma message "UWAGA: w dist nie ma PresentMon*.exe - instalator powstanie bez niego."
#endif

; Ikona instalatora i deinstalatora (te same lokalizacje co w build.spec)
#if FileExists(ProjectDir + "icon.ico")
  #define MyIcon "icon.ico"
#elif FileExists(ProjectDir + "assets\icon.ico")
  #define MyIcon "assets\icon.ico"
#elif FileExists(ProjectDir + "assets\DynamicBar.ico")
  #define MyIcon "assets\DynamicBar.ico"
#endif

[Setup]
AppId={{8F3C2A71-5B4D-4E6A-9C1F-2D7E0A4B6C93}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoVersion={#MyAppVersion}
VersionInfoProductName={#MyAppName}
VersionInfoDescription={#MyAppName} - instalator
DefaultDirName={autopf}\{#MyAppName}
UsePreviousAppDir=yes
DisableProgramGroupPage=yes
DisableDirPage=auto
OutputDir=installer_output
OutputBaseFilename=DynamicBar_Setup
Compression=lzma2/ultra64
SolidCompression=yes
; kompresja w osobnym (64-bitowym) procesie - bez tego ultra64 może przerwać kompilację
; błędem "Out of memory"
LZMAUseSeparateProcess=yes
WizardStyle=modern
; Qt 6 (PySide6) wymaga co najmniej Windows 10 1809
MinVersion=10.0.17763
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
; skrypt świadomie czyta HKCU i foldery użytkownika (autostart, usuwanie danych za zgodą)
UsedUserAreasWarning=no
; nie pozwalaj uruchomić dwóch instalatorów naraz
SetupMutex=DynamicBarSetupMutex
; wybór języka instalatora (Polski / English) przy każdym uruchomieniu
ShowLanguageDialog=yes
UsePreviousLanguage=no
; aktualizacja: główne zamykanie programu robi PrepareToInstall poniżej (działa także dla
; programu ukrytego w zasobniku); Restart Manager to dodatkowe zabezpieczenie
CloseApplications=yes
CloseApplicationsFilter=*.exe,*.dll,*.pyd
RestartApplications=no
; Nowy dziennik deinstalacji zastępuje stary. Dzięki temu znika zapisana przez poprzednie
; instalatory reguła kasująca CAŁY folder {app} razem z cudzymi plikami.
UninstallLogMode=overwrite
; ikona programu w "Programy i funkcje"
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
#ifdef MyIcon
; SetupIconFile ustawia ikonę instalatora ORAZ deinstalatora (unins000.exe)
SetupIconFile={#MyIcon}
#endif

[Languages]
Name: "polish"; MessagesFile: "compiler:Languages\Polish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
polish.RunAtStartup=Uruchamiaj DynamicBar przy starcie systemu
english.RunAtStartup=Launch DynamicBar at system startup
polish.LaunchApp=Uruchom %1
english.LaunchApp=Launch %1
polish.CannotCloseApp=Nie udało się zamknąć programu DynamicBar. Zamknij go ręcznie (zasobnik systemowy lub Menedżer zadań) i uruchom instalator ponownie.
english.CannotCloseApp=DynamicBar could not be closed. Close it manually (system tray or Task Manager) and run the installer again.
polish.AskDeleteSettings=Czy usunąć także dane użytkownika (ustawienia, klucz API Gemini i inne dane aplikacji)?
english.AskDeleteSettings=Do you also want to remove user data (settings, the Gemini API key and other application data)?

[Tasks]
; wybór ikony na pulpicie jest zapamiętywany między aktualizacjami
; (użytkownik, który jej nie chce, nie dostanie jej z powrotem po każdej aktualizacji)
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; czysta aktualizacja: usuń stare biblioteki PyInstallera i moduły (ustawienia w AppData zostają nietknięte)
Type: filesandordirs; Name: "{app}\_internal"
#ifdef HasPresentMon
; stara wersja PresentMon (nazwa pliku zawiera numer wersji)
Type: files; Name: "{app}\tools\PresentMon*.exe"
#endif

[Files]
; Cała zawartość dist\DynamicBar\ - w tym wszystkie moduły aplikacji, biblioteki WinRT/pycaw/psutil/pynvml
; oraz dane (locales, tzdata, ikona, PresentMon) zebrane przez build.spec. Nowe moduły nie wymagają
; zmian w tym pliku. Folder ustawień w AppData nie jest ruszany.
Source: "dist\DynamicBar\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
#ifdef HasPresentMon
Source: "dist\DynamicBar\_internal\tools\PresentMon*.exe"; DestDir: "{app}\tools"; Flags: ignoreversion
#endif
#ifdef MyIcon
; kopia ikony obok programu (m.in. dla skrótów)
Source: "{#MyIcon}"; DestDir: "{app}"; DestName: "icon.ico"; Flags: ignoreversion
#endif

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
; --- checkboxy na ostatniej stronie instalatora ---
; Wszystkie wpisy mają runasoriginaluser: instalator działa jako administrator, ale autostart (HKCU)
; i sam program muszą działać w kontekście zwykłego użytkownika - inaczej wpis trafiłby do
; rejestru administratora, a program uruchomiłby się z podwyższonymi uprawnieniami.
;
; Autostart: ta sama wartość rejestru ("DynamicBar" w HKCU\...\Run), której używa okno Ustawień.
; Dla nowej instalacji pole jest domyślnie odznaczone, dla aktualizacji (autostart już włączony) - zaznaczone.
Filename: "{sys}\reg.exe"; \
  Parameters: "add ""HKCU\Software\Microsoft\Windows\CurrentVersion\Run"" /v {#MyAppName} /t REG_SZ /d ""\""{app}\{#MyAppExeName}\"""" /f"; \
  Description: "{cm:RunAtStartup}"; \
  Flags: postinstall runhidden skipifsilent unchecked runasoriginaluser; Check: AutostartNotSet
Filename: "{sys}\reg.exe"; \
  Parameters: "add ""HKCU\Software\Microsoft\Windows\CurrentVersion\Run"" /v {#MyAppName} /t REG_SZ /d ""\""{app}\{#MyAppExeName}\"""" /f"; \
  Description: "{cm:RunAtStartup}"; \
  Flags: postinstall runhidden skipifsilent runasoriginaluser; Check: AutostartAlreadySet
; uruchomienie po instalacji / aktualizacji - program prosi o wybór języka
Filename: "{app}\{#MyAppExeName}"; Parameters: "--choose-lang"; WorkingDir: "{app}"; \
  Description: "{cm:LaunchApp,{#MyAppName}}"; \
  Flags: nowait postinstall skipifsilent runasoriginaluser
; cicha aktualizacja (/SILENT, /VERYSILENT): uruchom program ponownie (bez pytania o język),
; ale tylko wtedy, gdy działał przed aktualizacją
Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; \
  Flags: nowait runasoriginaluser; Check: ShouldRelaunchSilently

[UninstallDelete]
; Usuwamy tylko to, co należy do programu - nigdy całego {app}, bo użytkownik mógł wybrać
; folder, w którym są też inne pliki.
Type: filesandordirs; Name: "{app}\_internal"
Type: files; Name: "{app}\tools\PresentMon*.exe"
Type: dirifempty; Name: "{app}\tools"
Type: files; Name: "{autodesktop}\{#MyAppName}.lnk"
Type: dirifempty; Name: "{app}"

[Code]
const
  RunKey = 'Software\Microsoft\Windows\CurrentVersion\Run';

var
  // czy DynamicBar działał w chwili uruchomienia instalatora (steruje cichym restartem po aktualizacji)
  WasRunning: Boolean;
  // czy zwykły (niepodniesiony) użytkownik ma już włączony autostart
  AutostartWasSet: Boolean;

function IsAppRunning: Boolean;
var
  ResultCode: Integer;
begin
  // find zwraca 0, gdy tasklist wypisał proces; działa niezależnie od języka systemu.
  // Katalog roboczy {sys} sprawia, że uruchamiane są narzędzia systemowe, a nie inne z PATH.
  Result := Exec(ExpandConstant('{cmd}'),
    '/C tasklist.exe /FI "IMAGENAME eq {#MyAppExeName}" /NH | find.exe /I "{#MyAppExeName}"',
    ExpandConstant('{sys}'), SW_HIDE, ewWaitUntilTerminated, ResultCode) and (ResultCode = 0);
end;

procedure WaitForAppExit(Attempts, DelayMs: Integer);
var
  I: Integer;
begin
  for I := 1 to Attempts do
  begin
    if not IsAppRunning then
      Break;
    Sleep(DelayMs);
  end;
end;

// Kończy procesy PresentMon uruchomione z folderu programu (mogły zostać po zamknięciu
// DynamicBar i blokują pliki). PresentMon innych aplikacji nie jest ruszany.
procedure StopBundledPresentMon;
var
  Locator, Service, Processes, Process: Variant;
  AppDir, ProcessPath: String;
  I, Stopped: Integer;
begin
  AppDir := Lowercase(AddBackslash(ExpandConstant('{app}')));
  Stopped := 0;
  try
    Locator := CreateOleObject('WbemScripting.SWbemLocator');
    Service := Locator.ConnectServer('.', 'root\CIMV2');
    Processes := Service.ExecQuery('SELECT * FROM Win32_Process WHERE Name LIKE ''PresentMon%''');
    for I := 0 to Processes.Count - 1 do
    begin
      Process := Processes.ItemIndex(I);
      // ścieżka jest pusta (Null) dla procesów, do których nie ma dostępu
      if not VarIsNull(Process.ExecutablePath) then
      begin
        ProcessPath := Process.ExecutablePath;
        if Pos(AppDir, Lowercase(ProcessPath)) = 1 then
        begin
          Process.Terminate();
          Stopped := Stopped + 1;
        end;
      end;
    end;
  except
    Log('Nie udało się sprawdzić procesów PresentMon: ' + GetExceptionMessage);
  end;
  // chwila na zwolnienie plików
  if Stopped > 0 then
    Sleep(500);
end;

// Zwraca True, gdy DynamicBar na pewno już nie działa.
// Celowo bez taskkill /T: instalator lub deinstalator uruchomiony z poziomu programu
// (aktualizacja, przycisk "Odinstaluj") jest jego procesem potomnym i zostałby zabity.
function StopApp: Boolean;
var
  ResultCode: Integer;
begin
  if IsAppRunning then
  begin
    // 1) łagodne zamknięcie - program może zdążyć zapisać stan
    Exec(ExpandConstant('{sys}\taskkill.exe'), '/IM {#MyAppExeName}', '',
      SW_HIDE, ewWaitUntilTerminated, ResultCode);
    WaitForAppExit(10, 300);

    // 2) wymuszenie (program w zasobniku bez okna zwykle nie reaguje na łagodną prośbę)
    if IsAppRunning then
    begin
      Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM {#MyAppExeName}', '',
        SW_HIDE, ewWaitUntilTerminated, ResultCode);
      WaitForAppExit(20, 250);
    end;
  end;
  StopBundledPresentMon;
  Result := not IsAppRunning;
end;

// Sprawdza autostart w rejestrze użytkownika, który uruchomił instalator. Przy podaniu
// hasła innego konta administratora HKCU instalatora to rejestr tamtego konta.
function DetectAutostart: Boolean;
var
  ResultCode: Integer;
begin
  if ExecAsOriginalUser(ExpandConstant('{sys}\reg.exe'),
    'query "HKCU\' + RunKey + '" /v {#MyAppName}', '',
    SW_HIDE, ewWaitUntilTerminated, ResultCode) then
    Result := ResultCode = 0
  else
    Result := RegValueExists(HKCU, RunKey, '{#MyAppName}');
end;

function AutostartAlreadySet: Boolean;
begin
  Result := AutostartWasSet;
end;

function AutostartNotSet: Boolean;
begin
  Result := not AutostartWasSet;
end;

function ShouldRelaunchSilently: Boolean;
begin
  Result := WizardSilent and WasRunning;
end;

function InitializeSetup: Boolean;
begin
  WasRunning := IsAppRunning;
  AutostartWasSet := DetectAutostart;
  Result := True;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  // aktualizacja: zakończ proces działający w tle (zasobnik), by pliki dało się nadpisać
  if IsAppRunning then
    WasRunning := True;
  if StopApp then
    Result := ''
  else
    Result := CustomMessage('CannotCloseApp');
end;

// Usuwa wpis autostartu (ten sam, który tworzy okno Ustawień): u bieżącego konta oraz
// u innych zalogowanych użytkowników, jeśli wskazuje na odinstalowywany program.
procedure RemoveAutostart;
var
  Users: TArrayOfString;
  Key, Command, ExePath: String;
  I: Integer;
begin
  RegDeleteValue(HKCU, RunKey, '{#MyAppName}');

  ExePath := Lowercase(ExpandConstant('{app}\{#MyAppExeName}'));
  if RegGetSubkeyNames(HKU, '', Users) then
    for I := 0 to GetArrayLength(Users) - 1 do
    begin
      Key := Users[I] + '\' + RunKey;
      if RegQueryStringValue(HKU, Key, '{#MyAppName}', Command) then
        if Pos(ExePath, Lowercase(Command)) > 0 then
          RegDeleteValue(HKU, Key, '{#MyAppName}');
    end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ConfigDir: String;
  CacheDir: String;
begin
  if CurUninstallStep = usUninstall then
  begin
    if not StopApp then
      Log('DynamicBar nadal działa - część plików może zostać usunięta dopiero po restarcie.');
    RemoveAutostart;
  end;

  if CurUninstallStep = usPostUninstall then
  begin
    ConfigDir := ExpandConstant('{userappdata}\{#MyAppName}');
    CacheDir := ExpandConstant('{localappdata}\{#MyAppName}');
    // dane użytkownika usuwamy tylko za zgodą (przycisk "Odinstaluj" w aplikacji mógł je już skasować);
    // aktualizacja NIGDY nie dotyka tych folderów, a cicha dezinstalacja ich zachowuje
    if (DirExists(ConfigDir) or DirExists(CacheDir)) and (not UninstallSilent) then
    begin
      if MsgBox(CustomMessage('AskDeleteSettings'),
        mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        if DirExists(ConfigDir) then
          DelTree(ConfigDir, True, True, True);
        if DirExists(CacheDir) then
          DelTree(CacheDir, True, True, True);
      end;
    end;
  end;
end;
