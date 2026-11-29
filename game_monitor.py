"""Tryb gamingowy DynamicBar: wykrywanie gry i odczyt statystyk (Windows).

Moduł nie importuje main.py ani widgets.py. Cała praca odbywa się w wątku
GameMonitor (QThread), więc interfejs nigdy nie czeka na system.

Wykrywanie gry (okno na pierwszym planie), w tej kolejności:
  1. lista ignorowanych użytkownika (config["gaming_ignored_games"]) -> nie gra,
  2. lista własnych gier użytkownika (config["gaming_extra_games"]) -> gra,
  3. programy, które na pewno nie są grami (przeglądarki, launchery...),
  4. znane pliki .exe gier oraz Minecraft Java (javaw.exe + tytuł okna),
  5. duże okno programu z folderu biblioteki gier (Steam, Epic, Riot, GOG...),
     z klasą okna silnika (Unreal, Unity, Source...) albo uznanego za grę
     przez Windows (rejestr GameConfigStore - tylko na pełnym ekranie),
  6. pełny ekran + wysokie obciążenie GPU (silnik 3D) przez ten proces.

Źródła statystyk (bez wstrzykiwania czegokolwiek do gry):
  FPS - pamięć współdzielona RivaTuner Statistics Server (MSI Afterburner),
        a gdy jej brak: PresentMon*.exe leżący obok programu (zwykle wymaga
        uprawnień administratora). Bez żadnego z nich FPS to "—".
  CPS - kliknięcia lewym i prawym przyciskiem myszy z ostatniej sekundy.
  TPS - plik %APPDATA%\\DynamicBar\\tps.txt (jedna liczba, odświeżana przez
        moda / skrypt) albo odpowiedź na komendę /tps w logu Minecrafta.
  GPU - liczniki wydajności Windows "GPU Engine" (jak Menedżer zadań).
  RAM - GlobalMemoryStatusEx.

Poza Windows monitor działa "na pusto" (nie wykrywa gier).
"""

import os
import re
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QThread, Signal

import config

METRICS = ("fps", "cps", "tps", "gpu", "ram")

LOOP_INTERVAL = 0.1             # s - takt pętli wątku
DETECT_INTERVAL = 0.75          # s - jak często sprawdzać okno na pierwszym planie
SAMPLE_INTERVAL = 0.5           # s - jak często wysyłać statystyki
CONFIRM_READINGS = 2            # tyle kolejnych odczytów potwierdza nową grę
FOCUS_GRACE_SECONDS = 3.0       # tyle po Alt+Tab pasek jeszcze pokazuje wskaźniki
GPU_GAME_THRESHOLD = 40.0       # % silnika 3D: pełny ekran + tyle = gra
MIN_GAME_COVERAGE = 0.30        # okno musi zająć tyle monitora (pomija splashe)
REGISTRY_REFRESH_SECONDS = 60.0

# Zwracane przez detekcję, gdy na pierwszym planie jest okno samego DynamicBar.
OWN_WINDOW = object()

# --------------------------------------------------------------------------
# Listy rozpoznawania
# --------------------------------------------------------------------------
KNOWN_GAMES = {
    "cs2.exe": "Counter-Strike 2",
    "csgo.exe": "CS:GO",
    "valorant-win64-shipping.exe": "VALORANT",
    "league of legends.exe": "League of Legends",
    "fortniteclient-win64-shipping.exe": "Fortnite",
    "dota2.exe": "Dota 2",
    "r5apex.exe": "Apex Legends",
    "r5apex_dx12.exe": "Apex Legends",
    "rocketleague.exe": "Rocket League",
    "overwatch.exe": "Overwatch",
    "robloxplayerbeta.exe": "Roblox",
    "minecraft.windows.exe": "Minecraft",
    "gta5.exe": "GTA V",
    "gta5_enhanced.exe": "GTA V",
    "rdr2.exe": "Red Dead Redemption 2",
    "tslgame.exe": "PUBG",
    "cod.exe": "Call of Duty",
    "escapefromtarkov.exe": "Escape from Tarkov",
    "rustclient.exe": "Rust",
    "eldenring.exe": "Elden Ring",
    "witcher3.exe": "The Witcher 3",
    "cyberpunk2077.exe": "Cyberpunk 2077",
    "osu!.exe": "osu!",
    "terraria.exe": "Terraria",
    "wow.exe": "World of Warcraft",
    "genshinimpact.exe": "Genshin Impact",
}

