"""Zarządzanie konfiguracją aplikacji DynamicBar.

Ustawienia są przechowywane w pliku config.json w folderze
%APPDATA%\\DynamicBar (czyli AppData\\Roaming\\DynamicBar), dzięki czemu
nie znikają podczas aktualizacji programu.
"""

import copy
import json
import os
import tempfile
import threading
from pathlib import Path

APP_NAME = "DynamicBar"
APP_VERSION = "1.1.0"
CONFIG_FILENAME = "config.json"

VALID_POSITIONS = (
    "top-left",
    "top-center",
    "top-right",
    "bottom-left",
    "bottom-center",
    "bottom-right",
)

VALID_TRIGGERS = ("hover", "click")
VALID_EXPAND_MODES = ("hover", "click")
VALID_TEMPERATURE_UNITS = ("celsius", "fahrenheit")
# "island" - zaokrąglona pływająca wyspa, "notch" - pasek przyklejony do
# krawędzi ekranu (jak wycięcie w telefonie).
VALID_BAR_SHAPES = ("island", "notch")

OFFSET_LIMIT = 10000
WEATHER_REFRESH_RANGE = (5, 180)  # minuty

# Twarde minima wymiarów paska (w pikselach). Poniżej tych wartości ikony,
# teksty, oczka (zwinięty pasek) i zakładki (rozwinięty pasek) przestają być
# dobrze widoczne, dlatego:
#   * suwaki w oknie ustawień nie pozwalają zejść niżej,
#   * _sanitize() podnosi zbyt małe wartości (także ręcznie wpisane w config.json),
#   * te same wartości są domyślnymi rozmiarami paska.
# Są to minima STATYCZNE. Dodatkowo main.py w czasie działania mierzy, ile miejsca
# realnie zajmuje zawartość (liczba zakładek, język, zegar) i w razie potrzeby
# podnosi minimum jeszcze wyżej (DynamicBar.min_dimensions()).
# Wysokość rozwiniętego paska NIE jest ustawieniem - każda zakładka sama dobiera
# swoją wysokość.
MIN_COLLAPSED_WIDTH = 200
MIN_COLLAPSED_HEIGHT = 34
MIN_EXPANDED_WIDTH = 560

# Dopuszczalne zakresy (min, max) w pikselach dla wymiarów paska.
SIZE_LIMITS = {
    "collapsed_width": (MIN_COLLAPSED_WIDTH, 1000),
    "collapsed_height": (MIN_COLLAPSED_HEIGHT, 300),
    "expanded_width": (MIN_EXPANDED_WIDTH, 3000),
}

