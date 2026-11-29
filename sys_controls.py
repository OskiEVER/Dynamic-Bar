"""sys_controls.py - panel szybkiej kontroli systemu dla DynamicBar (PySide6).

Zawiera (od góry):
  * dwa przyciski szybkiego wyciszenia: wyjście audio (głośniki) i wejście audio
    (mikrofon) - każdy działa niezależnie i pokazuje aktualny stan,
  * suwak głośności systemowej (pycaw) z odczytem w %,
  * suwak głośności mikrofonu (pycaw, domyślne urządzenie nagrywające) - gdy
    mikrofonu brak albo nie udostępnia regulacji, karta jest wyszarzona z
    podpowiedzią, a przycisk wyciszenia mikrofonu jest wyłączony,
  * suwak jasności ekranu (screen-brightness-control) - odczyt i zapis w wątku
    roboczym, odporny na monitory zewnętrzne bez DDC/CI,
  * przełączniki Wi-Fi i Bluetooth (radia Windows przez WinRT) z podświetleniem
    aktywnego stanu w fioletowo-niebieskim gradiencie,
  * przycisk trybu samolotowego (wyłącza wszystkie radia Windows; po ponownym
    kliknięciu przywraca te, które działały wcześniej),
  * listy wyboru domyślnego urządzenia wyjściowego i wejściowego audio nad suwakami
    głośności i mikrofonu (zmiana przez COM IPolicyConfig w wątku roboczym; lista
    odświeża się co kilka sekund, więc nowo podłączone słuchawki pojawiają się same),
  * mikser aplikacji: osobny suwak i przycisk wyciszenia dla każdej aplikacji z
    otwartą sesją dźwiękową (pycaw); przy wielu aplikacjach lista się przewija.

Oprócz panelu moduł udostępnia VolumeWatcher - lekki obserwator głośności
systemowej (niezależny od panelu, działa także przy zwiniętym pasku). Co ułamek
sekundy odczytuje poziom i wyciszenie domyślnego urządzenia wyjściowego i emituje
volume_changed(poziom, wyciszone), gdy cokolwiek się zmieni (klawisze multimedialne,
Windows, inna aplikacja, suwak w pasku). Używa go popup głośności w main.py;
ma też metody set_volume() / set_mute() / toggle_mute() dla suwaka w popupie.

Analogicznie działa BrightnessWatcher - obserwator jasności ekranu dla popupu jasności.
Odczyt i zapis (DDC/CI / WMI bywają wolne) idą w wątku roboczym, więc interfejs się nie
blokuje. Co POLL_MS sprawdza jasność i emituje brightness_changed(poziom), gdy się zmieniła
(klawisze Fn, Windows, inna aplikacja). Ma set_brightness() dla suwaka w popupie: zapisy są
łączone (zawsze leci najnowsza wartość), a odczyty zaległe względem zapisu są odrzucane, więc
przeciągany suwak nie „skacze” i nie wywołuje własnego popupu. Gdy monitor nie obsługuje
regulacji jasności, watcher cicho przechodzi w tryb „niedostępny” i ponawia próbę rzadko
(RETRY_S), żeby nie obciążać sprzętu. Wątek roboczy jest wspólny z suwakiem jasności w
panelu (nigdy dwa równoległe wywołania screen-brightness-control).

Suwaki są jednowierszowe (tytuł | suwak | wartość), a przyciski i odstępy
zmniejszone, żeby całość zajmowała tyle miejsca co poprzednio mimo nowych elementów.

Klucze z config["modules"]:
  "volume" - suwak głośności i przycisk wyciszenia wyjścia,
  "mic"    - suwak głośności i przycisk wyciszenia mikrofonu; gdy klucza brak
             w konfiguracji, mikrofon podąża za kluczem "volume",
  "brightness", "wifi", "bluetooth",
  "mixer"    - mikser aplikacji; gdy klucza brak w konfiguracji, podąża za "volume",
  "airplane" - tryb samolotowy; gdy klucza brak, pokazuje się razem z Wi-Fi/Bluetooth.
  Wybór urządzeń audio jest częścią "volume" (wyjście) i "mic" (wejście).

Wszystkie napisy pochodzą z locales.t(...) - panel zna aktualny język (PL/EN)
i można go zmienić w trakcie działania przez set_language().

Instalacja zależności (Windows):
    pip install pycaw comtypes psutil screen-brightness-control
    pip install winrt-runtime winrt-Windows.Devices.Radios ^
                winrt-Windows.Foundation winrt-Windows.Foundation.Collections
  (alternatywnie, na Pythonie <= 3.12:  pip install winsdk)

Każdy element degraduje się łagodnie: gdy biblioteki lub sprzętu brakuje,
kontrolka zostaje wyszarzona z podpowiedzią, a aplikacja działa dalej.

Użycie w main.py:
    panel = QuickControlsPanel(cfg["modules"], lang=cfg["language"])
    panel.set_language("en")                     # zmiana języka "na żywo"
    panel.activate() / panel.deactivate()        # start/stop odpytywania

    watcher = VolumeWatcher(parent)
    watcher.volume_changed.connect(on_volume)    # (poziom 0-100, wyciszone)
    watcher.start() / watcher.stop()

    bright = BrightnessWatcher(parent)
    bright.brightness_changed.connect(on_brightness)   # (poziom 0-100)
    bright.start() / bright.stop()                     # start() = nowy stan wyjściowy bez sygnału
    bright.set_brightness(70)                          # z suwaka w popupie
"""

import asyncio
import contextlib
import time
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from locales import DEFAULT_LANG, TRANSLATIONS, t
from widgets import BG_CARD, BG_DEEP, BORDER_SOFT, MUTED, SKY, TEXT, VIOLET

# --------------------------------------------------------------------------
# Radia Windows (Wi-Fi / Bluetooth) przez WinRT
# --------------------------------------------------------------------------
try:
    from winrt.windows.devices.radios import (
        Radio,
        RadioAccessStatus,
        RadioKind,
        RadioState,
    )
except Exception:  # noqa: BLE001 - brak pakietu lub system inny niż Windows
    try:
        from winsdk.windows.devices.radios import (
            Radio,
            RadioAccessStatus,
            RadioKind,
            RadioState,
        )
    except Exception:  # noqa: BLE001
        Radio = RadioAccessStatus = RadioKind = RadioState = None

RADIO_AVAILABLE = Radio is not None

# Jeden wątek roboczy: operacje sprzętowe (DDC/CI, WinRT) nie blokują interfejsu
# i nie nakładają się na siebie.
_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sys_controls")
# Osobny wątek na urządzenia audio (COM), żeby wolne odczyty radiów nie blokowały listy urządzeń.
_AUDIO_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sys_audio")
# Jasność (DDC/CI, WMI) ma własny wątek, wspólny dla panelu i BrightnessWatchera: odczyty
# i zapisy nigdy nie nakładają się, a wolne monitory nie blokują radiów ani audio.
_BRIGHTNESS_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sys_brightness")


def _tr_error(error, lang):
    """Błędy z warstwy sprzętowej to klucze tłumaczeń (np. "sys_radio_no_adapter")
    albo surowy tekst wyjątku systemowego - klucz tłumaczymy, resztę zostawiamy."""
    if error and error in TRANSLATIONS["en"]:
        return t(error, lang)
    return error


def _radio_kind(key):
    return RadioKind.WI_FI if key == "wifi" else RadioKind.BLUETOOTH


async def _get_radios(key):
    status = await Radio.request_access_async()
    if status != RadioAccessStatus.ALLOWED:
        raise PermissionError("sys_radio_access_denied")
    radios = await Radio.get_radios_async()
    kind = _radio_kind(key)
    return [r for r in radios if r.kind == kind]


def _radio_read_single(key):
    """Zwraca (stan, błąd). stan: True/False albo None, gdy brak adaptera.
    Błąd to klucz tłumaczenia lub surowy tekst wyjątku."""
    if not RADIO_AVAILABLE:
        return None, "sys_radio_lib_missing"

    async def run():
        radios = await _get_radios(key)
        if not radios:
            return None
        return any(r.state == RadioState.ON for r in radios)

    try:
        state = asyncio.run(run())
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)
    return state, ("" if state is not None else "sys_radio_no_adapter")


def _radio_write_single(key, on):
    """Włącza/wyłącza radio. Zwraca (nowy_stan, błąd)."""
    if not RADIO_AVAILABLE:
        return None, "sys_radio_lib_missing"

    async def run():
        radios = await _get_radios(key)
        if not radios:
            raise RuntimeError("sys_radio_no_adapter")
        for radio in radios:
            result = await radio.set_state_async(RadioState.ON if on else RadioState.OFF)
            if result != RadioAccessStatus.ALLOWED:
                raise PermissionError("sys_radio_change_denied")
        return on

    try:
        return asyncio.run(run()), ""
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


# --------------------------------------------------------------------------
# Tryb samolotowy: wszystkie radia Windows (WinRT Radio API)
# --------------------------------------------------------------------------
AIRPLANE_KEY = "airplane"

# Radia, które działały tuż przed włączeniem trybu samolotowego: (rodzaj, nazwa).
# Po jego wyłączeniu przywracamy dokładnie te radia (jak robi to Windows).
_airplane_restore = []


async def _get_all_radios():
    status = await Radio.request_access_async()
    if status != RadioAccessStatus.ALLOWED:
        raise PermissionError("sys_radio_access_denied")
    return list(await Radio.get_radios_async())


def _airplane_read():
    """Tryb samolotowy = istnieje co najmniej jedno radio i żadne nie jest włączone."""

    async def run():
        radios = await _get_all_radios()
        if not radios:
            return None
        return all(r.state != RadioState.ON for r in radios)

    try:
        state = asyncio.run(run())
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)
    return state, ("" if state is not None else "sys_airplane_unavailable")


