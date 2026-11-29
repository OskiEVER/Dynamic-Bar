# -*- mode: python ; coding: utf-8 -*-
# Budowanie:  python -m PyInstaller build.spec --noconfirm --clean
# Wynik:      dist\DynamicBar\DynamicBar.exe  (tryb onedir - wymagany przez setup.iss)
#
# Własne moduły są wykrywane automatycznie (pliki .py i pakiety obok tego pliku),
# a ich importy sprawdzane przed budowaniem. Brak wymaganej biblioteki przerywa
# budowanie, zamiast tworzyć exe, które nie działa.

import ast
import glob
import importlib.metadata
import importlib.util
import os
import sys

from PyInstaller.utils.hooks import (
    collect_data_files,
    collect_dynamic_libs,
    collect_submodules,
)

ROOT = os.path.abspath(SPECPATH)  # katalog, w którym leży build.spec
ENTRY_SCRIPT = "main.py"


def log(message):
    text = f"[build.spec] {message}"
    try:
        print(text, flush=True)
    except UnicodeEncodeError:
        # Wyjście przekierowane do pliku lub potoku w Windows bez polskiej strony
        # kodowej (np. cp1252, serwer CI) - polskie znaki nie mogą przerwać budowania.
        encoding = sys.stdout.encoding or "ascii"
        print(text.encode(encoding, "replace").decode(encoding), flush=True)


def in_root(*parts):
    return os.path.join(ROOT, *parts)


def has(name):
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:  # brak pakietu nadrzędnego, błąd DLL itp.
        return False