DEFAULT_CONFIG = {
    "bar_position": "top-center",
    # Kształt paska: "island" (pływająca wyspa) lub "notch" (wycięcie
    # przyklejone do krawędzi ekranu).
    "bar_shape": "island",
    # Przesunięcie paska względem pozycji bazowej, w pikselach ekranu
    # (X dodatni = w prawo, Y dodatni = w dół).
    "offset_x": 0,
    "offset_y": 0,
    # "hover" - pasek rozwija się po najechaniu, kliknięcie go przypina;
    # "click" - pasek rozwija się dopiero po kliknięciu.
    "expand_trigger": "hover",
    # Jak wyżej - tryb rozwijania paska ("hover" lub "click").
    "expand_mode": "hover",
    # Wymiary paska w pikselach: zwinięty (szerokość i wysokość) oraz
    # rozwinięty (tylko szerokość). Domyślnie są to bezpieczne minima (zob.
    # MIN_* wyżej). Wysokość rozwiniętego paska jest dynamiczna - każda
    # zakładka dopasowuje ją do swojej zawartości.
    "collapsed_width": MIN_COLLAPSED_WIDTH,
    "collapsed_height": MIN_COLLAPSED_HEIGHT,
    "expanded_width": MIN_EXPANDED_WIDTH,
    # Język interfejsu; pusty string = użytkownik nie wybrał jeszcze języka
    # (np. przy pierwszym uruchomieniu).
    "language": "",
    # false = oczka są statyczne (całkowite ukrycie: modules.eyes = false)
    "animated_eyes": True,
    # true = podczas odtwarzania mediów oczka zamieniają się w nutki
    "eyes_to_notes": True,
    # true = wyświetlanie tekstu piosenki na żywo
    "show_lyrics": True,
    "weather_city": "Kielce",
    # "celsius" albo "fahrenheit"
    "temperature_unit": "celsius",
    # Co ile minut odświeżać pogodę (5-180).
    "weather_refresh_minutes": 15,
    "timezone": "Europe/Warsaw",
    # true = 24-godzinny zegar, false = 12-godzinny (AM/PM)
    "clock_24h": True,
    "gemini_api_key": "",
    # Preferowany model Gemini (np. "gemini-3.8-flash"). Pusty = model domyślny
    # z ai_assistant.py (GEMINI_MODEL).
    "gemini_model": "",
    # Modele zapasowe, próbowane po kolei, gdy preferowany model jest niedostępny
    # (404), przeciążony (500/503) albo wyczerpał limit (429). Lista po przecinku,
    # np. "gemini-3.6-flash, gemini-3.5-flash-lite". Pusty = lista wbudowana
    # z ai_assistant.py (GEMINI_FALLBACK_MODELS).
    "gemini_fallback_models": "",
    # false = bez modeli zapasowych: używany jest wyłącznie model preferowany
    # i każdy jego błąd jest zwracany od razu.
    "gemini_auto_fallback": True,
    "autostart": False,
    # --- aktualizacje ---
    "check_updates": True,
    # Ostatnia wersja programu, którą użytkownik już widział
    # (np. do pokazania informacji "co nowego" po aktualizacji).
    "last_seen_version": APP_VERSION,
    # --- alerty systemowe (system_monitor.py) ---
    # Główny przełącznik; false = monitor w ogóle się nie uruchamia.
    "alerts_enabled": True,
    "alert_usb": True,            # podłączenie / odłączenie USB
    "alert_network": True,        # Wi-Fi, Bluetooth, tryb samolotowy
    "alert_keys": True,           # CAPS LOCK / NUM LOCK
    "alert_notifications": True,  # powiadomienia systemowe Windows
    # --- powiadomienia i zakładka powiadomień ---
    # false = pasek nie przechwytuje powiadomień Windows i ukrywa zakładkę.
    "notifications_enabled": True,
    # --- popupy głośności i jasności ---
    # true = po zmianie głośności / jasności pokazuje się małe okienko.
    "volume_brightness_popup": True,
    # --- tryb gamingowy ---
    # UWAGA: gaming_mode i fullscreen_hide wykluczają się - włączenie
    # jednego automatycznie wyłącza drugie.
    "gaming_mode": False,
    "gaming_show_fps": True,
    "gaming_show_cps": True,
    "gaming_show_tps": True,
    "gaming_show_gpu": True,
    "gaming_show_ram": True,
    # Ręczne poprawki wykrywania gier: nazwy plików .exe po przecinku,
    # np. "mojagra.exe, inna.exe". Pierwsza lista zawsze włącza wskaźniki,
    # druga nigdy (i ma pierwszeństwo).
    "gaming_extra_games": "",
    "gaming_ignored_games": "",
    # true = pasek chowa się, gdy aplikacja działa na pełnym ekranie.
    "fullscreen_hide": False,
    "modules": {
        "eyes": True,
        "clock": True,
        "weather": True,
        "gemini": True,
        # zakładki używane przez main.py (wcześniej brakowało ich tutaj -
        # main.py traktował brak klucza jako "włączone", więc wartość domyślna
        # jest ta sama, ale teraz klucze są jawne i widoczne w config.json)
        "media": True,
        "clipboard": True,
        "notifications": True,
        "volume": True,
        "mic": True,
        "mixer": True,
        "brightness": True,
        "wifi": True,
        "bluetooth": True,
        "airplane": True,
    },
}

_lock = threading.RLock()
_cache = None