def _airplane_write(on):
    """Włącza (on=True) albo wyłącza tryb samolotowy. Zwraca (nowy_stan, błąd)."""

    async def run():
        radios = await _get_all_radios()
        if not radios:
            raise RuntimeError("sys_airplane_unavailable")
        if on:
            enabled = [r for r in radios if r.state == RadioState.ON]
            if enabled:  # pusta lista nie nadpisuje poprzednio zapamiętanych radiów
                _airplane_restore[:] = [(r.kind, r.name) for r in enabled]
            targets, target_state = enabled, RadioState.OFF
        else:
            saved = set(_airplane_restore)
            off = [r for r in radios if r.state != RadioState.ON]
            targets = [r for r in off if (r.kind, r.name) in saved]
            if not targets:  # np. po restarcie programu: wróć przynajmniej do Wi-Fi i Bluetooth
                targets = [r for r in off if r.kind in (RadioKind.WI_FI, RadioKind.BLUETOOTH)]
            target_state = RadioState.ON
        changed, failed = 0, 0
        for radio in targets:
            result = await radio.set_state_async(target_state)
            if result == RadioAccessStatus.ALLOWED:
                changed += 1
            else:
                failed += 1
        if failed and not changed:
            raise PermissionError("sys_radio_change_denied")
        if not on:
            _airplane_restore.clear()
        return on

    try:
        return asyncio.run(run()), ""
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def radio_read(key):
    """Zwraca (stan, błąd) dla "wifi", "bluetooth" albo "airplane"."""
    if not RADIO_AVAILABLE:
        return None, "sys_radio_lib_missing"
    if key == AIRPLANE_KEY:
        return _airplane_read()
    return _radio_read_single(key)


def radio_write(key, on):
    """Włącza/wyłącza radio albo tryb samolotowy. Zwraca (nowy_stan, błąd)."""
    if not RADIO_AVAILABLE:
        return None, "sys_radio_lib_missing"
    if key == AIRPLANE_KEY:
        return _airplane_write(on)
    return _radio_write_single(key, on)


# --------------------------------------------------------------------------
# Jasność ekranu (screen-brightness-control)
# --------------------------------------------------------------------------
def _load_sbc():
    try:
        import screen_brightness_control as sbc

        return sbc
    except Exception:  # noqa: BLE001
        return None


def _as_values(raw):
    if raw is None:
        return []
    if not isinstance(raw, (list, tuple)):
        raw = [raw]
    return [int(v) for v in raw if isinstance(v, (int, float))]


def brightness_read():
    """Zwraca jasność 0-100 pierwszego działającego monitora albo None.

    Monitory zewnętrzne bez DDC/CI zgłaszają wyjątki lub puste listy -
    wtedy próbujemy każdy wyświetlacz osobno i w razie porażki zwracamy None.
    """
    sbc = _load_sbc()
    if sbc is None:
        return None
    try:
        values = _as_values(sbc.get_brightness())
        if values:
            return max(0, min(100, values[0]))
    except Exception:  # noqa: BLE001
        pass
    try:
        count = len(sbc.list_monitors())
    except Exception:  # noqa: BLE001
        count = 0
    for index in range(count):
        try:
            values = _as_values(sbc.get_brightness(display=index))
        except Exception:  # noqa: BLE001
            continue
        if values:
            return max(0, min(100, values[0]))
    return None


def brightness_write(value):
    """Ustawia jasność; True, jeśli choć jeden monitor ją przyjął."""
    sbc = _load_sbc()
    if sbc is None:
        return False
    try:
        sbc.set_brightness(value)
        return True
    except Exception:  # noqa: BLE001
        pass
    ok = False
    try:
        count = len(sbc.list_monitors())
    except Exception:  # noqa: BLE001
        count = 0
    for index in range(count):
        try:
            sbc.set_brightness(value, display=index)
            ok = True
        except Exception:  # noqa: BLE001
            continue
    return ok


# --------------------------------------------------------------------------
# Audio (pycaw): wyjście (głośniki) i wejście (mikrofon)
# --------------------------------------------------------------------------
def _default_capture_device():
    """Domyślny mikrofon przez enumerator MMDevice (gdy pycaw nie ma GetMicrophone)."""
    import comtypes
    from pycaw.constants import CLSID_MMDeviceEnumerator
    from pycaw.pycaw import IMMDeviceEnumerator

    enumerator = comtypes.CoCreateInstance(
        CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, comtypes.CLSCTX_INPROC_SERVER
    )
    # 1 = eCapture, 1 = eMultimedia
    return enumerator.GetDefaultAudioEndpoint(1, 1)


class AudioEndpointBackend:
    """Opakowanie IAudioEndpointVolume. Wywoływane w wątku GUI (szybkie, COM).

    Każda operacja przy błędzie zwalnia uchwyt i próbuje raz otworzyć urządzenie
    od nowa (np. po zmianie domyślnego urządzenia). Nieudane otwarcie jest
    ponawiane najwyżej co RETRY_INTERVAL_S sekund, żeby brak urządzenia nie
    obciążał odpytywania.

    `error` to klucz tłumaczenia (np. "sys_audio_no_device"), a `detail` -
    surowy tekst wyjątku do podpowiedzi diagnostycznej.
    """

    NO_DEVICE_KEY = "sys_audio_no_device"
    RETRY_INTERVAL_S = 3.0

    def __init__(self):
        self._endpoint = None
        self._next_try = 0.0
        self.error = ""
        self.detail = ""
        self._ensure()

    # --- do nadpisania ---
    @classmethod
    def _default_device(cls):
        from pycaw.pycaw import AudioUtilities

        return AudioUtilities.GetSpeakers()

    # --- otwieranie ---
    @classmethod
    def _open(cls):
        from pycaw.pycaw import IAudioEndpointVolume

        device = cls._default_device()
        if device is None:
            raise RuntimeError(cls.NO_DEVICE_KEY)
        endpoint = getattr(device, "EndpointVolume", None)  # nowsze wersje pycaw
        if endpoint is not None:
            return endpoint
        from ctypes import POINTER, cast

        from comtypes import CLSCTX_ALL

        iface = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        return cast(iface, POINTER(IAudioEndpointVolume))

    def _ensure(self, force=False):
        if self._endpoint is not None:
            return True
        now = time.monotonic()
        if not force and now < self._next_try:
            return False
        try:
            self._endpoint = self._open()
            self.error = ""
            self.detail = ""
        except ImportError as exc:
            self._endpoint = None
            self.error = "sys_audio_lib_missing"
            self.detail = str(exc)
            self._next_try = now + self.RETRY_INTERVAL_S
        except Exception as exc:  # noqa: BLE001 - np. COMError przy braku urządzenia
            self._endpoint = None
            self.error = self.NO_DEVICE_KEY
            self.detail = "" if str(exc) == self.NO_DEVICE_KEY else str(exc)
            self._next_try = now + self.RETRY_INTERVAL_S
        return self._endpoint is not None

    def _drop(self):
        # np. zmiana urządzenia - przy następnym wywołaniu otwórz na nowo
        self._endpoint = None
        self._next_try = 0.0

    def reset(self):
        """Wymusza ponowne otwarcie urządzenia (np. po zmianie domyślnego urządzenia)."""
        self._drop()

    def _call(self, func, default=None):
        """Wykonuje func(endpoint); przy błędzie otwiera urządzenie na nowo i
        próbuje jeszcze raz. Zwraca `default`, gdy się nie udało."""
        for attempt in range(2):
            if not self._ensure(force=attempt > 0):
                return default
            try:
                return func(self._endpoint)
            except Exception:  # noqa: BLE001
                self._drop()
        return default

    # --- API ---
    @property
    def available(self):
        return self._ensure()

    def get(self):
        """Głośność 0-100 albo None (brak urządzenia / brak regulacji poziomu)."""
        return self._call(lambda ep: int(round(ep.GetMasterVolumeLevelScalar() * 100)), None)

    def set(self, percent):
        level = max(0, min(100, percent)) / 100.0

        def apply(endpoint):
            endpoint.SetMasterVolumeLevelScalar(level, None)
            return True

        return self._call(apply, False)

    def get_mute(self):
        """True/False albo None, gdy stanu wyciszenia nie da się odczytać."""
        return self._call(lambda ep: bool(ep.GetMute()), None)

    def set_mute(self, muted):
        def apply(endpoint):
            endpoint.SetMute(1 if muted else 0, None)
            return True

        return self._call(apply, False)


class VolumeBackend(AudioEndpointBackend):
    """Wyjście audio (domyślne głośniki/słuchawki)."""


class MicrophoneBackend(AudioEndpointBackend):
    """Wejście audio (domyślny mikrofon). Brak mikrofonu to normalna sytuacja."""

    NO_DEVICE_KEY = "sys_audio_no_input"

    @classmethod
    def _default_device(cls):
        from pycaw.pycaw import AudioUtilities

        getter = getattr(AudioUtilities, "GetMicrophone", None)
        if getter is not None:
            return getter()
        return _default_capture_device()