def safe(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except Exception as exc:
        log(f"pominięto {args}: {exc}")
        return []


hiddenimports = []
datas = []
binaries = []

# =====================================================================
# 1. Ikona programu
# =====================================================================
# Szukamy w katalogu głównym projektu, potem w assets\ (zachowana zgodność
# ze starą nazwą assets\DynamicBar.ico). Plik trafia też do paczki, żeby
# aplikacja mogła użyć go w oknach i w zasobniku systemowym.
ICON_CANDIDATES = [
    in_root("icon.ico"),
    in_root("assets", "icon.ico"),
    in_root("assets", "DynamicBar.ico"),
]
icon_arg = next((p for p in ICON_CANDIDATES if os.path.exists(p)), None)
if icon_arg:
    datas.append((icon_arg, "."))
    log(f"ikona: {icon_arg}")
else:
    log("UWAGA: nie znaleziono icon.ico - exe zostanie zbudowany bez ikony")

# PresentMon (opcjonalny) - źródło FPS w trybie gamingowym, gdy nie działa
# RivaTuner. Pobierz wersję konsolową (PresentMon-*-x64.exe) i połóż ją obok
# build.spec albo w folderze tools\. game_monitor.find_presentmon() szuka jej
# w folderze programu i w podfolderze "tools".
presentmon_files = sorted(
    path
    for folder in (ROOT, in_root("tools"))
    for path in glob.glob(os.path.join(glob.escape(folder), "PresentMon*.exe"))
)
if presentmon_files:
    datas += [(path, "tools") for path in presentmon_files]
    log("PresentMon: " + ", ".join(os.path.relpath(p, ROOT) for p in presentmon_files))
else:
    log(
        "UWAGA: brak PresentMon*.exe - licznik FPS zadziała tylko z RivaTuner "
        "Statistics Server (MSI Afterburner)"
    )

# =====================================================================
# 2. Własne moduły aplikacji (wykrywane automatycznie)
# =====================================================================
SKIP_DIRS = {
    "build", "dist", "output", "installer", "venv", ".venv", "env",
    "__pycache__", "site-packages", "tests", "test",
}
SKIP_FILES = {"setup.py", "conftest.py"}


def find_local_sources():
    """Zwraca {nazwa_modułu: ścieżka} dla plików .py i pakietów projektu."""
    found = {}
    for current, dirs, files in os.walk(ROOT):
        dirs[:] = [
            d for d in dirs
            if d.lower() not in SKIP_DIRS
            and not d.startswith(".")
            and not os.path.exists(os.path.join(current, d, "pyvenv.cfg"))
        ]
        relative = os.path.relpath(current, ROOT)
        package = [] if relative == "." else relative.split(os.sep)
        if not all(part.isidentifier() for part in package):
            dirs[:] = []
            continue
        for fname in sorted(files):
            stem, ext = os.path.splitext(fname)
            if ext not in (".py", ".pyw") or not stem.isidentifier():
                continue
            if fname.lower() in SKIP_FILES or stem.startswith("test_"):
                continue
            parts = package if stem == "__init__" else package + [stem]
            if parts:
                found[".".join(parts)] = os.path.join(current, fname)
    return found


LOCAL_SOURCES = find_local_sources()
LOCAL_TOP_LEVEL = {name.split(".")[0] for name in LOCAL_SOURCES}
ENTRY_NAME = os.path.splitext(ENTRY_SCRIPT)[0]

if ENTRY_NAME not in LOCAL_SOURCES:
    raise SystemExit(f"[build.spec] BŁĄD: brak pliku {ENTRY_SCRIPT} w {ROOT}")

local_modules = sorted(name for name in LOCAL_SOURCES if name != ENTRY_NAME)
hiddenimports += local_modules
log("moduły aplikacji: " + (", ".join(local_modules) or "(brak)"))

# Moduły, bez których aplikacja nie ma części funkcji. To tylko kontrola
# kompletności - jeśli któregoś nie ma w projekcie, dostaniesz ostrzeżenie.
EXPECTED_MODULES = [
    "config",
    "locales",
    "language_dialog",
    "update_checker",
    "widgets",
    "media_player",
    "sys_controls",
    "system_monitor",
    "settings_dialog",
    "clipboard_manager",
    "ai_assistant",
    "game_monitor",   # tryb gamingowy (FPS / CPS / TPS / GPU / RAM)
    "ui_adaptive",    # AdaptivePanel - bazowa klasa paneli schowka i Gemini
]
for mod in EXPECTED_MODULES:
    if mod not in LOCAL_TOP_LEVEL:
        log(f"UWAGA: nie znaleziono modułu {mod} w katalogu projektu")

# pliki tłumaczeń i inne dane w folderze locales (jeśli to folder)
if os.path.isdir(in_root("locales")):
    for current, _dirs, files in os.walk(in_root("locales")):
        for fname in files:
            if fname.endswith((".json", ".txt", ".po", ".mo", ".yaml", ".yml")):
                datas.append(
                    (os.path.join(current, fname), os.path.relpath(current, ROOT))
                )

# =====================================================================
# 3. Wymagane biblioteki zewnętrzne (patrz requirements.txt)
# =====================================================================
# moduł -> pakiet pip
REQUIRED = {
    "PySide6": "PySide6",
    "tzdata": "tzdata",
    "pycaw": "pycaw",
    "comtypes": "comtypes",
    "screen_brightness_control": "screen-brightness-control",
    "wmi": "wmi",
    "win32api": "pywin32",
    "psutil": "psutil",
    "pynvml": "nvidia-ml-py",
}

# media_player.py i inne moduły mogą ładować WinRT dynamicznie (importlib),
# czego PyInstaller nie widzi - dlatego lista jest jawna.
WINRT_NAMESPACES = [
    "windows.foundation",
    "windows.foundation.collections",
    "windows.applicationmodel",
    "windows.media.control",
    "windows.storage.streams",
    "windows.devices.radios",
    "windows.ui.notifications",
    "windows.ui.notifications.management",
]


def winrt_versions():
    """Zwraca {nazwa_pakietu: wersja} dla zainstalowanych pakietów winrt-*."""
    found = {}
    for dist in importlib.metadata.distributions():
        name = (dist.metadata["Name"] or "").lower().replace("_", "-")
        if name.startswith("winrt-"):
            # przy zdublowanych wpisach liczy się pierwszy na sys.path
            found.setdefault(name, dist.version)
    return found


# Pomieszane linie pakietów (np. winrt-runtime 3.x obok przestrzeni nazw 4.x)
# dają exe, które buduje się poprawnie, a psuje dopiero po uruchomieniu.
WINRT_INSTALLED = winrt_versions()
winrt_lines = {version.split(".")[0] for version in WINRT_INSTALLED.values()}
if len(winrt_lines) > 1:
    raise SystemExit(
        "[build.spec] BŁĄD: pomieszane wersje pakietów WinRT:\n"
        + "\n".join(f"  - {n} {v}" for n, v in sorted(WINRT_INSTALLED.items()))
        + "\nOdinstaluj wypisane pakiety (python -m pip uninstall ...), a potem uruchom:"
        + "\n  python -m pip install -r requirements.txt"
    )
if winrt_lines and winrt_lines != {"3"}:
    log(
        "UWAGA: zainstalowano pakiety WinRT w wersji "
        f"{', '.join(sorted(winrt_lines))}.x, a requirements.txt przewiduje 3.x"
    )

if has("winrt"):
    REQUIRED["winrt.system"] = "winrt-runtime"
    for namespace in WINRT_NAMESPACES:
        REQUIRED[f"winrt.{namespace}"] = "winrt-" + namespace.replace(".", "-")
elif not has("winsdk"):
    REQUIRED["winrt.system"] = "winrt-runtime"

# =====================================================================
# 4. Analiza importów we własnym kodzie
# =====================================================================
PIP_NAMES = {
    "PIL": "Pillow",
    "cv2": "opencv-python",
    "win32gui": "pywin32",
    "win32process": "pywin32",
    "win32pdh": "pywin32",
    "win32con": "pywin32",
    "win32com": "pywin32",
    "pythoncom": "pywin32",
    "pywintypes": "pywin32",
    "pynvml": "nvidia-ml-py",
    "screen_brightness_control": "screen-brightness-control",
}
# pakiety nadrzędne WinRT, z których importuje się całe przestrzenie nazw
WINRT_PARENTS = {
    "winrt.windows", "winrt.windows.devices", "winrt.windows.media",
    "winrt.windows.networking", "winrt.windows.storage", "winrt.windows.ui",
}
OPTIONAL_EXCEPTIONS = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}


