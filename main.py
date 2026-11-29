"""DynamicBar - pływająca, rozwijana pigułka na pulpicie (PySide6).

Architektura:
  * DynamicBar  - bezramkowe okno; animuje rozmiar pigułki (właściwość `progress`
                  0.0 = zwinięta, 1.0 = rozwinięta), pozycjonuje ją wg config.json
                  i obsługuje hover / kliknięcie / przypinanie.
                  Tryb rozwijania: config["expand_mode"] ("hover" albo "click").
                  Wymiary: config["collapsed_width/height"] i ["expanded_width"].
                  Wysokość rozwiniętego paska NIE jest ustawieniem - jest dynamiczna:
                  każda zakładka (Module) podaje wysokość swojej zawartości
                  (Module.preferred_height), a pasek płynnie (animacja) dopasowuje do
                  niej swoją wysokość przy zmianie zakładki lub zawartości.
                  Minimalne rozmiary: config.SIZE_LIMITS (minima statyczne) oraz
                  DynamicBar.min_dimensions() (minima zmierzone w czasie działania:
                  szerokość wszystkich zakładek, oczka + pogoda + zegar). Pasek nigdy
                  nie jest mniejszy niż to wynika z obu; to samo minimum dostaje okno
                  ustawień (suwaki nie pozwalają zejść niżej).
                  update_dimensions_and_position() stosuje wymiary (oraz pozycję) na żywo
                  i utrzymuje pasek wyrównany do wybranej pozycji (np. wyśrodkowany).
                  Podgląd na żywo z okna ustawień (bez klikania „Zapisz”): publiczne
                  metody preview_collapsed_size(), preview_expanded_size(),
                  preview_position() i preview_bar_shape(). Podgląd jest tylko
                  tymczasową nakładką na config - po zamknięciu okna ustawień (albo gdy
                  wartości zostaną zapisane) pasek wraca do zapisanej konfiguracji.
                  Kształt: config["bar_shape"] - "island" (pływająca pigułka z odstępem
                  od krawędzi ekranu) albo "notch" (wycięcie przy samej krawędzi, z
                  płaską krawędzią przy ekranie, zaokrąglonymi narożnikami od strony
                  wnętrza i wklęsłymi „kołnierzami" łączącymi je z krawędzią ekranu).
                  Zmiana kształtu działa na żywo (apply_config -> reposition).
                  Przełączniki z okna ustawień (tryb gamingowy + FPS/CPS/TPS/GPU/RAM,
                  ukrywanie w pełnym ekranie, powiadomienia, popupy głośności i jasności)
                  zapisują się po „Zapisz" i są stosowane przez apply_config();
                  zmiana trybu gamingowego / pełnego ekranu z menu paska jest od razu
                  odzwierciedlana w otwartym oknie (_sync_settings_toggles).
  * CompactView - zawartość zwiniętej pigułki (oczka + pogoda + zegar).
  * Module      - klasa bazowa zakładki w rozwiniętym pasku. Każdy moduł dostaje
                  siatkę kafelków (TileGrid) i dokłada do niej Tile lub kartę.
  * @register_module - rejestruje moduł; zakładka pojawia się automatycznie,
                  gdy odpowiadający jej klucz w config["modules"] jest włączony.
  * widgets.py  - oczka, zegar i pogoda (Open-Meteo) jako osobne widżety.
  * settings_dialog.py - okno ustawień (ikona zębatki w nagłówku paska,
                  menu zasobnika i menu kontekstowe).

  * sys_controls.py - panel szybkiej kontroli (wyciszenie wyjścia i mikrofonu, głośność,
                  głośność mikrofonu, wybór urządzeń wejściowego/wyjściowego audio,
                  mikser głośności aplikacji, jasność, Wi-Fi, Bluetooth, tryb samolotowy)
                  używany przez zakładkę „Sterowanie". Zawiera też VolumeWatcher i
                  BrightnessWatcher - obserwatorów głośności i jasności systemowej dla
                  popupów głośności i jasności.
  * Popupy głośności i jasności - config["volume_brightness_popup"]. Gdy głośność systemowa (lub
                  jej wyciszenie) się zmieni - klawiszami multimedialnymi, w Windows,
                  w innej aplikacji - zwinięty pasek rozwija kompaktowy popup (ikona,
                  suwak do przeciągania i klikania, wartość w %). Ikona wycisza /
                  włącza dźwięk. Popup chowa się sam po POPUP_IDLE_MS bezczynności
                  (nie chowa się, dopóki suwak jest przeciągany albo kursor jest nad
                  popupem). Zasady współistnienia z resztą paska:
                    - popup pojawia się tylko, gdy pasek jest zwinięty; rozwinięcie
                      paska (najechanie, kliknięcie, przypięcie, zasobnik) natychmiast
                      go zamyka, a przy rozwiniętym pasku popup się nie pokazuje
                      (głośność jest wtedy w zakładce „Sterowanie"),
                    - gdy popup jest widoczny, najechanie kursorem nie rozwija paska,
                      a kliknięcie w tło popupu niczego nie przypina,
                    - nie pokazuje się, gdy pasek jest schowany przez pełny ekran
                      (fullscreen_hide), a ukrycie paska zamyka widoczny popup,
                    - w trybie gamingowym działa normalnie (nie aktywuje okna,
                      nie rozwija paska ani nie zmienia jego ustawień),
                    - przykrywa trwający alert systemowy (alert nadal odlicza swój czas).
                  Popup jasności (BrightnessPopupView) ma ten sam rozmiar, położenie,
                  animację i zasady co popup głośności: ikona słońca, suwak w bursztynowym
                  gradiencie (klik i przeciąganie ustawiają jasność ekranu) i wartość w %.
                  Oba popupy dzielą jedno miejsce i jeden licznik bezczynności - widoczny
                  jest zawsze najwyżej jeden (_popup_kind). Zmiana drugiej wielkości
                  przełącza widok, ale nie wtedy, gdy użytkownik właśnie przeciąga suwak
                  aktualnego popupu. BrightnessWatcher jest wstrzymany, gdy pasek jest
                  rozwinięty (jasnością steruje wtedy zakładka „Sterowanie") albo schowany
                  przez pełny ekran (brak niepotrzebnych odczytów DDC/CI podczas gry); po
                  wznowieniu jego pierwszy odczyt jest tylko stanem wyjściowym, więc zmiany
                  dokonane w międzyczasie nie wywołują popupu.
  * system_monitor.py - wątek QThread wykrywający USB, Wi-Fi/Bluetooth/tryb
                  samolotowy, CAPS/NUM LOCK i powiadomienia Windows; DynamicBar
                  pokazuje je jako 3-sekundowy alert (AlertView, kolejka alertów).
                  Włączane/wyłączane kluczami alerts_enabled i alert_* w config.json.
                  Powiadomienia systemowe Windows (przy config["notifications_enabled"]
                  i alert_notifications) rozszerzają pasek tak samo jak alert Caps Locka,
                  ale w wyższym wariancie (ALERT_NOTIF_SIZE): ikona aplikacji (gdy
                  system ją poda, inaczej 🔔), nazwa aplikacji i maksymalnie 2 linijki
                  treści, przycięte wielokropkiem (wrap_elide). Idą osobnym sygnałem
                  SystemMonitor.notification -> DynamicBar.show_notification i dzielą
                  kolejkę z pozostałymi alertami.
  * media_player.py - odtwarzacz mediów (Windows SMTC przez winrt/winsdk):
                  MediaController działa w osobnym wątku asyncio, MediaPanel
                  (okładka, tytuł, wykonawca, prev/play/next, suwak) jest
                  zakładką „Muzyka". Klucz config["modules"]["media"]
                  (gdy go brak, moduł jest włączony).
                  Stan odtwarzania steruje oczkami: sygnał
                  MediaController.playing_changed(bool) jest podpięty pod
                  EyesWidget.set_music_playing (widgets.py); gdy muzyka gra i
                  włączone jest config["eyes_to_notes"], oczka płynnie
                  zamieniają się w nutki, a po zatrzymaniu wracają.
  * ai_assistant.py - czat z Google Gemini (zakładka „Gemini"): zapytania HTTP w
                  osobnym wątku (QThread), klucz API z config["gemini_api_key"];
                  bez klucza pokazuje kartę z przyciskiem otwierającym Ustawienia.
                  Pasek pozostaje rozwinięty, gdy pole pytania ma fokus albo trwa
                  zapytanie (Module.keeps_open).
  * clipboard_manager.py - historia schowka (15 ostatnich wpisów: tekst oraz
                  pliki/foldery z Eksploratora z nazwami i ikonami). ClipboardHistory
                  należy do paska i działa, gdy zakładka „Schowek" jest włączona
                  (config["modules"]["clipboard"]; gdy klucza brak, jest włączona);
                  ClipboardPanel to lista z przyciskiem „Wyczyść historię".
                  Oba panele (schowek i Gemini) dziedziczą po AdaptivePanel
                  (ui_adaptive.py): podają wysokość dla danej szerokości
                  (preferred_height) i zgłaszają jej zmiany (height_changed).

  * Zakładka „Powiadomienia" (NotificationsModule / NotificationsPanel) - historia
                  powiadomień systemowych Windows. NotificationHistory należy do paska
                  (przeżywa przebudowy zakładek) i trzyma do NOTIF_HISTORY_MAX ostatnich
                  odebranych, nieusuniętych powiadomień (aplikacja, treść, ikona, czas).
                  Każde powiadomienie można usunąć (✕) albo wyczyścić całą listę. Lista
                  przewija się, a zakładka podaje pasekowi wysokość swojej zawartości
                  (Module.preferred_height), więc pasek płynnie rośnie wraz z liczbą
                  powiadomień (do Module.max_content_height / limitu ekranu), a dalej
                  lista się przewija. Historia zbiera powiadomienia przy
                  config["notifications_enabled"] - niezależnie od tego, czy pokazują
                  się też jako alert (alert_notifications / alerts_enabled).
                  Klucz zakładki: config["modules"]["notifications"] (gdy go brak,
                  zakładka jest włączona). Teksty: locales.py (notifications_*).
  * locales.py + language_dialog.py - wielojęzyczność (PL/EN). Wszystkie teksty
                  interfejsu pochodzą z t(klucz, język) (tu przez pomocnika tr()).
                  Przy pierwszym uruchomieniu albo z argumentem --choose-lang pokazuje się okno
                  wyboru języka, zanim powstanie pasek. Zmiana języka w locie:
                  DynamicBar.refresh_language() odświeża wszystkie napisy paska,
                  menu, zasobnika i zakładek (wywoływana też z apply_config).
  * update_checker.py - wątek QThread odpytujący GitHub API o najnowsze wydanie.
                  DynamicBar sprawdza aktualizacje 5 s po starcie (gdy włączone
                  config["check_updates"]) oraz na żądanie z menu („Sprawdź
                  teraz"); nowa wersja pojawia się jako alert (kliknięcie w alert
                  otwiera GitHub Releases) i pozycja w menu o tym samym działaniu.
  * FullscreenMonitor (poniżej) - wątek QThread (Win32 API przez ctypes) wykrywający
                  w tle, że okno na pierwszym planie (inne niż DynamicBar) działa na
                  pełnym ekranie: gra, film, prezentacja itp. Gdy włączone jest
                  config["fullscreen_hide"], pasek płynnie się chowa (zanik
                  przezroczystości), a po wyjściu z pełnego ekranu wraca.
                  "fullscreen_hide" i "gaming_mode" wykluczają się: włączenie jednego
                  wyłącza drugi i zapisuje to w config.json (DynamicBar.
                  set_fullscreen_hide / set_gaming_mode oraz _resolve_exclusive_modes).
  * Tryb gamingowy - config["gaming_mode"] przy wyłączonym "fullscreen_hide"
                  (tylko Windows). game_monitor.py (wątek GameMonitor) wykrywa grę
                  na pierwszym planie i zbiera statystyki; DynamicBar animuje
                  właściwość `gaming_progress`: zawartość zwiniętej pigułki odjeżdża
                  w górę, pasek zmienia rozmiar i kolory, a widżet GamingHud
                  (widgets.py) wsuwa kafelki FPS / CPS / TPS / GPU / RAM zgodnie z
                  ustawieniami "gaming_show_*". Po zamknięciu gry (lub kilka sekund
                  po przełączeniu się z niej) animacja przebiega wstecz, a pasek
                  odzyskuje zwykłe zachowanie (rozwijanie wg "expand_mode").
                  Gdy widać wskaźniki, pasek rozwija się WYŁĄCZNIE po kliknięciu
                  myszką - nawet przy expand_mode = "hover" (najechanie niczego
                  nie rozwija, żeby nie zasłaniać gry). Kliknięcie działa wtedy jak
                  w trybie "click": rozwija pasek, a opuszczenie go kursorem zwija
                  (nic się nie przypina); przypięcie paska jest zdejmowane w chwili
                  wykrycia gry. Przełącznik trybu jest też w menu.
                  Gry w trybie „wyłączny pełny ekran" zasłaniają wszystkie okna -
                  pasek widać nad grą okienkową i „borderless".
  * icon.ico    - ikona okna, paska zadań i zasobnika. Szukana obok programu
                  (oraz w pakiecie PyInstallera); gdy jej brak, ikona jest
                  rysowana i zapisywana do %APPDATA%\\DynamicBar\\icon.ico.

Aby dodać nowy moduł wystarczy napisać klasę dziedziczącą po Module
(zob. ClockModule poniżej), ozdobić ją @register_module i dopisać klucz do
DEFAULT_CONFIG["modules"] w config.py.
"""

import html
import math
import os
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from PySide6.QtCore import (
    Property,
    QAbstractAnimation,
    QEasingCurve,
    QEvent,
    QFileSystemWatcher,
    QObject,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QThread,
    QTimer,
    QUrl,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QDesktopServices,
    QFont,
    QGuiApplication,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QFontMetrics,
    QPen,
    QPixmap,
    QTransform,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QStackedWidget,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

import config
from ai_assistant import AIAssistantPanel, shutdown_workers
from clipboard_manager import ClipboardHistory, ClipboardPanel
from game_monitor import GameMonitor, raise_window_topmost
from language_dialog import run_language_dialog_if_needed
from locales import DEFAULT_LANG, SUPPORTED_LANGS, t
from settings_dialog import SettingsDialog
from sys_controls import BrightnessWatcher, QuickControlsPanel, VolumeWatcher
from media_player import MediaController, MediaPanel
from system_monitor import SystemMonitor
from update_checker import RELEASES_URL, UpdateChecker
from widgets import (
    BG_CARD,
    BG_DEEP,
    BORDER_SOFT,
    GAMING_METRICS,
    MAGENTA,
    MUTED,
    SKY,
    TEXT,
    VIOLET,
    ClockCard,
    EyesWidget,
    GamingHud,
    WeatherBadge,
    WeatherCard,
    WeatherService,
    format_time,
)

# --------------------------------------------------------------------------
# Wymiary
# --------------------------------------------------------------------------
# Rzeczywiste wymiary paska pochodzą z config.json (collapsed_* / expanded_*) i są
# trzymane w DynamicBar._collapsed_size / ._expanded_size. Poniższe wartości to tylko
# awaryjny fallback (domyślne z config.py).
COLLAPSED_SIZE = (config.DEFAULT_CONFIG["collapsed_width"], config.DEFAULT_CONFIG["collapsed_height"])
# Wysokość rozwiniętego paska jest dynamiczna (zależy od zakładki) - tu tylko wartość
# startowa, zanim pasek policzy wysokość bieżącej zakładki.
EXPANDED_HEIGHT_FALLBACK = 220
EXPANDED_SIZE = (config.DEFAULT_CONFIG["expanded_width"], EXPANDED_HEIGHT_FALLBACK)
MIN_EXPANDED_HEIGHT = 120       # najniższy dozwolony rozwinięty pasek
MAX_EXPANDED_SCREEN_RATIO = 0.85  # rozwinięty pasek nie wyższy niż tyle wysokości ekranu
HEIGHT_ANIM_MIN_MS = 140        # czas animacji zmiany wysokości (mała / duża zmiana)
HEIGHT_ANIM_MAX_MS = 300
HEIGHT_ANIM_FULL_DISTANCE = 300.0  # zmiana o tyle px = najdłuższa animacja
HEIGHT_REFRESH_DELAY_MS = 30    # opóźnienie (debounce) przeliczenia wysokości po zmianie układu
RADIUS_EXPANDED = 28.0
SCREEN_MARGIN = 12  # odstęp pigułki od krawędzi ekranu (tryb "island")
NOTCH_RADIUS_COLLAPSED = 16.0  # promień dolnych narożników zwiniętego "notch"
NOTCH_RADIUS_EXPANDED = 24.0   # promień dolnych narożników rozwiniętego "notch"

# Ikona aplikacji
ICON_FILENAME = "icon.ico"
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)
# Identyfikator procesu dla Windows - dzięki niemu pasek zadań pokazuje ikonę
# DynamicBar, a nie ikonę python.exe.
APP_USER_MODEL_ID = "DynamicBar.DynamicBar.App"

# Alert systemowy: kompaktowa pigułka z fioletowo-niebieską poświatą.
ALERT_SIZE = (400, 70)       # wraz z marginesem na poświatę
ALERT_INSET = 7              # margines poświaty wewnątrz okna
ALERT_DURATION_MS = 3000     # czas wyświetlania jednego alertu
ALERT_UPDATE_DURATION_MS = 6000  # alert o aktualizacji (z linkiem) jest widoczny dłużej
# Powiadomienia systemowe Windows: ten sam styl i szerokość co alert, ale wyższy
# (nazwa aplikacji + 2 linijki treści) i widoczny odrobinę dłużej, żeby dało się przeczytać.
ALERT_NOTIF_SIZE = (400, 92)
ALERT_NOTIF_DURATION_MS = 4000
ALERT_NOTIF_MAX_LINES = 2    # maksymalna liczba linijek treści (reszta: wielokropek)
ALERT_ICON_PX = 32           # rozmiar ikony aplikacji w powiadomieniu
ALERT_VIOLET = "#8B5CF6"
ALERT_BLUE = "#3B82F6"
ALERT_ICONS = {
    "usb": "🔌",
    "wifi": "📶",
    "bluetooth": "🔷",
    "airplane": "✈",
    "key": "⌨",
    "notification": "🔔",
    "toast": "🔔",  # powiadomienie systemowe (gdy brak ikony aplikacji)
}

# Historia powiadomień (zakładka „Powiadomienia"). Karty mają stałą wysokość, dzięki czemu
# zakładka dokładnie zna wysokość swojej zawartości (do dynamicznej wysokości paska).
NOTIF_HISTORY_MAX = 100      # tyle ostatnich powiadomień pamięta pasek
NOTIF_CARD_H = 70            # wysokość jednej karty
NOTIF_CARD_GAP = 8           # odstęp między kartami
NOTIF_HEADER_H = 28          # nagłówek listy (licznik + „Wyczyść wszystkie")
NOTIF_SECTION_GAP = 8        # odstęp między nagłówkiem a listą
NOTIF_EMPTY_H = 110          # wysokość pustego stanu
NOTIF_ICON_PX = 36           # rozmiar ikony aplikacji na karcie
NOTIF_TIME_REFRESH_S = 20    # co ile sekund odświeżać „5 min temu"

# Popup głośności: kompaktowa pigułka z ikoną, suwakiem i wartością (ta sama poświata
# co alert). Okno rośnie do POPUP_SIZE, a po POPUP_IDLE_MS bezczynności chowa się.
POPUP_SIZE = (320, 64)       # wraz z marginesem na poświatę
POPUP_INSET = 7              # margines poświaty wewnątrz okna
POPUP_IDLE_MS = 2200         # bezczynność, po której popup się chowa
POPUP_RECHECK_MS = 600       # ponowne sprawdzenie, gdy popup jest przeciągany / pod kursorem
# Popup jasności ma ten sam rozmiar (POPUP_SIZE); wyróżnia go bursztynowo-słoneczny gradient suwaka.
SUN_AMBER = "#F59E0B"
SUN_LIGHT = "#FDE68A"

# Aktualizacje: pierwsze sprawdzenie po starcie programu (żeby nie spowalniać uruchamiania).
UPDATE_CHECK_DELAY_MS = 5000

# Wykrywanie pełnego ekranu (fullscreen_hide)
FULLSCREEN_POLL_SECONDS = 0.4   # co ile sekund wątek sprawdza okno na pierwszym planie
FULLSCREEN_CONFIRM_POLLS = 2    # tyle kolejnych identycznych odczytów potwierdza zmianę
FULLSCREEN_FADE_MS = 220        # czas płynnego chowania / pokazywania paska