# --------------------------------------------------------------------------
# Obserwator głośności systemowej (dla popupu głośności)
# --------------------------------------------------------------------------
class VolumeWatcher(QObject):
    """Wykrywa zmiany głośności i wyciszenia domyślnego urządzenia wyjściowego.

    Działa niezależnie od QuickControlsPanel (także przy zwiniętym pasku): co
    POLL_MS odczytuje stan przez własny VolumeBackend i emituje
    volume_changed(poziom 0-100, wyciszone), gdy różni się od poprzedniego.
    Pierwszy odczyt po start() tylko ustawia stan wyjściowy (bez sygnału).

    Co RESYNC_S sekund uchwyt urządzenia jest otwierany od nowa, żeby śledzić
    zmianę domyślnego urządzenia. Zmiana samego urządzenia (np. podłączenie
    słuchawek) jest przyjmowana po cichu - nie wywołuje popupu.

    set_volume() / set_mute() / toggle_mute() służą do sterowania z popupu; po
    zmianie stan jest od razu odczytywany i - jeśli się zmienił - emitowany."""

    volume_changed = Signal(int, bool)

    POLL_MS = 200
    RESYNC_S = 5.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self._backend = None
        self._last = None  # (poziom, wyciszone) albo None przed pierwszym odczytem
        self._resync_at = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(self.POLL_MS)
        self._timer.timeout.connect(self._poll)

    # --- cykl życia ---
    def start(self):
        if self._timer.isActive():
            return
        if self._backend is None:
            self._backend = VolumeBackend()
        self._last = None
        self._resync_at = time.monotonic() + self.RESYNC_S
        self._last = self._read()  # stan wyjściowy bez emisji
        self._timer.start()

    def stop(self):
        self._timer.stop()
        self._last = None

    def is_running(self):
        return self._timer.isActive()

    # --- odczyt ---
    def _read(self):
        backend = self._backend
        if backend is None:
            return None
        level = backend.get()
        if level is None:
            return None
        muted = backend.get_mute()
        return (int(level), bool(muted))

    def _check(self):
        """Odczytuje stan i emituje sygnał, gdy się zmienił. Zwraca stan albo None."""
        state = self._read()
        if state is None:
            return None
        if self._last is not None and state != self._last:
            self._last = state
            self.volume_changed.emit(state[0], state[1])
        else:
            self._last = state
        return state

    def _poll(self):
        self._check()
        now = time.monotonic()
        if now >= self._resync_at and self._backend is not None:
            self._resync_at = now + self.RESYNC_S
            # ponowne otwarcie urządzenia; ewentualna zmiana urządzenia = po cichu
            self._backend.reset()
            fresh = self._read()
            if fresh is not None:
                self._last = fresh

    def state(self):
        """Ostatni znany stan (poziom, wyciszone) albo None."""
        return self._last

    # --- sterowanie ---
    def set_volume(self, percent):
        """Ustawia głośność; poziom > 0 zdejmuje wyciszenie. Zwraca True przy sukcesie."""
        backend = self._backend
        if backend is None:
            return False
        ok = backend.set(int(percent))
        if ok and percent > 0 and backend.get_mute():
            backend.set_mute(False)
        self._check()
        return bool(ok)

    def set_mute(self, muted):
        backend = self._backend
        if backend is None:
            return False
        ok = backend.set_mute(bool(muted))
        self._check()
        return bool(ok)

    def toggle_mute(self):
        backend = self._backend
        if backend is None:
            return False
        current = backend.get_mute()
        if current is None:
            return False
        return self.set_mute(not current)


# --------------------------------------------------------------------------
# Obserwator jasności ekranu (dla popupu jasności)
# --------------------------------------------------------------------------
class BrightnessWatcher(QObject):
    """Wykrywa zmiany jasności ekranu i pozwala ją ustawiać z popupu.

    Działa niezależnie od QuickControlsPanel. Co POLL_MS zleca w wątku roboczym odczyt
    jasności i emituje brightness_changed(poziom 0-100), gdy różni się od poprzedniej.
    Pierwszy odczyt po start() tylko ustawia stan wyjściowy (bez sygnału), dlatego
    zmiany dokonane, gdy watcher był zatrzymany (np. przy rozwiniętym pasku), nie
    wywołują popupu.

    Spójność z własnymi zapisami (set_brightness):
      * zapisy są łączone - gdy trwa zapis, kolejne wartości zastępują się nawzajem i
        wychodzi tylko najnowsza (płynne przeciąganie suwaka na wolnym monitorze),
      * odczyt zlecony przed zapisem albo zakończony w trakcie zapisu jest odrzucany,
      * tuż po zapisie przez SETTLE_S odczyty są pomijane (część monitorów DDC/CI
        przez chwilę zgłasza starą wartość).

    Gdy monitor nie obsługuje jasności (brak DDC/CI, brak pakietu), watcher jest
    „niedostępny” i ponawia odczyt najwyżej co RETRY_S sekund."""

    brightness_changed = Signal(int)

    # sygnały wewnętrzne: wyniki z wątku roboczego dostarczane w wątku GUI
    _read_done = Signal(int, object)  # generacja zlecenia, poziom albo None
    _write_done = Signal(bool)

    POLL_MS = 1200
    RETRY_S = 10.0
    SETTLE_S = 0.5

    def __init__(self, parent=None):
        super().__init__(parent)
        self._last = None          # ostatni znany poziom albo None przed pierwszym odczytem
        self._gen = 0              # zmienia się przy start/stop i każdym zapisie
        self._available = None     # None = jeszcze nie wiadomo
        self._retry_at = 0.0
        self._hold_until = 0.0     # do tej chwili odczyty są pomijane (po zapisie)
        self._read_busy = False
        self._write_busy = False
        self._pending = None       # najnowsza wartość czekająca na zapis
        self._timer = QTimer(self)
        self._timer.setInterval(self.POLL_MS)
        self._timer.timeout.connect(self._poll)
        self._read_done.connect(self._on_read_done)
        self._write_done.connect(self._on_write_done)

    # --- cykl życia ---
    def start(self):
        """Rozpoczyna obserwację; pierwszy odczyt jest tylko stanem wyjściowym."""
        if self._timer.isActive():
            return
        self._last = None
        self._gen += 1
        self._retry_at = 0.0
        self._timer.start()
        self._request_read()

    def stop(self):
        """Zatrzymuje obserwację; wyniki zleconych odczytów są odrzucane.
        Zapis, który już trwa lub czeka, nadal się dokończy (zmiana użytkownika nie ginie)."""
        self._timer.stop()
        self._last = None
        self._gen += 1

    def is_running(self):
        return self._timer.isActive()

    # --- stan ---
    @property
    def available(self):
        """True / False albo None, gdy jeszcze nie sprawdzono."""
        return self._available

    def level(self):
        """Ostatni znany poziom jasności albo None."""
        return self._last

    # --- sterowanie ---
    def set_brightness(self, percent):
        """Ustawia jasność (0-100) w wątku roboczym. Wynik od razu staje się stanem
        „znanym”, więc własna zmiana nie wywoła sygnału brightness_changed."""
        percent = max(0, min(100, int(percent)))
        self._gen += 1  # odczyty zlecone wcześniej są już nieaktualne
        self._last = percent
        self._pending = percent
        self._flush_write()

    # --- zapis ---
    def _flush_write(self):
        if self._write_busy or self._pending is None:
            return
        value, self._pending = self._pending, None
        self._write_busy = True
        _BRIGHTNESS_EXECUTOR.submit(self._write_job, value)

    def _write_job(self, value):
        self._safe_emit(self._write_done, bool(brightness_write(value)))

    def _on_write_done(self, ok):
        self._write_busy = False
        now = time.monotonic()
        self._hold_until = now + self.SETTLE_S
        if not ok:
            # monitor odmówił - zapomnij stan, następny udany odczyt będzie nowym wyjściowym
            self._pending = None
            self._available = False
            self._retry_at = now + self.RETRY_S
            self._last = None
            return
        self._flush_write()

    # --- odczyt ---
    def _poll(self):
        if self._available is False and time.monotonic() < self._retry_at:
            return
        self._request_read()

    def _request_read(self):
        if self._read_busy:
            return
        self._read_busy = True
        _BRIGHTNESS_EXECUTOR.submit(self._read_job, self._gen)

    def _read_job(self, gen):
        self._safe_emit(self._read_done, gen, brightness_read())

    def _on_read_done(self, gen, value):
        self._read_busy = False
        if not self._timer.isActive() or gen != self._gen:
            return  # zatrzymany albo wynik starszy niż ostatni zapis / start
        if self._pending is not None or self._write_busy:
            return  # zapis w toku - ten odczyt mógł zobaczyć stan sprzed zapisu
        now = time.monotonic()
        if now < self._hold_until:
            return
        if value is None:
            self._available = False
            self._retry_at = now + self.RETRY_S
            return
        self._available = True
        level = max(0, min(100, int(value)))
        if self._last is None:
            self._last = level  # stan wyjściowy bez sygnału
        elif level != self._last:
            self._last = level
            self.brightness_changed.emit(level)

    @staticmethod
    def _safe_emit(signal, *args):
        """Emituje sygnał z wątku roboczego; ignoruje już usunięty obiekt."""
        try:
            signal.emit(*args)
        except RuntimeError:
            pass


# --------------------------------------------------------------------------
# Wybór urządzenia wejściowego / wyjściowego audio (MMDevice + IPolicyConfig)
# --------------------------------------------------------------------------
_AUDIO_FLOW = {"output": 0, "input": 1}  # eRender, eCapture
_DEVICE_STATE_ACTIVE = 1
_DEVICE_NAMES = {}  # id urządzenia -> przyjazna nazwa (nazwy rzadko się zmieniają)
_POLICY = None  # (interfejs IPolicyConfig, CLSID) - budowane przy pierwszym użyciu


@contextlib.contextmanager
def _com_scope():
    """COM w wątku roboczym: inicjalizacja i zwolnienie (wątek GUI ma ją od Qt/comtypes)."""
    initialized = False
    try:
        import comtypes

        comtypes.CoInitialize()
        initialized = True
    except Exception:  # noqa: BLE001 - brak comtypes zgłosi dopiero właściwa operacja
        pass
    try:
        yield
    finally:
        if initialized:
            try:
                comtypes.CoUninitialize()
            except Exception:  # noqa: BLE001
                pass