def catches_import_error(node):
    for handler in node.handlers:
        if handler.type is None:
            return True
        types = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
        if any(getattr(t, "id", None) in OPTIONAL_EXCEPTIONS for t in types):
            return True
    return False


def iter_imports(node, optional=False):
    """Zwraca (nazwa_modułu, importowane_nazwy, czy_opcjonalny)."""
    if isinstance(node, ast.Import):
        for alias in node.names:
            yield alias.name, [], optional
    elif isinstance(node, ast.ImportFrom):
        if node.level == 0 and node.module:
            yield node.module, [a.name for a in node.names], optional
    elif isinstance(node, ast.Call) and node.args:
        func_name = getattr(node.func, "attr", getattr(node.func, "id", ""))
        first = node.args[0]
        if (
            func_name in ("import_module", "__import__")
            and isinstance(first, ast.Constant)
            and isinstance(first.value, str)
            and not first.value.startswith(".")
        ):
            yield first.value, [], optional

    if isinstance(node, ast.Try) and catches_import_error(node):
        optional = True
    for child in ast.iter_child_nodes(node):
        yield from iter_imports(child, optional)


def scan_local_imports():
    """Zwraca {moduł: {"optional": bool, "files": set()}}."""
    result = {}

    def add(name, optional, source):
        entry = result.setdefault(name, {"optional": True, "files": set()})
        entry["optional"] = entry["optional"] and optional
        entry["files"].add(os.path.relpath(source, ROOT))

    for source in LOCAL_SOURCES.values():
        with open(source, "r", encoding="utf-8-sig") as handle:
            tree = ast.parse(handle.read(), filename=source)
        for module, names, optional in iter_imports(tree):
            # "from winrt.windows.devices import radios" wymaga tylko pakietu
            # podmodułu - sam "winrt.windows.devices" nie jest osobną zależnością
            only_submodules = module in WINRT_PARENTS and names and all(
                name.islower() for name in names
            )
            if not only_submodules:
                add(module, optional, source)
            # np. "from winrt.windows.devices import radios"
            if module == "winrt" or module.startswith("winrt."):
                for name in names:
                    full = f"{module}.{name}"
                    # małe litery = podmoduł (klasy WinRT zaczynają się wielką)
                    if name.islower() and (has(full) or module in WINRT_PARENTS):
                        add(full, optional, source)
    return result


imports = scan_local_imports()
missing = {}  # moduł -> (pakiet pip, pliki)