NON_GAMES = frozenset({
    # powłoka Windows
    "explorer.exe", "dwm.exe", "taskmgr.exe", "searchhost.exe", "searchapp.exe",
    "shellexperiencehost.exe", "startmenuexperiencehost.exe", "lockapp.exe",
    "applicationframehost.exe", "systemsettings.exe", "textinputhost.exe",
    # przeglądarki i multimedia
    "chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe",
    "vivaldi.exe", "iexplore.exe", "msedgewebview2.exe", "vlc.exe", "mpv.exe",
    "mpc-hc.exe", "mpc-hc64.exe", "mpc-be64.exe", "potplayermini64.exe",
    "wmplayer.exe", "microsoft.media.player.exe", "video.ui.exe",
    "spotify.exe", "photos.exe",
    # komunikatory, biuro, narzędzia twórcze
    "discord.exe", "teams.exe", "ms-teams.exe", "zoom.exe", "slack.exe",
    "obs64.exe", "obs32.exe", "powerpnt.exe", "winword.exe", "excel.exe",
    "acrobat.exe", "acrord32.exe", "code.exe", "devenv.exe", "pycharm64.exe",
    "idea64.exe", "blender.exe", "photoshop.exe", "afterfx.exe",
    "adobe premiere pro.exe", "resolve.exe", "unity.exe", "unity hub.exe",
    "unrealeditor.exe", "ue4editor.exe",
    # launchery i dodatki do gier
    "steam.exe", "steamwebhelper.exe", "epicgameslauncher.exe",
    "epicwebhelper.exe", "riotclientservices.exe", "riotclientux.exe",
    "riot client.exe", "leagueclient.exe", "leagueclientux.exe",
    "leagueclientuxrender.exe", "battle.net.exe", "galaxyclient.exe",
    "eadesktop.exe", "origin.exe", "upc.exe", "ubisoftconnect.exe",
    "xboxpcapp.exe", "minecraftlauncher.exe", "wallpaper32.exe",
    "wallpaper64.exe", "soundpad.exe", "msiafterburner.exe", "rtss.exe",
})

# fragmenty nazw programów pomocniczych (launchery, zgłaszanie awarii)
HELPER_NAME_PARTS = ("launcher", "crashreport", "crashpad", "crashhandler", "setup", "unins")

GAME_PATH_MARKERS = (
    "\\steamapps\\common\\",
    "\\epic games\\",
    "\\riot games\\",
    "\\xboxgames\\",
    "\\gog games\\",
    "\\gog galaxy\\games\\",
    "\\ea games\\",
    "\\origin games\\",
    "\\ubisoft game launcher\\games\\",
    "\\rockstar games\\",
)

ENGINE_WINDOW_CLASSES = frozenset({
    "UnrealWindow",   # Unreal Engine
    "UnityWndClass",  # Unity
    "Valve001",       # Source / Source 2
    "grcWindow",      # RAGE (GTA, RDR)
    "CryENGINE",
})

MINECRAFT_TITLES = ("minecraft", "lunar client", "badlion", "feather client")

SHELL_WINDOW_CLASSES = frozenset({
    "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
    "XamlExplorerHostIslandWindow", "SearchApp", "StartMenuExperienceHost",
    "ForegroundStaging", "MultitaskingViewFrame", "TaskSwitcherWnd",
    "TaskListThumbnailWnd",
})


# --------------------------------------------------------------------------
# Wykrywanie gry (logika niezależna od systemu)
# --------------------------------------------------------------------------
def exe_basename(path):
    return str(path or "").replace("/", "\\").rsplit("\\", 1)[-1].lower()


def normalize_path(path):
    return str(path or "").replace("/", "\\").lower()


@dataclass(frozen=True)
class WindowInfo:
    pid: int
    exe_path: str = ""
    title: str = ""
    class_name: str = ""
    fullscreen: bool = False
    coverage: float = 0.0  # część monitora zajęta przez okno (0..1)

    @property
    def exe_name(self):
        return exe_basename(self.exe_path)


@dataclass(frozen=True)
class GameInfo:
    pid: int
    exe_name: str
    name: str
    reason: str  # "user" / "known" / "minecraft" / "library" / "engine" / "registry" / "gpu"

    @property
    def is_minecraft(self):
        return self.reason == "minecraft" or self.exe_name == "minecraft.windows.exe"


def parse_process_list(text):
    """"gra.exe, Inna Gra; trzecia" -> {"gra.exe", "inna gra.exe", "trzecia.exe"}."""
    names = set()
    for part in re.split(r"[,;\n]", str(text or "")):
        name = exe_basename(part.strip().strip('"'))
        if name:
            names.add(name if name.endswith(".exe") else name + ".exe")
    return frozenset(names)


def classify_window(window, extra=frozenset(), ignored=frozenset(),
                    registry_paths=frozenset(), gpu_percent=None):
    """Zwraca powód uznania okna za grę (str) albo None."""
    name = window.exe_name
    if window.class_name in SHELL_WINDOW_CLASSES or name in ignored:
        return None
    if name and name in extra:
        return "user"
    if name in NON_GAMES:
        return None
    if name in KNOWN_GAMES:
        return "known"
    if name in ("javaw.exe", "java.exe"):
        if window.title.strip().lower().startswith(MINECRAFT_TITLES):
            return "minecraft"
    if any(part in name for part in HELPER_NAME_PARTS):
        return None

    if window.fullscreen or window.coverage >= MIN_GAME_COVERAGE:
        path = normalize_path(window.exe_path)
        if path and any(marker in path for marker in GAME_PATH_MARKERS):
            return "library"
        if window.class_name in ENGINE_WINDOW_CLASSES:
            return "engine"
        if window.fullscreen and path and path in registry_paths:
            return "registry"

    if window.fullscreen and gpu_percent is not None and gpu_percent >= GPU_GAME_THRESHOLD:
        return "gpu"
    return None