def get_config_dir():
    """Zwraca folder konfiguracji: %APPDATA%\\DynamicBar."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        base = Path(appdata)
    else:
        base = Path.home() / "AppData" / "Roaming"
    return base / APP_NAME


def get_config_path():
    """Zwraca pełną ścieżkę do pliku config.json."""
    return get_config_dir() / CONFIG_FILENAME


def _default_copy():
    return copy.deepcopy(DEFAULT_CONFIG)


def _enforce_exclusive_modes(cfg, prefer="gaming_mode"):
    """Dba o to, by gaming_mode i fullscreen_hide nie były włączone naraz.

    `prefer` wskazuje, który z dwóch trybów ma zostać, gdy oba są włączone."""
    if cfg.get("gaming_mode") and cfg.get("fullscreen_hide"):
        if prefer == "fullscreen_hide":
            cfg["gaming_mode"] = False
        else:
            cfg["fullscreen_hide"] = False


def _sanitize(raw):
    """Łączy wczytane dane z domyślnymi i poprawia niepoprawne typy."""
    result = _default_copy()
    if not isinstance(raw, dict):
        return result

    for key, default_value in DEFAULT_CONFIG.items():
        if key not in raw:
            continue
        value = raw[key]

        if key == "modules":
            if isinstance(value, dict):
                for module_name, module_default in default_value.items():
                    if module_name in value and isinstance(value[module_name], bool):
                        result["modules"][module_name] = value[module_name]
                for module_name, module_value in value.items():
                    if module_name not in default_value and isinstance(module_value, bool):
                        result["modules"][module_name] = module_value
            continue

        if isinstance(default_value, bool):
            if isinstance(value, bool):
                result[key] = value
        elif isinstance(default_value, int):
            # bool jest podklasą int, więc odrzucamy go jawnie
            if isinstance(value, int) and not isinstance(value, bool):
                low, high = SIZE_LIMITS.get(key, (-OFFSET_LIMIT, OFFSET_LIMIT))
                result[key] = max(low, min(high, value))
        elif isinstance(default_value, str):
            if isinstance(value, str):
                result[key] = value.strip()

    if result["bar_position"] not in VALID_POSITIONS:
        result["bar_position"] = DEFAULT_CONFIG["bar_position"]
    result["expand_trigger"] = result["expand_trigger"].lower()
    if result["expand_trigger"] not in VALID_TRIGGERS:
        result["expand_trigger"] = DEFAULT_CONFIG["expand_trigger"]
    result["expand_mode"] = result["expand_mode"].lower()
    if result["expand_mode"] not in VALID_EXPAND_MODES:
        result["expand_mode"] = DEFAULT_CONFIG["expand_mode"]
    # Migracja: stary config.json miał tylko expand_trigger.
    if "expand_mode" not in raw and "expand_trigger" in raw:
        result["expand_mode"] = result["expand_trigger"]
    result["temperature_unit"] = result["temperature_unit"].lower()
    if result["temperature_unit"] not in VALID_TEMPERATURE_UNITS:
        result["temperature_unit"] = DEFAULT_CONFIG["temperature_unit"]
    low, high = WEATHER_REFRESH_RANGE
    result["weather_refresh_minutes"] = max(low, min(high, result["weather_refresh_minutes"]))
    if not result["weather_city"]:
        result["weather_city"] = DEFAULT_CONFIG["weather_city"]
    if not result["timezone"]:
        result["timezone"] = DEFAULT_CONFIG["timezone"]
    if not result["last_seen_version"]:
        result["last_seen_version"] = DEFAULT_CONFIG["last_seen_version"]

    result["bar_shape"] = result["bar_shape"].lower()
    if result["bar_shape"] not in VALID_BAR_SHAPES:
        result["bar_shape"] = DEFAULT_CONFIG["bar_shape"]

    # Rozwinięty pasek nie może być węższy niż zwinięty
    # (wysokość rozwiniętego paska jest dynamiczna, więc nie jest tu sprawdzana).
    result["expanded_width"] = max(result["expanded_width"], result["collapsed_width"])

    # Tryb gamingowy i ukrywanie w pełnym ekranie wykluczają się. Gdy plik
    # (np. edytowany ręcznie) ma oba włączone, wygrywa tryb gamingowy.
    _enforce_exclusive_modes(result)

    return result


def _write_atomic(path, data):
    """Bezpieczny zapis: najpierw plik tymczasowy, potem podmiana."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix="config_", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
            json.dump(data, tmp_file, indent=4, ensure_ascii=False)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.remove(tmp_name)
        except OSError:
            pass
        raise


def _backup_corrupted(path):
    """Zachowuje uszkodzony plik jako config.json.bak."""
    backup = path.with_name(path.name + ".bak")
    try:
        os.replace(path, backup)
    except OSError:
        pass


def save_config(config):
    """Zapisuje całą konfigurację na dysk. Zwraca True, gdy się udało."""
    global _cache
    with _lock:
        clean = _sanitize(config)
        try:
            _write_atomic(get_config_path(), clean)
        except OSError:
            return False
        _cache = clean
        return True


def load_config(force_reload=False):
    """Wczytuje konfigurację. Gdy plik nie istnieje lub jest uszkodzony,
    tworzy go na nowo z ustawieniami domyślnymi."""
    global _cache
    with _lock:
        if _cache is not None and not force_reload:
            return copy.deepcopy(_cache)

        path = get_config_path()

        if not path.exists():
            config = _default_copy()
            save_config(config)
            _cache = config
            return copy.deepcopy(config)

        try:
            with open(path, "r", encoding="utf-8") as config_file:
                raw = json.load(config_file)
        except (json.JSONDecodeError, UnicodeDecodeError):
            _backup_corrupted(path)
            config = _default_copy()
            save_config(config)
            _cache = config
            return copy.deepcopy(config)
        except OSError:
            config = _default_copy()
            _cache = config
            return copy.deepcopy(config)

        config = _sanitize(raw)
        if config != raw:
            save_config(config)
        _cache = config
        return copy.deepcopy(config)