# Tryb gamingowy
GAMING_ENTER_MS = 760           # pełna animacja przejścia do wskaźników
GAMING_LEAVE_MS = 480           # powrót do zwykłej zawartości
GAMING_HUD_MIN_HEIGHT = 46      # zwinięty pasek ze wskaźnikami nie jest niższy
GAMING_HUD_RADIUS = 18.0        # zaokrąglenie „wyspy" ze wskaźnikami
GAMING_TOPMOST_MS = 1500        # jak często przywracać pasek nad okno gry
# Okna powłoki Windows, które zajmują cały ekran, ale nie są „pełnym ekranem"
# w sensie gry / filmu (pulpit, pasek zadań, menu Start, wyszukiwarka itp.).
FULLSCREEN_IGNORED_CLASSES = frozenset({
    "Progman",
    "WorkerW",
    "Shell_TrayWnd",
    "Shell_SecondaryTrayWnd",
    "XamlExplorerHostIslandWindow",
    "Windows.UI.Core.CoreWindow",
    "SearchApp",
    "StartMenuExperienceHost",
    "ForegroundStaging",
    "MultitaskingViewFrame",
    "TaskSwitcherWnd",
    "TaskListThumbnailWnd",
})

APP_QSS = f"""
QLabel {{ color: {TEXT}; background: transparent; }}
QPushButton#Tab {{
    color: {MUTED}; background: transparent; border: 1px solid transparent;
    border-radius: 12px; padding: 5px 10px; font-size: 12px; font-weight: 600;
}}
QPushButton#Tab:hover {{ color: {TEXT}; background: {BG_CARD}; }}
QPushButton#Tab:checked {{
    color: #FFFFFF; background: rgba(139, 92, 246, 0.22);
    border: 1px solid rgba(139, 92, 246, 0.7);
}}
QPushButton#Pin {{
    color: {MUTED}; background: transparent; border: 1px solid {BORDER_SOFT};
    border-radius: 12px; padding: 5px 12px; font-size: 11px;
}}
QPushButton#Pin:hover {{ color: {TEXT}; border-color: {SKY}; }}
QPushButton#Pin:checked {{
    color: #FFFFFF; background: rgba(192, 38, 211, 0.25); border-color: {MAGENTA};
}}
QPushButton#Gear {{
    color: {MUTED}; background: transparent; border: 1px solid {BORDER_SOFT};
    border-radius: 12px; padding: 4px 9px; font-size: 14px;
}}
QPushButton#Gear:hover {{ color: #FFFFFF; border-color: {VIOLET}; background: rgba(139, 92, 246, 0.22); }}
QMenu {{
    background: {BG_CARD}; color: {TEXT}; border: 1px solid {BORDER_SOFT};
    padding: 4px;
}}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {VIOLET}; }}
"""

POPUP_QSS = f"""
QPushButton#PopupIcon {{
    color: {TEXT}; background: rgba(139, 92, 246, 0.18);
    border: 1px solid rgba(139, 92, 246, 0.6); border-radius: 16px;
    font-size: 15px; padding: 0;
}}
QPushButton#PopupIcon:hover {{ border-color: {SKY}; background: rgba(59, 130, 246, 0.28); }}
QPushButton#PopupIcon[muted="true"] {{
    border: 1px solid #EF4444; background: rgba(239, 68, 68, 0.28);
}}
QLabel#PopupValue {{
    color: {TEXT}; font-size: 13px; font-weight: 700; background: transparent;
}}
QLabel#PopupValue[muted="true"] {{ color: {MUTED}; }}
QSlider#PopupSlider::groove:horizontal {{
    height: 6px; border-radius: 3px; background: rgba(255, 255, 255, 0.12);
}}
QSlider#PopupSlider::sub-page:horizontal {{
    height: 6px; border-radius: 3px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {VIOLET}, stop:1 {SKY});
}}
QSlider#PopupSlider::handle:horizontal {{
    width: 14px; height: 14px; margin: -5px 0; border-radius: 7px;
    background: #FFFFFF; border: 2px solid {VIOLET};
}}
QSlider#PopupSlider::handle:horizontal:hover {{ border: 2px solid {SKY}; }}
QSlider#PopupSlider[muted="true"]::sub-page:horizontal {{ background: rgba(255, 255, 255, 0.25); }}
QSlider#PopupSlider[muted="true"]::handle:horizontal {{ border: 2px solid {MUTED}; }}
QLabel#PopupIconSun {{
    color: {TEXT}; background: rgba(245, 158, 11, 0.16);
    border: 1px solid rgba(245, 158, 11, 0.65); border-radius: 16px;
    font-size: 15px; padding: 0;
}}
QSlider#PopupSliderSun::groove:horizontal {{
    height: 6px; border-radius: 3px; background: rgba(255, 255, 255, 0.12);
}}
QSlider#PopupSliderSun::sub-page:horizontal {{
    height: 6px; border-radius: 3px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {SUN_AMBER}, stop:1 {SUN_LIGHT});
}}
QSlider#PopupSliderSun::handle:horizontal {{
    width: 14px; height: 14px; margin: -5px 0; border-radius: 7px;
    background: #FFFFFF; border: 2px solid {SUN_AMBER};
}}
QSlider#PopupSliderSun::handle:horizontal:hover {{ border: 2px solid {SUN_LIGHT}; }}
"""


NOTIF_QSS = f"""
QLabel#NotifCount {{
    color: {MUTED}; font-size: 11px; font-weight: 700; background: transparent;
}}
QPushButton#NotifClear {{
    color: {MUTED}; background: transparent; border: 1px solid {BORDER_SOFT};
    border-radius: 12px; padding: 3px 12px; font-size: 11px;
}}
QPushButton#NotifClear:hover {{
    color: #FFFFFF; background: rgba(192, 38, 211, 0.25); border-color: {MAGENTA};
}}
QFrame#NotifCard {{
    background: {BG_CARD}; border: 1px solid {BORDER_SOFT}; border-radius: 14px;
}}
QFrame#NotifCard:hover {{ border: 1px solid {VIOLET}; }}
QPushButton#NotifDismiss {{
    color: {MUTED}; background: transparent; border: 1px solid transparent;
    border-radius: 13px; font-size: 12px; padding: 0;
}}
QPushButton#NotifDismiss:hover {{
    color: #FFFFFF; background: rgba(239, 68, 68, 0.35); border: 1px solid #EF4444;
}}
QLabel#NotifEmpty {{ color: {MUTED}; font-size: 13px; background: transparent; }}
QScrollArea#NotifScroll {{ background: transparent; border: none; }}
QWidget#NotifList {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 6px; margin: 2px 0; }}
QScrollBar::handle:vertical {{
    background: rgba(255, 255, 255, 0.22); border-radius: 3px; min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{ background: rgba(255, 255, 255, 0.4); }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
"""


def lerp(a, b, amount):
    return a + (b - a) * amount


def clamp(value, low, high):
    return max(low, min(high, value))


def smoothstep(value, start, end):
    """0 przed `start`, 1 po `end`, pomiędzy łagodne przejście."""
    x = clamp((value - start) / (end - start), 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def mix_color(first, second, amount):
    a, b = QColor(first), QColor(second)
    return QColor(
        round(lerp(a.red(), b.red(), amount)),
        round(lerp(a.green(), b.green(), amount)),
        round(lerp(a.blue(), b.blue(), amount)),
    )


def build_notch_paths(width, height, radius, flare=0.0, overshoot=4.0):
    """Buduje kształt „wycięcia" przy górnej krawędzi (współrzędne lokalne:
    płaska krawędź przy ekranie na y = 0, wnętrze rośnie w dół).

    width, height - obwiednia kształtu (łącznie z kołnierzami po bokach),
    radius        - promień dolnych (zaokrąglonych) narożników,
    flare         - promień wklęsłych „kołnierzy" przy ekranie; korpus jest wtedy
                    węższy o 2 * flare i płynnie łączy się z krawędzią ekranu,
    overshoot     - o ile wypełnienie wystaje ponad krawędź (ukrywa obramowanie).

    Zwraca (wypełnienie, kontur): kontur jest otwarty (bez krawędzi przy ekranie),
    dzięki czemu obramowanie i poświata nie są rysowane wzdłuż krawędzi ekranu.
    Dla dolnej pozycji paska ścieżki należy odbić pionowo."""
    w, h = float(width), float(height)
    fr = max(0.0, float(flare))
    r = max(0.0, min(float(radius), h - fr, (w - 2.0 * fr) / 2.0))

    outline = QPainterPath()
    outline.moveTo(0.0, 0.0)
    if fr > 0.0:
        # lewy kołnierz: łuk (0,0) -> (fr,fr), środek okręgu w (0,fr)
        outline.arcTo(QRectF(-fr, 0.0, 2.0 * fr, 2.0 * fr), 90.0, -90.0)
    outline.lineTo(fr, h - r)
    if r > 0.0:
        outline.arcTo(QRectF(fr, h - 2.0 * r, 2.0 * r, 2.0 * r), 180.0, 90.0)
    outline.lineTo(w - fr - r, h)
    if r > 0.0:
        outline.arcTo(QRectF(w - fr - 2.0 * r, h - 2.0 * r, 2.0 * r, 2.0 * r), 270.0, 90.0)
    outline.lineTo(w - fr, fr)
    if fr > 0.0:
        # prawy kołnierz: łuk (w-fr,fr) -> (w,0), środek okręgu w (w,fr)
        outline.arcTo(QRectF(w - fr, 0.0, 2.0 * fr, 2.0 * fr), 180.0, -90.0)

    fill = QPainterPath(outline)
    fill.lineTo(w, -overshoot)
    fill.lineTo(0.0, -overshoot)
    fill.closeSubpath()
    return fill, outline


# --------------------------------------------------------------------------
# Język interfejsu
# --------------------------------------------------------------------------
_current_lang = DEFAULT_LANG


def set_language(code):
    """Ustawia język używany przez tr(); nieznany lub pusty kod jest ignorowany."""
    global _current_lang
    if isinstance(code, str) and code in SUPPORTED_LANGS:
        _current_lang = code
    return _current_lang


def get_language():
    return _current_lang


def tr(key, **kwargs):
    """Skrót do t(klucz, bieżący_język, **placeholdery)."""
    return t(key, _current_lang, **kwargs)


# --------------------------------------------------------------------------
# Wykrywanie pełnego ekranu (Win32 API przez ctypes)
# --------------------------------------------------------------------------
_win32_api = None
_win32_checked = False


def _load_win32():
    """Leniwie ładuje potrzebne funkcje Win32 (user32 / dwmapi) i zwraca obiekt
    z ich opisem albo None (poza Windows lub gdy ładowanie się nie uda)."""
    global _win32_api, _win32_checked
    if _win32_checked:
        return _win32_api
    _win32_checked = True
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        from types import SimpleNamespace

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)

        class MONITORINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD),
            ]

        user32.GetForegroundWindow.argtypes = []
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.IsWindowVisible.argtypes = [wintypes.HWND]
        user32.IsWindowVisible.restype = wintypes.BOOL
        user32.IsIconic.argtypes = [wintypes.HWND]
        user32.IsIconic.restype = wintypes.BOOL
        user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        user32.GetWindowRect.restype = wintypes.BOOL
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetClassNameW.restype = ctypes.c_int
        user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.GetWindowLongW.restype = ctypes.c_long
        user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        user32.MonitorFromWindow.restype = ctypes.c_void_p
        user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MONITORINFO)]
        user32.GetMonitorInfoW.restype = wintypes.BOOL
        dwmapi.DwmGetWindowAttribute.argtypes = [
            wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
        ]
        dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long

        _win32_api = SimpleNamespace(
            ctypes=ctypes,
            wintypes=wintypes,
            user32=user32,
            dwmapi=dwmapi,
            MONITORINFO=MONITORINFO,
        )
    except Exception:
        _win32_api = None
    return _win32_api


def is_foreground_fullscreen(own_pid):
    """Sprawdza, czy okno na pierwszym planie działa na pełnym ekranie.

    Zwraca True / False albo None, gdy okno należy do tego procesu (DynamicBar,
    okno ustawień itp.) - wtedy poprzedni stan ma pozostać bez zmian.

    Okno uznajemy za pełnoekranowe, gdy jest widoczne, nie jest zminimalizowane
    ani „zasłonięte" (cloaked), nie należy do powłoki Windows (pulpit, pasek
    zadań, Start) i pokrywa cały monitor, na którym się znajduje (łącznie z
    obszarem paska zadań). Zwykłe zmaksymalizowane okno z paskiem tytułu nie
    liczy się, chyba że jego prostokąt jest dokładnie równy monitorowi."""
    api = _load_win32()
    if api is None:
        return False

    ctypes = api.ctypes
    wintypes = api.wintypes
    user32 = api.user32

    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return False

    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == own_pid:
        return None  # własne okno - pomijamy, stan bez zmian

    if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
        return False

    # okna UWP ukryte przez DWM (DWMWA_CLOAKED = 14)
    cloaked = wintypes.DWORD(0)
    if api.dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked)) == 0:
        if cloaked.value:
            return False

    buffer = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buffer, 256)
    if buffer.value in FULLSCREEN_IGNORED_CLASSES:
        return False

    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return False

    monitor = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    if not monitor:
        return False
    info = api.MONITORINFO()
    info.cbSize = ctypes.sizeof(api.MONITORINFO)
    if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return False
    mon = info.rcMonitor

    covers = (
        rect.left <= mon.left
        and rect.top <= mon.top
        and rect.right >= mon.right
        and rect.bottom >= mon.bottom
    )
    if not covers:
        return False

    exact = (
        rect.left == mon.left
        and rect.top == mon.top
        and rect.right == mon.right
        and rect.bottom == mon.bottom
    )
    style = user32.GetWindowLongW(hwnd, -16) & 0xFFFFFFFF  # GWL_STYLE
    has_caption = (style & 0x00C00000) == 0x00C00000      # WS_CAPTION
    # zmaksymalizowane okno z paskiem tytułu (np. przy autoukrywanym pasku
    # zadań) wystaje poza monitor, ale nie jest pełnym ekranem
    return exact or not has_caption


class FullscreenMonitor(QThread):
    """Wątek w tle: co FULLSCREEN_POLL_SECONDS sprawdza, czy okno na pierwszym
    planie (poza oknami tego procesu) działa na pełnym ekranie, i emituje
    fullscreen_changed(bool) tylko przy zmianie stanu. Zmiana jest potwierdzana
    FULLSCREEN_CONFIRM_POLLS kolejnymi odczytami, żeby chwilowe przełączanie
    okien (np. Alt+Tab) nie powodowało migotania paska."""

    fullscreen_changed = Signal(bool)

    def __init__(self, parent=None, interval=FULLSCREEN_POLL_SECONDS):
        super().__init__(parent)
        self._interval = float(interval)
        self._stop_event = threading.Event()
        self._own_pid = os.getpid()

    def run(self):
        current = None   # ostatnio zgłoszony stan
        pending = None   # kandydat na nowy stan
        pending_count = 0
        while not self._stop_event.is_set():
            try:
                state = is_foreground_fullscreen(self._own_pid)
            except Exception:
                state = False
            if state is not None:
                if state == current:
                    pending, pending_count = None, 0
                else:
                    if state == pending:
                        pending_count += 1
                    else:
                        pending, pending_count = state, 1
                    needed = 1 if current is None else FULLSCREEN_CONFIRM_POLLS
                    if pending_count >= needed:
                        current = state
                        pending, pending_count = None, 0
                        self.fullscreen_changed.emit(current)
            self._stop_event.wait(self._interval)

    def stop(self):
        self._stop_event.set()
        self.wait(2000)


# --------------------------------------------------------------------------
# Kafelki
# --------------------------------------------------------------------------
class Tile(QFrame):
    """Pojedynczy kafelek: tytuł, wartość i opcjonalna podpowiedź.
    Emituje `clicked`, więc moduły mogą go używać jak przycisk."""

    clicked = Signal()

    def __init__(self, title, value="—", accent=VIOLET, hint="", parent=None):
        super().__init__(parent)
        self.setObjectName("Tile")
        self.setMinimumHeight(80)
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet(
            f"QFrame#Tile {{ background: {BG_CARD}; border: 1px solid {BORDER_SOFT};"
            f" border-radius: 14px; }}"
            f"QFrame#Tile:hover {{ border: 1px solid {accent}; }}"
        )

        self._title = QLabel(title.upper())
        self._title.setStyleSheet(
            f"color: {MUTED}; font-size: 10px; font-weight: 700; background: transparent;"
        )
        self._value = QLabel(value)
        self._value.setStyleSheet(
            f"color: {accent}; font-size: 22px; font-weight: 700; background: transparent;"
        )
        self._hint = QLabel(hint)
        self._hint.setStyleSheet(f"color: {MUTED}; font-size: 11px; background: transparent;")
        self._hint.setVisible(bool(hint))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(2)
        layout.addWidget(self._title)
        layout.addWidget(self._value)
        layout.addWidget(self._hint)
        layout.addStretch(1)

    def set_value(self, text):
        self._value.setText(text)

    def set_hint(self, text):
        self._hint.setText(text)
        self._hint.setVisible(bool(text))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
            event.accept()
        else:
            super().mousePressEvent(event)


class TileGrid(QWidget):
    """Siatka kafelków z automatycznym zawijaniem do kolejnych wierszy.
    Przyjmuje dowolny widżet (kafelek lub kartę z widgets.py)."""

    def __init__(self, columns=3, parent=None):
        super().__init__(parent)
        self._columns = columns
        self._row = 0
        self._col = 0
        self._layout = QGridLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(10)
        for col in range(columns):
            self._layout.setColumnStretch(col, 1)

    def set_row_stretch(self, row, stretch=1):
        """Wiersz o współczynniku > 0 zajmuje całą wolną wysokość siatki (np. lista)."""
        self._layout.setRowStretch(row, stretch)

    def add_tile(self, tile, colspan=1):
        colspan = clamp(colspan, 1, self._columns)
        if self._col + colspan > self._columns:
            self._row += 1
            self._col = 0
        self._layout.addWidget(tile, self._row, self._col, 1, colspan)
        self._col += colspan
        if self._col >= self._columns:
            self._row += 1
            self._col = 0
        return tile


# --------------------------------------------------------------------------
# Moduły (zakładki)
# --------------------------------------------------------------------------
MODULE_REGISTRY = []


def register_module(cls):
    """Dekorator: dodaje klasę modułu do rejestru (kolejność = kolejność zakładek)."""
    MODULE_REGISTRY.append(cls)
    return cls


class Module(QWidget):
    """Klasa bazowa zakładki.

    Atrybuty klasy:
      id     - unikalna nazwa (domyślny klucz w config["modules"]),
      title_key - klucz tłumaczenia (locales.py) tekstu zakładki,
      icon   - krótki symbol przed tytułem,
      accent - kolor akcentu,
      keys   - klucze z config["modules"]; zakładka jest widoczna, gdy włączony
               jest choć jeden z nich (domyślnie tylko `id`),
      columns - liczba kolumn siatki kafelków.
    """

    id = ""
    title_key = ""
    icon = "•"
    accent = VIOLET
    keys = ()
    columns = 3
    # Wysokość zawartości zakładki (px, bez nagłówka z zakładkami) - wysokość rozwiniętego
    # paska jest dynamiczna i dopasowuje się do tych wartości:
    #   min_content_height - dolna granica (np. wyższa dla czatu AI, powiadomień);
    #   max_content_height - górna granica (0 = bez ograniczenia).
    # Gdy nic nie podano, wysokość wynika z rozmiaru zawartości zakładki.
    min_content_height = 0
    max_content_height = 0

    @classmethod
    def enabled(cls, cfg):
        keys = cls.keys or (cls.id,)
        return any(cfg["modules"].get(key, False) for key in keys)

    @classmethod
    def tab_title(cls):
        """Tekst zakładki w bieżącym języku."""
        return tr(cls.title_key)

    def __init__(self, bar, cfg):
        super().__init__()
        self.bar = bar
        self.cfg = cfg
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.grid = TileGrid(self.columns)
        layout.addWidget(self.grid)
        layout.addStretch(1)
        self.build(self.grid)

    def key_enabled(self, key):
        return self.cfg["modules"].get(key, False)

    def preferred_height(self, width):
        """Wysokość zawartości zakładki (px) przy podanej szerokości.

        Domyślnie wynika z rozmiaru zawartości, z uwzględnieniem
        min_content_height / max_content_height. Moduł może to nadpisać.
        Gdy zawartość zmieni rozmiar w trakcie działania, pasek sam to wykryje
        (zdarzenie układu); można też wywołać self.bar.refresh_expanded_height()."""
        self.ensurePolished()
        layout = self.layout()
        if layout is not None:
            layout.activate()
            if layout.hasHeightForWidth():
                height = layout.heightForWidth(max(1, int(width)))
            else:
                height = layout.sizeHint().height()
        else:
            height = self.sizeHint().height()
        height = max(height, self.minimumSizeHint().height(), self.min_content_height)
        if self.max_content_height > 0:
            height = min(height, self.max_content_height)
        return int(height)

    def keeps_open(self):
        """Czy pasek ma zostać rozwinięty mimo opuszczenia go kursorem
        (np. trwa pisanie pytania albo oczekiwanie na odpowiedź)."""
        return False

    # --- do nadpisania w modułach ---
    def build(self, grid):
        """Tutaj twórz kafelki i dodawaj je przez grid.add_tile(...)."""

    def on_activated(self):
        """Zakładka stała się widoczna (pasek rozwinięty + wybrana zakładka)."""

    def on_deactivated(self):
        """Zakładka przestała być widoczna."""

    def apply_config(self, cfg):
        """Wywoływane po zmianie config.json (bez przebudowy listy modułów)."""
        self.cfg = cfg