def make_game_info(window, reason):
    name = KNOWN_GAMES.get(window.exe_name)
    if not name:
        if reason == "minecraft":
            name = "Minecraft"
        else:
            stem = window.exe_name[:-4] if window.exe_name.endswith(".exe") else window.exe_name
            name = window.title.strip() or stem or "?"
    return GameInfo(window.pid, window.exe_name, name, reason)


class GameTracker:
    """Wygładza odczyty detekcji: nowa gra wymaga potwierdzenia, a chwilowe
    przełączenie okna (Alt+Tab) nie chowa od razu wskaźników. Zamknięcie
    procesu gry kończy tryb natychmiast."""

    def __init__(self, grace=FOCUS_GRACE_SECONDS, confirm=CONFIRM_READINGS):
        self.grace = grace
        self.confirm = confirm
        self.current = None
        self._pending_pid = None
        self._pending_count = 0
        self._last_seen = 0.0

    def update(self, now, observed, is_alive=lambda pid: True):
        """observed: GameInfo, None (to nie gra) albo OWN_WINDOW. Zwraca bieżącą grę."""
        if self.current is not None and not is_alive(self.current.pid):
            self.current = None

        if observed is OWN_WINDOW:  # klikanie w pasek / ustawienia niczego nie zmienia
            self._last_seen = now
        elif observed is None:
            self._pending_pid, self._pending_count = None, 0
            if self.current is not None and now - self._last_seen >= self.grace:
                self.current = None
        elif self.current is not None and observed.pid == self.current.pid:
            self._pending_pid, self._pending_count = None, 0
            self._last_seen = now
        else:
            if observed.pid == self._pending_pid:
                self._pending_count += 1
            else:
                self._pending_pid, self._pending_count = observed.pid, 1
            if self._pending_count >= self.confirm:
                self.current = observed
                self._pending_pid, self._pending_count = None, 0
                self._last_seen = now
            elif self.current is not None and now - self._last_seen >= self.grace:
                self.current = None
        return self.current


# --------------------------------------------------------------------------
# Win32 (ctypes)
# --------------------------------------------------------------------------
_api = None
_api_checked = False