def _device_enumerator():
    import comtypes
    from pycaw.constants import CLSID_MMDeviceEnumerator
    from pycaw.pycaw import IMMDeviceEnumerator

    return comtypes.CoCreateInstance(
        CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, comtypes.CLSCTX_INPROC_SERVER
    )


def _load_friendly_names():
    try:
        from pycaw.pycaw import AudioUtilities

        for device in AudioUtilities.GetAllDevices():
            name = getattr(device, "FriendlyName", None)
            if device.id and name:
                _DEVICE_NAMES[device.id] = name
    except Exception:  # noqa: BLE001 - lista nazw jest tylko kosmetyką
        pass


def _read_devices(kind):
    enumerator = _device_enumerator()
    flow = _AUDIO_FLOW[kind]
    collection = enumerator.EnumAudioEndpoints(flow, _DEVICE_STATE_ACTIVE)
    ids = [collection.Item(i).GetId() for i in range(collection.GetCount())]
    if any(device_id not in _DEVICE_NAMES for device_id in ids):
        _load_friendly_names()
    devices = [(device_id, _DEVICE_NAMES.get(device_id) or device_id[-12:]) for device_id in ids]
    default_id = ""
    try:
        default_id = enumerator.GetDefaultAudioEndpoint(flow, 1).GetId()  # 1 = eMultimedia
    except Exception:  # noqa: BLE001 - brak urządzenia domyślnego
        pass
    return devices, default_id


def audio_devices_read(kind):
    """Zwraca ([(id, nazwa)], id_domyślnego, błąd). Błąd to klucz tłumaczenia albo "".
    Wywoływane w wątku roboczym; nigdy nie rzuca wyjątku."""
    try:
        with _com_scope():
            devices, default_id = _read_devices(kind)
        return devices, default_id, ""
    except ImportError:
        return [], "", "sys_audio_lib_missing"
    except Exception:  # noqa: BLE001
        return [], "", "sys_audio_devices_unavailable"


def _policy_interface():
    """Nieudokumentowany, ale powszechnie używany interfejs IPolicyConfig (jedyny sposób
    zmiany domyślnego urządzenia audio). Zdefiniowany leniwie, by brak comtypes nie
    przeszkadzał w imporcie modułu."""
    global _POLICY
    if _POLICY is None:
        from ctypes import HRESULT, c_int, c_void_p
        from ctypes.wintypes import LPCWSTR

        from comtypes import COMMETHOD, GUID, IUnknown

        def stub(name, argc):  # metody, których nie wywołujemy - ważna tylko kolejność w vtable
            return COMMETHOD([], HRESULT, name, *[(["in"], c_void_p, f"a{i}") for i in range(argc)])

        class IPolicyConfig(IUnknown):
            _iid_ = GUID("{F8679F50-850A-41CF-9C72-430F290290C8}")
            _methods_ = (
                stub("GetMixFormat", 2),
                stub("GetDeviceFormat", 3),
                stub("ResetDeviceFormat", 1),
                stub("SetDeviceFormat", 3),
                stub("GetProcessingPeriod", 4),
                stub("SetProcessingPeriod", 2),
                stub("GetShareMode", 2),
                stub("SetShareMode", 2),
                stub("GetPropertyValue", 3),
                stub("SetPropertyValue", 3),
                COMMETHOD(
                    [], HRESULT, "SetDefaultEndpoint",
                    (["in"], LPCWSTR, "pszDeviceId"), (["in"], c_int, "role"),
                ),
                stub("SetEndpointVisibility", 2),
            )

        _POLICY = (IPolicyConfig, GUID("{870AF99C-171D-4F9E-AF0D-E63DF40C2BC9}"))
    return _POLICY


def audio_set_default(device_id):
    """Ustawia urządzenie jako domyślne (konsola, multimedia, komunikacja).
    Zwraca (powodzenie, tekst_błędu). Wywoływane w wątku roboczym; nie rzuca."""
    try:
        import comtypes

        with _com_scope():
            interface, clsid = _policy_interface()
            policy = comtypes.CoCreateInstance(clsid, interface, comtypes.CLSCTX_ALL)
            for role in (0, 1, 2):  # eConsole, eMultimedia, eCommunications
                policy.SetDefaultEndpoint(device_id, role)
            del policy
        return True, ""
    except ImportError:
        return False, "sys_audio_lib_missing"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


# --------------------------------------------------------------------------
# Mikser głośności aplikacji (sesje audio pycaw)
# --------------------------------------------------------------------------
def _resolve_indirect(text):
    """Rozwija zasoby Windows w rodzaju "@%SystemRoot%\\System32\\AudioSrv.Dll,-202"."""
    if not text or not text.startswith("@"):
        return text or ""
    try:
        import ctypes

        buffer = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shlwapi.SHLoadIndirectString(text, buffer, len(buffer), None) == 0:
            return buffer.value
    except Exception:  # noqa: BLE001
        pass
    return ""


def _pretty_process_name(name):
    if name.lower().endswith(".exe"):
        name = name[:-4]
    return name[:1].upper() + name[1:] if name.islower() else name


class MixerBackend:
    """Sesje audio domyślnego urządzenia wyjściowego, zgrupowane per aplikacja.

    Wpis: {"key", "name" ("" = nieznana), "volume" 0-100, "muted", "active"}.
    Wywoływane w wątku GUI (szybkie wywołania COM, jak AudioEndpointBackend).
    `error` to klucz tłumaczenia, `detail` - surowy tekst wyjątku.
    """

    RETRY_INTERVAL_S = 3.0

    def __init__(self):
        self.error = ""
        self.detail = ""
        self._next_try = 0.0
        self._names = {}  # pid -> nazwa procesu (bez ponownych zapytań do psutil)

    @staticmethod
    def _sessions():
        from pycaw.pycaw import AudioUtilities

        return AudioUtilities.GetAllSessions()

    def _identify(self, session):
        """Zwraca (klucz grupy, nazwa do wyświetlenia albo "")."""
        pid = int(getattr(session, "ProcessId", 0) or 0)
        display = ""
        try:
            display = _resolve_indirect(getattr(session, "DisplayName", "") or "")
        except Exception:  # noqa: BLE001
            pass
        if pid == 0:
            return "system", display
        proc = self._names.get(pid)
        if proc is None:
            proc = ""
            try:
                proc = session.Process.name()
            except Exception:  # noqa: BLE001 - proces zniknął / brak uprawnień
                pass
            self._names[pid] = proc
        if proc:
            return proc.lower(), display or _pretty_process_name(proc)
        return f"pid:{pid}", display

    def _fail(self, key, exc):
        self.error = key
        self.detail = str(exc)
        self._next_try = time.monotonic() + self.RETRY_INTERVAL_S

    def read(self):
        """Zwraca (lista wpisów, błąd)."""
        if self.error and time.monotonic() < self._next_try:
            return [], self.error
        try:
            sessions = list(self._sessions())
        except ImportError as exc:
            self._fail("sys_audio_lib_missing", exc)
            return [], self.error
        except Exception as exc:  # noqa: BLE001
            self._fail("sys_mixer_unavailable", exc)
            return [], self.error
        self.error = self.detail = ""
        groups = {}
        seen_pids = set()
        for session in sessions:
            try:
                if int(getattr(session, "State", 1)) == 2:  # wygasła sesja
                    continue
                volume = session.SimpleAudioVolume
                level = int(round(volume.GetMasterVolume() * 100))
                muted = bool(volume.GetMute())
                active = int(getattr(session, "State", 1)) == 1
                seen_pids.add(int(getattr(session, "ProcessId", 0) or 0))
                key, name = self._identify(session)
            except Exception:  # noqa: BLE001 - uszkodzona sesja pomijamy
                continue
            group = groups.setdefault(
                key, {"key": key, "name": name, "volume": 0, "muted": True, "active": False}
            )
            group["name"] = group["name"] or name
            group["volume"] = max(group["volume"], level)
            group["muted"] = group["muted"] and muted
            group["active"] = group["active"] or active
        self._names = {pid: n for pid, n in self._names.items() if pid in seen_pids}
        entries = sorted(groups.values(), key=lambda e: (e["name"] or "~").lower())
        return entries, ""

    def _apply(self, key, func):
        try:
            done = False
            for session in self._sessions():
                try:
                    if self._identify(session)[0] != key:
                        continue
                    func(session.SimpleAudioVolume)
                    done = True
                except Exception:  # noqa: BLE001
                    continue
            return done
        except Exception:  # noqa: BLE001
            return False

    def set_volume(self, key, percent):
        level = max(0, min(100, percent)) / 100.0
        return self._apply(key, lambda v: v.SetMasterVolume(level, None))

    def set_mute(self, key, muted):
        return self._apply(key, lambda v: v.SetMute(1 if muted else 0, None))