@register_module
class ClockModule(Module):
    id = "clock"
    title_key = "tab_clock"
    icon = "◷"
    accent = SKY

    def build(self, grid):
        self.card = ClockCard()
        self.card.configure(self.cfg["timezone"], self.cfg["clock_24h"])
        grid.add_tile(self.card, colspan=3)

    def apply_config(self, cfg):
        super().apply_config(cfg)
        self.card.configure(cfg["timezone"], cfg["clock_24h"])


@register_module
class WeatherModule(Module):
    id = "weather"
    title_key = "tab_weather"
    icon = "☁"
    accent = VIOLET

    def build(self, grid):
        # dane pobiera wspólny serwis paska (self.bar.weather)
        self.card = WeatherCard(self.bar.weather)
        self.card.set_city_hint(self.cfg["weather_city"])
        grid.add_tile(self.card, colspan=3)

    def apply_config(self, cfg):
        super().apply_config(cfg)
        self.card.set_city_hint(cfg["weather_city"])


@register_module
class MediaModule(Module):
    """Odtwarzacz mediów (SMTC): okładka, tytuł, wykonawca, przyciski i suwak."""

    id = "media"
    title_key = "tab_music"
    icon = "♫"
    accent = MAGENTA
    columns = 1

    @classmethod
    def enabled(cls, cfg):
        # brak klucza "media" w config.json oznacza: włączony
        return bool(cfg["modules"].get("media", True))

    def build(self, grid):
        # kontroler (wątek asyncio) należy do paska i przeżywa przebudowy zakładek
        self.panel = MediaPanel(self.bar.media)
        grid.add_tile(self.panel, colspan=self.columns)

    def on_activated(self):
        self.panel.activate()

    def on_deactivated(self):
        self.panel.deactivate()


@register_module
class ClipboardModule(Module):
    """Historia schowka: 15 ostatnich wpisów (tekst i pliki), klik przywraca wpis."""

    id = "clipboard"
    title_key = "tab_clipboard"
    icon = "📋"
    accent = SKY
    columns = 1

    @classmethod
    def enabled(cls, cfg):
        # brak klucza "clipboard" w config.json oznacza: włączony
        return bool(cfg["modules"].get("clipboard", True))

    def build(self, grid):
        # historia (monitor QClipboard) należy do paska i przeżywa przebudowy zakładek
        self.panel = ClipboardPanel(self.bar.clipboard_history)
        # liczba wpisów (i szerokość) zmienia wysokość zakładki
        self.panel.height_changed.connect(lambda _h: self.bar.refresh_expanded_height())
        grid.add_tile(self.panel, colspan=self.columns)

    def preferred_height(self, width):
        return self.panel.preferred_height(width)


@register_module
class NotificationsModule(Module):
    """Historia powiadomień systemowych: lista z usuwaniem pojedynczych wpisów i
    przyciskiem „Wyczyść wszystkie". Dane trzyma pasek (bar.notification_history).

    Wysokość: zakładka sama zna wysokość swojej zawartości (liczba kart * stała
    wysokość karty), więc pasek płynnie rośnie / maleje razem z listą - do
    max_content_height (i limitu ekranu); powyżej lista się przewija."""

    id = "notifications"
    title_key = "tab_notifications"
    icon = "🔔"
    accent = VIOLET
    columns = 1
    min_content_height = 150   # pusty stan
    max_content_height = 360   # ok. 4 karty + zapowiedź kolejnej (wtedy lista się przewija)

    @classmethod
    def enabled(cls, cfg):
        # brak klucza "notifications" w config.json oznacza: włączona
        return bool(cfg["modules"].get("notifications", True))

    def build(self, grid):
        self.panel = NotificationsPanel(
            self.bar.notification_history,
            capture_enabled=self.cfg.get("notifications_enabled", True),
        )
        # dodanie / usunięcie powiadomienia zmienia wysokość zawartości zakładki
        self.panel.content_changed.connect(lambda: self.bar.refresh_expanded_height())
        # względne czasy („5 min temu") odświeżane co sekundę z zegara paska (z ograniczeniem)
        self.bar.tick.connect(self.panel.on_tick)
        # panel wypełnia całą wysokość zakładki (przy braku miejsca lista się przewija)
        layout = self.layout()
        layout.setStretch(0, 1)  # TileGrid
        layout.setStretch(1, 0)  # rozciągliwy odstęp na końcu
        grid.set_row_stretch(0, 1)
        grid.add_tile(self.panel, colspan=self.columns)

    def preferred_height(self, width):
        height = max(self.panel.content_height(), self.min_content_height)
        if self.max_content_height > 0:
            height = min(height, self.max_content_height)
        return int(height)

    def on_activated(self):
        self.panel.refresh_times()

    def apply_config(self, cfg):
        super().apply_config(cfg)
        self.panel.set_capture_enabled(cfg.get("notifications_enabled", True))


@register_module
class GeminiModule(Module):
    """Czat z Google Gemini (ai_assistant.py)."""

    id = "gemini"
    title_key = "tab_gemini"
    icon = "✦"
    accent = MAGENTA
    columns = 1
    min_content_height = 300  # czat AI potrzebuje miejsca na rozmowę

    def build(self, grid):
        self.panel = AIAssistantPanel(
            self.cfg["gemini_api_key"], open_settings=self.bar.open_settings
        )
        # po utracie fokusu / zakończeniu zapytania pasek może się zwinąć
        self.panel.focus_released.connect(self.bar.schedule_leave_check)
        # długość odpowiedzi (i szerokość) zmienia wysokość zakładki
        self.panel.height_changed.connect(lambda _h: self.bar.refresh_expanded_height())
        # panel wypełnia całą wysokość zakładki (nadmiar dostaje okno odpowiedzi)
        layout = self.layout()
        layout.setStretch(0, 1)  # TileGrid
        layout.setStretch(1, 0)  # rozciągliwy odstęp na końcu
        grid.set_row_stretch(0, 1)
        grid.add_tile(self.panel, colspan=self.columns)

    def preferred_height(self, width):
        return max(self.panel.preferred_height(width), self.min_content_height)

    def keeps_open(self):
        return self.panel.is_loading() or self.panel.input_has_focus()

    def apply_config(self, cfg):
        super().apply_config(cfg)
        self.panel.set_api_key(cfg["gemini_api_key"])


@register_module
class QuickControlsModule(Module):
    """Szybkie sterowanie - jedna zakładka, kafelki włączane osobnymi kluczami."""

    id = "quick"
    title_key = "tab_system"
    icon = "≡"  # zębatka jest zarezerwowana dla ustawień
    accent = SKY
    # "mic", "mixer" i "airplane" są opcjonalne: gdy klucza brak w config["modules"], panel
    # pokazuje mikrofon i mikser razem z głośnością ("volume"), a tryb samolotowy razem
    # z Wi-Fi / Bluetooth. Listy urządzeń audio należą do "volume" (wyjście) i "mic" (wejście).
    keys = ("volume", "mic", "mixer", "brightness", "wifi", "bluetooth", "airplane")
    columns = 1

    def build(self, grid):
        # panel (sys_controls.py) sam pokazuje tylko włączone klucze z config["modules"];
        # zmiana kluczy lub języka przebudowuje moduły, więc wystarczy podać je przy tworzeniu
        self.panel = QuickControlsPanel(self.cfg["modules"], lang=get_language())
        # zmiana liczby aplikacji w mikserze zmienia wysokość zakładki
        self.panel.content_changed.connect(lambda: self.bar.refresh_expanded_height())
        # po zamknięciu listy urządzeń audio pasek może znów sprawdzić, gdzie jest kursor
        self.panel.released.connect(self.bar.schedule_leave_check)
        grid.add_tile(self.panel, colspan=self.columns)

    def keeps_open(self):
        # rozwinięta lista urządzeń to osobne okno - kursor nad nią nie może zwinąć paska
        return self.panel.popup_open()

    def apply_config(self, cfg):
        super().apply_config(cfg)
        self.panel.set_language(get_language())

    def on_activated(self):
        self.panel.activate()

    def on_deactivated(self):
        self.panel.deactivate()


# --------------------------------------------------------------------------
# Zwinięta pigułka: oczka + pogoda + zegar
# --------------------------------------------------------------------------
class CompactView(QWidget):
    """Zawartość zwiniętej pigułki."""

    def __init__(self, weather, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 16, 0)
        layout.setSpacing(8)
        self._layout = layout
        self._side_inset = 0  # dodatkowy margines boczny (kołnierze trybu "notch")
        self.eyes = EyesWidget()
        self.weather = WeatherBadge(weather)
        self.label = QLabel("--:--")
        self.label.setStyleSheet(
            f"color: {TEXT}; font-size: 13px; font-weight: 700; background: transparent;"
        )
        layout.addWidget(self.eyes)
        layout.addStretch(1)
        layout.addWidget(self.weather)
        layout.addWidget(self.label)

    def set_side_inset(self, inset):
        """Dodatkowy margines po bokach (tryb "notch": korpus jest węższy o kołnierze)."""
        inset = int(round(inset))
        if inset == self._side_inset:
            return
        self._side_inset = inset
        self._layout.setContentsMargins(14 + inset, 0, 16 + inset, 0)

    def min_content_size(self):
        """Najmniejszy rozmiar (szerokość, wysokość), przy którym widoczne elementy
        (oczka, pogoda, zegar) mieszczą się w całości - bez dodatkowego marginesu
        trybu "notch" (dolicza go DynamicBar.min_dimensions()).

        Zegar liczony jest dla najszerszego możliwego zapisu czasu (z sekundami i
        AM/PM), żeby zmiana godziny albo formatu nie ucinała tekstu."""
        self.ensurePolished()
        margins = self._layout.contentsMargins()
        base_margins = margins.left() + margins.right() - 2 * self._side_inset
        visible = [w for w in (self.eyes, self.weather, self.label) if w.isVisibleTo(self)]
        widths = []
        heights = []
        for widget in visible:
            hint = widget.sizeHint().expandedTo(widget.minimumSizeHint())
            width = hint.width()
            if widget is self.label:
                width = max(width, widget.fontMetrics().horizontalAdvance("00:00:00 AM"))
            elif widget is self.weather:
                width += 12  # zapas na dłuższą temperaturę (np. "-12°C")
            widths.append(width)
            heights.append(hint.height())
        # odstępy: między widżetami oraz przed rozciągliwym odstępem (stretch)
        spacing = self._layout.spacing() * len(visible)
        width = base_margins + sum(widths) + spacing
        height = max(heights, default=0) + 8  # po 4 px oddechu u góry i u dołu
        return int(width), int(height)

    def apply_config(self, cfg):
        modules = cfg["modules"]
        show_eyes = modules.get("eyes", True)
        show_clock = modules.get("clock", True)
        self.eyes.setVisible(show_eyes)
        self.eyes.set_animated(cfg["animated_eyes"])
        self.eyes.refresh_settings()  # np. zmienione "eyes_to_notes"
        self.weather.set_enabled(modules.get("weather", True))
        self.label.setVisible(show_clock or not show_eyes)
        if not show_clock:
            self.label.setText(tr("app_name"))

    def set_time(self, text, show_clock):
        if show_clock:
            self.label.setText(text)

    def set_music_playing(self, playing):
        """Oczka <-> nutki: True = gra muzyka (EyesWidget sam sprawdza
        ustawienie "eyes_to_notes")."""
        self.eyes.set_music_playing(playing)


# --------------------------------------------------------------------------
# Poświata pigułki (alert systemowy i popup głośności)
# --------------------------------------------------------------------------
def _glow_gradient(rect, alpha):
    gradient = QLinearGradient(rect.topLeft(), rect.topRight())
    start, end = QColor(ALERT_VIOLET), QColor(ALERT_BLUE)
    start.setAlpha(alpha)
    end.setAlpha(alpha)
    gradient.setColorAt(0.0, start)
    gradient.setColorAt(1.0, end)
    return gradient


def paint_glow_pill(widget, painter, inset, notch, flip, pulse):
    """Rysuje ciemną pigułkę z fioletowo-niebieską poświatą (wspólne dla AlertView i
    VolumePopupView). `inset` - margines poświaty, `notch` - kształt przy krawędzi
    ekranu (flip = krawędź na dole), `pulse` - 0..1, siła poświaty."""
    painter.setRenderHint(QPainter.Antialiasing)

    if notch:
        width, height = float(widget.width()), float(widget.height())
        inner_w = width - 2 * inset
        inner_h = height - inset
        top = float(inset) if flip else 0.0
        rect = QRectF(inset, top, inner_w, inner_h)
        path, stroke_path = build_notch_paths(
            inner_w, inner_h, min(inner_h / 2.0, 26.0), 0.0, 2.0
        )
        if flip:
            transform = QTransform().translate(inset, height).scale(1.0, -1.0)
            background = QLinearGradient(rect.bottomLeft(), rect.topLeft())
        else:
            transform = QTransform().translate(inset, 0.0)
            background = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        path = transform.map(path)
        stroke_path = transform.map(stroke_path)
    else:
        rect = QRectF(widget.rect()).adjusted(inset, inset, -inset, -inset)
        radius = rect.height() / 2
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        stroke_path = path
        background = QLinearGradient(rect.topLeft(), rect.bottomLeft())

    background.setColorAt(0.0, QColor(BG_CARD))
    background.setColorAt(1.0, QColor(BG_DEEP))
    painter.fillPath(path, background)

    strength = 0.6 + 0.4 * pulse
    for width, alpha in ((12, 20), (8, 38), (4, 70)):
        painter.setPen(QPen(_glow_gradient(rect, int(alpha * strength)), width))
        painter.drawPath(stroke_path)
    painter.setPen(QPen(_glow_gradient(rect, 255), 1.5))
    painter.drawPath(stroke_path)


# --------------------------------------------------------------------------
# Pomocnicze: tekst w kilku linijkach z wielokropkiem, ikona aplikacji
# --------------------------------------------------------------------------
def wrap_elide(text, metrics, width, max_lines):
    """Łamie `text` na co najwyżej `max_lines` linijek o szerokości `width` px.
    Jeśli tekst się nie mieści, ostatnia linijka kończy się wielokropkiem.
    Zwraca linijki połączone znakiem nowej linii."""
    text = " ".join(str(text).split())
    if not text:
        return ""
    lines = []
    remaining = text
    while remaining and len(lines) < max_lines:
        if len(lines) == max_lines - 1:
            # ostatnia dozwolona linijka: wszystko, co zostało, z wielokropkiem
            lines.append(metrics.elidedText(remaining, Qt.ElideRight, width))
            remaining = ""
            break
        if metrics.horizontalAdvance(remaining) <= width:
            lines.append(remaining)
            remaining = ""
            break
        # największy prefiks mieszczący się w szerokości (wyszukiwanie binarne)
        low, high = 1, len(remaining)
        while low < high:
            mid = (low + high + 1) // 2
            if metrics.horizontalAdvance(remaining[:mid]) <= width:
                low = mid
            else:
                high = mid - 1
        cut = low
        # wolimy złamać na spacji, o ile nie skraca to linijki do połowy
        space = remaining.rfind(" ", 0, cut + 1)
        if space > cut // 2:
            cut = space
        lines.append(remaining[:cut].rstrip())
        remaining = remaining[cut:].lstrip()
    return "\n".join(lines)