def _load_api():
    """Leniwie ładuje funkcje Win32; None poza Windows albo przy błędzie."""
    global _api, _api_checked
    if _api_checked:
        return _api
    if sys.platform != "win32":
        _api_checked = True
        return None
    try:
        import ctypes
        from ctypes import wintypes as w
        from types import SimpleNamespace

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", w.DWORD), ("rcMonitor", w.RECT),
                        ("rcWork", w.RECT), ("dwFlags", w.DWORD)]

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength", w.DWORD), ("dwMemoryLoad", w.DWORD)] + [
                (field, ctypes.c_ulonglong) for field in (
                    "ullTotalPhys", "ullAvailPhys", "ullTotalPageFile",
                    "ullAvailPageFile", "ullTotalVirtual", "ullAvailVirtual",
                    "ullAvailExtendedVirtual")
            ]

        def bind(dll, name, restype, *argtypes):
            function = getattr(dll, name)
            function.restype = restype
            function.argtypes = list(argtypes)

        bind(user32, "GetForegroundWindow", w.HWND)
        bind(user32, "IsWindowVisible", w.BOOL, w.HWND)
        bind(user32, "IsIconic", w.BOOL, w.HWND)
        bind(user32, "GetWindowRect", w.BOOL, w.HWND, ctypes.POINTER(w.RECT))
        bind(user32, "GetWindowThreadProcessId", w.DWORD, w.HWND, ctypes.POINTER(w.DWORD))
        bind(user32, "GetClassNameW", ctypes.c_int, w.HWND, w.LPWSTR, ctypes.c_int)
        bind(user32, "GetWindowTextW", ctypes.c_int, w.HWND, w.LPWSTR, ctypes.c_int)
        bind(user32, "GetWindowLongW", ctypes.c_long, w.HWND, ctypes.c_int)
        bind(user32, "MonitorFromWindow", ctypes.c_void_p, w.HWND, w.DWORD)
        bind(user32, "GetMonitorInfoW", w.BOOL, ctypes.c_void_p, ctypes.POINTER(MONITORINFO))
        bind(user32, "GetAsyncKeyState", ctypes.c_short, ctypes.c_int)
        bind(user32, "SetWindowPos", w.BOOL, w.HWND, w.HWND, ctypes.c_int,
             ctypes.c_int, ctypes.c_int, ctypes.c_int, w.UINT)
        bind(kernel32, "OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
        bind(kernel32, "CloseHandle", w.BOOL, w.HANDLE)
        bind(kernel32, "GetExitCodeProcess", w.BOOL, w.HANDLE, ctypes.POINTER(w.DWORD))
        bind(kernel32, "QueryFullProcessImageNameW", w.BOOL, w.HANDLE, w.DWORD,
             w.LPWSTR, ctypes.POINTER(w.DWORD))
        bind(kernel32, "GlobalMemoryStatusEx", w.BOOL, ctypes.POINTER(MEMORYSTATUSEX))
        bind(kernel32, "OpenFileMappingW", w.HANDLE, w.DWORD, w.BOOL, w.LPCWSTR)
        bind(kernel32, "MapViewOfFile", ctypes.c_void_p, w.HANDLE, w.DWORD, w.DWORD,
             w.DWORD, ctypes.c_size_t)
        bind(kernel32, "UnmapViewOfFile", w.BOOL, ctypes.c_void_p)

        _api = SimpleNamespace(
            ctypes=ctypes, w=w, user32=user32, kernel32=kernel32,
            MONITORINFO=MONITORINFO, MEMORYSTATUSEX=MEMORYSTATUSEX,
        )
    except Exception:
        _api = None
    _api_checked = True
    return _api


def raise_window_topmost(hwnd):
    """Przywraca oknu pozycję „zawsze na wierzchu" bez zabierania fokusu grze."""
    api = _load_api()
    if api is not None:
        # HWND_TOPMOST = -1; SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
        api.user32.SetWindowPos(hwnd, api.w.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)


def process_path(api, pid):
    handle = api.kernel32.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
    if not handle:
        return ""
    try:
        buffer = api.ctypes.create_unicode_buffer(1024)
        size = api.w.DWORD(len(buffer))
        if api.kernel32.QueryFullProcessImageNameW(handle, 0, buffer, api.ctypes.byref(size)):
            return buffer.value
        return ""
    finally:
        api.kernel32.CloseHandle(handle)


def process_alive(api, pid):
    handle = api.kernel32.OpenProcess(0x1000, False, pid)
    if not handle:
        # ERROR_ACCESS_DENIED (5): proces istnieje, ale jest chroniony
        return api.ctypes.get_last_error() == 5
    try:
        code = api.w.DWORD(0)
        if not api.kernel32.GetExitCodeProcess(handle, api.ctypes.byref(code)):
            return True
        return code.value == 259  # STILL_ACTIVE
    finally:
        api.kernel32.CloseHandle(handle)


def read_foreground_window(api, own_pid):
    """WindowInfo okna na pierwszym planie, OWN_WINDOW albo None."""
    ctypes, w, user32 = api.ctypes, api.w, api.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = w.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == own_pid:
        return OWN_WINDOW
    if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
        return None

    class_name = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, class_name, 256)
    title = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, title, 256)

    fullscreen, coverage = False, 0.0
    rect = w.RECT()
    monitor = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    info = api.MONITORINFO()
    info.cbSize = ctypes.sizeof(info)
    if (monitor and user32.GetWindowRect(hwnd, ctypes.byref(rect))
            and user32.GetMonitorInfoW(monitor, ctypes.byref(info))):
        mon = info.rcMonitor
        area = max(1, (mon.right - mon.left) * (mon.bottom - mon.top))
        overlap_w = max(0, min(rect.right, mon.right) - max(rect.left, mon.left))
        overlap_h = max(0, min(rect.bottom, mon.bottom) - max(rect.top, mon.top))
        coverage = overlap_w * overlap_h / area
        covers = (rect.left <= mon.left and rect.top <= mon.top
                  and rect.right >= mon.right and rect.bottom >= mon.bottom)
        exact = (rect.left, rect.top, rect.right, rect.bottom) == (
            mon.left, mon.top, mon.right, mon.bottom)
        style = user32.GetWindowLongW(hwnd, -16) & 0xFFFFFFFF  # GWL_STYLE
        has_caption = (style & 0x00C00000) == 0x00C00000      # WS_CAPTION
        fullscreen = covers and (exact or not has_caption)

    return WindowInfo(
        pid=pid.value,
        exe_path=process_path(api, pid.value),
        title=title.value,
        class_name=class_name.value,
        fullscreen=fullscreen,
        coverage=coverage,
    )


def read_registry_games():
    """Ścieżki .exe, które Windows (Xbox Game Bar) zapamiętał jako gry."""
    paths = set()
    if sys.platform != "win32":
        return frozenset()
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"System\GameConfigStore\Children") as root:
            for index in range(winreg.QueryInfoKey(root)[0]):
                try:
                    with winreg.OpenKey(root, winreg.EnumKey(root, index)) as child:
                        value = winreg.QueryValueEx(child, "MatchedExeFullPath")[0]
                        paths.add(normalize_path(value))
                except OSError:
                    continue
    except OSError:
        pass
    return frozenset(paths)


def read_ram():
    """(procent, użyte GB, całkowite GB) albo None."""
    api = _load_api()
    if api is None:
        return None
    status = api.MEMORYSTATUSEX()
    status.dwLength = api.ctypes.sizeof(status)
    if not api.kernel32.GlobalMemoryStatusEx(api.ctypes.byref(status)):
        return None
    gib = 1024 ** 3
    used = status.ullTotalPhys - status.ullAvailPhys
    percent = 100.0 * used / max(1, status.ullTotalPhys)
    return percent, used / gib, status.ullTotalPhys / gib


# --------------------------------------------------------------------------
# GPU - liczniki wydajności Windows (PDH), każda marka karty
# --------------------------------------------------------------------------
_GPU_INSTANCE = re.compile(r"^pid_(\d+)_(.*engtype_(.+))$", re.IGNORECASE)


def aggregate_gpu(items):
    """items: [(nazwa_instancji, procent)]. Zwraca (obciążenie GPU, {pid: % 3D}).

    Jak Menedżer zadań: procesy sumują się w obrębie silnika, a wynikiem jest
    najbardziej obciążony silnik."""
    engines, per_process = {}, {}
    for name, value in items:
        match = _GPU_INSTANCE.match(name)
        if not match:
            continue
        pid, engine, kind = int(match.group(1)), match.group(2).lower(), match.group(3).lower()
        engines[engine] = engines.get(engine, 0.0) + value
        if kind == "3d":
            per_process[pid] = max(per_process.get(pid, 0.0), value)
    total = min(100.0, max(engines.values())) if engines else None
    return total, per_process