def reset_config():
    """Przywraca ustawienia domyślne i zapisuje je na dysk."""
    with _lock:
        config = _default_copy()
        save_config(config)
        return copy.deepcopy(config)


def export_config(filepath, include_api_key=False):
    """Eksportuje aktualne ustawienia do pliku JSON.

    Domyślnie klucz Gemini API NIE trafia do pliku, żeby przypadkiem nie
    udostępnić go razem z ustawieniami (include_api_key=True to zmienia).
    Zwraca True, gdy się udało."""
    with _lock:
        config = load_config()
        if not include_api_key:
            config["gemini_api_key"] = ""
        data = {"app_version": APP_VERSION}
        data.update(config)
        try:
            _write_atomic(Path(filepath), data)
        except OSError:
            return False
        return True


def import_config(filepath):
    """Importuje ustawienia z pliku JSON (np. z export_config).

    Importowane są tylko klucze obecne w pliku - brakujące zostają bez zmian.
    Niepoprawne wartości są korygowane tak jak przy zwykłym wczytywaniu.
    Pusty klucz API w pliku nie nadpisuje aktualnego klucza.
    Zwraca True, gdy się udało."""
    with _lock:
        try:
            with open(Path(filepath), "r", encoding="utf-8") as import_file:
                raw = json.load(import_file)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            return False
        if not isinstance(raw, dict):
            return False

        imported = _sanitize(raw)
        result = load_config()

        for key in DEFAULT_CONFIG:
            if key not in raw:
                continue
            if key == "modules":
                if isinstance(raw["modules"], dict):
                    for module_name in raw["modules"]:
                        if module_name in imported["modules"]:
                            result["modules"][module_name] = imported["modules"][module_name]
            elif key == "gemini_api_key":
                if imported[key]:
                    result[key] = imported[key]
            else:
                result[key] = imported[key]

        # Jeśli import włącza jeden z wykluczających się trybów, drugi
        # (np. włączony wcześniej lokalnie) zostaje wyłączony.
        if raw.get("fullscreen_hide") is True and "gaming_mode" not in raw:
            _enforce_exclusive_modes(result, prefer="fullscreen_hide")
        else:
            _enforce_exclusive_modes(result, prefer="gaming_mode")

        return save_config(result)


def get_setting(key, default=None):
    """Zwraca pojedyncze ustawienie. Obsługuje zapis z kropką,
    np. get_setting("modules.weather")."""
    with _lock:
        value = load_config()
        for part in key.split("."):
            if isinstance(value, dict) and part in value:
                value = value[part]
            else:
                return default
        return value


def set_setting(key, value):
    """Ustawia i zapisuje pojedyncze ustawienie. Obsługuje zapis z kropką,
    np. set_setting("modules.weather", False). Zwraca True, gdy się udało."""
    with _lock:
        config = load_config()
        parts = key.split(".")

        if len(parts) == 1:
            if parts[0] not in DEFAULT_CONFIG:
                return False
            config[parts[0]] = value
            # Włączenie jednego z wykluczających się trybów wyłącza drugi.
            if value is True and parts[0] == "gaming_mode":
                config["fullscreen_hide"] = False
            elif value is True and parts[0] == "fullscreen_hide":
                config["gaming_mode"] = False
        elif len(parts) == 2 and parts[0] == "modules":
            if not isinstance(value, bool):
                return False
            config["modules"][parts[1]] = value
        else:
            return False

        if parts[0] != "modules":
            expected = value.strip() if isinstance(value, str) else value
            if _sanitize(config)[parts[0]] != expected:
                return False

        return save_config(config)


def is_module_enabled(module_name):
    """Sprawdza, czy dany moduł jest włączony."""
    return bool(get_setting("modules." + module_name, False))


def set_module_enabled(module_name, enabled):
    """Włącza lub wyłącza dany moduł."""
    return set_setting("modules." + module_name, bool(enabled))


if __name__ == "__main__":
    current = load_config()
    print("DynamicBar", APP_VERSION)
    print("Ścieżka konfiguracji:", get_config_path())
    print(json.dumps(current, indent=4, ensure_ascii=False))