def make_icon_pixmap(data, size):
    """Ikona aplikacji z bajtów obrazu: kwadratowa plakietka z lekkim tłem i
    zaokrąglonymi rogami (logo bywa przezroczyste). None, gdy dane są puste
    albo nie da się ich odczytać jako obrazu."""
    if not data:
        return None
    source = QPixmap()
    if not source.loadFromData(bytes(data)) or source.isNull():
        return None
    result = QPixmap(size, size)
    result.fill(Qt.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    plate = QPainterPath()
    plate.addRoundedRect(QRectF(0, 0, size, size), 8, 8)
    painter.fillPath(plate, QColor(255, 255, 255, 28))
    painter.setClipPath(plate)
    inner = size - 6
    scaled = source.scaled(inner, inner, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    painter.drawPixmap((size - scaled.width()) // 2, (size - scaled.height()) // 2, scaled)
    painter.end()
    return result


# --------------------------------------------------------------------------
# Historia powiadomień systemowych (zakładka „Powiadomienia")
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class NotificationEntry:
    id: int
    app: str
    text: str
    icon: bytes        # bajty obrazu ikony aplikacji albo b""
    timestamp: float   # time.time() w chwili odebrania


class NotificationHistory(QObject):
    """Przechowuje odebrane i nieusunięte powiadomienia (od najnowszego do najstarszego
    w entries()). Należy do DynamicBar, więc przeżywa przebudowy zakładek. Pamięta
    maksymalnie `limit` wpisów - najstarsze wypadają. Historia jest tylko w pamięci
    (znika po zamknięciu programu)."""

    added = Signal(object)    # NotificationEntry
    removed = Signal(int)     # id usuniętego wpisu (także wypadniętego z limitu)
    cleared = Signal()

    def __init__(self, parent=None, limit=NOTIF_HISTORY_MAX):
        super().__init__(parent)
        self._limit = max(1, int(limit))
        self._items = []  # od najstarszego do najnowszego
        self._next_id = 1

    def count(self):
        return len(self._items)

    def entries(self):
        return list(reversed(self._items))

    def add(self, app, text, icon=b"", timestamp=None):
        entry = NotificationEntry(
            self._next_id,
            str(app),
            str(text),
            bytes(icon) if icon else b"",
            time.time() if timestamp is None else float(timestamp),
        )
        self._next_id += 1
        self._items.append(entry)
        dropped = []
        while len(self._items) > self._limit:
            dropped.append(self._items.pop(0))
        for old in dropped:
            self.removed.emit(old.id)
        self.added.emit(entry)
        return entry

    def remove(self, entry_id):
        for index, entry in enumerate(self._items):
            if entry.id == entry_id:
                del self._items[index]
                self.removed.emit(entry_id)
                return True
        return False

    def clear(self):
        if not self._items:
            return
        self._items.clear()
        self.cleared.emit()


def format_notification_age(timestamp, now=None):
    """„Przed chwilą" / „5 min temu" / „2 godz. temu" (teksty z locales.py); starsze
    niż doba: data i godzina."""
    now = time.time() if now is None else now
    delta = max(0, int(now - timestamp))
    if delta < 60:
        return tr("notifications_just_now")
    if delta < 3600:
        return tr("notifications_minutes_ago", count=delta // 60)
    if delta < 86400:
        return tr("notifications_hours_ago", count=delta // 3600)
    return datetime.fromtimestamp(timestamp).strftime("%d.%m %H:%M")


class ElidedTextLabel(QLabel):
    """Etykieta tekstu zwykłego (nigdy HTML) skracanego wielokropkiem do `max_lines`
    linijek przy bieżącej szerokości (wrap_elide); przelicza się przy zmianie rozmiaru.
    Nie rozpycha układu - szerokość wynika z rodzica."""

    def __init__(self, text="", max_lines=1, pixel_size=12, bold=False, color=TEXT, parent=None):
        super().__init__(parent)
        self.setTextFormat(Qt.PlainText)
        self._max_lines = max(1, int(max_lines))
        font = QFont(self.font())
        font.setPixelSize(int(pixel_size))
        font.setWeight(QFont.Bold if bold else QFont.DemiBold)
        self._metrics = QFontMetrics(font)
        self.setStyleSheet(
            f"color: {color}; font-size: {int(pixel_size)}px;"
            f" font-weight: {700 if bold else 600}; background: transparent;"
        )
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.setFixedHeight(self._max_lines * self._metrics.lineSpacing())
        self._full = ""
        self._shown_width = -1
        self.set_full_text(text)

    def set_full_text(self, text):
        self._full = " ".join(str(text).split())
        self._shown_width = -1
        self._elide()

    def _elide(self):
        width = self.contentsRect().width()
        if width <= 8 or width == self._shown_width:
            return
        self._shown_width = width
        self.setText(wrap_elide(self._full, self._metrics, width, self._max_lines))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()


class NotificationCard(QFrame):
    """Jedno powiadomienie: ikona aplikacji, nazwa, czas, treść (do 2 linijek) i ✕.
    Stała wysokość NOTIF_CARD_H. Treść pochodzi z zewnątrz - zawsze jako zwykły tekst."""

    dismissed = Signal(int)  # id wpisu

    def __init__(self, entry, parent=None):
        super().__init__(parent)
        self.entry = entry
        self.setObjectName("NotifCard")
        self.setFixedHeight(NOTIF_CARD_H)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # pełna treść w podpowiedzi (jako HTML z wyescapowaną zawartością)
        self.setToolTip(
            "<p><b>%s</b><br>%s</p>"
            % (
                html.escape(tr("notifications_from_app", app=entry.app)),
                html.escape(entry.text),
            )
        )

        self.icon = QLabel()
        self.icon.setFixedSize(NOTIF_ICON_PX, NOTIF_ICON_PX)
        self.icon.setAlignment(Qt.AlignCenter)
        pixmap = make_icon_pixmap(entry.icon, NOTIF_ICON_PX)
        if pixmap is not None:
            self.icon.setPixmap(pixmap)
        else:
            self.icon.setText(ALERT_ICONS["toast"])
            self.icon.setStyleSheet("font-size: 20px; background: transparent;")

        self.app = ElidedTextLabel(entry.app, 1, pixel_size=11, bold=True, color=SKY)
        self.when = QLabel("")
        self.when.setStyleSheet(f"color: {MUTED}; font-size: 10px; background: transparent;")
        self.message = ElidedTextLabel(entry.text, ALERT_NOTIF_MAX_LINES, pixel_size=12, color=TEXT)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        top.addWidget(self.app, 1)
        top.addWidget(self.when)

        texts = QVBoxLayout()
        texts.setContentsMargins(0, 0, 0, 0)
        texts.setSpacing(2)
        texts.addStretch(1)
        texts.addLayout(top)
        texts.addWidget(self.message)
        texts.addStretch(1)

        self.dismiss = QPushButton("✕")
        self.dismiss.setObjectName("NotifDismiss")
        self.dismiss.setFixedSize(26, 26)
        self.dismiss.setCursor(Qt.PointingHandCursor)
        self.dismiss.setFocusPolicy(Qt.NoFocus)
        self.dismiss.setToolTip(tr("notifications_dismiss"))
        self.dismiss.clicked.connect(lambda _checked=False: self.dismissed.emit(self.entry.id))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 8, 8)
        layout.setSpacing(10)
        layout.addWidget(self.icon, 0, Qt.AlignVCenter)
        layout.addLayout(texts, 1)
        layout.addWidget(self.dismiss, 0, Qt.AlignVCenter)

        self.refresh_time()

    def refresh_time(self, now=None):
        text = format_notification_age(self.entry.timestamp, now)
        if self.when.text() != text:
            self.when.setText(text)


class NotificationsPanel(QWidget):
    """Zawartość zakładki „Powiadomienia": nagłówek (licznik + „Wyczyść wszystkie") i
    przewijana lista kart (najnowsze na górze) albo komunikat o pustej liście.

    Wysokość: content_height() zwraca wysokość pełnej zawartości (nagłówek + wszystkie
    karty albo pusty stan); zakładka przekazuje ją pasekowi, który dopasowuje swoją
    wysokość. Gdy pasek jest niższy niż zawartość (limit zakładki / ekranu), lista
    wypełnia dostępne miejsce i się przewija. Każda zmiana zawartości emituje
    content_changed."""

    content_changed = Signal()

    def __init__(self, history, capture_enabled=True, parent=None):
        super().__init__(parent)
        self._history = history
        self._capture_enabled = bool(capture_enabled)
        self._cards = {}          # id wpisu -> NotificationCard
        self._time_bucket = None  # do ograniczenia odświeżania względnych czasów
        self.setStyleSheet(NOTIF_QSS)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # nagłówek
        self.count_label = QLabel("")
        self.count_label.setObjectName("NotifCount")
        self.clear_btn = QPushButton(tr("notifications_clear_all"))
        self.clear_btn.setObjectName("NotifClear")
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.setFocusPolicy(Qt.NoFocus)
        self.clear_btn.setFixedHeight(NOTIF_HEADER_H - 2)
        self.clear_btn.setToolTip(tr("notifications_clear_all"))
        self.clear_btn.clicked.connect(lambda _checked=False: self._history.clear())
        header = QWidget()
        header.setFixedHeight(NOTIF_HEADER_H)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(2, 0, 0, 0)
        header_layout.setSpacing(8)
        header_layout.addWidget(self.count_label)
        header_layout.addStretch(1)
        header_layout.addWidget(self.clear_btn)

        # przewijana lista kart
        self.list_widget = QWidget()
        self.list_widget.setObjectName("NotifList")
        self.list_layout = QVBoxLayout(self.list_widget)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(NOTIF_CARD_GAP)
        self.list_layout.addStretch(1)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("NotifScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.list_widget)
        # QScrollArea włącza wypełnianie tła - pasek ma przezroczyste, własne tło
        self.scroll.viewport().setAutoFillBackground(False)
        self.list_widget.setAutoFillBackground(False)

        # pusty stan
        self.empty_label = QLabel("")
        self.empty_label.setObjectName("NotifEmpty")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setWordWrap(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(NOTIF_SECTION_GAP)
        root.addWidget(header)
        root.addWidget(self.scroll, 1)
        root.addWidget(self.empty_label, 1)

        for entry in reversed(history.entries()):  # od najstarszego: najnowszy ląduje na górze
            self._insert_card(entry)
        history.added.connect(self._on_added)
        history.removed.connect(self._on_removed)
        history.cleared.connect(self._on_cleared)
        self._update_state(notify=False)

    # --- wysokość ---
    def content_height(self):
        count = len(self._cards)
        if count:
            body = count * NOTIF_CARD_H + (count - 1) * NOTIF_CARD_GAP
        else:
            body = NOTIF_EMPTY_H
        return NOTIF_HEADER_H + NOTIF_SECTION_GAP + body

    # --- zmiany danych ---
    def _insert_card(self, entry):
        card = NotificationCard(entry, self.list_widget)
        card.dismissed.connect(self._history.remove)
        self.list_layout.insertWidget(0, card)  # najnowsze na górze
        self._cards[entry.id] = card

    def _drop_card(self, entry_id):
        card = self._cards.pop(entry_id, None)
        if card is not None:
            self.list_layout.removeWidget(card)
            card.hide()
            card.deleteLater()

    def _on_added(self, entry):
        self._insert_card(entry)
        self._update_state()

    def _on_removed(self, entry_id):
        self._drop_card(entry_id)
        self._update_state()

    def _on_cleared(self):
        for entry_id in list(self._cards):
            self._drop_card(entry_id)
        self._update_state()

    def set_capture_enabled(self, enabled):
        """Odzwierciedla config[\"notifications_enabled\"] w komunikacie pustego stanu."""
        enabled = bool(enabled)
        if enabled != self._capture_enabled:
            self._capture_enabled = enabled
            self._update_state()

    def _update_state(self, notify=True):
        count = len(self._cards)
        self.count_label.setText(tr("notifications_count", count=count))
        self.clear_btn.setVisible(count > 0)
        self.scroll.setVisible(count > 0)
        self.empty_label.setVisible(count == 0)
        self.empty_label.setText(
            tr("notifications_empty")
            if self._capture_enabled
            else tr("notifications_disabled_hint")
        )
        if notify:
            self.content_changed.emit()

    # --- względne czasy ---
    def refresh_times(self):
        now = time.time()
        self._time_bucket = int(now // NOTIF_TIME_REFRESH_S)
        for card in self._cards.values():
            card.refresh_time(now)

    def on_tick(self):
        """Co sekundę z zegara paska; czasy odświeżane rzadziej i tylko, gdy widać zakładkę."""
        if not self.isVisible():
            return
        if int(time.time() // NOTIF_TIME_REFRESH_S) != self._time_bucket:
            self.refresh_times()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_times()


# --------------------------------------------------------------------------
# Alert systemowy
# --------------------------------------------------------------------------
class AlertView(QWidget):
    """Kompaktowy alert: ikona + tytuł + komunikat, fioletowo-niebieska
    pulsująca poświata. Rysuje własne tło, więc wygląda tak samo, gdy pasek
    jest zwinięty i gdy jest rozwinięty (wtedy zasłania nagłówek).

    Dwa warianty: zwykły (ALERT_SIZE: USB, Wi-Fi, Caps Lock...) i powiadomienie
    systemowe, kind == "toast" (ALERT_NOTIF_SIZE: ikona aplikacji, nazwa aplikacji
    i do ALERT_NOTIF_MAX_LINES linijek treści z wielokropkiem)."""

    TEXT_WIDTH = ALERT_SIZE[0] - 2 * ALERT_INSET - 80

    STYLE_TITLE = f"color: {ALERT_BLUE}; font-size: 10px; font-weight: 700; background: transparent;"
    STYLE_MESSAGE = f"color: {TEXT}; font-size: 13px; font-weight: 700; background: transparent;"
    STYLE_TOAST_TITLE = f"color: {ALERT_BLUE}; font-size: 11px; font-weight: 700; background: transparent;"
    STYLE_TOAST_MESSAGE = f"color: {TEXT}; font-size: 12px; font-weight: 600; background: transparent;"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFixedSize(*ALERT_SIZE)

        self.icon = QLabel("🔔")
        self.icon.setFixedWidth(34)
        self.icon.setAlignment(Qt.AlignCenter)
        self.icon.setStyleSheet("font-size: 20px; background: transparent;")
        # treść pochodzi z zewnątrz (powiadomienia innych aplikacji) - nigdy jako HTML
        self.title = QLabel("")
        self.title.setTextFormat(Qt.PlainText)
        self.title.setStyleSheet(self.STYLE_TITLE)
        self.message = QLabel("")
        self.message.setTextFormat(Qt.PlainText)
        self.message.setStyleSheet(self.STYLE_MESSAGE)

        texts = QVBoxLayout()
        texts.setContentsMargins(0, 0, 0, 0)
        texts.setSpacing(1)
        texts.addStretch(1)
        texts.addWidget(self.title)
        texts.addWidget(self.message)
        texts.addStretch(1)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(ALERT_INSET + 16, ALERT_INSET, ALERT_INSET + 16, ALERT_INSET)
        layout.setSpacing(10)
        layout.addWidget(self.icon)
        layout.addLayout(texts, 1)
        self._layout = layout
        self._notch = False  # tryb "notch": alert przylega do krawędzi ekranu
        self._flip = False   # krawędź ekranu na dole (pasek w dolnej pozycji)
        self._toast = False  # wariant powiadomienia systemowego

    def set_shape(self, notch, flip=False):
        """Dopasowuje alert do kształtu paska: "island" - pływająca pigułka,
        "notch" - przy samej krawędzi ekranu (flip = krawędź na dole)."""
        notch = bool(notch)
        flip = bool(flip) and notch
        if notch == self._notch and flip == self._flip:
            return
        self._notch, self._flip = notch, flip
        top = 0 if (notch and not flip) else ALERT_INSET
        bottom = 0 if (notch and flip) else ALERT_INSET
        self._layout.setContentsMargins(ALERT_INSET + 16, top, ALERT_INSET + 16, bottom)
        self.update()

    def set_alert(self, kind, title, message, icon=None):
        """`icon` - bajty obrazu ikony aplikacji (tylko dla kind == "toast")."""
        toast = kind == "toast"
        size = ALERT_NOTIF_SIZE if toast else ALERT_SIZE
        if (self.width(), self.height()) != tuple(size):
            self.setFixedSize(*size)
        if toast != self._toast:
            self._toast = toast
            self.title.setStyleSheet(self.STYLE_TOAST_TITLE if toast else self.STYLE_TITLE)
            self.message.setStyleSheet(self.STYLE_TOAST_MESSAGE if toast else self.STYLE_MESSAGE)

        pixmap = make_icon_pixmap(icon, ALERT_ICON_PX) if toast else None
        if pixmap is not None:
            self.icon.setPixmap(pixmap)
        else:
            self.icon.clear()
            self.icon.setText(ALERT_ICONS.get(kind, "🔔"))

        if toast:
            title_font = QFont(self.title.font())
            title_font.setPixelSize(11)
            title_font.setWeight(QFont.Bold)
            message_font = QFont(self.message.font())
            message_font.setPixelSize(12)
            message_font.setWeight(QFont.DemiBold)
            self.title.setText(
                QFontMetrics(title_font).elidedText(" ".join(str(title).split()), Qt.ElideRight, self.TEXT_WIDTH)
            )
            self.message.setText(
                wrap_elide(message, QFontMetrics(message_font), self.TEXT_WIDTH, ALERT_NOTIF_MAX_LINES)
            )
        else:
            self.title.setText(title.upper())
            self.message.ensurePolished()  # czcionka ze stylu, także przed 1. pokazaniem
            metrics = QFontMetrics(self.message.font())
            self.message.setText(metrics.elidedText(message, Qt.ElideRight, self.TEXT_WIDTH))
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        pulse = 0.5 + 0.5 * math.sin(time.monotonic() * 5.0)  # 0..1
        paint_glow_pill(self, painter, ALERT_INSET, self._notch, self._flip, pulse)


# --------------------------------------------------------------------------
# Popupy głośności i jasności
# --------------------------------------------------------------------------
class JumpSlider(QSlider):
    """Suwak, który po kliknięciu w dowolne miejsce rowka od razu skacze do tej
    wartości i pozwala ją przeciągać (zwykły QSlider przesuwa się tylko o krok)."""

    def __init__(self, orientation=Qt.Horizontal, parent=None):
        super().__init__(orientation, parent)
        self._dragging = False

    def _value_at(self, event):
        x = int(round(event.position().x()))
        return QStyle.sliderValueFromPosition(
            self.minimum(), self.maximum(), x, max(1, self.width())
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self.setSliderDown(True)
            self.setValue(self._value_at(event))
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            self.setValue(self._value_at(event))
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._dragging and event.button() == Qt.LeftButton:
            self._dragging = False
            self.setSliderDown(False)
            event.accept()
        else:
            super().mouseReleaseEvent(event)


def _repolish(widget):
    """Odświeża styl po zmianie dynamicznej właściwości używanej w QSS."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


class SliderPopupView(QWidget):
    """Wspólna baza popupów z suwakiem: [ikona] [suwak] [wartość %].

    Rysuje własne tło (jak AlertView), więc wygląda tak samo przy każdym kształcie
    paska. Podklasy podają ikonę (widżet), nazwę obiektu suwaka (styl w POPUP_QSS) oraz
    implementują _render() i _emit_chosen(). Podczas przeciągania suwaka wartość z
    systemu go nie nadpisuje (_set_slider_silently)."""

    def __init__(self, icon, slider_name, parent=None):
        super().__init__(parent)
        self.setFixedSize(*POPUP_SIZE)
        self.setStyleSheet(POPUP_QSS)
        self._notch = False
        self._flip = False

        self.icon = icon

        self.slider = JumpSlider(Qt.Horizontal)
        self.slider.setObjectName(slider_name)
        self.slider.setRange(0, 100)
        self.slider.setSingleStep(2)
        self.slider.setFixedHeight(22)
        self.slider.setCursor(Qt.PointingHandCursor)
        self.slider.setFocusPolicy(Qt.NoFocus)
        self.slider.valueChanged.connect(self._on_slider)

        self.value = QLabel("0%")
        self.value.setObjectName("PopupValue")
        self.value.setFixedWidth(42)
        self.value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(POPUP_INSET + 16, POPUP_INSET, POPUP_INSET + 16, POPUP_INSET)
        layout.setSpacing(10)
        layout.addWidget(self.icon)
        layout.addWidget(self.slider, 1)
        layout.addWidget(self.value)
        self._layout = layout

    # --- kształt ---
    def set_shape(self, notch, flip=False):
        """Jak AlertView.set_shape: "notch" przylega do krawędzi ekranu."""
        notch = bool(notch)
        flip = bool(flip) and notch
        if notch == self._notch and flip == self._flip:
            return
        self._notch, self._flip = notch, flip
        top = 0 if (notch and not flip) else POPUP_INSET
        bottom = 0 if (notch and flip) else POPUP_INSET
        self._layout.setContentsMargins(POPUP_INSET + 16, top, POPUP_INSET + 16, bottom)
        self.update()

    # --- stan ---
    def is_dragging(self):
        return self.slider.isSliderDown()

    def _set_slider_silently(self, level):
        """Ustawia suwak bez emitowania sygnałów; nie rusza suwaka przeciąganego myszką."""
        if not self.slider.isSliderDown():
            self.slider.blockSignals(True)
            self.slider.setValue(int(level))
            self.slider.blockSignals(False)

    def refresh_texts(self):
        """Odświeża podpowiedzi po zmianie języka."""
        self._render()

    def _on_slider(self, value):
        self._render()
        self._emit_chosen(int(value))

    def _render(self):
        raise NotImplementedError

    def _emit_chosen(self, value):
        raise NotImplementedError

    def paintEvent(self, _event):
        painter = QPainter(self)
        paint_glow_pill(self, painter, POPUP_INSET, self._notch, self._flip, 0.6)


class VolumePopupView(SliderPopupView):
    """Kompaktowy popup głośności: [ikona / wyciszenie] [suwak] [wartość %].

    Jest interaktywny: suwak można przeciągać i klikać (emituje volume_chosen), ikona
    wycisza / włącza dźwięk (mute_clicked). Stan z systemu ustawia się przez
    set_state()."""

    volume_chosen = Signal(int)
    mute_clicked = Signal()

    def __init__(self, parent=None):
        icon = QPushButton("🔊")
        icon.setObjectName("PopupIcon")
        icon.setFixedSize(32, 32)
        icon.setCursor(Qt.PointingHandCursor)
        icon.setFocusPolicy(Qt.NoFocus)
        super().__init__(icon, "PopupSlider", parent)
        self._muted = False
        self.icon.clicked.connect(lambda _checked=False: self.mute_clicked.emit())

    @staticmethod
    def _icon_for(level, muted):
        if muted or level <= 0:
            return "🔇"
        if level < 34:
            return "🔈"
        if level < 67:
            return "🔉"
        return "🔊"

    def set_state(self, level, muted):
        """Ustawia wartość i wyciszenie z systemu (bez emitowania volume_chosen)."""
        self._muted = bool(muted)
        self._set_slider_silently(level)
        self._render()

    def _emit_chosen(self, value):
        self.volume_chosen.emit(value)

    def _render(self):
        level = self.slider.value()
        muted = self._muted
        self.icon.setText(self._icon_for(level, muted))
        self.value.setText(f"{level}%")
        for widget in (self.icon, self.value, self.slider):
            flag = "true" if muted else "false"
            if widget.property("muted") != flag:
                widget.setProperty("muted", flag)
                _repolish(widget)
        self.icon.setToolTip(tr("sys_unmute") if muted else tr("sys_mute"))
        self.slider.setToolTip(
            tr("popup_volume_muted") if muted else tr("popup_volume_value", value=level)
        )


class BrightnessPopupView(SliderPopupView):
    """Kompaktowy popup jasności: [słońce] [suwak w bursztynowym gradiencie] [wartość %].

    Rozmiarem, położeniem i kształtem (island / notch) odpowiada popupowi głośności.
    Suwak można przeciągać i klikać - emituje brightness_chosen (main ustawia jasność przez
    BrightnessWatcher). Stan z systemu ustawia set_level()."""

    brightness_chosen = Signal(int)

    def __init__(self, parent=None):
        icon = QLabel("🔆")
        icon.setObjectName("PopupIconSun")
        icon.setFixedSize(32, 32)
        icon.setAlignment(Qt.AlignCenter)
        super().__init__(icon, "PopupSliderSun", parent)
        self._render()

    @staticmethod
    def _icon_for(level):
        return "🔅" if level < 50 else "🔆"

    def set_level(self, level):
        """Ustawia wartość z systemu (bez emitowania brightness_chosen)."""
        self._set_slider_silently(level)
        self._render()

    def _emit_chosen(self, value):
        self.brightness_chosen.emit(value)

    def _render(self):
        level = self.slider.value()
        self.icon.setText(self._icon_for(level))
        self.value.setText(f"{level}%")
        self.icon.setToolTip(tr("popup_brightness"))
        self.slider.setToolTip(tr("popup_brightness_value", value=level))


# --------------------------------------------------------------------------
# Główne okno
# --------------------------------------------------------------------------
def _draw_icon_pixmap(size):
    """Rysuje ikonę (pigułka z oczkami) w zadanym rozmiarze."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(size / 64.0, size / 64.0)
    grad = QLinearGradient(0, 0, 64, 0)
    grad.setColorAt(0, QColor(VIOLET))
    grad.setColorAt(0.5, QColor(MAGENTA))
    grad.setColorAt(1, QColor(SKY))
    painter.setBrush(QColor(BG_DEEP))
    painter.setPen(QPen(grad, 4))
    painter.drawRoundedRect(QRectF(4, 16, 56, 32), 16, 16)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(SKY))
    painter.drawEllipse(QPointF(22, 32), 5, 5)
    painter.drawEllipse(QPointF(42, 32), 5, 5)
    painter.end()
    return pixmap


def make_icon():
    """Ikona rysowana programowo (wiele rozmiarów, żeby była ostra wszędzie)."""
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(_draw_icon_pixmap(size))
    return icon


def _icon_search_paths():
    paths = []
    if getattr(sys, "frozen", False):
        bundle = getattr(sys, "_MEIPASS", None)  # PyInstaller (--onefile / --add-data)
        if bundle:
            paths.append(Path(bundle) / ICON_FILENAME)
        paths.append(Path(sys.executable).resolve().parent / ICON_FILENAME)
    paths.append(Path(__file__).resolve().parent / ICON_FILENAME)
    paths.append(config.get_config_dir() / ICON_FILENAME)
    return paths


_app_icon = None


def get_app_icon():
    """Zwraca ikonę aplikacji. Najpierw szuka pliku icon.ico (obok programu,
    w pakiecie PyInstallera, w folderze konfiguracji); gdy go nie ma, używa
    ikony rysowanej i próbuje zapisać ją jako icon.ico w folderze konfiguracji.
    Wymaga istniejącego QApplication."""
    global _app_icon
    if _app_icon is not None:
        return _app_icon

    for path in _icon_search_paths():
        try:
            if path.is_file():
                icon = QIcon(str(path))
                if not icon.isNull():
                    _app_icon = icon
                    return _app_icon
        except OSError:
            continue

    _app_icon = make_icon()
    try:
        target = config.get_config_dir() / ICON_FILENAME
        target.parent.mkdir(parents=True, exist_ok=True)
        _draw_icon_pixmap(256).save(str(target), "ICO")
    except Exception:  # brak zapisu nie może zatrzymać programu
        pass
    return _app_icon


def set_windows_app_id():
    """Windows: osobny AppUserModelID, by pasek zadań używał naszej ikony."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        pass


class DynamicBar(QWidget):
    tick = Signal()  # co sekundę; moduły mogą podpiąć odświeżanie

    def __init__(self, language=None):
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_AlwaysShowToolTips)  # pasek zwykle nie ma fokusu
        self.cfg = config.load_config()
        # wymiary paska z config.json (aktualizowane w update_dimensions_and_position);
        # wysokość rozwiniętego paska jest dynamiczna (_expanded_h, animowana)
        self._collapsed_size, self._expanded_w = self._read_dimensions(self.cfg)
        self._expanded_h = float(EXPANDED_HEIGHT_FALLBACK)         # bieżąca (animowana)
        self._expanded_h_target = float(EXPANDED_HEIGHT_FALLBACK)  # docelowa (dla zakładki)
        self._expanded_size = (self._expanded_w, EXPANDED_HEIGHT_FALLBACK)
        # podgląd na żywo z okna ustawień (nakładka na self.cfg; zob. preview_*)
        self._preview = {}
        self._preview_expand = None  # True = podgląd trzyma pasek rozwinięty, False = zwinięty
        # język: ten wybrany w oknie startowym albo zapisany w config.json
        set_language(language or self.cfg.get("language"))
        self.setWindowTitle(tr("app_name"))
        self.setWindowIcon(get_app_icon())
        self.setStyleSheet(APP_QSS)

        self.weather = WeatherService(self)  # wspólne źródło pogody dla pigułki i zakładki
        self.media = MediaController(self)  # SMTC w osobnym wątku; start w _apply_media()
        self.clipboard_history = ClipboardHistory(self)  # start w _apply_clipboard()
        self.notification_history = NotificationHistory(self)  # zakładka „Powiadomienia"
        self.volume_watcher = VolumeWatcher(self)  # start w _apply_volume_popup()
        self.brightness_watcher = BrightnessWatcher(self)  # start/stop w _sync_brightness_watcher()
        self._progress = 0.0
        self._target_expanded = False
        self._pinned = False
        self._anchor = QPoint(0, 0)
        self._h_anchor = "center"
        self._v_anchor = "top"
        self._shape = self._read_shape(self.cfg)  # "island" albo "notch" (config["bar_shape"])
        self._tz = None
        self._modules = []
        self._tab_buttons = []
        self._settings = None  # otwarte okno ustawień (jedno naraz)

        # alerty systemowe
        self.monitor = None  # SystemMonitor (QThread), tworzony wg konfiguracji
        self._alert_progress = 0.0
        self._alert_queue = deque(maxlen=8)
        self._alert_active = False
        self._alert_current = None  # (rodzaj, tytuł, komunikat, url albo None, ikona albo None)
        self._alert_size = ALERT_SIZE             # rozmiar nakładki bieżącego alertu
        self._alert_h = float(ALERT_SIZE[1])      # wysokość okna dla alertu (animowana)

        # popupy głośności i jasności (volume_brightness_popup): jedno miejsce, jedna animacja
        self._popup_progress = 0.0   # 0.0 = schowany, 1.0 = w pełni widoczny
        self._popup_active = False   # popup jest (lub ma być) pokazany
        self._popup_kind = "volume"  # który popup jest pokazany: "volume" albo "brightness"

        # aktualizacje (update_checker.py)
        self._update_checker = None   # działający wątek UpdateChecker albo None
        self._update_info = None      # (wersja, url) ostatnio wykrytej nowej wersji
        self._update_notified = None  # wersja, o której już pokazano alert w tej sesji

        # ukrywanie w pełnym ekranie (fullscreen_hide)
        self._fs_monitor = None       # wątek FullscreenMonitor albo None
        self._fs_detected = False     # ostatni stan zgłoszony przez wątek
        self._fs_hidden = False       # czy pasek jest (lub chowa się) z powodu pełnego ekranu
        self._hide_progress = 0.0     # 0.0 = widoczny, 1.0 = schowany

        # tryb gamingowy (gaming_mode)
        self._game_monitor = None     # wątek GameMonitor albo None
        self._game = None             # GameInfo wykrytej gry albo None
        self._gaming_target = False   # czy zwinięty pasek ma pokazywać wskaźniki
        self._gaming_progress = 0.0   # 0.0 = zwykła zawartość, 1.0 = wskaźniki

        self._build_ui()
        self._build_menu()
        self._build_animation()
        self._build_timers()
        self._build_watcher()
        self._build_tray()
        self._connect_screens()
        self._connect_media_to_eyes()
        self._connect_volume_popup()

        self.apply_config(self.cfg, rebuild=True)
        self._on_tick()

        # pierwsze sprawdzenie aktualizacji, chwilę po starcie
        QTimer.singleShot(UPDATE_CHECK_DELAY_MS, self._startup_update_check)

    # ---------------------------------------------------------- budowa UI
    def _build_ui(self):
        # zwinięty widok
        self.compact = CompactView(self.weather, self)
        self._compact_fx = QGraphicsOpacityEffect(self.compact)
        self.compact.setGraphicsEffect(self._compact_fx)

        # rozwinięty widok (rozmiar = bieżąca wysokość dynamiczna, odsłaniany przez
        # rosnące okno)
        self.body = QWidget(self)
        self.body.setFixedSize(*self._expanded_size)
        self._body_fx = QGraphicsOpacityEffect(self.body)
        self.body.setGraphicsEffect(self._body_fx)

        # wskaźniki trybu gamingowego (zastępują zwiniętą zawartość)
        self.gaming_hud = GamingHud(self)
        self.gaming_hud.hide()

        # alert systemowy (nakładka o stałym rozmiarze, odsłaniana przez okno)
        self.alert_view = AlertView(self)
        self._alert_fx = QGraphicsOpacityEffect(self.alert_view)
        self.alert_view.setGraphicsEffect(self._alert_fx)
        self.alert_view.hide()

        # popupy głośności i jasności (interaktywne nakładki o stałym rozmiarze, nad
        # alertem; w danej chwili widoczny jest co najwyżej jeden - zob. _popup_kind)
        self.popup_view = VolumePopupView(self)
        self._popup_fx = QGraphicsOpacityEffect(self.popup_view)
        self.popup_view.setGraphicsEffect(self._popup_fx)
        self.popup_view.hide()
        self.brightness_popup_view = BrightnessPopupView(self)
        self._brightness_popup_fx = QGraphicsOpacityEffect(self.brightness_popup_view)
        self.brightness_popup_view.setGraphicsEffect(self._brightness_popup_fx)
        self.brightness_popup_view.hide()
        self._popup_views = {"volume": self.popup_view, "brightness": self.brightness_popup_view}
        self._popup_fxs = {"volume": self._popup_fx, "brightness": self._brightness_popup_fx}

        root = QVBoxLayout(self.body)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        self._header_layout = header
        header.setSpacing(6)
        self.tab_layout = QHBoxLayout()
        self.tab_layout.setSpacing(4)
        header.addLayout(self.tab_layout)
        header.addStretch(1)

        self.pin_btn = QPushButton(tr("bar_pin"))
        self.pin_btn.setObjectName("Pin")
        self.pin_btn.setCheckable(True)
        self.pin_btn.setCursor(Qt.PointingHandCursor)
        self.pin_btn.setFocusPolicy(Qt.NoFocus)
        self.pin_btn.setMinimumWidth(82)  # „Przypięty” jest szersze niż „Przypnij”
        self.pin_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.pin_btn.clicked.connect(self.toggle_pin)
        header.addWidget(self.pin_btn)

        self.gear_btn = QPushButton("⚙")
        self.gear_btn.setObjectName("Gear")
        self.gear_btn.setToolTip(tr("settings_open_tooltip"))
        self.gear_btn.setCursor(Qt.PointingHandCursor)
        self.gear_btn.setFocusPolicy(Qt.NoFocus)
        self.gear_btn.clicked.connect(self.open_settings)
        header.addWidget(self.gear_btn)
        root.addLayout(header)

        self.stack = QStackedWidget()
        # wysokość stosu wynika z dynamicznej wysokości paska, a nie z największej zakładki
        self.stack.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        root.addWidget(self.stack, 1)

        self.empty_label = QLabel(tr("bar_no_modules"))
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setStyleSheet(f"color: {MUTED}; font-size: 13px;")
        root.addWidget(self.empty_label, 1)

        self._tab_group = QButtonGroup(self)
        self._tab_group.setExclusive(True)
        self._tab_group.idClicked.connect(self._select_tab)

        self.alert_view.raise_()
        self.popup_view.raise_()
        self.brightness_popup_view.raise_()

    def _build_menu(self):
        self.menu = QMenu(self)
        self.act_toggle = QAction(tr("menu_expand"), self)
        self.act_toggle.triggered.connect(self.toggle_pin)
        self.act_settings = QAction(tr("menu_settings"), self)
        self.act_settings.triggered.connect(self.open_settings)
        self.act_reload = QAction(tr("menu_reload_config"), self)
        self.act_reload.triggered.connect(self.reload_config)
        self.act_folder = QAction(tr("menu_open_config_folder"), self)
        self.act_folder.triggered.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(config.get_config_dir())))
        )
        self.act_check_updates = QAction(tr("update_check_now"), self)
        self.act_check_updates.triggered.connect(lambda: self.check_for_updates(manual=True))
        # pozycja widoczna dopiero po wykryciu nowej wersji; otwiera stronę wydań
        self.act_update = QAction("", self)
        self.act_update.setVisible(False)
        self.act_update.triggered.connect(self.open_update_page)
        self.act_alerts = QAction(tr("menu_alerts"), self)
        self.act_alerts.setCheckable(True)
        self.act_alerts.triggered.connect(self._toggle_alerts)
        self.act_test_alert = QAction(tr("menu_test_alert"), self)
        self.act_test_alert.triggered.connect(
            lambda: self.show_alert(
                "notification", tr("app_name"), tr("alert_test_message"), force=True
            )
        )
        self.act_gaming = QAction(tr("setting_gaming_mode"), self)
        self.act_gaming.setCheckable(True)
        self.act_gaming.triggered.connect(self.set_gaming_mode)
        self.act_quit = QAction(tr("tray_quit"), self)
        self.act_quit.triggered.connect(QApplication.quit)
        self.menu.addAction(self.act_toggle)
        self.menu.addAction(self.act_settings)
        self.menu.addAction(self.act_reload)
        self.menu.addAction(self.act_folder)
        self.menu.addSeparator()
        self.menu.addAction(self.act_update)
        self.menu.addAction(self.act_check_updates)
        self.menu.addSeparator()
        self.menu.addAction(self.act_gaming)
        self.menu.addAction(self.act_alerts)
        self.menu.addAction(self.act_test_alert)
        self.menu.addSeparator()
        self.menu.addAction(self.act_quit)
        self.menu.aboutToShow.connect(self._on_menu_about_to_show)

    def _on_menu_about_to_show(self):
        self.act_toggle.setText(
            tr("menu_collapse_unpin") if self._pinned else tr("menu_expand_pin")
        )
        self.act_alerts.setChecked(bool(self.cfg.get("alerts_enabled", True)))
        self.act_gaming.setChecked(bool(self.cfg.get("gaming_mode", False)))

    def _retranslate(self):
        """Odświeża teksty stałych elementów paska (okno, przyciski nagłówka,
        menu, zasobnik). Zakładki i ich zawartość odtwarza _rebuild_modules."""
        self.setWindowTitle(tr("app_name"))
        self.gear_btn.setToolTip(tr("settings_open_tooltip"))
        self.pin_btn.setText(tr("bar_pinned") if self._pinned else tr("bar_pin"))
        self.empty_label.setText(tr("bar_no_modules"))
        self.act_toggle.setText(
            tr("menu_collapse_unpin") if self._pinned else tr("menu_expand_pin")
        )
        self.act_settings.setText(tr("menu_settings"))
        self.act_reload.setText(tr("menu_reload_config"))
        self.act_folder.setText(tr("menu_open_config_folder"))
        self.act_check_updates.setText(tr("update_check_now"))
        self._refresh_update_action()
        self.act_alerts.setText(tr("menu_alerts"))
        self.act_test_alert.setText(tr("menu_test_alert"))
        self.act_quit.setText(tr("tray_quit"))
        self.act_gaming.setText(tr("setting_gaming_mode"))
        self.gaming_hud.refresh_texts(get_language())
        self.popup_view.refresh_texts()
        self.brightness_popup_view.refresh_texts()
        if self.tray is not None:
            self.tray.setToolTip(tr("tray_tooltip"))

    def refresh_language(self, code=None, rebuild=True):
        """Natychmiast odświeża wszystkie napisy po zmianie języka.

        code    - kod języka ("pl"/"en"); bez argumentu brany z config.json
                  (self.cfg["language"]), więc wystarczy wywołać
                  bar.refresh_language() po zapisaniu ustawień.
        rebuild - czy odtworzyć zakładki (ich napisy powstają przy budowie);
                  apply_config() przekazuje False, bo przebudowuje je sam.

        Odświeża: tytuł okna, tooltipy, przycisk „Przypnij/Przypięty", menu
        kontekstowe i zasobnika, etykietę „brak modułów", zakładki wraz z
        zawartością, napis w zwiniętej pigułce (gdy zegar jest wyłączony),
        pozycję „Dostępna aktualizacja", zegar, podpowiedzi popupów głośności i jasności oraz
        otwarte okno ustawień (jeśli ma metodę retranslate()/refresh_language()).
        Aktualnie wyświetlany alert zostaje w języku, w którym powstał.
        Zwraca kod aktywnego języka."""
        if code is None:
            code = self.cfg.get("language")
        new_lang = set_language(code)

        self._retranslate()
        if rebuild:
            self._rebuild_modules()
        self.compact.apply_config(self.cfg)
        if rebuild:  # inne długości nazw zakładek zmieniają minimalną szerokość
            self.update_dimensions_and_position()
        self._on_tick()

        if self._settings is not None:
            for name in ("retranslate", "refresh_language"):
                method = getattr(self._settings, name, None)
                if callable(method):
                    method()
                    break
        return new_lang

    def _toggle_alerts(self, checked):
        config.set_setting("alerts_enabled", bool(checked))
        self.reload_config()

    def _build_animation(self):
        self.animation = QPropertyAnimation(self, b"progress", self)
        self.alert_animation = QPropertyAnimation(self, b"alert_progress", self)
        self.popup_animation = QPropertyAnimation(self, b"popup_progress", self)
        # płynna zmiana wysokości rozwiniętego paska (zmiana zakładki / zawartości)
        self.height_animation = QPropertyAnimation(self, b"expanded_height", self)
        self._height_timer = QTimer(self)
        self._height_timer.setSingleShot(True)
        self._height_timer.setInterval(HEIGHT_REFRESH_DELAY_MS)
        self._height_timer.timeout.connect(lambda: self._update_expanded_height(animate=True))
        # płynne chowanie / pokazywanie paska przy pełnym ekranie
        self.hide_animation = QPropertyAnimation(self, b"hide_progress", self)
        self.hide_animation.finished.connect(self._on_hide_animation_finished)
        # przejście zwykła zawartość <-> wskaźniki trybu gamingowego
        self.gaming_animation = QPropertyAnimation(self, b"gaming_progress", self)
        # gry „borderless" potrafią przykryć pasek - przypominamy, że jest na wierzchu
        self._topmost_timer = QTimer(self)
        self._topmost_timer.setInterval(GAMING_TOPMOST_MS)
        self._topmost_timer.timeout.connect(self._keep_on_top)
        # odświeżanie pulsującej poświaty, tylko gdy alert jest widoczny
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(33)
        self._pulse_timer.timeout.connect(self.alert_view.update)
        self._alert_hold = QTimer(self)
        self._alert_hold.setSingleShot(True)
        self._alert_hold.timeout.connect(self._alert_next)
        # płynna zmiana wysokości okna, gdy po sobie następują alerty o różnej wysokości
        # (np. Caps Lock -> powiadomienie z 2 linijkami)
        self._alert_h_anim = QVariantAnimation(self)
        self._alert_h_anim.setDuration(160)
        self._alert_h_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._alert_h_anim.valueChanged.connect(self._on_alert_height_changed)
        # automatyczne chowanie popupu głośności po bezczynności
        self._popup_hold = QTimer(self)
        self._popup_hold.setSingleShot(True)
        self._popup_hold.timeout.connect(self._popup_idle_timeout)

    def _build_timers(self):
        self._leave_timer = QTimer(self)
        self._leave_timer.setSingleShot(True)
        self._leave_timer.timeout.connect(self._on_leave_timeout)

        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._on_tick)
        self._clock_timer.start()

    def _build_watcher(self):
        """Obserwuje config.json, żeby zmiany w pliku działały na żywo."""
        self._reload_timer = QTimer(self)
        self._reload_timer.setSingleShot(True)
        self._reload_timer.setInterval(300)
        self._reload_timer.timeout.connect(self.reload_config)

        self._watcher = QFileSystemWatcher(self)
        self._watcher.directoryChanged.connect(lambda _p: self._reload_timer.start())
        self._watcher.fileChanged.connect(lambda _p: self._reload_timer.start())
        self._rewatch()

    def _rewatch(self):
        directory = str(config.get_config_dir())
        path = str(config.get_config_path())
        if directory not in self._watcher.directories():
            self._watcher.addPath(directory)
        if config.get_config_path().exists() and path not in self._watcher.files():
            self._watcher.addPath(path)

    def _build_tray(self):
        icon = get_app_icon()
        self.setWindowIcon(icon)
        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(icon, self)
            self.tray.setToolTip(tr("tray_tooltip"))
            self.tray.setContextMenu(self.menu)
            self.tray.activated.connect(self._on_tray_activated)
            self.tray.show()

    def _connect_screens(self):
        app = QGuiApplication.instance()
        app.primaryScreenChanged.connect(lambda *_: self._watch_primary_screen())
        app.screenAdded.connect(lambda *_: self.reposition())
        app.screenRemoved.connect(lambda *_: self.reposition())
        self._watch_primary_screen()

    def _watch_primary_screen(self):
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            screen.availableGeometryChanged.connect(
                lambda *_: self.update_dimensions_and_position()
            )
        # inny ekran = inny limit wysokości, więc nie wystarczy samo reposition()
        self.update_dimensions_and_position()

    # ---------------------------------------------------------- ustawienia
    def open_settings(self):
        """Otwiera okno ustawień (lub wysuwa już otwarte na wierzch)."""
        if self._settings is not None:
            self._settings.show()
            self._settings.raise_()
            self._settings.activateWindow()
            return

        # suwaki rozmiarów dostają minima z paska (min_dimensions), więc nie da się zejść
        # poniżej rozmiaru, w którym zawartość paska jest jeszcze dobrze widoczna
        dialog = SettingsDialog(min_sizes_provider=self.min_dimensions)
        dialog.setWindowIcon(get_app_icon())
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.saved.connect(self.reload_config)
        dialog.preview_changed.connect(self.preview_position)
        dialog.collapsed_size_changed.connect(self.preview_collapsed_size)
        dialog.expanded_size_changed.connect(self.preview_expanded_size)
        dialog.shape_changed.connect(self.preview_bar_shape)
        # przełączniki (kształt, tryb gamingowy, pełny ekran, powiadomienia, popupy)
        # zapisują się z „Zapisz" -> saved -> reload_config -> apply_config
        dialog.uninstall_started.connect(self._on_uninstall_started)
        dialog.finished.connect(self._on_settings_closed)
        self._settings = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    # ---------------------------------------------------------- podgląd na żywo
    # Publiczne metody dla okna ustawień: działają natychmiast, bez „Zapisz”.
    # Podgląd jest nakładką (self._preview) na zapisaną konfigurację; znika po
    # zamknięciu okna ustawień, a wartości zapisane do config.json są z niej usuwane.
    def preview_collapsed_size(self, width, height):
        """Natychmiast zmienia rozmiar zwiniętego paska i wyśrodkowuje go (zgodnie
        z pozycją). Na czas podglądu pasek jest zwinięty, żeby było go widać."""
        try:
            new_w, new_h = int(width), int(height)
        except (TypeError, ValueError):
            return
        low_w, high_w = config.SIZE_LIMITS["collapsed_width"]
        low_h, high_h = config.SIZE_LIMITS["collapsed_height"]
        self._preview["collapsed_width"] = clamp(new_w, low_w, high_w)
        self._preview["collapsed_height"] = clamp(new_h, low_h, high_h)
        self._preview_expand = False
        self._sync_gaming_view()  # podgląd rozmiaru musi być widoczny
        self.update_dimensions_and_position()
        self.set_expanded(False)

    def preview_expanded_size(self, width):
        """Natychmiast zmienia szerokość rozwiniętego paska (wysokość jest dynamiczna -
        dopasowana do bieżącej zakładki) i wyśrodkowuje go. Na czas podglądu pasek
        jest rozwinięty (nie zwija się po opuszczeniu go kursorem)."""
        try:
            new_w = int(width)
        except (TypeError, ValueError):
            return
        low, high = config.SIZE_LIMITS["expanded_width"]
        self._preview["expanded_width"] = clamp(new_w, low, high)
        self._preview_expand = True
        self._sync_gaming_view()
        self.update_dimensions_and_position()
        self.set_expanded(True)

    def preview_position(self, pos_mode, offset_x, offset_y):
        """Natychmiast przesuwa pasek: pos_mode to jedna z config.VALID_POSITIONS
        (np. "top-center"), offset_x / offset_y - przesunięcie w pikselach ekranu."""
        mode = pos_mode.strip().lower() if isinstance(pos_mode, str) else ""
        if mode not in config.VALID_POSITIONS:
            return
        try:
            off_x, off_y = int(offset_x), int(offset_y)
        except (TypeError, ValueError):
            return
        limit = config.OFFSET_LIMIT
        self._preview["bar_position"] = mode
        self._preview["offset_x"] = clamp(off_x, -limit, limit)
        self._preview["offset_y"] = clamp(off_y, -limit, limit)
        self.update_dimensions_and_position()

    def preview_bar_shape(self, shape):
        """Natychmiast przełącza kształt paska: "island" albo "notch"."""
        value = shape.strip().lower() if isinstance(shape, str) else ""
        if value not in config.VALID_BAR_SHAPES:
            return
        self._preview["bar_shape"] = value
        self.update_dimensions_and_position()

    def _preview_position(self, position, offset_x, offset_y):
        """Zgodność wsteczna: stara nazwa; patrz preview_position()."""
        self.preview_position(position, offset_x, offset_y)

    def _on_settings_closed(self, _result=0):
        self._settings = None
        forced = self._preview_expand
        self._preview.clear()
        self._preview_expand = None
        self._sync_gaming_view()
        # po „Anuluj” wraca na zapisany rozmiar, pozycję i kształt
        self.update_dimensions_and_position()
        if forced is True:
            self.schedule_leave_check()  # zwija pasek, jeśli kursor jest poza nim
        elif forced is False and self._pinned:
            self.set_expanded(True)  # przypięty pasek wraca do rozwiniętego

    def _on_uninstall_started(self):
        """Okno ustawień zaraz czyści konfigurację i zamyka program - nie
        pozwalamy, by obserwator pliku odtworzył config.json."""
        self._reload_timer.stop()
        self._watcher.blockSignals(True)
        if self.tray is not None:
            self.tray.hide()

    # ---------------------------------------------------------- konfiguracja
    def apply_config(self, cfg, rebuild=False):
        previous_cfg = self.cfg
        old_modules = previous_cfg.get("modules")
        # "fullscreen_hide" i "gaming_mode" wykluczają się - ewentualny konflikt
        # rozstrzygamy tutaj (i zapisujemy w config.json)
        cfg = self._resolve_exclusive_modes(cfg, previous_cfg)
        self.cfg = cfg
        # wartości z podglądu, które trafiły już do konfiguracji (zapis), przestają
        # być nakładką
        self._preview = {k: v for k, v in self._preview.items() if cfg.get(k) != v}

        # zmiana języka w config.json / ustawieniach: odśwież wszystkie teksty
        # (zakładki przebudowuje niżej ten sam warunek, więc rebuild=False)
        old_lang = get_language()
        new_lang = set_language(cfg.get("language"))
        lang_changed = new_lang != old_lang
        if lang_changed:
            self.refresh_language(new_lang, rebuild=False)

        try:
            self._tz = ZoneInfo(cfg["timezone"])
        except Exception:  # brak tzdata / zła nazwa -> czas lokalny
            self._tz = None

        self.weather.configure(
            city=cfg["weather_city"],
            unit=cfg["temperature_unit"],
            refresh_minutes=cfg["weather_refresh_minutes"],
            enabled=cfg["modules"].get("weather", True),
        )

        if rebuild or lang_changed or old_modules != cfg["modules"]:
            self._rebuild_modules()
        else:
            for module in self._modules:
                module.apply_config(cfg)

        self.compact.apply_config(cfg)
        self.update_dimensions_and_position()
        self._on_tick()
        self._apply_media()
        self._apply_clipboard()
        self._apply_monitor()
        self._apply_fullscreen_hide()
        self._apply_gaming_mode()
        self._apply_volume_popup()
        self._sync_eyes_settings()

    # ---------------------------------------------------------- wykluczanie trybów
    @staticmethod
    def _resolve_exclusive_modes(cfg, previous=None):
        """Dba o to, by "gaming_mode" i "fullscreen_hide" nie były włączone naraz.

        Gdy w `cfg` są oba, wygrywa ten, który został właśnie włączony (różni się
        od `previous`); przy remisie wygrywa "gaming_mode" (tak samo jak w
        config.py). Przegrany tryb jest wyłączany w zwracanej kopii i zapisywany
        w config.json. Gdy konfliktu nie ma, zwraca `cfg` bez zmian."""
        if not (cfg.get("gaming_mode") and cfg.get("fullscreen_hide")):
            return cfg
        previous = previous or {}
        fullscreen_just_enabled = not previous.get("fullscreen_hide", False)
        gaming_just_enabled = not previous.get("gaming_mode", False)
        if fullscreen_just_enabled and not gaming_just_enabled:
            loser = "gaming_mode"
        else:
            loser = "fullscreen_hide"
        resolved = dict(cfg)
        resolved[loser] = False
        config.set_setting(loser, False)
        return resolved

    def set_fullscreen_hide(self, enabled):
        """Włącza / wyłącza ukrywanie paska w pełnym ekranie. Włączenie
        automatycznie wyłącza "gaming_mode" (oba zapisywane w config.json).
        Zwraca True, gdy zapis się udał."""
        enabled = bool(enabled)
        if enabled:
            config.set_setting("gaming_mode", False)
        saved = config.set_setting("fullscreen_hide", enabled)
        self.reload_config()
        self._sync_settings_toggles()
        return saved

    def set_gaming_mode(self, enabled):
        """Włącza / wyłącza tryb gamingowy. Włączenie automatycznie wyłącza
        "fullscreen_hide" (oba zapisywane w config.json).
        Zwraca True, gdy zapis się udał."""
        enabled = bool(enabled)
        if enabled:
            config.set_setting("fullscreen_hide", False)
        saved = config.set_setting("gaming_mode", enabled)
        self.reload_config()
        self._sync_settings_toggles()
        return saved

    def _sync_settings_toggles(self):
        """Gdy okno ustawień jest otwarte, jego przełączniki trybu gamingowego i
        ukrywania w pełnym ekranie nadążają za zmianą zrobioną z menu paska
        (inaczej „Zapisz" cofnęłoby ją)."""
        if self._settings is not None:
            self._settings.sync_mode_toggles(
                self.cfg.get("gaming_mode", False), self.cfg.get("fullscreen_hide", False)
            )

    # ---------------------------------------------------------- pełny ekran
    def _fullscreen_hide_enabled(self):
        """Czy ukrywanie w pełnym ekranie ma działać (tylko Windows i nigdy
        razem z trybem gamingowym)."""
        return (
            sys.platform == "win32"
            and bool(self.cfg.get("fullscreen_hide", False))
            and not self.cfg.get("gaming_mode", False)
        )

    def _apply_fullscreen_hide(self):
        """Uruchamia albo zatrzymuje wątek wykrywający pełny ekran wg config.json.
        Po wyłączeniu funkcji pasek wraca, jeśli był schowany."""
        if self._fullscreen_hide_enabled():
            if self._fs_monitor is None:
                self._fs_monitor = FullscreenMonitor(self)
                self._fs_monitor.fullscreen_changed.connect(self._on_fullscreen_changed)
                self._fs_monitor.start()
        else:
            self._stop_fullscreen_monitor()
            self._set_fullscreen_hidden(False)

    def _stop_fullscreen_monitor(self):
        if self._fs_monitor is not None:
            self._fs_monitor.stop()
            self._fs_monitor.deleteLater()
            self._fs_monitor = None
        self._fs_detected = False

    def _on_fullscreen_changed(self, active):
        """Sygnał z wątku: aplikacja na pełnym ekranie uruchomiona / zamknięta."""
        self._fs_detected = bool(active)
        if self._fullscreen_hide_enabled():
            self._set_fullscreen_hidden(self._fs_detected)

    def _set_fullscreen_hidden(self, hidden):
        """Płynnie chowa pasek (zanik przezroczystości, potem hide()) albo
        pokazuje go z powrotem."""
        hidden = bool(hidden)
        if hidden == self._fs_hidden:
            return
        self._fs_hidden = hidden
        self._sync_brightness_watcher()  # bez odczytów jasności, gdy pasek jest schowany
        if hidden:
            self._leave_timer.stop()
            self._cancel_alerts()
            self._cancel_popup()
            self._animate_hide(1.0)
        else:
            if not self.isVisible():
                self.show()  # okno ma wtedy przezroczystość 0, więc nie błyśnie
            self._animate_hide(0.0)

    def _animate_hide(self, end):
        distance = abs(end - self._hide_progress)
        self.hide_animation.stop()
        self.hide_animation.setStartValue(self._hide_progress)
        self.hide_animation.setEndValue(end)
        self.hide_animation.setDuration(max(1, int(FULLSCREEN_FADE_MS * distance)))
        self.hide_animation.setEasingCurve(QEasingCurve.InOutCubic)
        self.hide_animation.start()

    def _on_hide_animation_finished(self):
        # po całkowitym zaniku okno jest naprawdę ukrywane (nie łapie myszy)
        if self._fs_hidden and self._hide_progress >= 0.99:
            self.hide()

    def _get_hide_progress(self):
        return self._hide_progress

    def _set_hide_progress(self, value):
        self._hide_progress = clamp(float(value), 0.0, 1.0)
        self.setWindowOpacity(1.0 - self._hide_progress)

    hide_progress = Property(float, _get_hide_progress, _set_hide_progress)

    # ---------------------------------------------------------- tryb gamingowy
    def _gaming_enabled(self):
        """Czy wykrywanie gier ma działać (tylko Windows i nigdy razem z
        ukrywaniem w pełnym ekranie)."""
        return (
            sys.platform == "win32"
            and bool(self.cfg.get("gaming_mode", False))
            and not self.cfg.get("fullscreen_hide", False)
        )

    def _apply_gaming_mode(self):
        """Uruchamia, aktualizuje albo zatrzymuje GameMonitor wg config.json."""
        cfg = self.cfg
        metrics = [m for m in GAMING_METRICS if cfg.get(f"gaming_show_{m}", True)]
        self.gaming_hud.set_metrics(metrics, get_language())
        if self._gaming_enabled():
            start = self._game_monitor is None
            if start:
                self._game_monitor = GameMonitor(self)
                self._game_monitor.game_changed.connect(self._on_game_changed)
                self._game_monitor.stats_updated.connect(self._on_game_stats)
            self._game_monitor.configure(
                metrics,
                cfg.get("gaming_extra_games", ""),
                cfg.get("gaming_ignored_games", ""),
            )
            if start:
                self._game_monitor.start()
        else:
            self._stop_game_monitor()
            self._on_game_changed(None)
        self._sync_gaming_view()
        self._apply_progress()  # liczba wskaźników mogła zmienić szerokość paska
        self._layout_children()

    def _stop_game_monitor(self):
        monitor, self._game_monitor = self._game_monitor, None
        if monitor is None:
            return
        monitor.game_changed.disconnect(self._on_game_changed)
        monitor.stats_updated.disconnect(self._on_game_stats)
        if monitor.stop():
            monitor.deleteLater()
        else:  # nie wolno niszczyć działającego wątku
            monitor.finished.connect(monitor.deleteLater)

    def _on_game_changed(self, game):
        """Sygnał z GameMonitor: wykryto grę (GameInfo) albo gra zniknęła (None)."""
        if game is not None:
            if self._game is None or game.pid != self._game.pid:
                self.gaming_hud.clear_stats()
            self.gaming_hud.set_game_name(game.name)
        # przy None zostają ostatnie wartości, żeby nie znikały w trakcie animacji
        self._game = game
        self._sync_gaming_view()

    def _on_game_stats(self, stats):
        if self._game is not None:
            self.gaming_hud.set_stats(stats)

    def _sync_gaming_view(self):
        """Decyduje, czy pokazać wskaźniki, i animuje przejście."""
        wanted = (
            self._game is not None
            and self._gaming_enabled()
            and self._preview_expand is not False  # podgląd rozmiaru z ustawień
        )
        if wanted == self._gaming_target:
            return
        self._gaming_target = wanted
        end = 1.0 if wanted else 0.0
        distance = abs(end - self._gaming_progress)
        self.gaming_animation.stop()
        self.gaming_animation.setStartValue(self._gaming_progress)
        self.gaming_animation.setEndValue(end)
        duration = GAMING_ENTER_MS if wanted else GAMING_LEAVE_MS
        self.gaming_animation.setDuration(max(1, int(duration * distance)))
        # liniowo: łagodzenie poszczególnych etapów robią smoothstep i GamingHud
        self.gaming_animation.setEasingCurve(QEasingCurve.Linear)
        self.gaming_animation.start()
        if wanted:
            # w grze pasek rozwija tylko kliknięcie (bez przypinania), więc
            # przypięcie z trybu "hover" zdejmujemy - inaczej zasłaniałby grę
            self._set_pinned(False)
            self._topmost_timer.start()
            self._keep_on_top()
            self.schedule_leave_check()  # rozwinięty pasek bez kursora się zwinie
        else:
            self._topmost_timer.stop()
            # po zakończeniu animacji powrotu pasek odzyskuje zwykłe zachowanie
            QTimer.singleShot(GAMING_LEAVE_MS + 60, self._restore_standard_behavior)

    def _restore_standard_behavior(self):
        """Po grze: jeśli tryb to "hover" i kursor już leży na zwiniętym pasku,
        najechanie nie wywoła enterEvent, więc rozwijamy pasek tak, jak zrobiłoby
        to najechanie."""
        if (
            self._gaming_target
            or self._preview_expand is not None
            or self._target_expanded
            or self._expand_mode() != "hover"
            or self._fs_hidden
            or not self.isVisible()
            or self._popup_visible()
            or self._alert_active
            or not self.frameGeometry().contains(QCursor.pos())
        ):
            return
        self.set_expanded(True)

    def _keep_on_top(self):
        # nie przykrywamy własnego menu ani okna ustawień
        if (
            self.isVisible()
            and self._settings is None
            and QApplication.activePopupWidget() is None
        ):
            raise_window_topmost(int(self.winId()))

    def _gaming_size(self):
        """Rozmiar zwiniętego paska ze wskaźnikami."""
        return (
            self.gaming_hud.preferred_width(),
            max(self._collapsed_size[1], GAMING_HUD_MIN_HEIGHT),
        )

    def _gaming_shape_amount(self):
        """0..1 - na ile rozmiar i kolory paska są już „gamingowe" (rozwinięty
        pasek wraca do zwykłego wyglądu)."""
        return smoothstep(self._gaming_progress, 0.06, 0.46) * (
            1.0 - clamp(self._progress, 0.0, 1.0)
        )

    def _get_gaming_progress(self):
        return self._gaming_progress

    def _set_gaming_progress(self, value):
        self._gaming_progress = clamp(float(value), 0.0, 1.0)
        self._apply_progress()
        self._layout_children()  # zwinięta zawartość przesuwa się przy tej samej geometrii

    gaming_progress = Property(float, _get_gaming_progress, _set_gaming_progress)

    # ---------------------------------------------------------- aktualizacje
    def _startup_update_check(self):
        """Automatyczne sprawdzenie po starcie - tylko gdy włączone w ustawieniach."""
        if self.cfg.get("check_updates", True):
            self.check_for_updates(manual=False)

    def check_for_updates(self, manual=False):
        """Uruchamia wątek UpdateChecker. Przy manual=True każdy wynik (także
        „masz najnowszą wersję" i błędy) jest pokazywany jako alert; przy
        sprawdzeniu automatycznym pasek odzywa się tylko, gdy jest nowa wersja."""
        if self._update_checker is not None and self._update_checker.isRunning():
            return

        checker = UpdateChecker(self)
        checker.update_available.connect(
            lambda version, url, _notes: self._on_update_available(version, url, manual)
        )
        checker.up_to_date.connect(lambda _version: self._on_up_to_date(manual))
        checker.check_failed.connect(lambda key: self._on_update_failed(key, manual))
        checker.finished.connect(self._on_update_checker_finished)
        self._update_checker = checker
        checker.start()

    def _on_update_available(self, version, url, manual):
        self._update_info = (version, url)
        self._refresh_update_action()
        # alert tylko raz na wersję w danej sesji (chyba że użytkownik sprawdza ręcznie);
        # kliknięcie w alert otwiera GitHub Releases
        if manual or version != self._update_notified:
            self._update_notified = version
            self.show_alert(
                "notification",
                tr("update_available_short"),
                tr("update_available", version=version),
                force=manual,
                url=url or RELEASES_URL,
            )

    def _on_up_to_date(self, manual):
        self._update_info = None
        self._refresh_update_action()
        if manual:
            self.show_alert("notification", tr("app_name"), tr("update_up_to_date"), force=True)

    def _on_update_failed(self, error_key, manual):
        if manual:
            self.show_alert("notification", tr("app_name"), tr(error_key), force=True)

    def _on_update_checker_finished(self):
        checker = self.sender()
        if checker is self._update_checker:
            self._update_checker = None
        if checker is not None:
            checker.deleteLater()

    def _refresh_update_action(self):
        """Pokazuje (albo chowa) pozycję menu „Dostępna aktualizacja"."""
        if self._update_info is None:
            self.act_update.setVisible(False)
            return
        version = self._update_info[0]
        self.act_update.setText(f"{tr('update_available_short')} ({version})")
        self.act_update.setVisible(True)

    def open_update_page(self):
        """Otwiera stronę wydań na GitHubie."""
        url = self._update_info[1] if self._update_info else RELEASES_URL
        QDesktopServices.openUrl(QUrl(url))

    # ---------------------------------------------------------- schowek
    def _apply_clipboard(self):
        """Monitoruje schowek tylko wtedy, gdy zakładka „Schowek" jest włączona."""
        if ClipboardModule.enabled(self.cfg):
            self.clipboard_history.start()
        else:
            self.clipboard_history.stop()

    # ---------------------------------------------------------- odtwarzacz mediów
    def _apply_media(self):
        """Uruchamia wątek SMTC tylko wtedy, gdy zakładka „Muzyka" jest włączona."""
        if MediaModule.enabled(self.cfg):
            self.media.start()
        else:
            self.media.stop()

    def _connect_media_to_eyes(self):
        """Stan odtwarzania (MediaController.playing_changed) steruje oczkami:
        gra muzyka -> nutki, pauza / stop -> oczka. Sygnał jest dostarczany do
        wątku GUI przez Qt, więc można go podłączyć bezpośrednio."""
        self.media.playing_changed.connect(self.compact.set_music_playing)
        self.compact.set_music_playing(self.media.is_playing)

    def _sync_eyes_settings(self):
        """Po zmianie konfiguracji (np. "eyes_to_notes") odświeża oczka i
        ponownie wylicza stan oczek w kontrolerze mediów."""
        self.compact.eyes.refresh_settings()
        self.media.refresh_eyes_state()

    # ---------------------------------------------------------- popupy głośności i jasności
    def _connect_volume_popup(self):
        """Zmiana głośności / jasności w systemie -> popup; suwak i ikona popupu -> system."""
        self.volume_watcher.volume_changed.connect(self._on_system_volume_changed)
        self.popup_view.volume_chosen.connect(self._on_popup_volume_chosen)
        self.popup_view.mute_clicked.connect(self._on_popup_mute_clicked)
        self.brightness_watcher.brightness_changed.connect(self._on_system_brightness_changed)
        self.brightness_popup_view.brightness_chosen.connect(self._on_popup_brightness_chosen)

    def _popup_enabled(self):
        """Czy popupy głośności i jasności są włączone w config.json."""
        return bool(self.cfg.get("volume_brightness_popup", True))

    def _apply_volume_popup(self):
        """Uruchamia albo zatrzymuje obserwatorów głośności i jasności wg config.json.
        Po wyłączeniu opcji widoczny popup od razu się chowa."""
        if self._popup_enabled():
            self.volume_watcher.start()
        else:
            self.volume_watcher.stop()
            self._cancel_popup()
        self._sync_brightness_watcher()

    def _sync_brightness_watcher(self):
        """Obserwator jasności działa tylko wtedy, gdy popup może się pojawić: opcja jest
        włączona, pasek jest zwinięty i nie jest schowany przez pełny ekran. Dzięki temu nie
        ma zbędnych (wolnych) odczytów DDC/CI podczas gry ani konfliktu z suwakiem jasności
        w zakładce „Sterowanie". Po wznowieniu pierwszy odczyt jest tylko stanem wyjściowym
        (zmiany dokonane w międzyczasie nie wywołują popupu). start()/stop() są idempotentne."""
        wanted = self._popup_enabled() and not self._fs_hidden and not self._target_expanded
        if wanted:
            self.brightness_watcher.start()
        else:
            self.brightness_watcher.stop()

    def _popup_allowed(self):
        """Czy popup może się teraz pojawić. Nie pokazujemy go, gdy pasek jest
        rozwinięty lub się rozwija (głośność i jasność są wtedy w zakładce „Sterowanie"
        i nie wolno kolidować z rozwijaniem), gdy pasek jest schowany z powodu
        pełnego ekranu albo gdy okno jest ukryte. Tryb gamingowy nie blokuje popupu."""
        return (
            self._popup_enabled()
            and not self._fs_hidden
            and self.isVisible()
            and not self._target_expanded
            and self._progress < 0.02
        )

    def _popup_visible(self, threshold=0.3):
        """Czy popup (któryś z dwóch) jest już na tyle widoczny, by przejmował myszkę."""
        return self._popup_active and self._popup_progress > threshold

    def _active_popup_view(self):
        return self._popup_views[self._popup_kind]

    def _show_popup(self, kind, apply_state):
        """Pokazuje popup rodzaju `kind` ("volume" / "brightness") albo odświeża już widoczny.

        apply_state(view) ustawia wartość w widoku tego rodzaju. Jeśli widoczny jest popup
        drugiego rodzaju, widoki są przełączane w miejscu (mają ten sam rozmiar) - chyba że
        użytkownik właśnie przeciąga suwak tamtego popupu: wtedy zmiana jest pomijana, żeby
        nie zabrać mu suwaka spod kursora."""
        view = self._popup_views[kind]
        if self._popup_active:
            if kind != self._popup_kind:
                if self._active_popup_view().is_dragging():
                    return
                self._popup_kind = kind
                apply_state(view)
                self._popup_hold.start(POPUP_IDLE_MS)
                self._apply_progress()
                return
            # ten sam popup już jest - tylko odśwież wartość i odnów licznik bezczynności
            apply_state(view)
            self._popup_hold.start(POPUP_IDLE_MS)
            return
        if not self._popup_allowed():
            return
        self._popup_kind = kind
        apply_state(view)
        self._popup_active = True
        self._animate_popup(1.0)
        self._popup_hold.start(POPUP_IDLE_MS)
        self._apply_progress()

    def _on_system_volume_changed(self, level, muted):
        """Sygnał z VolumeWatcher: głośność lub wyciszenie zmieniło się w systemie."""
        self._show_popup("volume", lambda view: view.set_state(level, muted))

    def _on_system_brightness_changed(self, level):
        """Sygnał z BrightnessWatcher: jasność ekranu zmieniła się w systemie."""
        self._show_popup("brightness", lambda view: view.set_level(level))

    def _on_popup_volume_chosen(self, value):
        """Użytkownik przeciąga suwak w popupie głośności."""
        self._popup_hold.start(POPUP_IDLE_MS)
        self.volume_watcher.set_volume(value)

    def _on_popup_brightness_chosen(self, value):
        """Użytkownik przeciąga suwak w popupie jasności."""
        self._popup_hold.start(POPUP_IDLE_MS)
        self.brightness_watcher.set_brightness(value)

    def _on_popup_mute_clicked(self):
        """Kliknięcie ikony popupu głośności: wycisz / włącz dźwięk."""
        self._popup_hold.start(POPUP_IDLE_MS)
        self.volume_watcher.toggle_mute()

    def _popup_idle_timeout(self):
        """Bezczynność: chowa popup, chyba że suwak jest przeciągany albo kursor
        jest nad popupem (wtedy sprawdza ponownie za chwilę)."""
        if self._popup_visible(0.5) and (
            self._active_popup_view().is_dragging()
            or self.frameGeometry().contains(QCursor.pos())
        ):
            self._popup_hold.start(POPUP_RECHECK_MS)
            return
        self._cancel_popup()

    def _cancel_popup(self):
        """Natychmiast zaczyna chować popup (np. gdy pasek się rozwija)."""
        self._popup_hold.stop()
        if self._popup_active or self._popup_progress > 0.0:
            self._popup_active = False
            self._animate_popup(0.0)

    def _animate_popup(self, end):
        distance = abs(end - self._popup_progress)
        self.popup_animation.stop()
        self.popup_animation.setStartValue(self._popup_progress)
        self.popup_animation.setEndValue(end)
        if end > self._popup_progress:
            self.popup_animation.setDuration(int(lerp(60, 220, distance)))
            self.popup_animation.setEasingCurve(QEasingCurve.OutCubic)
        else:
            self.popup_animation.setDuration(int(lerp(60, 200, distance)))
            self.popup_animation.setEasingCurve(QEasingCurve.InOutCubic)
        self.popup_animation.start()

    def _get_popup_progress(self):
        return self._popup_progress

    def _set_popup_progress(self, value):
        self._popup_progress = float(value)
        self._apply_progress()

    popup_progress = Property(float, _get_popup_progress, _set_popup_progress)

    # ---------------------------------------------------------- alerty systemowe
    def _apply_monitor(self):
        """Uruchamia, aktualizuje albo zatrzymuje wątek SystemMonitor wg config.json."""
        cfg = self.cfg
        alerts_on = bool(cfg.get("alerts_enabled", True))
        usb = alerts_on and bool(cfg.get("alert_usb", True))
        network = alerts_on and bool(cfg.get("alert_network", True))
        keys = alerts_on and bool(cfg.get("alert_keys", True))
        # powiadomienia systemowe są zbierane do historii (zakładka „Powiadomienia")
        # przy notifications_enabled - także gdy alerty są wyłączone; czy pokazują się
        # dodatkowo jako alert, rozstrzyga _notifications_allowed() (+ alerts_enabled)
        notifications = self._notification_capture_enabled()
        enabled = usb or network or keys or notifications

        if not alerts_on:
            self._cancel_alerts()
        if not enabled:
            self._stop_monitor()
            return

        lang = get_language()  # alerty w języku aplikacji (tłumaczenia z locales.py)
        if self.monitor is None:
            self.monitor = SystemMonitor(self, lang=lang)
            self.monitor.alert.connect(self.show_alert)
            self.monitor.notification.connect(self.show_notification)
            self.monitor.notification_overflow.connect(self.show_notification_overflow)
            self.monitor.configure(usb, network, keys, notifications, lang=lang)
            self.monitor.start()
        else:
            self.monitor.configure(usb, network, keys, notifications, lang=lang)

    def _notification_capture_enabled(self):
        """Czy powiadomienia systemowe mają być zbierane (historia w zakładce)."""
        return bool(self.cfg.get("notifications_enabled", True))

    def _notifications_allowed(self):
        """Czy powiadomienia systemowe mają być pokazywane na pasku jako alert."""
        return bool(self.cfg.get("notifications_enabled", True)) and bool(
            self.cfg.get("alert_notifications", True)
        )

    def _stop_monitor(self):
        if self.monitor is not None:
            self.monitor.stop()
            self.monitor.deleteLater()
            self.monitor = None

    def shutdown(self):
        """Wywoływane przy zamykaniu programu (aboutToQuit)."""
        self._stop_monitor()
        self._stop_fullscreen_monitor()
        self._topmost_timer.stop()
        self._stop_game_monitor()
        self._popup_hold.stop()
        self.volume_watcher.stop()
        self.brightness_watcher.stop()
        if self._update_checker is not None:
            self._update_checker.stop()  # trwające zapytanie do GitHuba
            self._update_checker = None
        self.media.stop()
        self.clipboard_history.stop()
        shutdown_workers()  # trwające zapytania do Gemini

    def show_alert(self, kind, title, message, force=False, url=None, icon=None):
        """Dodaje alert do kolejki; każdy widoczny jest ALERT_DURATION_MS.
        Alert z `url` (np. o aktualizacji) jest widoczny dłużej, a kliknięcie
        w niego otwiera ten adres w przeglądarce. Gdy pasek jest schowany z
        powodu pełnego ekranu, alerty (poza wymuszonymi) są pomijane.
        kind == "toast" to powiadomienie systemowe (wariant z ikoną aplikacji i
        2 linijkami treści); `icon` - bajty obrazu ikony aplikacji albo None."""
        if not force and not self.cfg.get("alerts_enabled", True):
            return
        if self._fs_hidden and not force:
            return
        item = (kind, title, message, url, icon or None)
        if item == self._alert_current and self._alert_active:
            return
        if self._alert_queue and self._alert_queue[-1] == item:
            return
        self._alert_queue.append(item)
        if not self._alert_active:
            self._alert_next()

    def show_notification(self, app, text, icon=b"", show_alert=True):
        """Powiadomienie systemowe Windows (sygnał SystemMonitor.notification).

        Zawsze (przy notifications_enabled) trafia do historii - zakładka
        „Powiadomienia". Jako alert (pasek rozszerza się jak przy Caps Locku, ikona
        aplikacji, jej nazwa i maksymalnie 2 linijki treści, reszta: wielokropek)
        pokazuje się tylko, gdy show_alert, alert_notifications i alerts_enabled są
        włączone."""
        if not self._notification_capture_enabled():
            return
        icon_bytes = bytes(icon) if icon else b""
        self.notification_history.add(app, text, icon_bytes)
        if show_alert and self._notifications_allowed():
            self.show_alert("toast", app, text, icon=icon_bytes or None)

    def show_notification_overflow(self, title, message):
        """Zbiorczy alert „+N nowych powiadomień" (reszta jest w historii)."""
        if self._notifications_allowed():
            self.show_alert("toast", title, message)

    def _alert_next(self):
        """Pokazuje następny alert z kolejki albo zwija alert, gdy kolejka jest pusta."""
        item = None
        while self._alert_queue:
            candidate = self._alert_queue.popleft()
            if candidate[0] == "toast" and not self._notifications_allowed():
                continue  # powiadomienia wyłączone w międzyczasie
            item = candidate
            break
        if item is None:
            self._alert_active = False
            self._alert_current = None
            self._animate_alert(0.0)
            return
        self._alert_active = True
        self._alert_current = item
        kind, title, message, url, icon = item
        self.alert_view.set_alert(kind, title, message, icon)
        self._set_alert_size((self.alert_view.width(), self.alert_view.height()))
        self._layout_children()
        self._animate_alert(1.0)
        if url:
            duration = ALERT_UPDATE_DURATION_MS
        elif kind == "toast":
            duration = ALERT_NOTIF_DURATION_MS
        else:
            duration = ALERT_DURATION_MS
        self._alert_hold.start(duration)

    def _set_alert_size(self, size):
        """Ustawia wysokość okna przeznaczoną na bieżący alert. Gdy alert jest już
        widoczny (kolejny z kolejki o innej wysokości), zmiana jest animowana."""
        self._alert_size = size
        target = float(size[1])
        self._alert_h_anim.stop()
        if self._alert_progress < 0.05 or abs(self._alert_h - target) < 0.5:
            self._alert_h = target
            self._apply_progress()
        else:
            self._alert_h_anim.setStartValue(self._alert_h)
            self._alert_h_anim.setEndValue(target)
            self._alert_h_anim.start()

    def _on_alert_height_changed(self, value):
        self._alert_h = float(value)
        self._apply_progress()

    def _cancel_alerts(self):
        self._alert_queue.clear()
        self._alert_hold.stop()
        if self._alert_active or self._alert_progress > 0.0:
            self._alert_active = False
            self._alert_current = None
            self._animate_alert(0.0)

    def _animate_alert(self, end):
        distance = abs(end - self._alert_progress)
        self.alert_animation.stop()
        self.alert_animation.setStartValue(self._alert_progress)
        self.alert_animation.setEndValue(end)
        self.alert_animation.setDuration(int(lerp(60, 260, distance)))
        self.alert_animation.setEasingCurve(QEasingCurve.OutCubic)
        self.alert_animation.start()

    def _get_alert_progress(self):
        return self._alert_progress

    def _set_alert_progress(self, value):
        self._alert_progress = float(value)
        if self._alert_progress > 0.001:
            if not self._pulse_timer.isActive():
                self._pulse_timer.start()
        else:
            self._pulse_timer.stop()
        self._apply_progress()

    alert_progress = Property(float, _get_alert_progress, _set_alert_progress)

    def reload_config(self):
        new_cfg = config.load_config(force_reload=True)
        if new_cfg != self.cfg:
            self.apply_config(new_cfg)
        self._rewatch()

    def now(self):
        return datetime.now(self._tz) if self._tz else datetime.now()

    def _on_tick(self):
        show_clock = self.cfg["modules"].get("clock", True)
        text = format_time(self.now(), self.cfg["clock_24h"])
        self.compact.set_time(text, show_clock)
        self.tick.emit()

    # ---------------------------------------------------------- moduły / zakładki
    def current_module(self):
        index = self.stack.currentIndex()
        if 0 <= index < len(self._modules):
            return self._modules[index]
        return None

    def _rebuild_modules(self):
        previous = self.current_module()
        previous_id = previous.id if previous else None
        if previous is not None and self._target_expanded:
            previous.on_deactivated()  # zanim widoczna zakładka zostanie usunięta

        for button in self._tab_buttons:
            self._tab_group.removeButton(button)
            button.deleteLater()
        self._tab_buttons.clear()
        for module in self._modules:
            self.stack.removeWidget(module)
            module.deleteLater()
        self._modules.clear()

        for cls in MODULE_REGISTRY:
            if not cls.enabled(self.cfg):
                continue
            module = cls(self, self.cfg)
            module.installEventFilter(self)  # zmiana układu zawartości -> nowa wysokość
            index = self.stack.addWidget(module)
            self._modules.append(module)

            button = QPushButton(f"{cls.icon}  {cls.tab_title()}")
            button.setObjectName("Tab")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setFocusPolicy(Qt.NoFocus)
            # zakładka nigdy nie jest węższa niż jej tekst (koniec z przyciętymi nazwami)
            button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            self._tab_group.addButton(button, index)
            self.tab_layout.addWidget(button)
            self._tab_buttons.append(button)

        has_modules = bool(self._modules)
        self.stack.setVisible(has_modules)
        self.empty_label.setVisible(not has_modules)

        if has_modules:
            ids = [m.id for m in self._modules]
            self._select_tab(ids.index(previous_id) if previous_id in ids else 0, notify=False)
            # także w trakcie rozwijania (jak w _select_tab)
            if self._target_expanded:
                self.current_module().on_activated()
        # wysokość zależy od bieżącej zakładki (albo od komunikatu o braku modułów)
        self._update_expanded_height(animate=False)

    def _select_tab(self, index, notify=True):
        if not (0 <= index < len(self._modules)):
            return
        old = self.current_module()
        self.stack.setCurrentIndex(index)
        self._tab_buttons[index].setChecked(True)
        # płynne dopasowanie wysokości paska do nowej zakładki
        self._update_expanded_height(animate=True)
        if notify and self._target_expanded:
            if old is not None and old is not self._modules[index]:
                old.on_deactivated()
            self._modules[index].on_activated()

    # ---------------------------------------------------------- wymiary
    @staticmethod
    def _read_dimensions(source):
        """Zwraca ((zwinięty_w, zwinięty_h), rozwinięty_w) ze słownika konfiguracji;
        wartości są ograniczane do config.SIZE_LIMITS, a rozwinięty pasek nie może
        być węższy od zwiniętego. Wysokość rozwiniętego paska jest dynamiczna
        (zob. _compute_expanded_height), więc nie pochodzi z konfiguracji."""

        def number(key):
            default = config.DEFAULT_CONFIG[key]
            low, high = config.SIZE_LIMITS[key]
            try:
                value = int(source.get(key, default))
            except (TypeError, ValueError):
                value = default
            return clamp(value, low, high)

        collapsed = (number("collapsed_width"), number("collapsed_height"))
        expanded_width = max(number("expanded_width"), collapsed[0])
        return collapsed, expanded_width

    def _effective_source(self, extra=None):
        """Konfiguracja z nałożonym podglądem z okna ustawień (i opcjonalnie `extra`)."""
        source = dict(self.cfg)
        source.update(self._preview)
        if extra:
            source.update(extra)
        return source

    # Największy możliwy promień kołnierza trybu "notch" (zob. _notch_flare) - minimum
    # szerokości liczone jest zawsze dla "notch", żeby przełączenie kształtu nie
    # ucinało zawartości.
    NOTCH_FLARE_MAX = 12

    def min_dimensions(self):
        """Minimalne rozmiary paska (px): słownik z kluczami collapsed_width,
        collapsed_height i expanded_width.

        Wartość to większa z dwóch: minimum statycznego (config.SIZE_LIMITS) i
        minimum zmierzonego na żywo - szerokość wszystkich zakładek + przycisków
        w nagłówku rozwiniętego paska oraz oczka + pogoda + zegar w zwiniętym.
        Okno ustawień używa tego jako dolnej granicy suwaków."""
        static = {key: config.SIZE_LIMITS[key][0] for key in config.SIZE_LIMITS}

        # --- zwinięty pasek
        content_w, content_h = self.compact.min_content_size()
        collapsed_w = max(static["collapsed_width"], content_w + 2 * self.NOTCH_FLARE_MAX)
        collapsed_h = max(static["collapsed_height"], content_h)

        # --- rozwinięty pasek: nagłówek z zakładkami, przypięciem i ustawieniami
        self.body.ensurePolished()
        margins = self.body.layout().contentsMargins()
        header_spacing = self._header_layout.spacing()
        tab_widths = [button.sizeHint().width() for button in self._tab_buttons]
        tabs_w = sum(tab_widths) + self.tab_layout.spacing() * max(0, len(tab_widths) - 1)
        pin_w = max(self.pin_btn.minimumWidth(), self.pin_btn.sizeHint().width())
        gear_w = self.gear_btn.sizeHint().width()
        # odstępy w nagłówku: zakładki | stretch | przypnij | ustawienia
        header_w = tabs_w + pin_w + gear_w + 3 * header_spacing
        expanded_w = max(
            static["expanded_width"],
            margins.left() + margins.right() + header_w + 8,
            collapsed_w,
        )
        return {
            "collapsed_width": int(collapsed_w),
            "collapsed_height": int(collapsed_h),
            "expanded_width": int(expanded_w),
        }

    def _apply_size_floor(self):
        """Podnosi bieżące rozmiary do minimów z min_dimensions() (po clamp z config)."""
        mins = self.min_dimensions()
        collapsed_w = max(self._collapsed_size[0], mins["collapsed_width"])
        collapsed_h = max(self._collapsed_size[1], mins["collapsed_height"])
        self._collapsed_size = (collapsed_w, collapsed_h)
        self._expanded_w = max(self._expanded_w, mins["expanded_width"], collapsed_w)

    def update_dimensions_and_position(self, preview=None):
        """Stosuje wymiary (collapsed_*, expanded_width), kształt i pozycję
        (bar_position, offset_x/y) natychmiast, bez restartu i bez animacji skoku.

        Bez argumentu bierze wartości z aktualnej konfiguracji (self.cfg) wraz z
        ewentualnym podglądem z okna ustawień (preview_*) - tak robi apply_config().
        Opcjonalny `preview` to słownik z dowolnymi z tych kluczy (brakujące są
        brane z konfiguracji), np.
            bar.update_dimensions_and_position({"expanded_width": 800})
        Po zmianie rozmiaru pasek zostaje wyrównany do swojej pozycji bazowej
        (dla *-center - wyśrodkowany poziomo na ekranie), a rosnące okno
        rozrasta się od krawędzi, przy której jest zakotwiczone. Wysokość
        rozwiniętego paska jest przeliczana dla bieżącej zakładki (bez animacji)."""
        source = self._effective_source(preview)

        self._collapsed_size, self._expanded_w = self._read_dimensions(source)
        self._apply_size_floor()  # nigdy mniej niż mieści zawartość (min_dimensions)
        self._update_expanded_height(animate=False)  # szerokość mogła zmienić wysokość
        self.reposition(source)  # liczy kotwicę i woła _apply_progress (setGeometry)
        self._layout_children()  # także gdy rozmiar okna się nie zmienił (pasek zwinięty)

    # ---------------------------------------------------------- dynamiczna wysokość
    def _header_height(self):
        """Wysokość nagłówka (zakładki + przypięcie + ustawienia)."""
        self.body.ensurePolished()
        heights = [self.pin_btn.sizeHint().height(), self.gear_btn.sizeHint().height()]
        heights += [button.sizeHint().height() for button in self._tab_buttons]
        return max(heights)

    def _max_expanded_height(self):
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return 10000
        limit = int(screen.availableGeometry().height() * MAX_EXPANDED_SCREEN_RATIO)
        return max(MIN_EXPANDED_HEIGHT, limit)

    def _compute_expanded_height(self):
        """Wysokość rozwiniętego paska dla bieżącej zakładki i szerokości:
        marginesy + nagłówek + odstęp + zawartość zakładki (Module.preferred_height)."""
        root = self.body.layout()
        margins = root.contentsMargins()
        inner_width = max(1, self._expanded_w - margins.left() - margins.right())
        module = self.current_module()
        if module is not None and self._modules:
            content = module.preferred_height(inner_width)
        else:
            content = self.empty_label.sizeHint().height() + 40
        total = (
            margins.top() + self._header_height() + root.spacing()
            + content + margins.bottom()
        )
        return clamp(int(math.ceil(total)), MIN_EXPANDED_HEIGHT, self._max_expanded_height())

    def _get_expanded_height(self):
        return self._expanded_h

    def _set_expanded_height(self, value):
        self._expanded_h = float(value)
        self._sync_expanded_size()

    expanded_height = Property(float, _get_expanded_height, _set_expanded_height)

    def _sync_expanded_size(self):
        """Przelicza _expanded_size z bieżącej (animowanej) wysokości i układa pasek.

        Widok rozwinięty ma wysokość max(bieżąca, docelowa): przy rośnięciu zawartość
        od razu ma docelowy rozmiar (bez przeliczania układu w każdej klatce), a okno
        ją tylko odsłania; przy malejącej wysokości układ płynnie się zmniejsza."""
        width = self._expanded_w
        height = max(int(round(self._expanded_h)), self._collapsed_size[1])
        self._expanded_size = (width, height)
        body_height = max(height, int(round(self._expanded_h_target)))
        if self.body.size() != QSize(width, body_height):
            self.body.setFixedSize(width, body_height)
        self._apply_progress()
        self._layout_children()

    def _update_expanded_height(self, animate=True):
        """Dopasowuje wysokość rozwiniętego paska do bieżącej zakładki.

        animate=True - płynna animacja (gdy pasek jest widoczny); False - natychmiast."""
        target = float(self._compute_expanded_height())
        same_target = abs(target - self._expanded_h_target) < 0.5
        running = self.height_animation.state() == QAbstractAnimation.Running
        if same_target and running:
            return  # animacja już zmierza do tej wysokości
        self.height_animation.stop()
        self._expanded_h_target = target
        distance = abs(target - self._expanded_h)
        if animate and distance > 0.5 and self._progress > 0.02:
            self.height_animation.setStartValue(self._expanded_h)
            self.height_animation.setEndValue(target)
            ratio = clamp(distance / HEIGHT_ANIM_FULL_DISTANCE, 0.0, 1.0)
            self.height_animation.setDuration(
                int(lerp(HEIGHT_ANIM_MIN_MS, HEIGHT_ANIM_MAX_MS, ratio))
            )
            self.height_animation.setEasingCurve(QEasingCurve.InOutCubic)
            self._sync_expanded_size()  # widok obejmuje max(bieżąca, docelowa)
            self.height_animation.start()
        else:
            self._set_expanded_height(target)

    def refresh_expanded_height(self, animate=True):
        """Publiczne: moduł (lub okno ustawień) zgłasza, że zawartość zmieniła rozmiar;
        pasek płynnie dopasowuje wysokość do bieżącej zakładki."""
        self._update_expanded_height(animate=animate)

    def eventFilter(self, obj, event):
        # zmiana układu bieżącej zakładki (np. pojawił się dodatkowy wiersz) -> nowa wysokość
        if event.type() == QEvent.LayoutRequest and obj is self.current_module():
            self._height_timer.start()
        return super().eventFilter(obj, event)

    # ---------------------------------------------------------- kształt
    @staticmethod
    def _read_shape(source, fallback=None):
        """Zwraca poprawny kształt paska ("island" / "notch") ze słownika
        konfiguracji; gdy go tam brak (np. podgląd pozycji z okna ustawień),
        bierze wartość z `fallback`, a w ostateczności "island"."""
        value = source.get("bar_shape") if source else None
        if value is None and fallback is not None:
            value = fallback.get("bar_shape")
        value = value.strip().lower() if isinstance(value, str) else ""
        return value if value in config.VALID_BAR_SHAPES else "island"

    def _notch_flare(self):
        """Promień wklęsłych kołnierzy trybu "notch" (skaluje się z wysokością
        zwiniętego paska)."""
        return clamp(self._collapsed_size[1] * 0.3, 5.0, 12.0)

    # ---------------------------------------------------------- pozycjonowanie
    def reposition(self, preview=None):
        """Ustawia pasek wg konfiguracji albo, gdy podano `preview`
        (słownik bar_position/offset_x/offset_y, opcjonalnie bar_shape), wg
        podglądu z ustawień. Kształt ("island" / "notch") wpływa na odstęp od
        krawędzi ekranu: "island" zostawia SCREEN_MARGIN, "notch" przylega do
        krawędzi (odstęp 0) i jest wyśrodkowany tak samo jak pigułka."""
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        source = preview if preview is not None else self._effective_source()
        shape = self._read_shape(source, self._effective_source())
        notch = shape == "notch"
        geo = screen.availableGeometry()
        vertical, horizontal = source["bar_position"].split("-")
        edge_margin = 0 if notch else SCREEN_MARGIN  # odstęp od górnej / dolnej krawędzi

        if horizontal == "left":
            ax = geo.left() + SCREEN_MARGIN
        elif horizontal == "right":
            ax = geo.left() + geo.width() - SCREEN_MARGIN
        else:
            ax = geo.left() + geo.width() // 2

        if vertical == "top":
            ay = geo.top() + edge_margin
        else:
            ay = geo.top() + geo.height() - edge_margin

        self._h_anchor = horizontal
        self._v_anchor = vertical
        self._shape = shape
        self._anchor = QPoint(ax + source["offset_x"], ay + source["offset_y"])

        # zawartość zwiniętej pigułki, alert i popupy dopasowują się do kształtu
        self.compact.set_side_inset(self._notch_flare() if notch else 0)
        self.gaming_hud.set_side_inset(self._notch_flare() if notch else 0)
        flip = notch and vertical == "bottom"
        self.alert_view.set_shape(notch, flip)
        self.popup_view.set_shape(notch, flip)
        self.brightness_popup_view.set_shape(notch, flip)
        self._apply_progress()
        self._layout_children()

    # ---------------------------------------------------------- animacja
    def _get_progress(self):
        return self._progress

    def _set_progress(self, value):
        self._progress = float(value)
        self._apply_progress()

    progress = Property(float, _get_progress, _set_progress)

    def _apply_progress(self):
        p = self._progress
        a = self._alert_progress
        q = self._popup_progress
        collapsed_w, collapsed_h = self._collapsed_size
        expanded_w, expanded_h = self._expanded_size
        # tryb gamingowy: „zwinięty" rozmiar płynnie przechodzi w rozmiar wskaźników
        gaming = self._gaming_progress
        shape = self._gaming_shape_amount()
        if shape > 0.0:
            gaming_w, gaming_h = self._gaming_size()
            collapsed_w = lerp(collapsed_w, gaming_w, shape)
            collapsed_h = lerp(collapsed_h, gaming_h, shape)
        width = round(max(
            lerp(collapsed_w, expanded_w, p),
            lerp(collapsed_w, self._alert_size[0], a),
            lerp(collapsed_w, POPUP_SIZE[0], q),
        ))
        height = round(max(
            lerp(collapsed_h, expanded_h, p),
            lerp(collapsed_h, self._alert_h, a),
            lerp(collapsed_h, POPUP_SIZE[1], q),
        ))

        if self._h_anchor == "left":
            x = self._anchor.x()
        elif self._h_anchor == "right":
            x = self._anchor.x() - width
        else:
            x = self._anchor.x() - width // 2
        y = self._anchor.y() if self._v_anchor == "top" else self._anchor.y() - height

        self.setGeometry(x, y, width, height)

        body_opacity = clamp((p - 0.45) / 0.55, 0.0, 1.0)
        popup_opacity = clamp((q - 0.35) / 0.65, 0.0, 1.0)
        # popup przykrywa trwający alert (alert dalej odlicza swój czas)
        alert_opacity = clamp((a - 0.35) / 0.65, 0.0, 1.0) * (1.0 - popup_opacity)
        compact_opacity = (
            clamp(1.0 - p / 0.4, 0.0, 1.0)
            * (1.0 - clamp(a / 0.5, 0.0, 1.0))
            * (1.0 - clamp(q / 0.5, 0.0, 1.0))
            * (1.0 - smoothstep(gaming, 0.0, 0.38))
        )
        # wskaźniki ustępują rozwiniętemu paskowi, alertom i popupom
        hud_opacity = (
            clamp(1.0 - p / 0.4, 0.0, 1.0)
            * (1.0 - clamp(a / 0.5, 0.0, 1.0))
            * (1.0 - clamp(q / 0.5, 0.0, 1.0))
        )
        self.gaming_hud.set_state(gaming, hud_opacity)
        self.gaming_hud.setVisible(gaming > 0.01 and hud_opacity > 0.01)
        self._body_fx.setOpacity(body_opacity)
        self._compact_fx.setOpacity(compact_opacity)
        self._alert_fx.setOpacity(alert_opacity)
        # widoczny jest tylko popup aktualnego rodzaju (volume / brightness)
        for kind, view in self._popup_views.items():
            opacity = popup_opacity if kind == self._popup_kind else 0.0
            self._popup_fxs[kind].setOpacity(opacity)
            view.setVisible(opacity > 0.01)
        self.body.setVisible(body_opacity > 0.01)
        self.compact.setVisible(compact_opacity > 0.01)
        self.alert_view.setVisible(alert_opacity > 0.01)
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._layout_children()

    def _layout_children(self):
        """Układa widok zwinięty, rozwinięty, alert i popup wewnątrz okna."""
        w, h = self.width(), self.height()
        # przy wejściu w tryb gamingowy zwykła zawartość odjeżdża w górę
        leaving = smoothstep(self._gaming_progress, 0.0, 0.38)
        compact_h = h if self._gaming_progress <= 0.0 else min(h, self._collapsed_size[1])
        compact_y = (h - compact_h) // 2 - int(round(leaving * compact_h * 0.65))
        self.compact.setGeometry(0, compact_y, w, compact_h)
        self.gaming_hud.setGeometry(0, 0, w, h)
        body_x = (w - self.body.width()) // 2
        body_y = 0 if self._v_anchor == "top" else h - self.body.height()
        self.body.move(body_x, body_y)
        alert_x = (w - self.alert_view.width()) // 2
        alert_y = 0 if self._v_anchor == "top" else h - self.alert_view.height()
        self.alert_view.move(alert_x, alert_y)
        self.alert_view.raise_()
        popup_x = (w - POPUP_SIZE[0]) // 2
        popup_y = 0 if self._v_anchor == "top" else h - POPUP_SIZE[1]
        self.popup_view.move(popup_x, popup_y)
        self.brightness_popup_view.move(popup_x, popup_y)
        self.popup_view.raise_()
        self.brightness_popup_view.raise_()

    def set_expanded(self, expanded):
        if expanded == self._target_expanded:
            return
        self._target_expanded = expanded
        self._leave_timer.stop()
        self._sync_brightness_watcher()  # rozwinięty pasek: jasnością steruje zakładka
        if expanded:
            # rozwijanie paska ma pierwszeństwo: popup głośności / jasności znika od razu
            self._cancel_popup()
            # zawartość mogła się zmienić, gdy pasek był zwinięty - wysokość bez skoku
            self._update_expanded_height(animate=False)

        end = 1.0 if expanded else 0.0
        distance = abs(end - self._progress)
        self.animation.stop()
        self.animation.setStartValue(self._progress)
        self.animation.setEndValue(end)
        if expanded:
            self.animation.setDuration(int(lerp(120, 320, distance)))
            self.animation.setEasingCurve(QEasingCurve.OutCubic)
        else:
            self.animation.setDuration(int(lerp(100, 260, distance)))
            self.animation.setEasingCurve(QEasingCurve.InOutCubic)
        self.animation.start()

        module = self.current_module()
        if module is not None:
            (module.on_activated if expanded else module.on_deactivated)()

    # ---------------------------------------------------------- mysz
    def enterEvent(self, event):
        self._leave_timer.stop()
        # gdy widoczny jest popup głośności lub jasności (rośnie pod kursorem), samo najechanie
        # nie rozwija paska - żeby popup nie był natychmiast zamykany
        # przy wskaźnikach gry też nie: _expand_mode() zwraca wtedy "click"
        # (rozwinięty pasek zasłoniłby grę - rozwija go dopiero kliknięcie)
        if self._expand_mode() == "hover" and not self._popup_visible():
            self.set_expanded(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not self._pinned:
            self._leave_timer.start(250)
        super().leaveEvent(event)

    def _on_leave_timeout(self):
        if self._pinned or self.frameGeometry().contains(QCursor.pos()):
            return
        if self._preview_expand:
            return  # trwa podgląd rozmiaru rozwiniętego paska z okna ustawień
        module = self.current_module()
        if self._progress > 0.5 and module is not None and module.keeps_open():
            return  # np. trwa pisanie pytania do Gemini
        self.set_expanded(False)

    def schedule_leave_check(self):
        """Moduł zgłasza, że już nie potrzebuje otwartego paska (np. utrata
        fokusu); pasek zwinie się, jeśli kursor jest poza nim i nie jest przypięty."""
        if not self._pinned and self._target_expanded:
            self._leave_timer.start(250)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self._popup_visible(0.5):
                # kliknięcie w tło popupu głośności / jasności niczego nie przypina ani nie rozwija
                # (suwak i ikona obsługują kliknięcia same, zanim zdarzenie tu dotrze)
                event.accept()
                return
            if self._alert_active and self._alert_progress > 0.5:
                # kliknięcie w widoczny alert zamyka go (bez przypinania);
                # alert z linkiem (aktualizacja) dodatkowo otwiera GitHub Releases
                url = self._alert_current[3] if self._alert_current else None
                self._alert_queue.clear()
                self._alert_hold.stop()
                self._alert_next()
                if url:
                    QDesktopServices.openUrl(QUrl(url))
                event.accept()
                return
            if self._expand_mode() == "click":
                # tryb „click” (także zawsze podczas gry, nawet gdy w ustawieniach
                # jest „hover”): kliknięcie zwiniętej pigułki ją rozwija; zwija ją
                # opuszczenie kursorem (jeśli nie jest przypięta). Kliknięcie w puste
                # miejsce rozwiniętego paska niczego nie zmienia.
                if not self._target_expanded:
                    self.set_expanded(True)
            else:
                self.toggle_pin()
            event.accept()
        else:
            super().mousePressEvent(event)

    def _configured_expand_mode(self):
        """Tryb rozwijania zapisany w config.json: "hover" albo "click"."""
        mode = self.cfg.get("expand_mode") or self.cfg.get("expand_trigger")
        return mode if mode in config.VALID_EXPAND_MODES else "hover"

    def _expand_mode(self):
        """Obowiązujący teraz tryb rozwijania. Gdy widać wskaźniki gry, jest to
        zawsze "click" (rozwinięty pasek zasłoniłby grę), niezależnie od ustawień;
        poza grą - tryb z config.json."""
        if self._gaming_target:
            return "click"
        return self._configured_expand_mode()

    def _set_pinned(self, pinned):
        """Ustawia stan przypięcia (bez rozwijania / zwijania). Zwraca True, gdy
        stan się zmienił."""
        pinned = bool(pinned)
        if pinned == self._pinned:
            return False
        self._pinned = pinned
        self.pin_btn.setChecked(pinned)
        self.pin_btn.setText(tr("bar_pinned") if pinned else tr("bar_pin"))
        return True

    def toggle_pin(self):
        """Kliknięcie: rozwija i przypina pasek albo odpina go (i zwija)."""
        self._set_pinned(not self._pinned)
        if self._pinned:
            self.set_expanded(True)
        elif not self.frameGeometry().contains(QCursor.pos()):
            self.set_expanded(False)

    def contextMenuEvent(self, event):
        self.menu.exec(event.globalPos())

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.toggle_pin()

    # ---------------------------------------------------------- rysowanie
    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        p = self._progress
        # gdy alert lub popup zastępuje zwiniętą pigułkę, jej tło i obramowanie znikają
        alert_cover = clamp((self._alert_progress - 0.35) / 0.65, 0.0, 1.0)
        popup_cover = clamp((self._popup_progress - 0.35) / 0.65, 0.0, 1.0)
        cover = max(alert_cover, popup_cover)
        pill_fade = 1.0 - cover * (1.0 - p)
        if pill_fade <= 0.01:
            return
        painter.setOpacity(pill_fade)
        gaming = self._gaming_shape_amount()
        if self._shape == "notch":
            # wycięcie: płaska krawędź przy ekranie, zaokrąglone dolne narożniki,
            # wklęsłe kołnierze po bokach; dla dolnej pozycji odbite pionowo
            width, height = float(self.width()), float(self.height())
            flip = self._v_anchor == "bottom"
            radius_collapsed = min(self._collapsed_size[1] / 2.0, NOTCH_RADIUS_COLLAPSED)
            radius_collapsed = lerp(radius_collapsed, NOTCH_RADIUS_COLLAPSED, gaming)
            radius = lerp(radius_collapsed, NOTCH_RADIUS_EXPANDED, p)
            path, stroke_path = build_notch_paths(
                width, height - 2.0, radius, self._notch_flare()
            )
            rect = QRectF(0.0, 0.0, width, height)
            if flip:
                flipper = QTransform().translate(0.0, height).scale(1.0, -1.0)
                path = flipper.map(path)
                stroke_path = flipper.map(stroke_path)
                background = QLinearGradient(rect.bottomLeft(), rect.topLeft())
            else:
                background = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        else:
            # wyspa: pływająca, w pełni zaokrąglona pigułka
            rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
            radius_collapsed = self._collapsed_size[1] / 2.0  # zwinięty pasek = pełna pigułka
            radius_collapsed = lerp(radius_collapsed, GAMING_HUD_RADIUS, gaming)
            radius = min(lerp(radius_collapsed, RADIUS_EXPANDED, p), rect.height() / 2)
            path = QPainterPath()
            path.addRoundedRect(rect, radius, radius)
            stroke_path = path
            background = QLinearGradient(rect.topLeft(), rect.bottomLeft())

        # w trybie gamingowym: głębsza czerń i fioletowo-niebieska obwódka
        background.setColorAt(0.0, mix_color(BG_CARD, "#120D26", gaming))
        background.setColorAt(0.35, mix_color(BG_DEEP, "#07060F", gaming))
        background.setColorAt(1.0, mix_color(BG_DEEP, "#050509", gaming))
        painter.fillPath(path, background)

        middle = mix_color(MAGENTA, "#4F46E5", gaming)
        border = QLinearGradient(rect.topLeft(), rect.topRight())
        border.setColorAt(0.0, QColor(VIOLET))
        border.setColorAt(0.5, middle)
        border.setColorAt(1.0, QColor(SKY))

        glow = QPen(border, 4)
        glow_color = QColor(middle)
        glow_color.setAlpha(int(lerp(25, 45, p)))
        glow.setBrush(glow_color)
        painter.setPen(glow)
        painter.drawPath(stroke_path)

        outline = QPen(border, 1.5)
        painter.setPen(outline)
        painter.setOpacity(lerp(0.75, 1.0, p) * pill_fade)
        painter.drawPath(stroke_path)


def main():
    set_windows_app_id()  # przed utworzeniem okien: ikona w pasku zadań Windows
    app = QApplication(sys.argv)
    app.setApplicationName(config.APP_NAME)
    app.setWindowIcon(get_app_icon())  # domyślna ikona wszystkich okien (też okna wyboru języka)
    app.setQuitOnLastWindowClosed(False)  # okno Tool nie powinno kończyć programu

    # Pierwsze uruchomienie (pusty "language") lub start z --choose-lang (aktualizacja):
    # pokazuje okno wyboru języka i zapisuje wybór w config.json. Zwraca kod języka.
    language = run_language_dialog_if_needed(sys.argv[1:])
    set_language(language)

    bar = DynamicBar(language=language)
    app.aboutToQuit.connect(bar.shutdown)  # czyste zatrzymanie wątku monitora
    bar.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