class GpuSampler:
    MAX_GAP = 5.0   # s - po dłuższej przerwie licznik trzeba „rozgrzać" od nowa
    MIN_GAP = 0.4   # s - częściej zwracamy poprzedni wynik

    def __init__(self):
        self._pdh = None
        self._query = None
        self._counter = None
        self._failed = False
        self._last_time = 0.0
        self._last = (None, {})

    def _open(self):
        if self._query is not None:
            return True
        api = _load_api()
        if api is None or self._failed:
            return False
        try:
            ctypes, w = api.ctypes, api.w
            pdh = ctypes.WinDLL("pdh")
            handle = ctypes.c_void_p
            pdh.PdhOpenQueryW.argtypes = [w.LPCWSTR, ctypes.c_size_t, ctypes.POINTER(handle)]
            pdh.PdhAddEnglishCounterW.argtypes = [
                handle, w.LPCWSTR, ctypes.c_size_t, ctypes.POINTER(handle)]
            pdh.PdhCollectQueryData.argtypes = [handle]
            pdh.PdhGetFormattedCounterArrayW.argtypes = [
                handle, w.DWORD, ctypes.POINTER(w.DWORD), ctypes.POINTER(w.DWORD),
                ctypes.c_void_p]
            pdh.PdhCloseQuery.argtypes = [handle]
            for name in ("PdhOpenQueryW", "PdhAddEnglishCounterW", "PdhCollectQueryData",
                         "PdhGetFormattedCounterArrayW", "PdhCloseQuery"):
                getattr(pdh, name).restype = w.DWORD

            class Value(ctypes.Structure):
                _fields_ = [("CStatus", w.DWORD), ("doubleValue", ctypes.c_double)]

            class Item(ctypes.Structure):
                _fields_ = [("szName", w.LPWSTR), ("FmtValue", Value)]

            query, counter = handle(), handle()
            if pdh.PdhOpenQueryW(None, 0, ctypes.byref(query)) != 0:
                raise OSError("PdhOpenQueryW")
            # "English" - nazwy liczników nie zależą od języka Windows
            if pdh.PdhAddEnglishCounterW(
                    query, r"\GPU Engine(*)\Utilization Percentage", 0,
                    ctypes.byref(counter)) != 0:
                pdh.PdhCloseQuery(query)
                raise OSError("PdhAddEnglishCounterW")
            self._pdh, self._query, self._counter = pdh, query, counter
            self._item_type = Item
            return True
        except Exception:
            self._failed = True
            return False

    def read(self):
        """(procent GPU albo None, {pid: % 3D})."""
        now = time.monotonic()
        if self._query is not None and now - self._last_time < self.MIN_GAP:
            return self._last
        if not self._open():
            return None, {}
        stale = now - self._last_time > self.MAX_GAP
        self._last_time = now
        if self._pdh.PdhCollectQueryData(self._query) != 0 or stale:
            self._last = (None, {})  # liczniki procentowe wymagają dwóch próbek
            return self._last
        self._last = aggregate_gpu(self._read_items())
        return self._last

    def _read_items(self):
        api = _load_api()
        ctypes, w = api.ctypes, api.w
        size, count = w.DWORD(0), w.DWORD(0)
        fmt = 0x00000200  # PDH_FMT_DOUBLE
        status = self._pdh.PdhGetFormattedCounterArrayW(
            self._counter, fmt, ctypes.byref(size), ctypes.byref(count), None)
        if status != 0x800007D2 or not size.value:  # PDH_MORE_DATA
            return []
        buffer = ctypes.create_string_buffer(size.value)
        if self._pdh.PdhGetFormattedCounterArrayW(
                self._counter, fmt, ctypes.byref(size), ctypes.byref(count), buffer) != 0:
            return []
        items = ctypes.cast(buffer, ctypes.POINTER(self._item_type))
        result = []
        for index in range(count.value):
            item = items[index]
            if item.FmtValue.CStatus in (0, 1):  # poprawne dane
                result.append((item.szName, item.FmtValue.doubleValue))
        return result

    def close(self):
        if self._query is not None:
            self._pdh.PdhCloseQuery(self._query)
            self._query = None


# --------------------------------------------------------------------------
# FPS - RivaTuner Statistics Server
# --------------------------------------------------------------------------
RTSS_SIGNATURE = 0x52545353  # 'RTSS'


def parse_rtss(read, pid):
    """(FPS, koniec okna pomiarowego) procesu `pid` z pamięci RTSS albo None.

    read(offset, size) -> bytes."""
    def dword(offset):
        return int.from_bytes(read(offset, 4), "little")

    if dword(0) != RTSS_SIGNATURE or dword(4) < 0x00020000:
        return None
    entry_size, array_offset, count = dword(8), dword(12), dword(16)
    if entry_size < 284 or count > 1024:
        return None
    for index in range(count):
        base = array_offset + index * entry_size
        if dword(base) != pid:
            continue
        # za nazwą (MAX_PATH = 260) leżą: flagi, time0, time1, liczba klatek
        time0, time1, frames = dword(base + 268), dword(base + 272), dword(base + 276)
        if time1 > time0 and frames:
            return 1000.0 * frames / (time1 - time0), time1
    return None