# --------------------------------------------------------------------------
# Interfejs
# --------------------------------------------------------------------------
PANEL_QSS = f"""
QFrame#CtrlCard {{
    background: {BG_CARD}; border: 1px solid {BORDER_SOFT}; border-radius: 12px;
}}
QLabel#CtrlTitle {{
    color: {MUTED}; font-size: 10px; font-weight: 700; background: transparent;
}}
QLabel#CtrlValue {{
    color: {TEXT}; font-size: 12px; font-weight: 700; background: transparent;
}}
QLabel#CtrlHint {{
    color: {MUTED}; font-size: 10px; background: transparent;
}}
QSlider::groove:horizontal {{
    height: 4px; border-radius: 2px; background: rgba(255, 255, 255, 0.10);
}}
QSlider::sub-page:horizontal {{
    height: 4px; border-radius: 2px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 {VIOLET}, stop:1 {SKY});
}}
QSlider::handle:horizontal {{
    width: 12px; height: 12px; margin: -4px 0; border-radius: 6px;
    background: #FFFFFF; border: 2px solid {VIOLET};
}}
QSlider::handle:horizontal:hover {{ border: 2px solid {SKY}; }}
QSlider:disabled::sub-page:horizontal {{ background: rgba(255, 255, 255, 0.12); }}
QSlider::handle:horizontal:disabled {{ background: {MUTED}; border: 2px solid {BORDER_SOFT}; }}
QPushButton#QuickMute {{
    color: {MUTED}; background: {BG_CARD}; border: 1px solid {BORDER_SOFT};
    border-radius: 12px; padding: 5px 10px; font-size: 12px; font-weight: 700;
}}
QPushButton#QuickMute:hover {{ color: {TEXT}; border-color: {SKY}; }}
QPushButton#QuickMute:checked {{
    color: #FFFFFF; border: 1px solid #EF4444; background: rgba(239, 68, 68, 0.28);
}}
QPushButton#QuickMute:checked:hover {{ border: 1px solid #F87171; }}
QPushButton#QuickMute:disabled {{
    color: {MUTED}; background: transparent; border: 1px dashed {BORDER_SOFT};
}}
QPushButton#Toggle {{
    color: {MUTED}; background: {BG_CARD}; border: 1px solid {BORDER_SOFT};
    border-radius: 12px; padding: 6px 10px; font-size: 12px; font-weight: 700;
}}
QPushButton#Toggle:hover {{ color: {TEXT}; border-color: {SKY}; }}
QPushButton#Toggle:checked {{
    color: #FFFFFF; border: 1px solid {VIOLET};
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 rgba(139, 92, 246, 0.55), stop:1 rgba(59, 130, 246, 0.55));
}}
QPushButton#Toggle:checked:hover {{ border: 1px solid {SKY}; }}
QPushButton#Toggle:disabled {{
    color: {MUTED}; background: transparent; border: 1px dashed {BORDER_SOFT};
}}
QComboBox#DeviceCombo {{
    color: {TEXT}; background: rgba(255, 255, 255, 0.06); border: 1px solid {BORDER_SOFT};
    border-radius: 8px; padding: 1px 22px 1px 8px; font-size: 11px;
}}
QComboBox#DeviceCombo:hover {{ border-color: {SKY}; }}
QComboBox#DeviceCombo:disabled {{
    color: {MUTED}; background: transparent; border: 1px dashed {BORDER_SOFT};
}}
QComboBox#DeviceCombo::drop-down {{ border: none; width: 20px; }}
QComboBox#DeviceCombo::down-arrow {{ image: none; width: 0px; height: 0px; }}
QComboBox#DeviceCombo QAbstractItemView {{
    color: {TEXT}; background: {BG_DEEP}; border: 1px solid {BORDER_SOFT};
    selection-background-color: rgba(139, 92, 246, 0.45); outline: 0; font-size: 11px;
}}
QLabel#MixName {{ color: {TEXT}; font-size: 11px; background: transparent; }}
QWidget#MixerBody {{ background: transparent; }}
QScrollArea#MixerScroll {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 6px; margin: 0; }}
QScrollBar::handle:vertical {{
    background: rgba(255, 255, 255, 0.22); border-radius: 3px; min-height: 16px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QPushButton#MixMute {{
    color: {MUTED}; background: transparent; border: 1px solid {BORDER_SOFT};
    border-radius: 8px; font-size: 11px; padding: 0;
}}
QPushButton#MixMute:hover {{ color: {TEXT}; border-color: {SKY}; }}
QPushButton#MixMute:checked {{
    color: #FFFFFF; border: 1px solid #EF4444; background: rgba(239, 68, 68, 0.28);
}}
"""

# Ikona + klucz tłumaczenia etykiety przełączników radiowych
_TOGGLE_SPECS = (
    ("wifi", "📶  ", "sys_wifi"),
    ("bluetooth", "ᛒ  ", "sys_bluetooth"),
    ("airplane", "✈  ", "sys_airplane"),
)

# Zmiana jednego radia zmienia też stan powiązanych przycisków (odświeżamy je po operacji).
_LINKED_RADIOS = {"airplane": ("wifi", "bluetooth"), "wifi": ("airplane",), "bluetooth": ("airplane",)}

# Gdy klucza brak w config["modules"], kontrolka podąża za wskazanymi kluczami.
_KEY_FALLBACKS = {"mic": ("volume",), "mixer": ("volume",), "airplane": ("wifi", "bluetooth")}

# Opis dwóch torów audio. "output" = głośniki (klucz "volume"), "input" = mikrofon ("mic").
_AUDIO_SPECS = {
    "output": {
        "title": "sys_volume",
        "none": "sys_audio_none",  # krótka podpowiedź: brak urządzenia
        "no_level": "sys_audio_unavailable",  # urządzenie jest, ale bez regulacji poziomu
        "icon_live": "🔊",
        "icon_muted": "🔇",
        "label_live": "sys_output_unmuted",
        "label_muted": "sys_output_muted",
        "tip_mute": "sys_mute_output",
        "tip_unmute": "sys_unmute_output",
        "device_title": "sys_audio_output",
        "device_tip": "sys_audio_output_device",
        "no_devices": "sys_audio_no_output",
    },
    "input": {
        "title": "sys_mic",
        "none": "sys_mic_none",
        "no_level": "sys_mic_unavailable",
        "icon_live": "🎙",
        "icon_muted": "🚫",
        "label_live": "sys_input_unmuted",
        "label_muted": "sys_input_muted",
        "tip_mute": "sys_mute_input",
        "tip_unmute": "sys_unmute_input",
        "device_title": "sys_audio_input",
        "device_tip": "sys_audio_input_device",
        "no_devices": "sys_audio_no_input",
    },
}


class SliderCard(QFrame):
    """Kompaktowa, jednowierszowa karta: tytuł | suwak 0-100 | odczyt w %.

    Gdy kontrolka jest niedostępna, suwak i odczyt znikają, a w ich miejscu
    pojawia się krótka podpowiedź (wysokość karty się nie zmienia).
    """

    TITLE_WIDTH = 88
    ROW_HEIGHT = 30

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setObjectName("CtrlCard")
        self.setMinimumHeight(self.ROW_HEIGHT)

        self.title = QLabel(title.upper())
        self.title.setObjectName("CtrlTitle")
        self.title.setMinimumWidth(self.TITLE_WIDTH)
        self.value = QLabel("—")
        self.value.setObjectName("CtrlValue")
        self.value.setMinimumWidth(34)
        self.value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.hint = QLabel("")
        self.hint.setObjectName("CtrlHint")
        self.hint.setVisible(False)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setFixedHeight(18)
        self.slider.setCursor(Qt.PointingHandCursor)
        self.slider.setFocusPolicy(Qt.NoFocus)

        row = QHBoxLayout(self)
        row.setContentsMargins(12, 4, 12, 4)
        row.setSpacing(8)
        row.addWidget(self.title)
        row.addWidget(self.hint, 1)
        row.addWidget(self.slider, 1)
        row.addWidget(self.value)

    def set_title(self, title):
        self.title.setText(title.upper())

    def set_percent(self, percent):
        """Ustawia suwak bez emitowania sygnałów (odświeżanie z systemu)."""
        self.slider.blockSignals(True)
        self.slider.setValue(percent)
        self.slider.blockSignals(False)
        self.value.setText(f"{percent}%")

    def set_unavailable(self, reason):
        self.slider.setEnabled(False)
        self.slider.setVisible(False)
        self.value.setText("—")
        self.value.setVisible(False)
        self.hint.setText(reason)
        self.hint.setVisible(True)
        self.setToolTip(reason)

    def set_available(self):
        self.slider.setEnabled(True)
        self.slider.setVisible(True)
        self.value.setVisible(True)
        self.hint.setVisible(False)
        self.setToolTip("")


class DeviceCombo(QComboBox):
    """Lista urządzeń audio. Zgłasza otwarcie/zamknięcie rozwijanej listy, bo pasek
    nie może się zwinąć, gdy kursor jest nad listą (to osobne okno)."""

    popup_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.popup_visible = False
        self.setObjectName("DeviceCombo")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(8)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)  # długa nazwa nie poszerza paska
        self.setFixedHeight(22)
        self.view().setTextElideMode(Qt.ElideRight)

    def wheelEvent(self, event):
        event.ignore()  # kółko myszy przewija panel, a nie zmienia urządzenia

    def showPopup(self):
        self.popup_visible = True
        self.popup_changed.emit(True)
        super().showPopup()

    def hidePopup(self):
        super().hidePopup()
        self.popup_visible = False
        self.popup_changed.emit(False)

    def paintEvent(self, event):
        super().paintEvent(event)  # strzałkę rysujemy sami (QSS ukrywa domyślną)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = QColor(TEXT if self.isEnabled() else MUTED)
        pen = QPen(color if color.isValid() else QColor("#FFFFFF"))
        pen.setWidthF(1.6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        cx, cy = self.width() - 12.0, self.height() / 2.0
        painter.drawPolyline([QPointF(cx - 3.5, cy - 1.5), QPointF(cx, cy + 2.0), QPointF(cx + 3.5, cy - 1.5)])
        painter.end()


class DeviceCard(QFrame):
    """Jednowierszowa karta: tytuł | lista urządzeń audio."""

    def __init__(self, title, tip, parent=None):
        super().__init__(parent)
        self.setObjectName("CtrlCard")
        self.setMinimumHeight(SliderCard.ROW_HEIGHT)
        self._tip = tip
        self.title = QLabel(title.upper())
        self.title.setObjectName("CtrlTitle")
        self.title.setMinimumWidth(SliderCard.TITLE_WIDTH)
        self.combo = DeviceCombo()
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 4, 12, 4)
        row.setSpacing(8)
        row.addWidget(self.title)
        row.addWidget(self.combo, 1)

    def set_texts(self, title, tip):
        self.title.setText(title.upper())
        self._tip = tip

    def set_devices(self, devices, current_id):
        """Wypełnia listę; zaznaczone jest urządzenie domyślne. Bez emitowania sygnałów."""
        combo = self.combo
        combo.blockSignals(True)
        combo.clear()
        selected = 0
        for index, (device_id, name) in enumerate(devices):
            combo.addItem(name, device_id)
            combo.setItemData(index, name, Qt.ToolTipRole)
            if device_id == current_id:
                selected = index
        combo.setCurrentIndex(selected)
        combo.setEnabled(bool(devices))
        combo.blockSignals(False)
        combo.setToolTip(f"{self._tip}\n{combo.currentText()}")

    def set_unavailable(self, text):
        combo = self.combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(text)
        combo.setEnabled(False)
        combo.blockSignals(False)
        combo.setToolTip(text)