for module, info in sorted(imports.items()):
    top = module.split(".")[0]
    if top in LOCAL_TOP_LEVEL or top in sys.stdlib_module_names:
        if has(module):
            hiddenimports.append(module)
        continue
    target = module if top in ("winrt", "winsdk", "win32com", "PySide6") else top
    if has(target):
        hiddenimports.append(module if has(module) else target)
        continue
    # "winsdk" to zapasowy wariant importu; przy zainstalowanym winrt nie jest
    # potrzebny (i nie należy go doinstalowywać), więc bez ostrzeżenia
    if top == "winsdk" and info["optional"] and has("winrt"):
        continue
    pip_name = target.replace(".", "-") if top == "winrt" else PIP_NAMES.get(top, top)
    if info["optional"]:
        log(
            f"UWAGA: opcjonalny import '{target}' ({', '.join(sorted(info['files']))}) "
            f"niedostępny - pakiet pip: {pip_name}"
        )
    else:
        missing[target] = (pip_name, ", ".join(sorted(info["files"])))

for module, pip_name in REQUIRED.items():
    if not has(module):
        missing.setdefault(module, (pip_name, "wymagany przez build.spec"))

if missing:
    lines = [f"  - {mod}  (pip: {pip}; {where})" for mod, (pip, where) in sorted(missing.items())]
    raise SystemExit(
        "[build.spec] BŁĄD: brakuje bibliotek:\n" + "\n".join(lines)
        + "\nUruchom: python -m pip install -r requirements.txt"
        + "\n(tym samym Pythonem, którym budujesz program)"
    )

hiddenimports += [m for m in REQUIRED if has(m)]

# =====================================================================
# 5. Biblioteki wymagające dodatkowego zbierania
# =====================================================================
# WinRT: moduły rozszerzeń i DLL
if has("winrt"):
    hiddenimports += safe(collect_submodules, "winrt")
    binaries += safe(collect_dynamic_libs, "winrt")

# alternatywnie, gdyby ktoś używał winsdk zamiast winrt
if has("winsdk"):
    hiddenimports += safe(collect_submodules, "winsdk")
    binaries += safe(collect_dynamic_libs, "winsdk")


def runtime_only(name):
    """Pomija testy i kod dla innych systemów niż Windows."""
    parts = name.split(".")
    return not any(p in ("test", "tests", "linux") for p in parts)


# dźwięk (pycaw + comtypes), jasność, monitoring zasobów
for pkg in ("pycaw", "comtypes", "screen_brightness_control"):
    if has(pkg):
        hiddenimports += safe(collect_submodules, pkg, filter=runtime_only)

hiddenimports += [
    # monitoring zasobów
    "psutil",
    "pynvml",
    # pywin32 / WMI
    "wmi",
    "win32api",
    "win32con",
    "win32gui",
    "win32process",
    "win32pdh",
    "win32com",
    "win32com.client",
    "pythoncom",
    "pywintypes",
    # biblioteka standardowa
    "ctypes.wintypes",
    "winreg",
    "sqlite3",
    "zoneinfo",
    # update_checker: zapytania HTTPS
    "ssl",
    "urllib.request",
    "urllib.error",
    "urllib.parse",
    "http.client",
    "json",
    "webbrowser",
]

# certifi / requests - tylko jeśli są zainstalowane
for pkg in ("certifi", "requests"):
    if has(pkg):
        hiddenimports += safe(collect_submodules, pkg)
        datas += safe(collect_data_files, pkg)

# strefy czasowe (settings_dialog używa available_timezones)
datas += safe(collect_data_files, "tzdata")
hiddenimports += safe(collect_submodules, "tzdata")

# =====================================================================
# 6. Budowanie
# =====================================================================
EXCLUDES = ["tkinter", "matplotlib", "numpy", "pandas", "PyQt5", "PyQt6", "unittest", "pydoc"]
# nie wykluczamy niczego, co kod aplikacji faktycznie importuje
used_top_level = {name.split(".")[0] for name in imports}
excludes = [name for name in EXCLUDES if name not in used_top_level]

a = Analysis(
    [in_root(ENTRY_SCRIPT)],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=sorted(set(hiddenimports)),
    hookspath=[],
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DynamicBar",
    debug=False,
    strip=False,
    upx=False,          # UPX zwiększa liczbę fałszywych alarmów antywirusów
    console=False,      # aplikacja okienkowa (do debugowania ustaw True)
    icon=icon_arg,      # ikona pliku DynamicBar.exe
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="DynamicBar",
)