class RtssReader:
    STALE_SECONDS = 2.0  # okno pomiarowe stoi w miejscu -> gra nie rysuje klatek

    def __init__(self):
        self._key = None
        self._changed = 0.0

    def fps(self, pid, now):
        sample = self._read(pid)
        if sample is None:
            return None
        value, window_end = sample
        if (pid, window_end) != self._key:
            self._key, self._changed = (pid, window_end), now
        return value if now - self._changed <= self.STALE_SECONDS else None

    @staticmethod
    def _read(pid):
        api = _load_api()
        if api is None:
            return None
        handle = api.kernel32.OpenFileMappingW(0x0004, False, "RTSSSharedMemoryV2")  # READ
        if not handle:
            return None  # RTSS nie działa
        try:
            view = api.kernel32.MapViewOfFile(handle, 0x0004, 0, 0, 0)
            if not view:
                return None
            try:
                return parse_rtss(
                    lambda offset, size: api.ctypes.string_at(view + offset, size), pid)
            finally:
                api.kernel32.UnmapViewOfFile(view)
        finally:
            api.kernel32.CloseHandle(handle)


# --------------------------------------------------------------------------
# FPS - PresentMon (konsolowy)
# --------------------------------------------------------------------------
class PresentFrames:
    """Liczy FPS z linii CSV PresentMon (wersje 1.x i 2.x)."""

    WINDOW = 2.0  # s (wyjście PresentMon przychodzi paczkami)
    FRAME_COLUMNS = ("msbetweenpresents", "frametime")

    def __init__(self):
        self._columns = None
        self._frames = deque(maxlen=4000)  # (czas, swapchain, ms)
        self._lock = threading.Lock()

    def feed(self, line, now):
        parts = line.strip().split(",")
        lowered = [part.strip().lower() for part in parts]
        if "processid" in lowered:  # nagłówek
            frame = next((lowered.index(c) for c in self.FRAME_COLUMNS if c in lowered), None)
            if frame is not None:
                chain = lowered.index("swapchainaddress") if "swapchainaddress" in lowered else None
                self._columns = (frame, chain)
            return
        if self._columns is None:
            return
        frame, chain = self._columns
        try:
            milliseconds = float(parts[frame])
        except (ValueError, IndexError):
            return
        if not 0.0 < milliseconds < 10000.0:
            return
        key = parts[chain] if chain is not None and chain < len(parts) else ""
        with self._lock:
            self._frames.append((now, key, milliseconds))

    def fps(self, now):
        with self._lock:
            while self._frames and now - self._frames[0][0] > self.WINDOW:
                self._frames.popleft()
            chains = {}
            for _, key, milliseconds in self._frames:
                chains.setdefault(key, []).append(milliseconds)
        if not chains:
            return None
        main_chain = max(chains.values(), key=len)  # okno gry rysuje najwięcej klatek
        return 1000.0 * len(main_chain) / sum(main_chain)


def find_presentmon():
    """Szuka PresentMon*.exe tylko w folderze programu (i podfolderze "tools").
    Celowo nie w AppData ani PATH: program uruchomiony jako administrator nie
    powinien startować plików z miejsc zapisywalnych bez uprawnień."""
    roots = []
    if getattr(sys, "frozen", False):
        roots.append(Path(sys.executable).parent)
        if hasattr(sys, "_MEIPASS"):
            roots.append(Path(sys._MEIPASS))
    else:
        roots.append(Path(__file__).resolve().parent)
    for root in roots:
        for folder in (root, root / "tools"):
            found = sorted(folder.glob("PresentMon*.exe"))
            if found:
                return found[-1]
    return None