class MixerRow(QWidget):
    """Wiersz miksera: [wycisz] nazwa aplikacji | suwak | wartość."""

    volume_changed = Signal(str, int)
    mute_clicked = Signal(str, bool)

    HEIGHT = 26
    NAME_WIDTH = 84

    def __init__(self, key, parent=None):
        super().__init__(parent)
        self.key = key
        self._active = None
        self.setFixedHeight(self.HEIGHT)
        self.mute = QPushButton("🔊")
        self.mute.setObjectName("MixMute")
        self.mute.setCheckable(True)
        self.mute.setFixedSize(26, 22)
        self.mute.setCursor(Qt.PointingHandCursor)
        self.mute.setFocusPolicy(Qt.NoFocus)
        self.name = QLabel("")
        self.name.setObjectName("MixName")
        self.name.setFixedWidth(self.NAME_WIDTH)
        self.name.ensurePolished()
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setFixedHeight(18)
        self.slider.setCursor(Qt.PointingHandCursor)
        self.slider.setFocusPolicy(Qt.NoFocus)
        self.value = QLabel("0%")
        self.value.setObjectName("CtrlValue")
        self.value.setMinimumWidth(34)
        self.value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addWidget(self.mute)
        row.addWidget(self.name)
        row.addWidget(self.slider, 1)
        row.addWidget(self.value)
        self.slider.valueChanged.connect(self._on_slider)
        self.mute.clicked.connect(lambda checked: self.mute_clicked.emit(self.key, checked))

    def _on_slider(self, value):
        self.value.setText(f"{value}%")
        self.volume_changed.emit(self.key, value)

    def set_percent(self, percent):
        self.slider.blockSignals(True)
        self.slider.setValue(percent)
        self.slider.blockSignals(False)
        self.value.setText(f"{percent}%")

    def set_muted(self, muted):
        self.mute.setChecked(muted)
        self.mute.setText("🔇" if muted else "🔊")

    def update_entry(self, entry, translate):
        """Odświeża wiersz z danych systemu (nie rusza suwaka, który użytkownik przeciąga)."""
        name = entry["name"] or translate("sys_mixer_unknown_app")
        self.name.setText(self.name.fontMetrics().elidedText(name, Qt.ElideRight, self.NAME_WIDTH))
        self.name.setToolTip(name)
        if bool(entry["active"]) != self._active:  # nieaktywne (cichy) wiersze przygaszone
            self._active = bool(entry["active"])
            color = TEXT if self._active else MUTED
            self.name.setStyleSheet(f"color: {color}; font-size: 11px; background: transparent;")
        if not self.slider.isSliderDown():
            self.set_percent(entry["volume"])
        self.set_muted(entry["muted"])
        self.slider.setToolTip(translate("sys_mixer_app_volume", app=name))
        self.value.setToolTip(translate("sys_mixer_app_value", app=name, value=entry["volume"]))
        self.mute.setToolTip(
            translate("sys_mixer_unmute_app" if entry["muted"] else "sys_mixer_mute_app", app=name)
        )


class MixerCard(QFrame):
    """Karta miksera: tytuł i lista wierszy (przewijana po przekroczeniu MAX_VISIBLE)."""

    volume_changed = Signal(str, int)
    mute_clicked = Signal(str, bool)
    layout_changed = Signal()  # zmieniła się wysokość karty

    MAX_VISIBLE = 4
    ROW_SPACING = 4

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setObjectName("CtrlCard")
        self._rows = {}
        self._order = []
        self._mode = ""  # "" | "message" | "rows"

        self.title = QLabel(title.upper())
        self.title.setObjectName("CtrlTitle")
        self.hint = QLabel("")
        self.hint.setObjectName("CtrlHint")
        self.hint.setWordWrap(True)
        self.body = QWidget()
        self.body.setObjectName("MixerBody")
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(self.ROW_SPACING)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("MixerScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.setWidget(self.body)
        self.scroll.setVisible(False)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 6, 12, 6)
        outer.setSpacing(4)
        outer.addWidget(self.title)
        outer.addWidget(self.hint)
        outer.addWidget(self.scroll)

    def set_title(self, title):
        self.title.setText(title.upper())

    def _clear_rows(self):
        for row in self._rows.values():
            self.body_layout.removeWidget(row)
            row.deleteLater()
        self._rows = {}
        self._order = []

    def show_message(self, text, detail=""):
        """Zamiast listy: krótka informacja (brak aplikacji, błąd)."""
        changed = self._mode != "message"
        if changed:
            self._clear_rows()
            self._mode = "message"
            self.scroll.setVisible(False)
            self.hint.setVisible(True)
        self.hint.setText(text)
        self.setToolTip(f"{text}\n{detail}" if detail else "")
        if changed:
            self.layout_changed.emit()

    def set_entries(self, entries, translate):
        keys = [entry["key"] for entry in entries]
        relayout = self._mode != "rows" or keys != self._order
        if relayout:
            self._clear_rows()
            for entry in entries:
                row = MixerRow(entry["key"])
                row.volume_changed.connect(self.volume_changed)
                row.mute_clicked.connect(self.mute_clicked)
                self.body_layout.addWidget(row)
                self._rows[entry["key"]] = row
            self._order = keys
            self._mode = "rows"
            visible = min(len(keys), self.MAX_VISIBLE)
            self.scroll.setFixedHeight(
                visible * MixerRow.HEIGHT + max(0, visible - 1) * self.ROW_SPACING
            )
            self.hint.setVisible(False)
            self.scroll.setVisible(True)
            self.setToolTip("")
        for entry in entries:
            self._rows[entry["key"]].update_entry(entry, translate)
        if relayout:
            self.layout_changed.emit()

    def is_dragging(self):
        return any(row.slider.isSliderDown() for row in self._rows.values())

    def row_muted(self, key):
        row = self._rows.get(key)
        return bool(row and row.mute.isChecked())

    def set_row_muted(self, key, muted):
        row = self._rows.get(key)
        if row is not None:
            row.set_muted(muted)


