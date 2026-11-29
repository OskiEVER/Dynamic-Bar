"""media_player.py - odtwarzacz mediów dla DynamicBar (Windows 11, PySide6).

Korzysta z Windows Global System Media Transport Controls (SMTC), więc działa
z każdą aplikacją i przeglądarką, która rejestruje się w systemowym panelu
multimediów: Spotify, YouTube/Chrome/Edge/Firefox, VLC, Media Player itd.

Architektura:
  * MediaState      - niezmienny snapshot stanu (utwór, okładka, przyciski, pozycja).
  * MediaController - QObject; w osobnym wątku uruchamia pętlę asyncio, która
                      rozmawia z WinRT (zdarzenia SMTC + lekki polling jako
                      zabezpieczenie). Do GUI wysyła tylko sygnały, więc
                      interfejs nigdy nie czeka na WinRT:
                        state_changed(MediaState)  - pełny stan odtwarzacza,
                        playing_changed(bool)      - czy gra muzyka,
                        eyes_state_changed(str)    - "notes" / "idle" dla oczek
                                                     (uwzględnia eyes_to_notes).
                      Komendy (poprzedni / play-pause / następny / przewijanie)
                      trafiają do pętli przez run_coroutine_threadsafe.
  * LyricsLoader    - pobiera teksty piosenek w osobnych wątkach (lrclib.net,
                      awaryjnie lyrics.ovh), z pamięcią podręczną. Używa tylko
                      biblioteki standardowej (urllib).
  * LyricsView      - przewijalne pole z tekstem; dla tekstów synchronizowanych
                      (LRC) podświetla bieżącą linijkę i sam przewija.
  * MediaPanel      - widżet UI: okładka, tytuł, wykonawca, trzy przyciski,
                      suwak i pole z tekstem (gdy show_lyrics = true). Pozycję
                      między próbkami z backendu wylicza lokalnie
                      (QTimer 200 ms, tylko gdy zakładka jest widoczna).

Teksty interfejsu pochodzą z locales.py (język z config.json -> "language").

Układ panelu dopasowuje się do paska o zmiennej szerokości i dynamicznej wysokości:
  * szerokość - panel przełącza "stopnie" (_TIERS): od pełnego widoku (okładka 120 px)
    po kompaktowy (mniejsza okładka, czcionki, przyciski), a przy bardzo wąskim pasku
    okładka znika; tytuł i wykonawca skracają się wielokropkiem, a długie podpowiedzi
    są zawijane (bez wymuszania szerokości),
  * wysokość - panel podaje sizeHint() / minimumSizeHint() oraz preferred_height() /
    minimum_height(); gdy zmienia się jego zawartość, emituje size_hint_changed i
    wywołuje updateGeometry(). Gdy zabraknie miejsca, chowa pole z tekstem zamiast
    ucinać okładkę, tytuł czy przyciski.

Wymagane biblioteki (jedna z dwóch opcji):
  pip install winrt-runtime winrt-Windows.Media.Control winrt-Windows.Storage.Streams winrt-Windows.Foundation winrt-Windows.Foundation.Collections
  albo (starszy, ale prostszy pakiet):
  pip install winsdk
"""

from __future__ import annotations

import asyncio
import bisect
import importlib
import json
import logging
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict
from dataclasses import dataclass, replace
from datetime import datetime, timezone

from PySide6.QtCore import QObject, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

import config
from locales import DEFAULT_LANG, SUPPORTED_LANGS, t
from widgets import BG_CARD, BG_DEEP, BORDER_SOFT, MAGENTA, MUTED, SKY, TEXT, VIOLET

log = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Import WinRT: najpierw modularne `winrt`, potem `winsdk`
# --------------------------------------------------------------------------
_Manager = _Buffer = _DataReader = _InputStreamOptions = None
BACKEND = None
IMPORT_ERROR = ""

for _pkg in ("winrt", "winsdk"):
    try:
        _ctl = importlib.import_module(f"{_pkg}.windows.media.control")
        _streams = importlib.import_module(f"{_pkg}.windows.storage.streams")
        _Manager = _ctl.GlobalSystemMediaTransportControlsSessionManager
        _Buffer = _streams.Buffer
        _DataReader = _streams.DataReader
        _InputStreamOptions = _streams.InputStreamOptions
        BACKEND = _pkg
        break
    except Exception as _exc:  # brak pakietu / system inny niż Windows
        IMPORT_ERROR = f"{_pkg}: {_exc}"

AVAILABLE = BACKEND is not None

TICKS_PER_SECOND = 10_000_000  # SMTC liczy pozycję w tickach po 100 ns
MAX_ART_BYTES = 8 * 1024 * 1024
COVER_SIZE = 120  # mniejsza okładka zostawia miejsce na pole z tekstem


# --------------------------------------------------------------------------
# Język / konfiguracja
# --------------------------------------------------------------------------
def _current_lang():
    """Język interfejsu z config.json (pusty / nieznany -> domyślny)."""
    try:
        lang = config.get_setting("language", "") or DEFAULT_LANG
    except Exception:
        lang = DEFAULT_LANG
    return lang if lang in SUPPORTED_LANGS else DEFAULT_LANG


def _tr(key, lang=None, **kwargs):
    """Tłumaczenie klucza; `lang` można podać, by nie czytać configu wielokrotnie."""
    return t(key, lang or _current_lang(), **kwargs)


def _lyrics_enabled():
    try:
        return bool(config.get_setting("show_lyrics", True))
    except Exception:
        return True


# --------------------------------------------------------------------------
# Stan
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class MediaState:
    has_session: bool = False
    app_id: str = ""
    title: str = ""
    artist: str = ""
    album: str = ""
    art: bytes | None = None
    art_id: int = 0  # zmienia się, gdy zmieni się okładka (tani odpowiednik porównania bajtów)
    status: str = "stopped"  # playing / paused / stopped
    can_prev: bool = False
    can_next: bool = False
    can_play_pause: bool = False
    can_seek: bool = False
    position: float = 0.0  # sekundy, w chwili sampled_at
    duration: float = 0.0
    rate: float = 1.0
    sampled_at: float = 0.0  # time.monotonic()

    @property
    def is_playing(self):
        return self.status == "playing"

    def position_at(self, now):
        """Pozycja w chwili `now` (time.monotonic()), z ekstrapolacją podczas odtwarzania."""
        pos = self.position
        if self.is_playing:
            pos += max(0.0, now - self.sampled_at) * self.rate
        if self.duration > 0:
            pos = min(pos, self.duration)
        return max(0.0, pos)

    def signature(self):
        """Pola, których zmiana wymaga ponownego wysłania stanu do GUI."""
        return (
            self.has_session, self.app_id, self.title, self.artist, self.album,
            self.art_id, self.status, self.can_prev, self.can_next,
            self.can_play_pause, self.can_seek, round(self.duration, 1),
            round(self.rate, 2),
        )


def _secs(value):
    """TimeSpan -> sekundy (winrt/winsdk zwracają timedelta)."""
    try:
        return value.total_seconds()
    except AttributeError:
        return float(value) / TICKS_PER_SECOND


def _age_seconds(moment):
    """Ile sekund minęło od `last_updated_time` (0, gdy wartość jest niewiarygodna)."""
    try:
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - moment).total_seconds()
    except Exception:
        return 0.0
    return age if 0.0 <= age < 6 * 3600 else 0.0