class PresentMonReader:
    SESSION = "DynamicBarFPS"
    NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW

    def __init__(self):
        self._process = None
        self._frames = None
        self._executable = None
        self._pid = None

    def fps(self, pid, now):
        if sys.platform != "win32":
            return None
        if pid != self._pid:
            self.stop()
            self._start(pid)
        return self._frames.fps(now) if self._frames else None

    def _start(self, pid):
        # próbujemy raz na grę - np. brak uprawnień nie powoduje pętli restartów
        self._pid = pid
        self._executable = find_presentmon()
        if self._executable is None:
            return
        command = [
            str(self._executable), "--process_id", str(pid), "--output_stdout",
            "--no_console_stats", "--session_name", self.SESSION,
            "--stop_existing_session", "--terminate_on_proc_exit",
        ]
        try:
            self._process = subprocess.Popen(
                command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
                errors="replace", creationflags=self.NO_WINDOW,
            )
        except OSError:
            return
        self._frames = PresentFrames()
        threading.Thread(
            target=self._pump, args=(self._process.stdout, self._frames), daemon=True
        ).start()

    @staticmethod
    def _pump(stream, frames):
        try:
            for line in stream:
                frames.feed(line, time.monotonic())
        except (OSError, ValueError):
            pass

    def stop(self):
        process, self._process = self._process, None
        self._frames = None
        self._pid = None
        if process is None:
            return
        try:
            process.terminate()
            process.wait(1.0)
        except (OSError, subprocess.TimeoutExpired):
            process.kill()
        try:  # zamknięcie sesji ETW, która zostaje po wymuszonym zakończeniu
            subprocess.run(
                [str(self._executable), "--session_name", self.SESSION,
                 "--terminate_existing_session"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=self.NO_WINDOW, timeout=2.0,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass


# --------------------------------------------------------------------------
# CPS
# --------------------------------------------------------------------------
class ClickWindow:
    """Kliknięcia z ostatniej sekundy (osobno lewy i prawy przycisk)."""

    def __init__(self, span=1.0):
        self.span = span
        self._clicks = (deque(), deque())
        self._lock = threading.Lock()

    def add(self, button, now):
        with self._lock:
            self._clicks[button].append(now)

    def counts(self, now):
        with self._lock:
            for queue in self._clicks:
                while queue and now - queue[0] >= self.span:
                    queue.popleft()
            return len(self._clicks[0]), len(self._clicks[1])


class ClickCounter:
    """Wątek odpytujący stan przycisków myszy (bez globalnych hooków, więc nie
    dodaje opóźnień do myszy w grze)."""

    POLL = 0.004  # s

    def __init__(self):
        self._thread = None
        self._stop = threading.Event()
        self.window = ClickWindow()

    @property
    def running(self):
        return self._thread is not None

    def start(self):
        api = _load_api()
        if api is None or self.running:
            return
        self._stop = threading.Event()
        self.window = ClickWindow()
        self._thread = threading.Thread(
            target=self._run, args=(api, self._stop, self.window), daemon=True)
        self._thread.start()

    def _run(self, api, stop, window):
        keys = (0x01, 0x02)  # VK_LBUTTON, VK_RBUTTON

        def pressed(key):
            return bool(api.user32.GetAsyncKeyState(key) & 0x8000)

        previous = [pressed(key) for key in keys]  # wciśnięty już przycisk nie liczy się
        while not stop.is_set():
            for button, key in enumerate(keys):
                state = pressed(key)
                if state and not previous[button]:
                    window.add(button, time.monotonic())
                previous[button] = state
            time.sleep(self.POLL)

    def stop(self):
        if self._thread is not None:
            self._stop.set()
            self._thread.join(1.0)
            self._thread = None


# --------------------------------------------------------------------------
# TPS
# --------------------------------------------------------------------------
# tylko komunikat serwera zaczynający wiadomość czatu (nie wpis gracza)
_TPS_LOG = re.compile(
    r"\[CHAT\] (?:§.)*(?:◴ )?TPS from last [^:]*:\s*(?:§.)*\*?(\d+(?:[.,]\d+)?)")


def parse_tps_log(line):
    match = _TPS_LOG.search(line)
    return float(match.group(1).replace(",", ".")) if match else None


class TpsReader:
    FILE_MAX_AGE = 10.0   # s - starszy plik tps.txt jest ignorowany
    LOG_MAX_AGE = 60.0    # s - tyle ważna jest odpowiedź na /tps
    LOG_CHUNK = 65536

    def __init__(self, file_path=None, log_path=None):
        self.file_path = Path(file_path) if file_path else config.get_config_dir() / "tps.txt"
        if log_path:
            self.log_path = Path(log_path)
        else:
            appdata = os.environ.get("APPDATA") or str(Path.home())
            self.log_path = Path(appdata) / ".minecraft" / "logs" / "latest.log"
        self.reset()

    def reset(self):
        self._offset = None
        self._log_value = None
        self._log_time = 0.0

    def read(self, is_minecraft, now=None):
        now = time.monotonic() if now is None else now
        value = self._read_file()
        if value is not None:
            return value
        if not is_minecraft:
            return None
        self._read_log(now)
        if self._log_value is not None and now - self._log_time <= self.LOG_MAX_AGE:
            return self._log_value
        return None

    def _read_file(self):
        try:
            if time.time() - self.file_path.stat().st_mtime > self.FILE_MAX_AGE:
                return None
            with open(self.file_path, "r", encoding="utf-8-sig") as handle:
                value = float(handle.read(32).strip().replace(",", "."))
        except (OSError, ValueError, UnicodeDecodeError):
            return None
        return value if 0.0 <= value <= 1000.0 else None

    def _read_log(self, now):
        try:
            size = self.log_path.stat().st_size
            if self._offset is None:
                self._offset = size  # stare wpisy nas nie interesują
                return
            if size < self._offset:
                self._offset = 0  # nowy log po restarcie gry
            if size == self._offset:
                return
            with open(self.log_path, "rb") as handle:
                handle.seek(max(self._offset, size - self.LOG_CHUNK))
                data = handle.read(self.LOG_CHUNK)
                end = handle.tell()
        except OSError:
            return
        complete = data.rfind(b"\n") + 1  # niedokończoną linię czytamy następnym razem
        if not complete:
            return
        self._offset = end - (len(data) - complete)
        for line in data[:complete].decode("utf-8", errors="replace").splitlines():
            value = parse_tps_log(line)
            if value is not None:
                self._log_value, self._log_time = value, now


# --------------------------------------------------------------------------
# Wątek monitora
# --------------------------------------------------------------------------
class GameMonitor(QThread):
    """Sygnały:
      game_changed(object)  - GameInfo wykrytej gry albo None (gra zamknięta /
                              zeszła z pierwszego planu)
      stats_updated(object) - słownik: fps, cps, cps_left, cps_right, tps, gpu,
                              ram, ram_used, ram_total (None = brak danych)
    """

    game_changed = Signal(object)
    stats_updated = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lock = threading.Lock()
        self._settings = (frozenset(METRICS), frozenset(), frozenset())
        self._stop_event = threading.Event()
        self._own_pid = os.getpid()
        self._rtss = RtssReader()
        self._rtss_pid = None  # gra, dla której FPS daje RTSS (PresentMon zbędny)

    def configure(self, metrics, extra_games="", ignored_games=""):
        """Można wywoływać w dowolnej chwili z wątku GUI."""
        settings = (
            frozenset(metrics),
            parse_process_list(extra_games),
            parse_process_list(ignored_games),
        )
        with self._lock:
            self._settings = settings

    def stop(self):
        """Zatrzymuje wątek. Zwraca True, gdy zdążył się zakończyć."""
        self._stop_event.set()
        return self.wait(5000)

    # --- wątek ---
    def run(self):
        api = _load_api()
        if api is None:
            return
        tracker = GameTracker()
        gpu = GpuSampler()
        presentmon = PresentMonReader()
        clicks = ClickCounter()
        tps = TpsReader()
        known = {}  # pid -> GameInfo: raz rozpoznana gra nie „gaśnie", gdy spadnie GPU
        current = None
        lists = None
        registry, registry_time = frozenset(), -REGISTRY_REFRESH_SECONDS
        next_detect = next_sample = 0.0

        try:
            while not self._stop_event.is_set():
                now = time.monotonic()
                with self._lock:
                    metrics, extra, ignored = self._settings
                if lists != (extra, ignored):
                    lists = (extra, ignored)
                    known.clear()
                    if tracker.current and tracker.current.exe_name in ignored:
                        tracker.current = None

                if now >= next_detect:
                    next_detect = now + DETECT_INTERVAL
                    try:
                        if now - registry_time >= REGISTRY_REFRESH_SECONDS:
                            registry, registry_time = read_registry_games(), now
                        observed = self._observe(api, gpu, known, extra, ignored, registry)
                        found = tracker.update(
                            now, observed, lambda pid: process_alive(api, pid))
                    except Exception:  # pojedynczy błąd systemu nie zabija wątku
                        found = tracker.current
                    if found != current:
                        if found is None or current is None or found.pid != current.pid:
                            presentmon.stop()
                            clicks.stop()
                            tps.reset()
                            current = found
                            next_sample = now
                            self.game_changed.emit(found)
                        current = found

                if current is not None and "cps" in metrics:
                    clicks.start()
                else:
                    clicks.stop()
                if "fps" not in metrics:
                    presentmon.stop()

                if current is not None and now >= next_sample:
                    next_sample = now + SAMPLE_INTERVAL
                    self.stats_updated.emit(
                        self._sample(current, metrics, gpu, presentmon, clicks, tps))

                self._stop_event.wait(LOOP_INTERVAL)
        finally:
            clicks.stop()
            presentmon.stop()
            gpu.close()

    def _observe(self, api, gpu, known, extra, ignored, registry):
        window = read_foreground_window(api, self._own_pid)
        if window is None or window is OWN_WINDOW:
            return window
        cached = known.get(window.pid)
        if cached is not None and cached.exe_name == window.exe_name:
            return cached
        reason = classify_window(window, extra, ignored, registry)
        if reason is None and window.fullscreen:
            percent = gpu.read()[1].get(window.pid)
            reason = classify_window(window, extra, ignored, registry, percent)
        if reason is None:
            return None
        info = make_game_info(window, reason)
        known[window.pid] = info
        return info

    def _sample(self, game, metrics, gpu, presentmon, clicks, tps):
        stats = dict.fromkeys(
            ("fps", "cps", "cps_left", "cps_right", "tps", "gpu",
             "ram", "ram_used", "ram_total"))

        def guarded(function):
            try:
                function()
            except Exception:  # brak jednej statystyki nie blokuje pozostałych
                pass

        def fps():
            value = self._rtss.fps(game.pid, time.monotonic())
            if value is not None:
                self._rtss_pid = game.pid
                presentmon.stop()
            elif self._rtss_pid != game.pid:
                # chwilowy brak odczytu RTSS (np. ekran ładowania) nie uruchamia
                # PresentMona, jeśli RTSS już działał dla tej gry
                value = presentmon.fps(game.pid, time.monotonic())
            stats["fps"] = value

        def cps():
            if clicks.running:
                left, right = clicks.window.counts(time.monotonic())
                stats.update(cps=left + right, cps_left=left, cps_right=right)

        def read_tps():
            stats["tps"] = tps.read(game.is_minecraft)

        def read_gpu():
            stats["gpu"] = gpu.read()[0]

        def ram():
            values = read_ram()
            if values:
                stats["ram"], stats["ram_used"], stats["ram_total"] = values

        for metric, function in (
            ("fps", fps), ("cps", cps), ("tps", read_tps), ("gpu", read_gpu), ("ram", ram)
        ):
            if metric in metrics:
                guarded(function)
        return stats