class QuickControlsPanel(QWidget):
    """Panel: wyciszenie, głośność i urządzenia audio, mikser aplikacji, jasność, Wi-Fi,
    Bluetooth, tryb samolotowy.

    Pokazuje tylko włączone klucze (patrz docstring modułu)."""

    # sygnały dla wyników z wątku roboczego (dostarczane w wątku GUI)
    _brightness_read = Signal(object)
    _brightness_written = Signal(bool)
    _radio_state = Signal(str, object, str)  # klucz, stan (True/False/None), błąd
    _devices_ready = Signal(str, object, str, str)  # rodzaj, [(id, nazwa)], id domyślnego, błąd
    _device_switched = Signal(str, bool, str)  # rodzaj, powodzenie, nazwa urządzenia

    content_changed = Signal()  # zmieniła się wysokość panelu (np. liczba aplikacji w mikserze)
    released = Signal()  # zamknięto listę urządzeń - pasek może znów sprawdzić kursor

    AUDIO_POLL_MS = 1000
    DEVICE_POLL_MS = 5000
    MIXER_WRITE_MS = 40  # zapis głośności aplikacji podczas przeciągania suwaka (throttling)
    BRIGHTNESS_DEBOUNCE_MS = 150

    def __init__(self, enabled_keys, parent=None, lang=DEFAULT_LANG):
        super().__init__(parent)
        self.setStyleSheet(PANEL_QSS)
        self._enabled = enabled_keys
        self.lang = lang
        self._brightness_ok = None  # None = jeszcze nie sprawdzono
        self._brightness_hint = None  # klucz tłumaczenia podpowiedzi albo None
        self._pending_brightness = None
        self._radio_buttons = {}
        self._radio_busy = set()
        self._radio_last = {}  # klucz -> (stan, błąd) ostatnio zgłoszony przez wątek roboczy

        # tory audio: "output" (głośniki) i "input" (mikrofon) - karty, backendy, przyciski
        self._audio_kinds = tuple(kind for kind in ("output", "input") if self._has_audio(kind))
        self._backends = {}
        self._cards = {}
        self._mute_buttons = {}
        self.volume_backend = None
        self.mic_backend = None
        self.volume_card = None
        self.mic_card = None
        self.brightness_card = None

        # urządzenia audio (listy wyboru) i mikser aplikacji
        self._device_cards = {}
        self._device_data = {}  # rodzaj -> (urządzenia, id domyślnego, błąd)
        self._device_jobs = set()  # rodzaje, dla których trwa odczyt/zmiana w wątku roboczym
        self._default_ids = {}
        self.mixer_card = None
        self._mixer_backend = None
        self._mixer_pending = {}

        self._devices_ready.connect(self._on_devices_ready)
        self._device_switched.connect(self._on_device_switched)
        self._brightness_read.connect(self._on_brightness_read)
        self._brightness_written.connect(self._on_brightness_written)
        self._radio_state.connect(self._on_radio_state)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        if self._audio_kinds:
            self._build_mute_row(layout)
        for kind in self._audio_kinds:
            self._build_device_card(layout, kind)
            self._build_audio_card(layout, kind)
        if self._on("mixer"):
            self._build_mixer(layout)
        if self._on("brightness"):
            self._build_brightness(layout)
        if self._on("wifi") or self._on("bluetooth") or self._on("airplane"):
            self._build_toggles(layout)
        layout.addStretch(1)

        self._audio_timer = QTimer(self)
        self._audio_timer.setInterval(self.AUDIO_POLL_MS)
        self._audio_timer.timeout.connect(self._poll_audio)

        self._devices_timer = QTimer(self)
        self._devices_timer.setInterval(self.DEVICE_POLL_MS)
        self._devices_timer.timeout.connect(self._poll_devices)

        self._mixer_timer = QTimer(self)
        self._mixer_timer.setSingleShot(True)
        self._mixer_timer.setInterval(self.MIXER_WRITE_MS)
        self._mixer_timer.timeout.connect(self._flush_mixer)

        self._brightness_timer = QTimer(self)
        self._brightness_timer.setSingleShot(True)
        self._brightness_timer.setInterval(self.BRIGHTNESS_DEBOUNCE_MS)
        self._brightness_timer.timeout.connect(self._flush_brightness)

        for kind in self._audio_kinds:
            self._refresh_audio(kind, force=True)

    def _on(self, key):
        if key in self._enabled:
            return bool(self._enabled[key])
        return any(bool(self._enabled.get(other, False)) for other in _KEY_FALLBACKS.get(key, ()))

    def _has_audio(self, kind):
        # wyjście: klucz "volume"; mikrofon: "mic" (gdy go brak w konfiguracji - jak "volume")
        return self._on("volume") if kind == "output" else self._on("mic")

    def popup_open(self):
        """Czy rozwinięta jest lista urządzeń (pasek nie może się wtedy zwinąć)."""
        return any(card.combo.popup_visible for card in self._device_cards.values())

    def _t(self, key, **kwargs):
        return t(key, self.lang, **kwargs)

    # ------------------------------------------------------------ język
    def set_language(self, lang):
        """Zmienia język i odświeża wszystkie napisy panelu."""
        if lang == self.lang:
            return
        self.lang = lang
        for kind in self._audio_kinds:
            spec = _AUDIO_SPECS[kind]
            self._cards[kind].set_title(self._t(spec["title"]))
            self._device_cards[kind].set_texts(self._t(spec["device_title"]), self._t(spec["device_tip"]))
            self._render_devices(kind)
            self._refresh_audio(kind, force=True)  # napisy przycisków, podpowiedzi, błędy
        if self.mixer_card is not None:
            self.mixer_card.set_title(self._t("sys_mixer"))
            self._refresh_mixer()
        if self._on("brightness"):
            self.brightness_card.set_title(self._t("sys_brightness"))
            if self._brightness_hint:
                self.brightness_card.set_unavailable(self._t(self._brightness_hint))
        for key, icon, label_key in _TOGGLE_SPECS:
            button = self._radio_buttons.get(key)
            if button is None:
                continue
            button.setText(icon + self._t(label_key))
            if not RADIO_AVAILABLE:
                button.setToolTip(self._t("sys_radio_install_hint"))
            elif key in self._radio_last:
                self._apply_radio_state(key)

    # ------------------------------------------------------------ budowa
    def _build_mute_row(self, layout):
        """Dwa przyciski szybkiego wyciszenia: wyjście i wejście (mikrofon)."""
        row = QHBoxLayout()
        row.setSpacing(8)
        for kind in self._audio_kinds:
            button = QPushButton()
            button.setObjectName("QuickMute")
            button.setCheckable(True)  # zaznaczony = wyciszony
            button.setCursor(Qt.PointingHandCursor)
            button.setFocusPolicy(Qt.NoFocus)
            button.clicked.connect(lambda checked, k=kind: self._on_mute_clicked(k, checked))
            self._mute_buttons[kind] = button
            row.addWidget(button, 1)
        layout.addLayout(row)

    def _build_audio_card(self, layout, kind):
        backend = VolumeBackend() if kind == "output" else MicrophoneBackend()
        card = SliderCard(self._t(_AUDIO_SPECS[kind]["title"]))
        card.slider.valueChanged.connect(lambda value, k=kind: self._on_level_changed(k, value))
        layout.addWidget(card)
        self._backends[kind] = backend
        self._cards[kind] = card
        if kind == "output":
            self.volume_backend, self.volume_card = backend, card
        else:
            self.mic_backend, self.mic_card = backend, card

    def _build_device_card(self, layout, kind):
        spec = _AUDIO_SPECS[kind]
        card = DeviceCard(self._t(spec["device_title"]), self._t(spec["device_tip"]))
        card.set_unavailable(self._t("sys_checking"))
        card.combo.activated.connect(lambda index, k=kind: self._on_device_chosen(k, index))
        card.combo.popup_changed.connect(self._on_popup_changed)
        layout.addWidget(card)
        self._device_cards[kind] = card

    def _build_mixer(self, layout):
        self._mixer_backend = MixerBackend()
        self.mixer_card = MixerCard(self._t("sys_mixer"))
        self.mixer_card.show_message(self._t("sys_checking"))
        self.mixer_card.volume_changed.connect(self._on_mixer_volume)
        self.mixer_card.mute_clicked.connect(self._on_mixer_mute)
        self.mixer_card.layout_changed.connect(self.content_changed)
        layout.addWidget(self.mixer_card)

    def _build_brightness(self, layout):
        self.brightness_card = SliderCard(self._t("sys_brightness"))
        self._set_brightness_unavailable("sys_checking")
        self.brightness_card.slider.valueChanged.connect(self._on_brightness_changed)
        layout.addWidget(self.brightness_card)

    def _build_toggles(self, layout):
        row = QHBoxLayout()
        row.setSpacing(8)
        airplane_button = None
        for key, icon, label_key in _TOGGLE_SPECS:
            if not self._on(key):
                continue
            button = QPushButton(icon + self._t(label_key))
            button.setObjectName("Toggle")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setFocusPolicy(Qt.NoFocus)
            button.setEnabled(RADIO_AVAILABLE)
            if not RADIO_AVAILABLE:
                button.setToolTip(self._t("sys_radio_install_hint"))
            button.clicked.connect(lambda checked, k=key: self._on_radio_clicked(k, checked))
            self._radio_buttons[key] = button
            if key == "airplane":
                airplane_button = button  # osobny, pełnej szerokości wiersz pod Wi-Fi/Bluetooth
            else:
                row.addWidget(button, 1)
        if row.count():
            layout.addLayout(row)
        if airplane_button is not None:
            layout.addWidget(airplane_button)

    # ------------------------------------------------------------ cykl życia
    def activate(self):
        """Pasek rozwinięty i zakładka widoczna: odśwież stany i włącz odpytywanie."""
        if self._audio_kinds:
            for kind in self._audio_kinds:
                self._refresh_audio(kind, force=True)
                self._refresh_devices(kind)
            self._devices_timer.start()
        if self._audio_kinds or self.mixer_card is not None:
            self._audio_timer.start()
        self._refresh_mixer()
        if self._on("brightness"):
            _BRIGHTNESS_EXECUTOR.submit(self._read_brightness_job)
        for key in self._radio_buttons:
            if RADIO_AVAILABLE:
                _EXECUTOR.submit(self._read_radio_job, key)

    def deactivate(self):
        self._audio_timer.stop()
        self._devices_timer.stop()

    # ------------------------------------------------------------ audio
    def _error_tip(self, backend):
        """Podpowiedź o braku urządzenia: przetłumaczony błąd (+ szczegóły techniczne)."""
        text = _tr_error(backend.error, self.lang) or self._t("status_unavailable")
        if backend.detail:
            text = f"{text}\n{backend.detail}"
        return text

    def _refresh_audio(self, kind, force=False):
        """Odświeża kartę (suwak + odczyt) i przycisk wyciszenia jednego toru."""
        card = self._cards[kind]
        backend = self._backends[kind]
        spec = _AUDIO_SPECS[kind]

        if not backend.available:
            card.set_unavailable(self._t(spec["none"]))
            card.setToolTip(self._error_tip(backend))
            self._render_mute(kind)
            return

        level = backend.get()
        if level is None:
            # urządzenie jest, ale nie udostępnia regulacji poziomu (częste przy mikrofonach)
            if backend.available:
                card.set_unavailable(self._t(spec["no_level"]))
            else:
                card.set_unavailable(self._t(spec["none"]))
                card.setToolTip(self._error_tip(backend))
        elif force or not card.slider.isSliderDown():
            card.set_available()
            card.set_percent(level)  # nie nadpisuje suwaka, który użytkownik przeciąga
        self._render_mute(kind)

    def _poll_audio(self):
        for kind in self._audio_kinds:
            self._refresh_audio(kind)
        self._refresh_mixer()

    def _render_mute(self, kind):
        """Ustawia tekst, stan i podpowiedź przycisku wyciszenia na podstawie systemu."""
        button = self._mute_buttons.get(kind)
        if button is None:
            return
        backend = self._backends[kind]
        spec = _AUDIO_SPECS[kind]
        muted = backend.get_mute() if backend.available else None
        if muted is None:  # brak urządzenia - bezpieczny fallback
            button.setChecked(False)
            button.setEnabled(False)
            button.setText(f"{spec['icon_live']}  {self._t(spec['none'])}")
            button.setToolTip(self._error_tip(backend))
            return
        button.setEnabled(True)
        button.setChecked(muted)
        if muted:
            button.setText(f"{spec['icon_muted']}  {self._t(spec['label_muted'])}")
            button.setToolTip(self._t(spec["tip_unmute"]))
        else:
            button.setText(f"{spec['icon_live']}  {self._t(spec['label_live'])}")
            button.setToolTip(self._t(spec["tip_mute"]))

    def _on_level_changed(self, kind, value):
        self._cards[kind].value.setText(f"{value}%")
        backend = self._backends[kind]
        if backend.set(value) and value > 0 and backend.get_mute():
            backend.set_mute(False)  # przesunięcie suwaka zdejmuje wyciszenie
            self._render_mute(kind)

    def _on_mute_clicked(self, kind, checked):
        ok = self._backends[kind].set_mute(checked)
        self._render_mute(kind)  # pokaż faktyczny stan, także po nieudanej zmianie
        if not ok:
            QToolTip.showText(QCursor.pos(), self._t("sys_mute_error"), self._mute_buttons[kind])

    # ------------------------------------------------------------ urządzenia audio
    def _render_devices(self, kind):
        """Wyświetla ostatnio odczytaną listę urządzeń (albo komunikat o błędzie)."""
        card = self._device_cards[kind]
        data = self._device_data.get(kind)
        if data is None:
            card.set_unavailable(self._t("sys_checking"))
            return
        devices, default_id, error = data
        if error:
            card.set_unavailable(_tr_error(error, self.lang) or self._t("sys_audio_devices_unavailable"))
        else:
            card.set_devices(devices, default_id)

    def _refresh_devices(self, kind):
        if kind in self._device_jobs:
            return
        self._device_jobs.add(kind)
        _AUDIO_EXECUTOR.submit(self._read_devices_job, kind)

    def _poll_devices(self):
        if self.popup_open():
            return  # nie zmieniamy listy pod kursorem użytkownika
        for kind in self._audio_kinds:
            self._refresh_devices(kind)

    def _read_devices_job(self, kind):
        devices, default_id, error = audio_devices_read(kind)
        if not error and not devices:
            error = _AUDIO_SPECS[kind]["no_devices"]
        self._safe_emit(self._devices_ready, kind, devices, default_id, error)

    def _on_devices_ready(self, kind, devices, default_id, error):
        self._device_jobs.discard(kind)
        card = self._device_cards.get(kind)
        if card is None:
            return
        self._device_data[kind] = (devices, default_id, error)
        if not error and default_id:
            previous = self._default_ids.get(kind)
            self._default_ids[kind] = default_id
            if previous is not None and previous != default_id:
                # domyślne urządzenie zmieniło się (np. w Ustawieniach Windows) -
                # suwak i wyciszenie mają sterować nowym urządzeniem
                self._backends[kind].reset()
                self._refresh_audio(kind, force=True)
        if not card.combo.popup_visible:
            self._render_devices(kind)

    def _on_popup_changed(self, opened):
        if not opened:
            self.released.emit()

    def _on_device_chosen(self, kind, index):
        card = self._device_cards[kind]
        device_id = card.combo.itemData(index)
        current = self._device_data.get(kind, (None, "", ""))[1]
        if not device_id or device_id == current:
            return
        if kind in self._device_jobs:  # trwa inna operacja - przywróć rzeczywisty wybór
            self._render_devices(kind)
            return
        self._device_jobs.add(kind)
        card.combo.setEnabled(False)  # blokada na czas zmiany
        _AUDIO_EXECUTOR.submit(self._switch_device_job, kind, device_id, card.combo.itemText(index))

    def _switch_device_job(self, kind, device_id, name):
        ok, _error = audio_set_default(device_id)
        self._safe_emit(self._device_switched, kind, ok, name)
        devices, default_id, error = audio_devices_read(kind)  # faktyczny stan po zmianie
        if not error and not devices:
            error = _AUDIO_SPECS[kind]["no_devices"]
        self._safe_emit(self._devices_ready, kind, devices, default_id, error)

    def _on_device_switched(self, kind, ok, name):
        if ok:
            self._backends[kind].reset()  # suwak i wyciszenie dotyczą teraz nowego urządzenia
            self._refresh_audio(kind, force=True)
            text = self._t("sys_audio_switched", name=name)
        else:
            text = self._t("sys_audio_switch_failed")
        QToolTip.showText(QCursor.pos(), text, self._device_cards[kind])

    # ------------------------------------------------------------ mikser aplikacji
    def _refresh_mixer(self):
        card = self.mixer_card
        if card is None or card.is_dragging():
            return
        entries, error = self._mixer_backend.read()
        if error:
            card.show_message(
                _tr_error(error, self.lang) or self._t("sys_mixer_unavailable"),
                self._mixer_backend.detail,
            )
        elif not entries:
            card.show_message(self._t("sys_mixer_empty"))
        else:
            card.set_entries(entries, self._t)

    def _on_mixer_volume(self, key, value):
        self._mixer_pending[key] = value
        if not self._mixer_timer.isActive():
            self._mixer_timer.start()  # throttling: głośność podąża za suwakiem bez zalewania COM

    def _flush_mixer(self):
        pending, self._mixer_pending = self._mixer_pending, {}
        for key, value in pending.items():
            if not self._mixer_backend.set_volume(key, value):
                QToolTip.showText(QCursor.pos(), self._t("sys_mixer_error"), self.mixer_card)
                continue
            if value > 0 and self.mixer_card.row_muted(key):  # przesunięcie suwaka zdejmuje wyciszenie
                if self._mixer_backend.set_mute(key, False):
                    self.mixer_card.set_row_muted(key, False)

    def _on_mixer_mute(self, key, muted):
        if not self._mixer_backend.set_mute(key, muted):
            self.mixer_card.set_row_muted(key, not muted)  # pokaż faktyczny stan
            QToolTip.showText(QCursor.pos(), self._t("sys_mixer_error"), self.mixer_card)

    # ------------------------------------------------------------ jasność
    def _set_brightness_unavailable(self, hint_key):
        """Pokazuje podpowiedź o niedostępnej jasności i pamięta jej klucz (zmiana języka)."""
        self._brightness_hint = hint_key
        self.brightness_card.set_unavailable(self._t(hint_key))

    def _read_brightness_job(self):
        value = brightness_read()
        self._safe_emit(self._brightness_read, value)

    def _on_brightness_read(self, value):
        card = self.brightness_card
        if value is None:
            self._brightness_ok = False
            self._set_brightness_unavailable("sys_brightness_unavailable")
            return
        self._brightness_ok = True
        if card.slider.isSliderDown():
            return
        self._brightness_hint = None
        card.set_available()
        card.set_percent(value)

    def _on_brightness_changed(self, value):
        self.brightness_card.value.setText(f"{value}%")
        self._pending_brightness = value
        self._brightness_timer.start()  # debounce: zapis dopiero po chwili spokoju

    def _flush_brightness(self):
        value = self._pending_brightness
        if value is None:
            return
        self._pending_brightness = None
        _BRIGHTNESS_EXECUTOR.submit(self._write_brightness_job, value)

    def _write_brightness_job(self, value):
        self._safe_emit(self._brightness_written, brightness_write(value))

    def _on_brightness_written(self, ok):
        if not ok:
            self._brightness_ok = False
            self._set_brightness_unavailable("sys_brightness_set_failed")
            # spróbuj ponownie odczytać, może monitor wróci po chwili
            QTimer.singleShot(
                3000, lambda: _BRIGHTNESS_EXECUTOR.submit(self._read_brightness_job)
            )

    # ------------------------------------------------------------ Wi-Fi / Bluetooth
    def _read_radio_job(self, key):
        state, error = radio_read(key)
        self._safe_emit(self._radio_state, key, state, error)

    def _on_radio_clicked(self, key, checked):
        if key in self._radio_busy:
            return
        self._radio_busy.add(key)
        button = self._radio_buttons[key]
        button.setEnabled(False)  # blokada na czas zmiany stanu
        _EXECUTOR.submit(self._write_radio_job, key, checked)

    def _write_radio_job(self, key, on):
        state, error = radio_write(key, on)
        if state is None:  # nieudane - odczytaj faktyczny stan
            actual, _ = radio_read(key)
            self._safe_emit(self._radio_state, key, actual, error)
        else:
            self._safe_emit(self._radio_state, key, state, "")
        # tryb samolotowy zmienia Wi-Fi/Bluetooth, a one zmieniają tryb samolotowy
        for other in _LINKED_RADIOS.get(key, ()):
            if other in self._radio_buttons:
                other_state, other_error = radio_read(other)
                self._safe_emit(self._radio_state, other, other_state, other_error)

    def _on_radio_state(self, key, state, error):
        self._radio_busy.discard(key)
        if key not in self._radio_buttons:
            return
        self._radio_last[key] = (state, error)
        self._apply_radio_state(key)

    def _apply_radio_state(self, key):
        """Nakłada ostatni znany stan radia na przycisk (też po zmianie języka)."""
        button = self._radio_buttons.get(key)
        state, error = self._radio_last.get(key, (None, ""))
        if button is None:
            return
        error_text = _tr_error(error, self.lang)
        if state is None:
            button.setChecked(False)
            button.setEnabled(False)
            button.setToolTip(error_text or self._t("status_unavailable"))
            return
        button.setEnabled(key not in self._radio_busy)
        button.setChecked(bool(state))
        if key == "airplane":
            status = self._t("sys_airplane_enabled" if state else "sys_airplane_disabled")
            button.setToolTip(error_text or f"{status}\n{self._t('sys_airplane_desc')}")
            return
        button.setToolTip(
            error_text or (self._t("status_on") if state else self._t("status_off"))
        )

    # ------------------------------------------------------------ pomocnicze
    @staticmethod
    def _safe_emit(signal, *args):
        """Emituje sygnał z wątku roboczego; ignoruje zamknięty już panel."""
        try:
            signal.emit(*args)
        except RuntimeError:
            pass