# --------------------------------------------------------------------------
# Backend: wątek asyncio + SMTC
# --------------------------------------------------------------------------
class MediaController(QObject):
    """Most między SMTC (WinRT) a GUI. Cała komunikacja z WinRT dzieje się w
    osobnym wątku; GUI dostaje wyłącznie sygnały (patrz opis modułu).

    Podłączenie do głównego paska (animacja oczka <-> nutki), np.:
        media.eyes_state_changed.connect(eyes_widget.set_mode)   # "notes" / "idle"
        # albo surowy stan:
        media.playing_changed.connect(eyes_widget.set_music_playing)
    Po zmianie ustawienia eyes_to_notes wywołaj media.refresh_eyes_state().
    """

    state_changed = Signal(object)
    playing_changed = Signal(bool)   # True = muzyka właśnie gra
    eyes_state_changed = Signal(str)  # "notes" (gra i eyes_to_notes = true) / "idle"
    backend_failed = Signal()         # nie udało się połączyć z menedżerem SMTC

    POLL_ACTIVE = 1.0  # sekundy: pasek rozwinięty i widoczna zakładka
    POLL_IDLE = 3.0    # zdarzenia SMTC i tak budzą pętlę natychmiast

    def __init__(self, parent=None):
        super().__init__(parent)
        self.last_state = MediaState()
        self._thread = None
        self._loop = None
        self._wake = None
        self._running = False
        self._interval = self.POLL_IDLE
        self._playing = False
        self._eyes_mode = "idle"
        self._failed = False

        # poniższe pola dotyka wyłącznie wątek asyncio
        self._manager = None
        self._mgr_tokens = []
        self._hooked = None  # (session, app_id, [(remove_name, token), ...])
        self._sent = None
        self._art = None
        self._art_id = 0
        self._art_key = None
        self._art_tries = 0

    # ------------------------------------------------------ API dla GUI
    @property
    def available(self):
        return AVAILABLE

    @property
    def is_playing(self):
        return self._playing

    @property
    def eyes_mode(self):
        return self._eyes_mode

    @property
    def has_failed(self):
        """True, gdy WinRT jest zainstalowany, ale menedżer sesji nie wystartował."""
        return self._failed

    def start(self):
        if not AVAILABLE:
            return False
        if self._thread is not None and self._thread.is_alive():
            return True
        self._running = True
        self._failed = False
        self._thread = threading.Thread(target=self._run, name="MediaController", daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._running = False
        self._poke()
        thread = self._thread
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        self._thread = None
        self.last_state = MediaState()
        self._update_playing(False)

    def set_active(self, active):
        """Szybszy polling, gdy zakładka jest widoczna; wolniejszy w tle."""
        self._interval = self.POLL_ACTIVE if active else self.POLL_IDLE
        self._poke()

    def refresh_eyes_state(self):
        """Ponownie wylicza i emituje stan oczek (np. po zmianie eyes_to_notes)."""
        self._update_eyes(force=True)

    def skip_previous(self):
        self._submit(self._do_previous)

    def skip_next(self):
        self._submit(self._do_next)

    def toggle_play_pause(self):
        self._submit(self._do_toggle)

    def seek(self, seconds):
        self._submit(lambda: self._do_seek(float(seconds)))

    # ------------------------------------------------------ stan odtwarzania
    def _update_playing(self, playing):
        playing = bool(playing)
        if playing != self._playing:
            self._playing = playing
            self.playing_changed.emit(playing)
        self._update_eyes()

    def _update_eyes(self, force=False):
        try:
            allow_notes = bool(config.get_setting("eyes_to_notes", True))
        except Exception:
            allow_notes = True
        mode = "notes" if (self._playing and allow_notes) else "idle"
        if force or mode != self._eyes_mode:
            self._eyes_mode = mode
            self.eyes_state_changed.emit(mode)

    # ------------------------------------------------------ wątek asyncio
    def _run(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._wake = asyncio.Event()
        self._loop = loop
        try:
            loop.run_until_complete(self._main())
        except Exception:
            log.exception("Pętla odtwarzacza mediów zakończyła się błędem")
        finally:
            self._loop = None
            self._wake = None
            try:
                loop.run_until_complete(loop.shutdown_asyncgens())
            except Exception:
                pass
            loop.close()

    def _poke(self, *_args):
        """Budzi pętlę (bezpieczne z dowolnego wątku, także z callbacków WinRT)."""
        loop, wake = self._loop, self._wake
        if loop is None or wake is None:
            return
        try:
            loop.call_soon_threadsafe(wake.set)
        except RuntimeError:  # pętla już zamknięta
            pass

    async def _main(self):
        self._sent = None
        self._art = None
        self._art_key = None
        try:
            self._manager = await _Manager.request_async()
        except Exception:
            log.exception("Nie udało się uzyskać menedżera sesji multimediów")
            self._failed = True
            try:
                self.backend_failed.emit()
            except RuntimeError:  # obiekt Qt już usunięty
                pass
            return
        self._hook_manager()
        try:
            while self._running:
                try:
                    await self._refresh()
                except Exception:
                    log.debug("Odświeżenie stanu nie powiodło się", exc_info=True)
                try:
                    await asyncio.wait_for(self._wake.wait(), timeout=self._interval)
                except asyncio.TimeoutError:
                    pass
                self._wake.clear()
                await asyncio.sleep(0.05)  # skleja serie zdarzeń w jedno odświeżenie
        finally:
            self._unhook_session()
            self._unhook_manager()
            self._manager = None

    # --- zdarzenia SMTC (opcjonalne - polling i tak działa) ---
    def _hook_manager(self):
        self._mgr_tokens = []
        for name in ("current_session_changed", "sessions_changed"):
            try:
                token = getattr(self._manager, f"add_{name}")(self._poke)
                self._mgr_tokens.append((f"remove_{name}", token))
            except Exception:
                pass

    def _unhook_manager(self):
        for remover, token in self._mgr_tokens:
            try:
                getattr(self._manager, remover)(token)
            except Exception:
                pass
        self._mgr_tokens = []

    def _hook_session(self, session, app_id):
        if self._hooked is not None and self._hooked[1] == app_id:
            return
        self._unhook_session()
        tokens = []
        for name in ("media_properties_changed", "playback_info_changed", "timeline_properties_changed"):
            try:
                token = getattr(session, f"add_{name}")(self._poke)
                tokens.append((f"remove_{name}", token))
            except Exception:
                pass
        self._hooked = (session, app_id, tokens)

    def _unhook_session(self):
        if self._hooked is None:
            return
        session, _app_id, tokens = self._hooked
        self._hooked = None
        for remover, token in tokens:
            try:
                getattr(session, remover)(token)
            except Exception:
                pass

    # --- odczyt stanu ---
    async def _refresh(self):
        session = self._manager.get_current_session()
        if session is None:
            self._unhook_session()
            self._art_key = None
            self._art = None
            self._publish(MediaState(sampled_at=time.monotonic()))
            return

        app_id = str(session.source_app_user_model_id or "")
        self._hook_session(session, app_id)

        info = session.get_playback_info()
        controls = info.controls
        status = {4: "playing", 5: "paused"}.get(int(info.playback_status), "stopped")
        rate = 1.0
        try:
            if info.playback_rate:
                rate = float(info.playback_rate)
        except Exception:
            pass

        title = artist = album = ""
        props = None
        try:
            props = await session.try_get_media_properties_async()
        except Exception:
            pass
        if props is not None:
            title = props.title or ""
            artist = props.artist or ""
            album = props.album_title or ""

        # okładka: wczytywana tylko przy zmianie utworu (+ kilka ponowień,
        # bo np. Spotify dokłada miniaturę z opóźnieniem)
        key = (app_id, title, artist, album)
        if key != self._art_key:
            self._art_key = key
            self._art = None
            self._art_tries = 0
            self._art_id += 1
        if self._art is None and props is not None and self._art_tries < 6:
            self._art_tries += 1
            thumbnail = getattr(props, "thumbnail", None)
            if thumbnail is not None:
                data = await self._read_thumbnail(thumbnail)
                if data:
                    self._art = data
                    self._art_id += 1

        position = duration = 0.0
        try:
            timeline = session.get_timeline_properties()
            start = _secs(timeline.start_time)
            end = _secs(timeline.end_time)
            duration = max(0.0, end - start)
            position = _secs(timeline.position) - start
            if status == "playing":
                position += _age_seconds(timeline.last_updated_time) * rate
            if duration > 0:
                position = min(position, duration)
            position = max(0.0, position)
        except Exception:
            pass

        seek_supported = bool(controls.is_playback_position_enabled)
        state = MediaState(
            has_session=True,
            app_id=app_id,
            title=title,
            artist=artist,
            album=album,
            art=self._art,
            art_id=self._art_id,
            status=status,
            can_prev=bool(controls.is_previous_enabled),
            can_next=bool(controls.is_next_enabled),
            can_play_pause=bool(
                controls.is_play_pause_toggle_enabled
                or controls.is_play_enabled
                or controls.is_pause_enabled
            ),
            can_seek=seek_supported and duration > 0,
            position=position,
            duration=duration,
            rate=rate,
            sampled_at=time.monotonic(),
        )
        self._publish(state)

    async def _read_thumbnail(self, reference):
        try:
            stream = await reference.open_read_async()
            size = int(getattr(stream, "size", 0) or 0)
            capacity = min(size, MAX_ART_BYTES) if size > 0 else 2 * 1024 * 1024
            buffer = _Buffer(capacity)
            await stream.read_async(buffer, capacity, _InputStreamOptions.READ_AHEAD)
            length = int(buffer.length)
            if length <= 0:
                return None
            data = bytearray(length)
            _DataReader.from_buffer(buffer).read_bytes(data)
            try:
                stream.close()
            except Exception:
                pass
            return bytes(data)
        except Exception:
            log.debug("Nie udało się wczytać okładki", exc_info=True)
            return None

    def _publish(self, state):
        """Wysyła stan do GUI tylko, gdy coś się zmieniło albo pozycja odbiega
        od tego, co GUI sam wylicza (przewinięcie, pauza, skok)."""
        previous = self._sent
        changed = previous is None or previous.signature() != state.signature()
        if not changed:
            expected = previous.position_at(state.sampled_at)
            changed = abs(expected - state.position) > 1.2
        if changed:
            self._sent = state
            self.last_state = state
            self.state_changed.emit(state)
            self._update_playing(state.has_session and state.is_playing)

    # --- komendy ---
    def _submit(self, factory):
        loop = self._loop
        if loop is None or not self._running:
            return
        try:
            asyncio.run_coroutine_threadsafe(self._guard(factory), loop)
        except Exception:
            log.debug("Nie udało się zlecić komendy", exc_info=True)

    async def _guard(self, factory):
        try:
            await factory()
        except Exception:
            log.debug("Komenda odtwarzacza nie powiodła się", exc_info=True)
        finally:
            if self._wake is not None:
                self._wake.set()
                await asyncio.sleep(0.3)  # aplikacje zmieniają stan z lekkim opóźnieniem
                self._wake.set()

    def _current(self):
        return self._manager.get_current_session() if self._manager is not None else None

    async def _do_previous(self):
        session = self._current()
        if session is not None:
            await session.try_skip_previous_async()

    async def _do_next(self):
        session = self._current()
        if session is not None:
            await session.try_skip_next_async()

    async def _do_toggle(self):
        session = self._current()
        if session is not None:
            await session.try_toggle_play_pause_async()

    async def _do_seek(self, seconds):
        session = self._current()
        if session is None:
            return
        try:
            start = _secs(session.get_timeline_properties().start_time)
        except Exception:
            start = 0.0
        ticks = int(max(0.0, seconds + start) * TICKS_PER_SECOND)
        await session.try_change_playback_position_async(ticks)


# --------------------------------------------------------------------------
# Teksty piosenek: pobieranie (lrclib.net -> lyrics.ovh), parser LRC, cache
# --------------------------------------------------------------------------
LRCLIB_URL = "https://lrclib.net/api"
LYRICSOVH_URL = "https://api.lyrics.ovh/v1"
HTTP_TIMEOUT = 8.0  # sekundy na jedno zapytanie
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
USER_AGENT = f"{config.APP_NAME}/{config.APP_VERSION} (media_player; Windows)"


@dataclass(frozen=True)
class LyricsResult:
    """Wynik wyszukiwania tekstu.

    status: "ok" (jest tekst) / "none" (nie znaleziono) /
            "instrumental" / "error" (problem z siecią - można ponowić).
    synced: ((sekundy, linijka), ...) - tylko, gdy źródło dało tekst LRC.
    """

    status: str
    plain: str = ""
    synced: tuple = ()
    source: str = ""


class _NetworkError(Exception):
    """Brak połączenia, timeout albo błąd serwera (5xx)."""


_LRC_TS = re.compile(r"\[(\d{1,3}):(\d{1,2}(?:[.:]\d{1,3})?)\]")
_NOISE_BRACKETS = re.compile(
    r"\s*[\(\[][^\)\]]*\b(official|video|audio|lyrics?|lyric video|remaster(?:ed)?|"
    r"visuali[sz]er|hd|hq|4k|live|explicit)\b[^\)\]]*[\)\]]",
    re.IGNORECASE,
)
_NOISE_SUFFIX = re.compile(
    r"\s+-\s+(?:\d{4}\s+)?(?:remaster(?:ed)?|single version|radio edit|mono|stereo)\b.*$",
    re.IGNORECASE,
)
_OVH_HEADER = re.compile(r"^\s*(Paroles de la chanson|Lyrics for)[^\n]*\n+", re.IGNORECASE)


def parse_lrc(text):
    """Zamienia tekst LRC na posortowaną krotkę (sekundy, linijka).

    Obsługuje wiele znaczników czasu w jednej linijce; puste linijki i
    znaczniki meta ([ar:...], [ti:...]) są pomijane."""
    lines = []
    for raw in (text or "").splitlines():
        stamps = list(_LRC_TS.finditer(raw))
        if not stamps:
            continue
        content = raw[stamps[-1].end():].strip()
        if not content:
            continue
        for match in stamps:
            try:
                seconds = int(match.group(1)) * 60 + float(match.group(2).replace(":", "."))
            except ValueError:
                continue
            lines.append((seconds, content))
    lines.sort(key=lambda item: item[0])
    return tuple(lines)


def _normalize_track(title, artist):
    """Czyści tytuł i wykonawcę z typowych dopisków (YouTube, remastery itd.)."""
    title = (title or "").strip()
    artist = (artist or "").strip()
    artist = re.sub(r"\s*-\s*Topic$", "", artist, flags=re.IGNORECASE)
    artist = re.sub(r"VEVO$", "", artist, flags=re.IGNORECASE).strip()
    if not artist and " - " in title:  # YouTube: "Wykonawca - Tytuł"
        artist, title = (part.strip() for part in title.split(" - ", 1))
    title = _NOISE_BRACKETS.sub("", title)
    title = _NOISE_SUFFIX.sub("", title).strip()
    return title, artist


def _http_json(url):
    """GET -> JSON. None dla 4xx / złego JSON-a; _NetworkError dla problemów sieci."""
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
            raw = response.read(MAX_RESPONSE_BYTES)
        return json.loads(raw.decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        if 400 <= exc.code < 500:
            return None
        raise _NetworkError(str(exc)) from exc
    except (urllib.error.URLError, OSError) as exc:
        raise _NetworkError(str(exc)) from exc
    except ValueError:
        return None


def _from_lrclib(item):
    if not isinstance(item, dict):
        return None
    if item.get("instrumental"):
        return LyricsResult("instrumental", source="lrclib.net")
    synced = parse_lrc(item.get("syncedLyrics") or "")
    plain = (item.get("plainLyrics") or "").strip()
    if not plain and synced:
        plain = "\n".join(line for _ts, line in synced)
    if synced or plain:
        return LyricsResult("ok", plain=plain, synced=synced, source="lrclib.net")
    return None


def _pick_best(items, duration):
    """Z listy wyników wyszukiwania wybiera najlepszy: najpierw z tekstem
    synchronizowanym, potem o czasie trwania najbliższym odtwarzanemu."""
    if not isinstance(items, list):
        return None
    best, best_score = None, None
    for item in items:
        result = _from_lrclib(item)
        if result is None or result.status != "ok":
            continue
        score = 100.0 if result.synced else 0.0
        try:
            length = float(item.get("duration") or 0)
        except (TypeError, ValueError):
            length = 0.0
        if duration > 0 and length > 0:
            score -= min(abs(length - duration), 90.0)
        if best_score is None or score > best_score:
            best, best_score = result, score
    return best


def _from_lyricsovh(data):
    if not isinstance(data, dict):
        return None
    text = _OVH_HEADER.sub("", (data.get("lyrics") or "").replace("\r\n", "\n")).strip()
    if text:
        return LyricsResult("ok", plain=text, source="lyrics.ovh")
    return None


def fetch_lyrics(title, artist, album="", duration=0.0):
    """Blokujące: szuka tekstu w lrclib.net, a potem w lyrics.ovh.
    Wywoływać wyłącznie poza wątkiem GUI (robi LyricsLoader)."""
    title, artist = _normalize_track(title, artist)
    if not title:
        return LyricsResult("none")

    errors = 0
    answered = False

    def attempt(url, handler):
        nonlocal errors, answered
        try:
            data = _http_json(url)
        except _NetworkError:
            errors += 1
            return None
        answered = True
        return handler(data) if data is not None else None

    quote = urllib.parse.quote

    # 1) dokładne dopasowanie (lrclib wymaga wykonawcy i czasu trwania)
    if artist and duration > 0:
        params = {"track_name": title, "artist_name": artist, "duration": int(round(duration))}
        if album:
            params["album_name"] = album
        url = f"{LRCLIB_URL}/get?{urllib.parse.urlencode(params, quote_via=quote)}"
        result = attempt(url, _from_lrclib)
        if result is not None:
            return result

    # 2) wyszukiwanie po tytule i wykonawcy
    params = {"track_name": title}
    if artist:
        params["artist_name"] = artist
    url = f"{LRCLIB_URL}/search?{urllib.parse.urlencode(params, quote_via=quote)}"
    result = attempt(url, lambda data: _pick_best(data, duration))
    if result is not None:
        return result

    # 3) wyszukiwanie swobodne
    if artist:
        url = f"{LRCLIB_URL}/search?{urllib.parse.urlencode({'q': f'{artist} {title}'}, quote_via=quote)}"
        result = attempt(url, lambda data: _pick_best(data, duration))
        if result is not None:
            return result

        # 4) awaryjnie lyrics.ovh (tylko zwykły tekst, bez synchronizacji)
        url = f"{LYRICSOVH_URL}/{quote(artist, safe='')}/{quote(title, safe='')}"
        result = attempt(url, _from_lyricsovh)
        if result is not None:
            return result

    if errors and not answered:
        return LyricsResult("error")
    return LyricsResult("none")


class LyricsLoader(QObject):
    """Pobiera teksty w osobnych wątkach (nigdy w GUI) i trzyma cache.

    Sygnał `loaded(key, LyricsResult)` jest emitowany z wątku roboczego;
    Qt dostarcza go do odbiorców w wątku GUI. Błędy sieci nie trafiają do
    cache, więc kolejna prośba ponawia pobieranie."""

    loaded = Signal(object, object)

    CACHE_SIZE = 60
    MAX_PARALLEL = 2

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cache = OrderedDict()
        self._pending = set()
        self._lock = threading.Lock()
        self._slots = threading.Semaphore(self.MAX_PARALLEL)

    def cached(self, key):
        with self._lock:
            result = self._cache.get(key)
            if result is not None:
                self._cache.move_to_end(key)
            return result

    def request(self, key, title, artist, album="", duration=0.0):
        """Zleca pobranie; gdy tekst jest w cache lub już się pobiera - nic nie robi."""
        with self._lock:
            if key in self._cache or key in self._pending:
                return
            self._pending.add(key)
        threading.Thread(
            target=self._work,
            args=(key, title, artist, album, float(duration)),
            name="LyricsFetch",
            daemon=True,
        ).start()

    def _work(self, key, title, artist, album, duration):
        try:
            with self._slots:
                result = fetch_lyrics(title, artist, album, duration)
        except Exception:
            log.debug("Pobieranie tekstu nie powiodło się", exc_info=True)
            result = LyricsResult("error")
        with self._lock:
            self._pending.discard(key)
            if result.status != "error":
                self._cache[key] = result
                while len(self._cache) > self.CACHE_SIZE:
                    self._cache.popitem(last=False)
        try:
            self.loaded.emit(key, result)
        except RuntimeError:  # obiekt Qt już usunięty (zamykanie aplikacji)
            pass


# --------------------------------------------------------------------------
# Pomocnicze UI
# --------------------------------------------------------------------------
def _qcolor(value, fallback):
    color = QColor(value)
    return color if color.isValid() else QColor(fallback)


def _allow_shrink(label):
    """Etykieta z zawijaniem, która nie wymusza szerokości (bez minimum równego
    najdłuższemu słowu), a jej wysokość nadal zależy od szerokości."""
    policy = label.sizePolicy()
    policy.setHorizontalPolicy(QSizePolicy.Ignored)
    policy.setHeightForWidth(label.wordWrap())
    label.setSizePolicy(policy)
    label.setMinimumWidth(0)


_SOFT_BREAK = re.compile(r"([.\-_/])(?=\w)")


def _soft_breaks(text):
    """Dodaje niewidoczne miejsca łamania po . - _ / (np. w nazwach pakietów pip),
    bo QLabel łamie tekst tylko na spacjach i długi token wypychałby układ."""
    return _SOFT_BREAK.sub("\\1\u200b", text)


def _font(pixel_size, bold=False):
    font = QFont()
    font.setPixelSize(pixel_size)
    font.setBold(bold)
    return font


def format_time(seconds):
    seconds = max(0, int(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


_KNOWN_APPS = (
    ("spotify", "Spotify"),
    ("msedge", "Edge"),
    ("edge", "Edge"),
    ("chrome", "Chrome"),
    ("firefox", "Firefox"),
    ("brave", "Brave"),
    ("opera", "Opera"),
    ("vlc", "VLC"),
    ("zunemusic", "Media Player"),
    ("media.player", "Media Player"),
    ("tidal", "TIDAL"),
    ("itunes", "iTunes"),
    ("applemusic", "Apple Music"),
)


def app_name(app_id):
    low = app_id.lower()
    for needle, name in _KNOWN_APPS:
        if needle in low:
            return name
    base = app_id.split("!")[0].split("_")[0].rsplit("\\", 1)[-1]
    if base.lower().endswith(".exe"):
        base = base[:-4]
    return base.split(".")[-1] or app_id


class ElidedLabel(QLabel):
    """Etykieta, która skraca tekst wielokropkiem zamiast rozpychać układ."""

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(0)
        self.set_full_text(text)

    def set_full_text(self, text):
        self._full = str(text or "").replace("\n", " ")
        self.setToolTip(self._full)
        self._refit()

    def setFont(self, font):
        super().setFont(font)
        self._refit()  # inna czcionka = inna szerokość tekstu

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refit()

    def _refit(self):
        metrics = QFontMetrics(self.font())
        self.setText(metrics.elidedText(self._full, Qt.ElideRight, max(10, self.width())))


class CoverWidget(QWidget):
    """Zaokrąglona okładka (przycięta do kwadratu) albo gradientowy placeholder.
    Rozmiar można zmienić w locie (set_side) - okładka jest wtedy skalowana ponownie."""

    def __init__(self, size, parent=None):
        super().__init__(parent)
        self._size = int(size)
        self._source = None
        self._pixmap = None
        self.setFixedSize(self._size, self._size)

    def set_side(self, size):
        size = int(size)
        if size != self._size:
            self._size = size
            self.setFixedSize(size, size)
            self._rescale()

    def set_pixmap(self, pixmap):
        """Skaluje raz (przy zmianie utworu / rozmiaru), a nie przy każdym repaint."""
        self._source = None if (pixmap is None or pixmap.isNull()) else pixmap
        self._rescale()

    def _rescale(self):
        if self._source is None:
            self._pixmap = None
        else:
            ratio = self.devicePixelRatioF()
            target = int(self._size * ratio)
            scaled = self._source.scaled(
                target, target, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
            )
            x = (scaled.width() - target) // 2
            y = (scaled.height() - target) // 2
            scaled = scaled.copy(x, y, target, target)
            scaled.setDevicePixelRatio(ratio)
            self._pixmap = scaled
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = QRectF(self.rect())
        radius = min(16.0, self._size * 0.15)
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        painter.setClipPath(path)

        if self._pixmap is not None:
            painter.drawPixmap(0, 0, self._pixmap)
        else:
            gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
            gradient.setColorAt(0.0, QColor(BG_CARD))
            gradient.setColorAt(1.0, QColor(BG_DEEP))
            painter.fillRect(rect, gradient)
            glyph = _qcolor(VIOLET, "#8B5CF6")
            glyph.setAlpha(150)
            painter.setPen(glyph)
            font = QFont("Segoe UI Symbol")
            font.setPixelSize(int(self._size * 0.42))
            painter.setFont(font)
            painter.drawText(rect, Qt.AlignCenter, "♪")

        painter.setClipping(False)
        painter.setPen(QPen(_qcolor(BORDER_SOFT, "#2B3050"), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)


class IconButton(QPushButton):
    """Okrągły przycisk z rysowaną ikoną (prev / next / play / pause) -
    bez glifów czcionki, więc wygląda tak samo na każdym systemie."""

    def __init__(self, kind, diameter, primary=False, parent=None):
        super().__init__(parent)
        self._kind = kind
        self._primary = primary
        self.setFixedSize(diameter, diameter)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setAttribute(Qt.WA_Hover, True)

    def set_kind(self, kind):
        if kind != self._kind:
            self._kind = kind
            self.update()

    def set_diameter(self, diameter):
        diameter = int(diameter)
        if diameter != self.width():
            self.setFixedSize(diameter, diameter)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        enabled = self.isEnabled()
        hover = enabled and self.underMouse()
        down = enabled and self.isDown()
        painter.setOpacity(1.0 if enabled else 0.3)

        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.setPen(Qt.NoPen)
        if self._primary:
            gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
            gradient.setColorAt(0.0, QColor(VIOLET))
            gradient.setColorAt(1.0, QColor(MAGENTA))
            painter.setBrush(gradient)
            painter.drawEllipse(rect)
            if hover or down:
                painter.setBrush(QColor(255, 255, 255, 25 if hover and not down else 0))
                painter.drawEllipse(rect)
            if down:
                painter.setBrush(QColor(0, 0, 0, 50))
                painter.drawEllipse(rect)
        elif hover or down:
            fill = _qcolor(VIOLET, "#8B5CF6")
            fill.setAlpha(70 if down else 40)
            painter.setBrush(fill)
            painter.drawEllipse(rect)

        painter.setBrush(_qcolor(TEXT, "#FFFFFF") if enabled else _qcolor(MUTED, "#888888"))
        cx, cy = rect.center().x(), rect.center().y()
        s = rect.width() * 0.19  # jednostka ikony

        if self._kind == "play":
            painter.drawPolygon(QPolygonF([
                QPointF(cx - 0.8 * s, cy - 1.25 * s),
                QPointF(cx - 0.8 * s, cy + 1.25 * s),
                QPointF(cx + 1.3 * s, cy),
            ]))
        elif self._kind == "pause":
            for offset in (-1.15, 0.45):
                painter.drawRoundedRect(QRectF(cx + offset * s, cy - 1.15 * s, 0.7 * s, 2.3 * s), 1.2, 1.2)
        elif self._kind == "prev":
            painter.drawRoundedRect(QRectF(cx - 1.35 * s, cy - 1.1 * s, 0.4 * s, 2.2 * s), 1.0, 1.0)
            painter.drawPolygon(QPolygonF([
                QPointF(cx + 1.3 * s, cy - 1.15 * s),
                QPointF(cx + 1.3 * s, cy + 1.15 * s),
                QPointF(cx - 0.75 * s, cy),
            ]))
        elif self._kind == "next":
            painter.drawRoundedRect(QRectF(cx + 0.95 * s, cy - 1.1 * s, 0.4 * s, 2.2 * s), 1.0, 1.0)
            painter.drawPolygon(QPolygonF([
                QPointF(cx - 1.3 * s, cy - 1.15 * s),
                QPointF(cx - 1.3 * s, cy + 1.15 * s),
                QPointF(cx + 0.75 * s, cy),
            ]))


class SeekBar(QWidget):
    """Suwak postępu rysowany ręcznie. Gdy `seekable` jest False, jest tylko
    podglądem (bez uchwytu, bez reakcji na mysz)."""

    dragChanged = Signal(float)  # 0..1, podczas przeciągania
    committed = Signal(float)    # 0..1, po puszczeniu myszy

    MARGIN = 7

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(18)
        self.setMinimumWidth(40)
        self.setMouseTracking(True)
        self._value = 0.0
        self._seekable = False
        self._dragging = False
        self._hover = False
        self._no_seek_tip = ""
        self._seek_tip = ""

    @property
    def dragging(self):
        return self._dragging

    def set_value(self, value):
        if self._dragging:
            return
        value = max(0.0, min(1.0, value))
        if abs(value - self._value) > 0.0005:
            self._value = value
            self.update()

    def set_no_seek_tip(self, text):
        """Podpowiedź (przetłumaczona), gdy aplikacja nie obsługuje przewijania."""
        self._no_seek_tip = text
        self._apply_tip()

    def set_seek_tip(self, text):
        """Podpowiedź (przetłumaczona), gdy przewijanie działa (klucz media_seek)."""
        self._seek_tip = text
        self._apply_tip()

    def _apply_tip(self):
        tip = self._seek_tip if self._seekable else self._no_seek_tip
        self.setToolTip(tip)
        self.setAccessibleName(self._seek_tip)

    def set_seekable(self, seekable):
        if seekable != self._seekable:
            self._seekable = seekable
            self.setCursor(Qt.PointingHandCursor if seekable else Qt.ArrowCursor)
            self._apply_tip()
            self.update()

    def _fraction(self, x):
        span = max(1.0, self.width() - 2 * self.MARGIN)
        return max(0.0, min(1.0, (x - self.MARGIN) / span))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self._seekable:
            self._dragging = True
            self._value = self._fraction(event.position().x())
            self.dragChanged.emit(self._value)
            self.update()
        event.accept()

    def mouseMoveEvent(self, event):
        if self._dragging:
            self._value = self._fraction(event.position().x())
            self.dragChanged.emit(self._value)
            self.update()
        event.accept()

    def mouseReleaseEvent(self, event):
        if self._dragging and event.button() == Qt.LeftButton:
            self._dragging = False
            self.committed.emit(self._value)
            self.update()
        event.accept()

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        margin = self.MARGIN
        span = self.width() - 2 * margin
        cy = self.height() / 2
        active = self._seekable and (self._hover or self._dragging)
        thickness = 6.0 if active else 4.0

        groove = QRectF(margin, cy - thickness / 2, span, thickness)
        painter.setPen(Qt.NoPen)
        painter.setBrush(_qcolor(BORDER_SOFT, "#2B3050"))
        painter.drawRoundedRect(groove, thickness / 2, thickness / 2)

        fill_width = span * self._value
        if fill_width > 0.5:
            gradient = QLinearGradient(groove.topLeft(), groove.topRight())
            gradient.setColorAt(0.0, QColor(VIOLET))
            gradient.setColorAt(1.0, QColor(SKY))
            painter.setOpacity(1.0 if self._seekable else 0.55)
            painter.setBrush(gradient)
            painter.drawRoundedRect(
                QRectF(margin, cy - thickness / 2, fill_width, thickness),
                thickness / 2, thickness / 2,
            )
            painter.setOpacity(1.0)

        if self._seekable:
            radius = 7.0 if active else 5.0
            painter.setBrush(QColor("#FFFFFF"))
            painter.drawEllipse(QPointF(margin + fill_width, cy), radius, radius)


class LyricsView(QScrollArea):
    """Przewijalne pole z tekstem piosenki.

    * komunikat (ładowanie / brak tekstu / błąd) - jedna wyśrodkowana etykieta,
    * zwykły tekst - jedna etykieta, przewijana kółkiem myszy,
    * tekst synchronizowany - osobna etykieta na linijkę; bieżąca jest
      podświetlana, a widok sam do niej przewija (po ręcznym przewinięciu
      automat robi pauzę na MANUAL_PAUSE sekund)."""

    MANUAL_PAUSE = 4.0
    MIN_HEIGHT = 44         # niżej pole z tekstem jest chowane przez MediaPanel
    PREFERRED_HEIGHT = 150  # wysokość, o którą panel prosi pasek

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.NoFocus)
        self.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollBar:vertical { background: transparent; width: 6px; margin: 0; }"
            f"QScrollBar::handle:vertical {{ background: {BORDER_SOFT}; border-radius: 3px; min-height: 20px; }}"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
            "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }"
        )
        self.viewport().setStyleSheet("background: transparent;")

        self._body = QWidget()
        self._body.setStyleSheet("background: transparent;")
        self._layout = QVBoxLayout(self._body)
        self._layout.setContentsMargins(2, 2, 8, 2)
        self._layout.setSpacing(6)
        self.setWidget(self._body)

        self._labels = []   # QLabel-e linijek (tryb synchronizowany)
        self._times = []    # czasy linijek, rosnąco
        self._current = -1
        self._manual_until = 0.0
        self.verticalScrollBar().sliderPressed.connect(self._mark_manual)
        # zmiana szerokości = inne zawijanie linijek = inne położenie bieżącej linijki
        self.verticalScrollBar().rangeChanged.connect(self._on_range_changed)

    def sizeHint(self):
        return QSize(240, self.PREFERRED_HEIGHT)

    def minimumSizeHint(self):
        return QSize(40, self.MIN_HEIGHT)

    def _on_range_changed(self, *_args):
        if self._current >= 0:
            QTimer.singleShot(0, self._scroll_to_current)

    @property
    def is_synced(self):
        return bool(self._times)

    # ------------------------------------------------------ budowanie treści
    def _clear(self):
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._labels = []
        self._times = []
        self._current = -1
        self.verticalScrollBar().setValue(0)

    def _make_label(self, text, color, size=13, align=Qt.AlignLeft | Qt.AlignTop):
        label = QLabel(text)
        label.setWordWrap(True)
        label.setFont(_font(size))
        label.setAlignment(align)
        label.setStyleSheet(f"color: {color}; background: transparent;")
        _allow_shrink(label)  # długie słowo nie może poszerzyć ani uciąć widoku
        return label

    def show_message(self, text):
        self._clear()
        self._layout.addStretch(1)
        if text:
            self._layout.addWidget(
                self._make_label(text, MUTED, 12, Qt.AlignHCenter | Qt.AlignVCenter)
            )
        self._layout.addStretch(1)  # komunikat wyśrodkowany w pionie

    def set_plain(self, text):
        self._clear()
        self._layout.addWidget(self._make_label(text, TEXT))
        self._layout.addStretch(1)

    def set_synced(self, lines):
        self._clear()
        for seconds, text in lines:
            label = self._make_label(text, MUTED)
            self._layout.addWidget(label)
            self._labels.append(label)
            self._times.append(seconds)
        self._layout.addStretch(1)

    # ------------------------------------------------------ synchronizacja
    def update_position(self, seconds):
        """Podświetla linijkę odpowiadającą pozycji utworu (tryb synchronizowany)."""
        if not self._times:
            return
        index = bisect.bisect_right(self._times, seconds + 0.25) - 1
        if index == self._current:
            return
        if 0 <= self._current < len(self._labels):
            self._style(self._labels[self._current], MUTED)
        self._current = index
        if index >= 0:
            self._style(self._labels[index], TEXT)
            QTimer.singleShot(0, self._scroll_to_current)

    @staticmethod
    def _style(label, color):
        label.setStyleSheet(f"color: {color}; background: transparent;")

    def _scroll_to_current(self):
        if time.monotonic() < self._manual_until:
            return
        if not (0 <= self._current < len(self._labels)):
            return
        label = self._labels[self._current]
        target = label.y() + label.height() // 2 - self.viewport().height() // 2
        self.verticalScrollBar().setValue(max(0, target))

    def _mark_manual(self):
        self._manual_until = time.monotonic() + self.MANUAL_PAUSE

    def wheelEvent(self, event):
        self._mark_manual()
        super().wheelEvent(event)


# --------------------------------------------------------------------------
# Panel zakładki „Muzyka"
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class _Tier:
    """Rozmiary elementów panelu dla danego przedziału szerokości."""

    min_width: int   # od tej szerokości panelu stopień obowiązuje
    cover: int       # bok okładki (0 = okładka ukryta)
    title_px: int
    artist_px: int
    app_px: int
    side_btn: int    # średnica przycisków prev / next
    play_btn: int    # średnica przycisku play / pauza
    ctl_gap: int     # odstęp między przyciskami
    top_gap: int     # odstęp między okładką a kolumną tekstów
    time_px: int     # czcionka znaczników czasu


_TIERS = (
    _Tier(440, COVER_SIZE, 18, 13, 10, 38, 46, 14, 16, 11),
    _Tier(340, 100, 16, 12, 10, 34, 42, 12, 14, 11),
    _Tier(270, 80, 15, 12, 9, 32, 40, 8, 12, 10),
    _Tier(230, 64, 14, 11, 9, 28, 36, 6, 10, 10),
    _Tier(0, 0, 14, 11, 9, 28, 36, 6, 0, 10),  # bardzo wąsko: bez okładki
)


class MediaPanel(QWidget):
    """Okładka + tytuł + wykonawca + [⏮ ⏯ ⏭] + suwak postępu + tekst piosenki.

    Układ (od góry):
      _top      - okładka | kolumna (aplikacja, tytuł, wykonawca, suwak, przyciski),
      hint_lbl  - zawijany komunikat (tylko gdy brakuje biblioteki WinRT),
      lyrics    - pole z tekstem, zajmuje całą pozostałą wysokość.

    Rozmiar: szerokość wybiera stopień z _TIERS; wysokość panelu to wysokość części
    _top + (opcjonalnie) komunikat + pole z tekstem. sizeHint() / minimumSizeHint()
    (oraz preferred_height() / minimum_height()) mówią paskowi, ile miejsca trzeba;
    gdy zawartość zmieni rozmiar, panel emituje size_hint_changed."""

    DEFAULT_WIDTH = 420  # szerokość używana w sizeHint(), gdy panel nie ma jeszcze rozmiaru
    SQUEEZE_HYSTERESIS = 12

    size_hint_changed = Signal()

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self._ctl = controller
        self._state = MediaState()
        self._art_id = -1
        self._hold_until = 0.0  # chwilowe „zamrożenie" pozycji po przewinięciu
        self._active = False    # zakładka widoczna (teksty pobieramy tylko wtedy)
        self._backend_failed = bool(getattr(controller, "has_failed", False))
        self._tier_index = -1
        self._lyrics_on = False   # czy pole z tekstem jest włączone (ustawienie + WinRT)
        self._squeezed = False    # pole z tekstem schowane z braku miejsca

        # teksty piosenek
        self._loader = LyricsLoader(self)
        self._loader.loaded.connect(self._on_lyrics_loaded)
        self._lyrics_key = None
        self._lyrics_status = "idle"  # idle / loading / ok / none / instrumental / error
        self._lyrics_result = None

        self.cover = CoverWidget(COVER_SIZE)

        self.app_lbl = ElidedLabel("")
        self.app_lbl.setStyleSheet(f"color: {SKY}; background: transparent;")
        self.title_lbl = ElidedLabel("")
        self.title_lbl.setStyleSheet(f"color: {TEXT}; background: transparent;")
        self.artist_lbl = ElidedLabel("")
        self.artist_lbl.setStyleSheet(f"color: {MUTED}; background: transparent;")

        self.hint_lbl = QLabel("")
        self.hint_lbl.setWordWrap(True)
        self.hint_lbl.setFont(_font(11))
        self.hint_lbl.setStyleSheet(f"color: {MUTED}; background: transparent;")
        _allow_shrink(self.hint_lbl)
        self.hint_lbl.setVisible(False)

        self.cur_lbl = QLabel("--:--")
        self.tot_lbl = QLabel("--:--")
        for label, align in ((self.cur_lbl, Qt.AlignLeft), (self.tot_lbl, Qt.AlignRight)):
            label.setAlignment(align | Qt.AlignVCenter)
            label.setStyleSheet(f"color: {MUTED}; background: transparent;")
        self.seek = SeekBar()
        self.seek.dragChanged.connect(self._on_drag)
        self.seek.committed.connect(self._on_seek_committed)

        self.btn_prev = IconButton("prev", 38)
        self.btn_play = IconButton("play", 46, primary=True)
        self.btn_next = IconButton("next", 38)
        self.btn_prev.clicked.connect(self._ctl.skip_previous)
        self.btn_play.clicked.connect(self._ctl.toggle_play_pause)
        self.btn_next.clicked.connect(self._ctl.skip_next)

        self.lyrics = LyricsView()
        self.lyrics.setVisible(False)

        seek_row = QHBoxLayout()
        seek_row.setSpacing(6)
        seek_row.addWidget(self.cur_lbl)
        seek_row.addWidget(self.seek, 1)
        seek_row.addWidget(self.tot_lbl)

        self._controls = QHBoxLayout()
        self._controls.setSpacing(14)
        self._controls.addStretch(1)
        self._controls.addWidget(self.btn_prev)
        self._controls.addWidget(self.btn_play)
        self._controls.addWidget(self.btn_next)
        self._controls.addStretch(1)

        column = QVBoxLayout()
        column.setContentsMargins(0, 2, 0, 0)
        column.setSpacing(3)
        column.addWidget(self.app_lbl)
        column.addWidget(self.title_lbl)
        column.addWidget(self.artist_lbl)
        column.addStretch(1)
        column.addLayout(seek_row)
        column.addLayout(self._controls)

        self._top = QWidget()
        self._top_layout = QHBoxLayout(self._top)
        self._top_layout.setContentsMargins(0, 0, 0, 0)
        self._top_layout.setSpacing(16)
        self._top_layout.addWidget(self.cover, 0, Qt.AlignTop)
        self._top_layout.addLayout(column, 1)

        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(0, 0, 0, 0)
        self._outer.setSpacing(8)
        self._outer.addWidget(self._top)
        self._outer.addWidget(self.hint_lbl)
        self._outer.addWidget(self.lyrics, 1)

        self._apply_tier(0)

        # lokalne odświeżanie suwaka między próbkami z backendu
        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self._tick)

        self._ctl.state_changed.connect(self.set_state)
        backend_failed = getattr(self._ctl, "backend_failed", None)
        if backend_failed is not None:
            backend_failed.connect(self._on_backend_failed)
        self.set_state(self._ctl.last_state)

    # ------------------------------------------------------ rozmiar
    def _tier_for(self, width):
        for index, tier in enumerate(_TIERS):
            if width >= tier.min_width:
                return index
        return len(_TIERS) - 1

    def _apply_tier(self, index):
        """Ustawia rozmiary okładki, czcionek i przycisków dla danej szerokości."""
        if index == self._tier_index:
            return
        self._tier_index = index
        tier = _TIERS[index]

        self.cover.setVisible(tier.cover > 0)
        if tier.cover > 0:
            self.cover.set_side(tier.cover)
        self._top_layout.setSpacing(tier.top_gap)

        self.app_lbl.setFont(_font(tier.app_px, True))
        self.title_lbl.setFont(_font(tier.title_px, True))
        self.artist_lbl.setFont(_font(tier.artist_px))

        self.btn_prev.set_diameter(tier.side_btn)
        self.btn_next.set_diameter(tier.side_btn)
        self.btn_play.set_diameter(tier.play_btn)
        self._controls.setSpacing(tier.ctl_gap)

        time_font = _font(tier.time_px)
        time_width = QFontMetrics(time_font).horizontalAdvance("0:00:00") + 6  # mieści też godziny
        for label in (self.cur_lbl, self.tot_lbl):
            label.setFont(time_font)
            label.setFixedWidth(time_width)

        self._notify_geometry()

    def _lyrics_height(self, minimum):
        if not self._lyrics_on:
            return 0
        return LyricsView.MIN_HEIGHT if minimum else LyricsView.PREFERRED_HEIGHT

    def _stack_height(self, minimum=False):
        """Wysokość wszystkich widocznych bloków panelu."""
        spacing = self._outer.spacing()
        top = self._top.minimumSizeHint() if minimum else self._top.sizeHint()
        total = top.height()
        if not self.hint_lbl.isHidden():
            width = self.width() if self.width() > 80 else self.DEFAULT_WIDTH
            total += spacing + self.hint_lbl.heightForWidth(width)
        lyrics = self._lyrics_height(minimum)
        if lyrics:
            total += spacing + lyrics
        return total

    def preferred_height(self):
        """Wysokość, jakiej panel potrzebuje, żeby pokazać wszystko wygodnie."""
        return self._stack_height(minimum=False)

    def minimum_height(self):
        """Najmniejsza wysokość, przy której nic nie jest ucięte."""
        return self._stack_height(minimum=True)

    def sizeHint(self):
        return QSize(self.DEFAULT_WIDTH, self.preferred_height())

    def minimumSizeHint(self):
        return QSize(self._top.minimumSizeHint().width(), self.minimum_height())

    def _notify_geometry(self):
        self.updateGeometry()
        self.size_hint_changed.emit()

    def _update_squeeze(self):
        """Chowa pole z tekstem, gdy panel jest za niski, by je pokazać (zamiast
        ucinać okładkę / przyciski). Histereza zapobiega miganiu na granicy."""
        if not self._lyrics_on:
            squeezed = False
        elif not self.isVisible():
            squeezed = self._squeezed  # nie decydujemy, gdy panel nie ma jeszcze rozmiaru
        else:
            need = self.minimum_height()
            if self._squeezed:
                need += self.SQUEEZE_HYSTERESIS
            squeezed = self.height() < need
        self._squeezed = squeezed
        self.lyrics.setVisible(self._lyrics_on and not squeezed)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_tier(self._tier_for(event.size().width()))
        self._update_squeeze()
        if not self.hint_lbl.isHidden():
            self._notify_geometry()  # zawinięty komunikat zmienia wysokość wraz z szerokością

    def showEvent(self, event):
        super().showEvent(event)
        self._update_squeeze()

    # ------------------------------------------------------ cykl życia
    def activate(self):
        self._active = True
        self._ctl.set_active(True)
        self._timer.start()
        # po błędzie sieci spróbuj ponownie przy każdym otwarciu zakładki
        if self._lyrics_status == "error":
            self._lyrics_key = None
        self.retranslate()
        self._tick()

    def deactivate(self):
        self._active = False
        self._ctl.set_active(False)
        self._timer.stop()

    def retranslate(self):
        """Odświeża napisy po zmianie języka i stan pola z tekstem po zmianie
        show_lyrics. Wywoływane przy aktywacji zakładki; można też ręcznie."""
        self._apply_texts()
        self._sync_lyrics()
        if self._lyrics_status != "ok":
            self._render_lyrics()

    def mousePressEvent(self, event):
        # kliknięcie w tło panelu nie powinno przypinać / odpinać paska
        event.accept()

    # ------------------------------------------------------ stan
    def _on_backend_failed(self):
        self._backend_failed = True
        self._apply_texts()

    def set_state(self, state):
        if time.monotonic() < self._hold_until and state.art_id == self._state.art_id:
            # tuż po przewinięciu zachowaj naszą (optymistyczną) pozycję
            state = replace(
                state, position=self._state.position, sampled_at=self._state.sampled_at
            )
        self._state = state
        if state.has_session:
            self._backend_failed = False

        if state.art_id != self._art_id:
            self._art_id = state.art_id
            pixmap = QPixmap()
            if state.art and pixmap.loadFromData(state.art):
                self.cover.set_pixmap(pixmap)
            else:
                self.cover.set_pixmap(None)

        self._apply_texts()
        self.btn_prev.setEnabled(state.can_prev)
        self.btn_next.setEnabled(state.can_next)
        self.btn_play.setEnabled(state.can_play_pause)
        self.btn_play.set_kind("pause" if state.is_playing else "play")
        self.seek.set_seekable(state.can_seek)
        self._sync_lyrics()
        self._tick()

    def _set_hint(self, text):
        """Pokazuje / chowa zawijany komunikat pod górną częścią panelu."""
        text = text or ""
        visible = bool(text)
        if self.hint_lbl.text() != text or self.hint_lbl.isHidden() == visible:
            self.hint_lbl.setText(text)
            self.hint_lbl.setVisible(visible)
            self._notify_geometry()

    def _apply_texts(self):
        """Wszystkie napisy zależne od języka i stanu (tytuł, podpowiedzi...).
        Język czytamy raz, a nie przy każdym kluczu."""
        lang = _current_lang()
        state = self._state
        if not AVAILABLE:
            self.app_lbl.set_full_text("")
            self.title_lbl.set_full_text(_tr("media_lib_missing", lang))
            self.artist_lbl.set_full_text("")
            self._set_hint(_soft_breaks(_tr("media_install_hint", lang)))
        elif state.has_session:
            self._set_hint("")
            self.app_lbl.set_full_text(app_name(state.app_id).upper())
            self.title_lbl.set_full_text(state.title or _tr("media_unknown_title", lang))
            self.artist_lbl.set_full_text(
                state.artist or state.album or _tr("media_unknown_artist", lang)
            )
        elif self._backend_failed:
            self._set_hint("")
            self.app_lbl.set_full_text("")
            self.title_lbl.set_full_text(_tr("media_unavailable", lang))
            self.artist_lbl.set_full_text(_tr("media_start_hint", lang))
        else:
            self._set_hint("")
            self.app_lbl.set_full_text("")
            self.title_lbl.set_full_text(_tr("media_no_playing", lang))
            self.artist_lbl.set_full_text(_tr("media_start_hint", lang))

        self.btn_prev.setToolTip(_tr("media_previous", lang))
        self.btn_next.setToolTip(_tr("media_next", lang))
        self.btn_play.setToolTip(
            _tr("media_pause", lang) if state.is_playing else _tr("media_play", lang)
        )
        self.seek.set_seek_tip(_tr("media_seek", lang))
        self.seek.set_no_seek_tip(_tr("media_no_seek", lang))

    def _tick(self):
        if self.seek.dragging:
            return
        state = self._state
        if not state.has_session:
            self.seek.set_value(0.0)
            self.cur_lbl.setText("--:--")
            self.tot_lbl.setText("--:--")
            return
        position = state.position_at(time.monotonic())
        duration = state.duration
        self.seek.set_value(position / duration if duration > 0 else 0.0)
        self.cur_lbl.setText(format_time(position))
        self.tot_lbl.setText(format_time(duration) if duration > 0 else "--:--")
        if self._lyrics_status == "ok" and self.lyrics.is_synced:
            self.lyrics.update_position(position)

    # ------------------------------------------------------ teksty piosenek
    def _sync_lyrics(self):
        """Dba o to, żeby pole z tekstem pasowało do bieżącego utworu i do
        ustawienia show_lyrics (czytanego z config.json przy każdym wywołaniu)."""
        enabled = _lyrics_enabled()
        wanted = bool(enabled and AVAILABLE)
        if wanted != self._lyrics_on:
            self._lyrics_on = wanted
            self._notify_geometry()  # pole z tekstem zmienia wysokość panelu
        self._update_squeeze()
        state = self._state

        if not enabled or not AVAILABLE or not state.has_session or not state.title:
            if self._lyrics_key is not None or self._lyrics_status != "idle":
                self._lyrics_key = None
                self._set_lyrics("idle")
            return
        if not self._active:
            return  # teksty pobieramy dopiero, gdy zakładka jest widoczna

        key = (state.title.strip().lower(), state.artist.strip().lower())
        if key == self._lyrics_key:
            return
        self._lyrics_key = key

        cached = self._loader.cached(key)
        if cached is not None:
            self._set_lyrics(cached.status, cached)
            return
        self._set_lyrics("loading")
        self._loader.request(key, state.title, state.artist, state.album, state.duration)

    def _on_lyrics_loaded(self, key, result):
        if key != self._lyrics_key:
            return  # w międzyczasie zmienił się utwór
        self._set_lyrics(result.status, result)
        self._tick()

    def _set_lyrics(self, status, result=None):
        self._lyrics_status = status
        self._lyrics_result = result
        self._render_lyrics()

    def _render_lyrics(self):
        status = self._lyrics_status
        result = self._lyrics_result
        lang = _current_lang()
        if status == "ok" and result is not None:
            if result.synced:
                self.lyrics.set_synced(result.synced)
            else:
                self.lyrics.set_plain(result.plain)
        elif status == "loading":
            self.lyrics.show_message(_tr("live_texts_loading", lang))
        elif status == "none":
            self.lyrics.show_message(_tr("live_texts_not_found", lang))
        elif status == "instrumental":
            self.lyrics.show_message(_tr("live_texts_instrumental", lang))
        elif status == "error":
            self.lyrics.show_message(_tr("live_texts_error", lang))
        else:
            self.lyrics.show_message("")

    # ------------------------------------------------------ suwak
    def _on_drag(self, fraction):
        self.cur_lbl.setText(format_time(fraction * self._state.duration))

    def _on_seek_committed(self, fraction):
        state = self._state
        if not state.can_seek or state.duration <= 0:
            return
        target = fraction * state.duration
        self._ctl.seek(target)
        self._state = replace(state, position=target, sampled_at=time.monotonic())
        self._hold_until = time.monotonic() + 1.2
        self._tick()
