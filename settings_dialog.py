"""Okno ustawień DynamicBar (PySide6) w fioletowo-czarnej stylistyce.

Zawiera:
  * SettingsDialog   - główne okno ustawień (język, zachowanie i położenie
                       paska, kształt i rozmiary paska na żywo, oczka, teksty
                       piosenek, moduły, pogoda i zegar, klucz Gemini,
                       aktualizacje, eksport/import ustawień, autostart,
                       odinstalowanie),
  * ApiKeyHelpDialog - instrukcja „Jak zdobyć klucz API Gemini?",
  * funkcje pomocnicze do autostartu (winreg) i deinstalacji.

Wszystkie teksty pochodzą z locales.py. Zmiana języka w oknie odświeża je na żywo
(język zapisuje się w config.json po kliknięciu „Zapisz").

Przełączniki (zapisują się po kliknięciu „Zapisz"): kształt paska, tryb gamingowy
(+ FPS / CPS / TPS / GPU / RAM), ukrywanie w pełnym ekranie, powiadomienia oraz
popupy głośności i jasności. Tryb gamingowy i ukrywanie w pełnym ekranie wykluczają
się - włączenie jednego od razu odznacza drugi (też gdy zmienisz je z menu paska:
main.py woła wtedy SettingsDialog.sync_mode_toggles()).

Sygnały dla main.py (podgląd na żywo, bez klikania „Zapisz"):
  * saved                  - zapisano / zaimportowano config.json (przeładuj konfigurację),
  * preview_changed        - pozycja: pozycja, X, Y            -> DynamicBar.preview_position,
  * collapsed_size_changed - zwinięty pasek: szerokość, wysokość -> DynamicBar.preview_collapsed_size,
  * expanded_size_changed  - rozwinięty pasek: szerokość        -> DynamicBar.preview_expanded_size
                             (wysokość rozwiniętego paska jest dynamiczna),
  * shape_changed          - kształt: "island" / "notch"        -> DynamicBar.preview_bar_shape,
  * uninstall_started      - tuż przed czyszczeniem i deinstalacją.

Po „Anuluj" nie trzeba nic przywracać z tej strony: DynamicBar sam czyści
podgląd po zamknięciu okna (_on_settings_closed).

Minimalne rozmiary: suwaki rozmiarów mają twarde minima (config.SIZE_LIMITS), a
main.py może je dodatkowo podnieść przez `min_sizes_provider` (funkcja zwracająca
słownik collapsed_width / collapsed_height / expanded_width, zob.
DynamicBar.min_dimensions) - zależą od liczby zakładek, języka i zegara. Suwaki nie
pozwalają zejść poniżej tych wartości, a pola liczbowe obok suwaków są duże i
kontrastowe (białe, pogrubione cyfry), więc wartości zawsze widać w całości.
"""

import re
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo, available_timezones

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

try:  # winreg istnieje tylko w Windows
    import winreg
except ImportError:  # pragma: no cover
    winreg = None

import config
from locales import DEFAULT_LANG, LANGUAGE_NAMES, SUPPORTED_LANGS, t
from update_checker import RELEASES_URL, UpdateChecker
from widgets import BG_CARD, BG_DEEP, BORDER_SOFT, MAGENTA, MUTED, SKY, TEXT, VIOLET

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
UNINSTALL_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
AI_STUDIO_URL = "https://aistudio.google.com/apikey"
EXPORT_DEFAULT_NAME = "dynamicbar_settings.json"

# (wartość w config.json, klucz tłumaczenia w locales.py)
POSITIONS = (
    ("top-center", "position_top_center"),
    ("top-left", "position_top_left"),
    ("top-right", "position_top_right"),
    ("bottom-center", "position_bottom_center"),
)
# Pozycje spoza listy wyżej, które mogą być w starym config.json.
EXTRA_POSITIONS = {
    "bottom-left": "position_bottom_left",
    "bottom-right": "position_bottom_right",
}
POSITION_KEYS = {**dict(POSITIONS), **EXTRA_POSITIONS}

EXPAND_MODES = (
    ("hover", "expand_mode_hover"),
    ("click", "expand_mode_click"),
)
EXPAND_KEYS = dict(EXPAND_MODES)

# Kształt paska (wartości z config.VALID_BAR_SHAPES) -> (etykieta, opis) w locales.py.
SHAPES = ("island", "notch")
SHAPE_KEYS = {
    "island": ("bar_shape_island", "bar_shape_island_desc"),
    "notch": ("bar_shape_notch", "bar_shape_notch_desc"),
}

# Wskaźniki trybu gamingowego (klucz config: gaming_show_<nazwa>).
GAMING_STATS = ("fps", "cps", "tps", "gpu", "ram")

MODULE_LABEL_KEYS = {
    "eyes": "module_eyes",
    "clock": "module_clock",
    "weather": "module_weather",
    "gemini": "module_gemini",
    "volume": "module_volume",
    "mic": "module_mic",
    "mixer": "module_mixer",
    "brightness": "module_brightness",
    "wifi": "module_wifi",
    "bluetooth": "module_bluetooth",
    "airplane": "module_airplane",
}

FALLBACK_TIMEZONES = (
    "Europe/Warsaw", "Europe/London", "Europe/Berlin", "Europe/Paris",
    "Europe/Kiev", "America/New_York", "America/Chicago", "America/Los_Angeles",
    "Asia/Tokyo", "Asia/Shanghai", "Australia/Sydney", "UTC",
)

SLIDER_RANGE = 1000  # zakres suwaka przesunięcia w pikselach (pole liczbowe pozwala na więcej)

# Pola rozmiaru: (klucz w config.json, klucz tłumaczenia podpisu).
# Wysokość rozwiniętego paska NIE jest ustawieniem - każda zakładka dobiera ją sama.
COLLAPSED_FIELDS = (
    ("collapsed_width", "setting_size_width"),
    ("collapsed_height", "setting_size_height"),
)
EXPANDED_FIELDS = (
    ("expanded_width", "setting_size_width"),
)
COLLAPSED_KEYS = tuple(field for field, _ in COLLAPSED_FIELDS)
SIZE_KEYS = COLLAPSED_KEYS + tuple(field for field, _ in EXPANDED_FIELDS)

# Wątki sprawdzania aktualizacji, których okno już nie potrzebuje (zamknięto je w trakcie
# zapytania). Trzymamy do końca pracy wątku, żeby Qt nie zniszczył działającego QThread.
_ORPHANED_CHECKERS = set()

DIALOG_QSS = f"""
QDialog {{ background: {BG_DEEP}; }}
QLabel {{ color: {TEXT}; background: transparent; font-size: 12px; }}
QLabel#Title {{ font-size: 20px; font-weight: 700; }}
QLabel#Muted {{ color: {MUTED}; font-size: 11px; }}
QLabel#CardTitle {{ color: {SKY}; font-size: 11px; font-weight: 700; letter-spacing: 1px; }}
QLabel#StepTitle {{ font-size: 13px; font-weight: 700; }}
QLabel#Badge {{
    color: #FFFFFF; font-size: 13px; font-weight: 700; border-radius: 14px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {VIOLET}, stop:1 {MAGENTA});
}}
QFrame#Card {{ background: {BG_CARD}; border: 1px solid {BORDER_SOFT}; border-radius: 14px; }}
QFrame#Note {{
    background: rgba(192, 38, 211, 0.12); border: 1px solid {MAGENTA}; border-radius: 12px;
}}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER_SOFT}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {VIOLET}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QLineEdit, QComboBox, QSpinBox {{
    background: {BG_DEEP}; color: {TEXT}; border: 1px solid {BORDER_SOFT};
    border-radius: 8px; padding: 6px 10px; font-size: 12px;
    selection-background-color: {VIOLET};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 1px solid {VIOLET}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox::down-arrow {{
    width: 0; height: 0; border-left: 5px solid transparent;
    border-right: 5px solid transparent; border-top: 6px solid {MUTED};
}}
QComboBox QAbstractItemView {{
    background: {BG_CARD}; color: {TEXT}; border: 1px solid {BORDER_SOFT};
    selection-background-color: {VIOLET}; outline: none;
}}
QCheckBox {{ color: {TEXT}; spacing: 8px; font-size: 12px; background: transparent; }}
QCheckBox:disabled {{ color: {MUTED}; }}
QCheckBox::indicator {{
    width: 16px; height: 16px; border-radius: 5px;
    border: 1px solid {MUTED}; background: {BG_DEEP};
}}
QCheckBox::indicator:hover {{ border-color: {SKY}; }}
QCheckBox::indicator:checked {{
    border: 1px solid {MAGENTA};
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {VIOLET}, stop:1 {MAGENTA});
}}
QCheckBox::indicator:disabled {{ border-color: {BORDER_SOFT}; }}
QSlider::groove:horizontal {{ height: 6px; background: {BORDER_SOFT}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {VIOLET}; border-radius: 3px; }}
QSlider::handle:horizontal {{
    background: #FFFFFF; width: 14px; height: 14px; margin: -6px 0;
    border-radius: 9px; border: 2px solid {VIOLET};
}}
QSlider::handle:horizontal:hover {{ border-color: {SKY}; }}
QSpinBox#SliderValue {{
    background: {BG_DEEP}; color: #FFFFFF; border: 1px solid {VIOLET};
    border-radius: 8px; padding: 4px 8px; font-size: 12px; font-weight: 700;
    selection-background-color: {VIOLET}; selection-color: #FFFFFF;
}}
QSpinBox#SliderValue:focus {{ border: 1px solid {SKY}; }}
QPushButton {{
    color: {TEXT}; background: rgba(139, 92, 246, 0.14); border: 1px solid {BORDER_SOFT};
    border-radius: 10px; padding: 7px 14px; font-size: 12px; font-weight: 600;
}}
QPushButton:hover {{ border-color: {VIOLET}; background: rgba(139, 92, 246, 0.26); }}
QPushButton:pressed {{ background: rgba(139, 92, 246, 0.4); }}
QPushButton:disabled {{ color: {MUTED}; }}
QPushButton#Primary {{
    color: #FFFFFF; border: none; padding: 8px 22px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {VIOLET}, stop:1 {MAGENTA});
}}
QPushButton#Primary:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #A78BFA, stop:1 #D946EF);
}}
QPushButton#Danger {{ border: 1px solid {MAGENTA}; background: transparent; }}
QPushButton#Danger:hover {{ background: rgba(192, 38, 211, 0.28); }}
QMessageBox {{ background: {BG_DEEP}; }}
"""


# --------------------------------------------------------------------------
# Autostart (rejestr Windows)
# --------------------------------------------------------------------------
def autostart_command():
    """Polecenie wpisywane do rejestru: zbudowany .exe albo pythonw + main.py."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")  # bez okna konsoli
    runner = pythonw if pythonw.exists() else exe
    script = Path(__file__).resolve().with_name("main.py")
    return f'"{runner}" "{script}"'


def is_autostart_enabled():
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, config.APP_NAME)
            return True
    except OSError:
        return False


def set_autostart(enabled):
    """Dodaje lub usuwa wpis autostartu. Zwraca True, gdy się udało."""
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enabled:
                winreg.SetValueEx(key, config.APP_NAME, 0, winreg.REG_SZ, autostart_command())
            else:
                try:
                    winreg.DeleteValue(key, config.APP_NAME)
                except FileNotFoundError:
                    pass  # i tak go nie było
        return True
    except OSError:
        return False


# --------------------------------------------------------------------------
# Deinstalacja
# --------------------------------------------------------------------------
def find_uninstall_command():
    """Szuka polecenia deinstalatora zarejestrowanego w Windows
    (Ustawienia > Aplikacje). Zwraca tekst polecenia albo None."""
    if winreg is None:
        return None

    sources = (
        (winreg.HKEY_CURRENT_USER, 0),
        (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY),
        (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY),
    )
    wanted = config.APP_NAME.lower()
    for hive, view in sources:
        try:
            root = winreg.OpenKey(hive, UNINSTALL_KEY, 0, winreg.KEY_READ | view)
        except OSError:
            continue
        with root:
            index = 0
            while True:
                try:
                    name = winreg.EnumKey(root, index)
                except OSError:
                    break
                index += 1
                try:
                    with winreg.OpenKey(root, name) as sub:
                        display = str(winreg.QueryValueEx(sub, "DisplayName")[0])
                        if not display.strip().lower().startswith(wanted):
                            continue
                        command = winreg.QueryValueEx(sub, "UninstallString")[0]
                except OSError:
                    continue
                if command:
                    return str(command)

    # program spakowany do .exe z deinstalatorem obok (np. Inno Setup)
    if getattr(sys, "frozen", False):
        for name in ("unins000.exe", "uninstall.exe"):
            candidate = Path(sys.executable).parent / name
            if candidate.exists():
                return f'"{candidate}"'
    return None


def launch_detached(command):
    """Uruchamia polecenie niezależnie od naszego procesu. True, gdy się udało."""
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
        subprocess, "CREATE_NEW_PROCESS_GROUP", 0
    )
    try:
        subprocess.Popen(command, shell=True, close_fds=True, creationflags=flags)
        return True
    except OSError:
        return False


def clear_config_files():
    """Usuwa config.json, jego kopię .bak i pliki tymczasowe (oraz pusty folder)."""
    directory = config.get_config_dir()
    targets = [
        directory / config.CONFIG_FILENAME,
        directory / (config.CONFIG_FILENAME + ".bak"),
    ]
    try:
        targets.extend(directory.glob("config_*.tmp"))
    except OSError:
        pass
    for target in targets:
        try:
            target.unlink()
        except OSError:
            pass
    try:
        directory.rmdir()  # tylko jeśli pusty
    except OSError:
        pass


# --------------------------------------------------------------------------
# Elementy interfejsu
# --------------------------------------------------------------------------
class SliderControl(QWidget):
    """Wiersz: podpis + suwak + pole liczbowe (zsynchronizowane).

    Pole liczbowe jest szerokie (mieści np. „-10000 px"), wyrównane do prawej i ma
    jasny, pogrubiony tekst na ciemnym tle (QSpinBox#SliderValue w DIALOG_QSS), więc
    liczba jest zawsze w pełni czytelna. Zakres można zmienić w trakcie działania
    (set_limits) - np. gdy pasek podniesie minimalny rozmiar."""

    changed = Signal(int)
    SPIN_WIDTH = 112

    def __init__(self, spin_range, slider_range, parent=None):
        super().__init__(parent)
        self._slider_min, self._slider_max = slider_range

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.caption = QLabel()
        self.caption.setFixedWidth(110)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(self._slider_min, self._slider_max)
        self.spin = QSpinBox()
        self.spin.setObjectName("SliderValue")
        self.spin.setRange(*spin_range)
        self.spin.setSuffix(" px")
        self.spin.setButtonSymbols(QSpinBox.NoButtons)
        self.spin.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.spin.setKeyboardTracking(False)  # wpisywana liczba działa po Enter / utracie fokusu
        self.spin.setFixedWidth(self.SPIN_WIDTH)

        layout.addWidget(self.caption)
        layout.addWidget(self.slider, 1)
        layout.addWidget(self.spin)

        self.slider.valueChanged.connect(self.spin.setValue)
        self.spin.valueChanged.connect(self._on_spin)

    def _on_spin(self, value):
        self.slider.blockSignals(True)
        self.slider.setValue(max(self._slider_min, min(self._slider_max, value)))
        self.slider.blockSignals(False)
        self.changed.emit(value)

    def set_caption(self, text):
        self.caption.setText(text)

    def set_unit(self, unit):
        self.spin.setSuffix(f" {unit}")

    def set_limits(self, low, high, slider_low=None, slider_high=None):
        """Zmienia zakres pola liczbowego (twardy limit) i suwaka (domyślnie ten sam).

        Nie emituje `changed`: gdy wartość wypada poza nowy zakres, jest po cichu
        przycinana, a właściciel kontrolki sam sprawdza value() po zmianie zakresu."""
        self._slider_min = low if slider_low is None else slider_low
        self._slider_max = high if slider_high is None else slider_high
        self.spin.blockSignals(True)
        self.spin.setRange(low, high)
        self.spin.blockSignals(False)
        self.slider.blockSignals(True)
        self.slider.setRange(self._slider_min, self._slider_max)
        self.slider.setValue(max(self._slider_min, min(self._slider_max, self.spin.value())))
        self.slider.blockSignals(False)

    def minimum(self):
        return self.spin.minimum()

    def value(self):
        return self.spin.value()

    def set_value(self, value):
        self.spin.setValue(int(value))


class ApiKeyHelpDialog(QDialog):
    """Prosta instrukcja zdobycia klucza API Gemini, krok po kroku
    (teksty z locales.py: gemini_howto_*)."""

    STEP_COUNT = 4

    def __init__(self, lang=DEFAULT_LANG, parent=None):
        super().__init__(parent)

        def tr(key):
            return t(key, lang)

        self.setWindowTitle(tr("gemini_howto_title"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setStyleSheet(DIALOG_QSS)
        self.setFixedWidth(500)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        title = QLabel(tr("gemini_howto_title"))
        title.setObjectName("Title")
        title.setWordWrap(True)
        root.addWidget(title)

        for number in range(1, self.STEP_COUNT + 1):
            # w locales.py kroki mają numer w treści ("1. ..."), a plakietka go już pokazuje
            text = re.sub(r"^\s*\d+\.\s*", "", tr(f"gemini_howto_step{number}"))
            root.addWidget(self._step_row(number, text))

        note = QFrame()
        note.setObjectName("Note")
        note_layout = QVBoxLayout(note)
        note_layout.setContentsMargins(14, 10, 14, 10)
        note_text = QLabel(tr("gemini_howto_note"))
        note_text.setWordWrap(True)
        note_layout.addWidget(note_text)
        root.addWidget(note)

        buttons = QHBoxLayout()
        open_btn = QPushButton(tr("gemini_open_site"))
        open_btn.setObjectName("Primary")
        open_btn.setCursor(Qt.PointingHandCursor)
        open_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(AI_STUDIO_URL)))
        close_btn = QPushButton(tr("btn_close"))
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        buttons.addStretch(1)
        buttons.addWidget(close_btn)
        buttons.addWidget(open_btn)
        root.addLayout(buttons)

    @staticmethod
    def _step_row(number, text):
        card = QFrame()
        card.setObjectName("Card")
        row = QHBoxLayout(card)
        row.setContentsMargins(12, 10, 14, 10)
        row.setSpacing(12)

        badge = QLabel(str(number))
        badge.setObjectName("Badge")
        badge.setAlignment(Qt.AlignCenter)
        badge.setFixedSize(28, 28)

        body = QLabel(text)
        body.setWordWrap(True)

        row.addWidget(badge, 0, Qt.AlignTop)
        row.addWidget(body, 1)
        return card


# --------------------------------------------------------------------------
# Główne okno ustawień
# --------------------------------------------------------------------------
class SettingsDialog(QDialog):
    saved = Signal()                            # zapisano / zaimportowano config.json
    preview_changed = Signal(str, int, int)     # podgląd pozycji: pozycja, X, Y
    collapsed_size_changed = Signal(int, int)   # podgląd zwiniętego paska: szerokość, wysokość
    expanded_size_changed = Signal(int)         # podgląd rozwiniętego paska: szerokość
    shape_changed = Signal(str)                 # podgląd kształtu: "island" / "notch"
    uninstall_started = Signal()                # tuż przed czyszczeniem i deinstalacją

    def __init__(self, parent=None, min_sizes_provider=None):
        """`min_sizes_provider` (opcjonalnie): funkcja bez argumentów zwracająca słownik
        {"collapsed_width", "collapsed_height", "expanded_width"} - minima zmierzone
        przez pasek (DynamicBar.min_dimensions). Gdy jej brak, obowiązują tylko
        statyczne minima z config.SIZE_LIMITS."""
        super().__init__(parent)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setStyleSheet(DIALOG_QSS)
        self.setMinimumSize(520, 560)
        self.resize(580, 800)

        self._min_sizes_provider = min_sizes_provider

        self._loading = True      # true = zmiany kontrolek nie wywołują podglądu
        self._syncing = False     # true = wartości są ustawiane programowo
        self._texts = []          # (setter, klucz, wielkie litery, argumenty) do tłumaczenia
        self.cfg = config.load_config(force_reload=True)
        self._lang = self._lang_from(self.cfg)
        self._checker = None      # działający wątek UpdateChecker albo None
        self._update_url = RELEASES_URL
        self._build_ui()
        self._load_values()
        self._loading = False

    # ------------------------------------------------------------ tłumaczenia
    @staticmethod
    def _lang_from(cfg):
        language = cfg.get("language")
        return language if language in SUPPORTED_LANGS else DEFAULT_LANG

    def _tr(self, key, **kwargs):
        """Tłumaczenie z locales.py w aktualnym języku okna."""
        return t(key, self._lang, **kwargs)

    def _bind(self, setter, key, upper=False, **kwargs):
        """Ustawia tekst teraz i zapamiętuje go do odświeżenia po zmianie języka."""
        self._texts.append((setter, key, upper, kwargs))
        text = self._tr(key, **kwargs)
        setter(text.upper() if upper else text)

    def _retranslate(self):
        """Odświeża wszystkie teksty okna w aktualnym języku (na żywo)."""
        for setter, key, upper, kwargs in self._texts:
            text = self._tr(key, **kwargs)
            setter(text.upper() if upper else text)
        for combo, keys in ((self.position_combo, POSITION_KEYS), (self.expand_combo, EXPAND_KEYS)):
            for index in range(combo.count()):
                key = keys.get(combo.itemData(index))
                if key:
                    combo.setItemText(index, self._tr(key))
        # kształt paska
        for index in range(self.shape_combo.count()):
            value = self.shape_combo.itemData(index)
            if value in SHAPE_KEYS:
                self.shape_combo.setItemText(index, self._tr(SHAPE_KEYS[value][0]))
        self._update_shape_desc()
        self._refresh_key_toggle_text()
        self._refresh_min_note()

    # ------------------------------------------------------------ budowa UI
    def _card(self, title_key):
        frame = QFrame()
        frame.setObjectName("Card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(10)
        heading = QLabel()
        heading.setObjectName("CardTitle")
        self._bind(heading.setText, title_key, upper=True)
        layout.addWidget(heading)
        return frame, layout

    def _hint(self, key, **kwargs):
        label = QLabel()
        label.setObjectName("Muted")
        label.setWordWrap(True)
        if key:
            self._bind(label.setText, key, **kwargs)
        return label

    def _caption(self, key):
        label = QLabel()
        self._bind(label.setText, key)
        return label

    def _check(self, key):
        check = QCheckBox()
        self._bind(check.setText, key)
        return check

    def _button(self, key, object_name=None, **kwargs):
        button = QPushButton()
        if object_name:
            button.setObjectName(object_name)
        button.setCursor(Qt.PointingHandCursor)
        self._bind(button.setText, key, **kwargs)
        return button

    def _build_ui(self):
        self._bind(self.setWindowTitle, "settings_title")

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 12)
        root.setSpacing(12)

        title = QLabel()
        title.setObjectName("Title")
        self._bind(title.setText, "tab_settings")
        root.addWidget(title)
        root.addWidget(self._hint("settings_subtitle"))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 8, 0)
        content_layout.setSpacing(12)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        for builder in (
            self._build_language_card,
            self._build_behavior_card,
            self._build_position_card,
            self._build_shape_card,
            self._build_size_card,
            self._build_eyes_card,
            self._build_live_texts_card,
            self._build_gaming_card,
            self._build_fullscreen_card,
            self._build_notifications_card,
            self._build_popup_card,
            self._build_modules_card,
            self._build_weather_card,
            self._build_gemini_card,
            self._build_updates_card,
            self._build_data_card,
            self._build_system_card,
        ):
            content_layout.addWidget(builder())
        content_layout.addStretch(1)

        # stopka: wersja aplikacji + przyciski
        footer = QHBoxLayout()
        self.version_label = QLabel()
        self.version_label.setObjectName("Muted")
        self._bind(
            lambda text: self.version_label.setText(f"{config.APP_NAME} · {text}"),
            "version_current",
            version=config.APP_VERSION,
        )
        footer.addWidget(self.version_label)
        footer.addStretch(1)
        cancel = self._button("btn_cancel")
        cancel.clicked.connect(self.reject)
        save = self._button("btn_save", "Primary")
        save.setDefault(True)
        save.clicked.connect(self._save)
        footer.addWidget(cancel)
        footer.addWidget(save)
        root.addLayout(footer)

    def _build_language_card(self):
        card, layout = self._card("settings_section_language")
        layout.addWidget(self._caption("setting_language"))
        self.language_combo = QComboBox()
        for code in SUPPORTED_LANGS:
            self.language_combo.addItem(LANGUAGE_NAMES.get(code, code), code)
        layout.addWidget(self.language_combo)
        layout.addWidget(self._hint("setting_language_desc"))
        self.language_combo.currentIndexChanged.connect(self._on_language_changed)
        return card

    def _build_behavior_card(self):
        card, layout = self._card("settings_section_bar")
        layout.addWidget(self._caption("setting_expand_mode"))
        self.expand_combo = QComboBox()
        for value, key in EXPAND_MODES:
            self.expand_combo.addItem(self._tr(key), value)
        layout.addWidget(self.expand_combo)
        layout.addWidget(self._hint("setting_expand_mode_desc"))
        return card

    def _build_position_card(self):
        card, layout = self._card("settings_section_position")

        layout.addWidget(self._caption("setting_position"))
        self.position_combo = QComboBox()
        for value, key in POSITIONS:
            self.position_combo.addItem(self._tr(key), value)
        layout.addWidget(self.position_combo)

        self.off_x = SliderControl(
            (-config.OFFSET_LIMIT, config.OFFSET_LIMIT), (-SLIDER_RANGE, SLIDER_RANGE)
        )
        self.off_y = SliderControl(
            (-config.OFFSET_LIMIT, config.OFFSET_LIMIT), (-SLIDER_RANGE, SLIDER_RANGE)
        )
        self._bind(self.off_x.set_caption, "setting_offset_x")
        self._bind(self.off_y.set_caption, "setting_offset_y")
        self._bind(self.off_x.set_unit, "setting_size_unit")
        self._bind(self.off_y.set_unit, "setting_size_unit")
        layout.addWidget(self.off_x)
        layout.addWidget(self.off_y)

        row = QHBoxLayout()
        row.addWidget(self._hint("setting_offset_hint"), 1)
        reset = self._button("btn_reset")
        reset.clicked.connect(self._reset_offsets)
        row.addWidget(reset)
        layout.addLayout(row)

        self.position_combo.currentIndexChanged.connect(self._emit_preview)
        self.off_x.changed.connect(self._emit_preview)
        self.off_y.changed.connect(self._emit_preview)
        return card

    def _build_shape_card(self):
        """Kształt paska (island / notch) - zmiana widoczna na żywo."""
        card, layout = self._card("settings_section_shape")
        layout.addWidget(self._caption("setting_bar_shape"))
        self.shape_combo = QComboBox()
        for value in SHAPES:
            self.shape_combo.addItem(value, value)  # teksty ustawia _retranslate()
        layout.addWidget(self.shape_combo)
        layout.addWidget(self._hint("setting_bar_shape_desc"))
        self.shape_desc = QLabel()
        self.shape_desc.setObjectName("Muted")
        self.shape_desc.setWordWrap(True)
        layout.addWidget(self.shape_desc)
        self.shape_combo.currentIndexChanged.connect(self._on_shape_changed)
        return card

    def _build_gaming_card(self):
        card, layout = self._card("settings_section_gaming")
        self.chk_gaming = self._check("setting_gaming_mode")
        layout.addWidget(self.chk_gaming)
        layout.addWidget(self._hint("setting_gaming_mode_desc"))

        stats_title = QLabel()
        stats_title.setObjectName("CardTitle")
        self._bind(stats_title.setText, "settings_section_gaming_stats", upper=True)
        layout.addSpacing(4)
        layout.addWidget(stats_title)

        self.gaming_stat_checks = {}
        for name in GAMING_STATS:
            check = self._check(f"setting_gaming_show_{name}")
            self.gaming_stat_checks[name] = check
            layout.addWidget(check)
            layout.addWidget(self._hint(f"setting_gaming_show_{name}_desc"))

        layout.addWidget(self._hint("gaming_exclusive_note"))
        self.chk_gaming.toggled.connect(self._on_gaming_toggled)
        return card

    def _build_fullscreen_card(self):
        card, layout = self._card("settings_section_fullscreen")
        self.chk_fullscreen = self._check("setting_fullscreen_hide")
        layout.addWidget(self.chk_fullscreen)
        layout.addWidget(self._hint("setting_fullscreen_hide_desc"))
        layout.addWidget(self._hint("gaming_exclusive_note"))
        self.chk_fullscreen.toggled.connect(self._on_fullscreen_toggled)
        return card

    def _build_notifications_card(self):
        card, layout = self._card("settings_section_notifications")
        self.chk_notifications = self._check("setting_notifications")
        layout.addWidget(self.chk_notifications)
        layout.addWidget(self._hint("setting_notifications_desc"))
        return card

    def _build_popup_card(self):
        card, layout = self._card("settings_section_popup")
        self.chk_popup = self._check("setting_popup")
        layout.addWidget(self.chk_popup)
        layout.addWidget(self._hint("setting_popup_desc"))
        return card

    def _build_size_card(self):
        card, layout = self._card("settings_section_size")
        self.size_controls = {}

        for title_key, fields in (
            ("setting_size_collapsed", COLLAPSED_FIELDS),
            ("setting_size_expanded", EXPANDED_FIELDS),
        ):
            layout.addWidget(self._caption(title_key))
            for field, caption_key in fields:
                limits = self._size_limits(field)
                control = SliderControl(limits, limits)
                self._bind(control.set_caption, caption_key)
                self._bind(control.set_unit, "setting_size_unit")
                control.changed.connect(lambda _value, f=field: self._on_size_changed(f))
                self.size_controls[field] = control
                layout.addWidget(control)

        # informacja o twardych minimach (aktualizowana razem z limitami suwaków)
        self.size_min_note = QLabel()
        self.size_min_note.setObjectName("Muted")
        self.size_min_note.setWordWrap(True)
        layout.addWidget(self.size_min_note)
        self._refresh_min_note()

        row = QHBoxLayout()
        row.addWidget(self._hint("setting_size_hint"), 1)
        reset = self._button("setting_size_reset")
        reset.clicked.connect(self._reset_sizes)
        row.addWidget(reset)
        layout.addLayout(row)
        return card

    # --- minima rozmiarów
    def _measured_minimums(self):
        """Minima z paska (min_sizes_provider) albo pusty słownik, gdy ich brak."""
        if self._min_sizes_provider is None:
            return {}
        try:
            data = self._min_sizes_provider()
        except Exception:
            return {}
        return data if isinstance(data, dict) else {}

    def _size_limits(self, field):
        """(min, max) dla pola rozmiaru: minimum to większa z wartości statycznej
        (config.SIZE_LIMITS) i zmierzonej przez pasek; nigdy nie przekracza maksimum."""
        low, high = config.SIZE_LIMITS[field]
        try:
            low = max(low, int(self._measured_minimums().get(field, low)))
        except (TypeError, ValueError):
            pass
        return min(low, high), high

    def _refresh_min_note(self):
        note = getattr(self, "size_min_note", None)
        if note is None:
            return
        note.setText(
            self._tr(
                "setting_size_min_note",
                min_w=self._size_limits("collapsed_width")[0],
                min_h=self._size_limits("collapsed_height")[0],
                min_exp_w=self._size_limits("expanded_width")[0],
            )
        )

    def refresh_size_limits(self):
        """Odświeża dolne granice suwaków rozmiarów (np. po zmianie liczby zakładek).
        Wartości poniżej nowego minimum są podnoszone, a pasek dostaje podgląd."""
        controls = getattr(self, "size_controls", None)
        if not controls:
            return
        before = self._read_sizes()
        for field, control in controls.items():
            control.set_limits(*self._size_limits(field))
        self._refresh_min_note()
        fixed = self._consistent_sizes(self._read_sizes())
        if fixed != self._read_sizes():
            self._write_sizes(fixed)
        if fixed != before and not self._loading:
            self.collapsed_size_changed.emit(fixed[0], fixed[1])
            self.expanded_size_changed.emit(fixed[2])

    def _build_eyes_card(self):
        card, layout = self._card("settings_section_eyes")
        self.chk_animated = self._check("setting_eyes")
        layout.addWidget(self.chk_animated)
        layout.addWidget(self._hint("setting_eyes_desc"))
        self.chk_notes = self._check("setting_eyes_to_notes")
        layout.addWidget(self.chk_notes)
        layout.addWidget(self._hint("setting_eyes_to_notes_desc"))
        return card

    def _build_live_texts_card(self):
        card, layout = self._card("settings_section_live_texts")
        self.chk_lyrics = self._check("setting_live_texts")
        layout.addWidget(self.chk_lyrics)
        layout.addWidget(self._hint("setting_live_texts_desc"))
        return card

    def _build_modules_card(self):
        card, layout = self._card("settings_section_modules")

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)
        self.module_checks = {}
        for index, key in enumerate(config.DEFAULT_CONFIG["modules"]):
            check = QCheckBox()
            label_key = MODULE_LABEL_KEYS.get(key)
            if label_key:
                self._bind(check.setText, label_key)
            else:
                check.setText(key.capitalize())
            self.module_checks[key] = check
            grid.addWidget(check, index // 2, index % 2)
        layout.addLayout(grid)
        layout.addWidget(self._hint("setting_modules_desc"))

        # oczka wyłączone jako moduł = ich ustawienia nie mają sensu
        self.module_checks["eyes"].toggled.connect(self._update_eyes_dependent)
        return card

    def _build_weather_card(self):
        card, layout = self._card("settings_section_weather")

        layout.addWidget(self._caption("setting_city"))
        self.city_edit = QLineEdit()
        self._bind(self.city_edit.setPlaceholderText, "setting_city_placeholder")
        layout.addWidget(self.city_edit)

        layout.addWidget(self._caption("setting_timezone"))
        self.tz_combo = QComboBox()
        self.tz_combo.setEditable(True)
        self.tz_combo.setInsertPolicy(QComboBox.NoInsert)
        try:
            zones = sorted(available_timezones())
        except Exception:
            zones = []
        self.tz_combo.addItems(zones or list(FALLBACK_TIMEZONES))
        layout.addWidget(self.tz_combo)
        layout.addWidget(self._hint("setting_timezone_hint"))
        return card

    def _build_gemini_card(self):
        card, layout = self._card("settings_section_gemini")

        layout.addWidget(self._caption("gemini_key_label"))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.key_edit = QLineEdit()
        self.key_edit.setEchoMode(QLineEdit.Password)
        self._bind(self.key_edit.setPlaceholderText, "gemini_key_placeholder")
        self.key_toggle = QPushButton()
        self.key_toggle.setCheckable(True)
        self.key_toggle.setCursor(Qt.PointingHandCursor)
        self.key_toggle.setFixedWidth(110)
        self.key_toggle.toggled.connect(self._toggle_key_visibility)
        row.addWidget(self.key_edit, 1)
        row.addWidget(self.key_toggle)
        layout.addLayout(row)

        help_btn = self._button("gemini_howto_title")
        help_btn.clicked.connect(self._show_api_help)
        layout.addWidget(help_btn, 0, Qt.AlignLeft)
        return card

    def _build_updates_card(self):
        card, layout = self._card("settings_section_updates")

        self.chk_updates = self._check("setting_check_updates")
        layout.addWidget(self.chk_updates)
        layout.addWidget(self._hint("setting_check_updates_desc"))

        row = QHBoxLayout()
        row.setSpacing(8)
        self.update_check_btn = self._button("update_check_now")
        self.update_check_btn.clicked.connect(self._check_updates_now)
        self.update_download_btn = self._button("update_download", "Primary")
        self.update_download_btn.clicked.connect(self._open_update_page)
        self.update_download_btn.hide()  # widoczny dopiero po wykryciu nowej wersji
        row.addWidget(self.update_check_btn)
        row.addWidget(self.update_download_btn)
        row.addStretch(1)
        layout.addLayout(row)

        self.update_status = self._hint(None)
        layout.addWidget(self.update_status)
        return card

    def _build_data_card(self):
        card, layout = self._card("settings_section_export")

        row = QHBoxLayout()
        row.setSpacing(8)
        export_btn = self._button("setting_export")
        export_btn.clicked.connect(self._export_settings)
        import_btn = self._button("setting_import")
        import_btn.clicked.connect(self._import_settings)
        row.addWidget(export_btn)
        row.addWidget(import_btn)
        row.addStretch(1)
        layout.addLayout(row)

        layout.addWidget(self._hint("export_desc"))
        layout.addWidget(self._hint("import_desc"))
        layout.addWidget(self._hint("export_key_note"))
        return card

    def _build_system_card(self):
        card, layout = self._card("settings_section_system")

        self.chk_autostart = self._check("setting_autostart")
        if winreg is None:
            self.chk_autostart.setEnabled(False)
            self._bind(self.chk_autostart.setToolTip, "autostart_unavailable")
        layout.addWidget(self.chk_autostart)
        layout.addWidget(self._hint("setting_autostart_desc"))

        layout.addSpacing(6)
        layout.addWidget(self._hint("setting_uninstall_desc"))
        uninstall = self._button("setting_uninstall", "Danger")
        uninstall.clicked.connect(self._uninstall)
        layout.addWidget(uninstall, 0, Qt.AlignLeft)
        return card

    # ------------------------------------------------------------ dane
    def _load_values(self):
        """Wypełnia kontrolki z self.cfg (bez wywoływania podglądów)."""
        previous = self._loading
        self._loading = True
        try:
            cfg = self.cfg

            # język (najpierw, żeby teksty w pozostałych polach były już poprawne)
            self._lang = self._lang_from(cfg)
            self.language_combo.setCurrentIndex(max(0, self.language_combo.findData(self._lang)))

            self.expand_combo.setCurrentIndex(
                max(0, self.expand_combo.findData(cfg.get("expand_mode", "hover")))
            )

            position = cfg["bar_position"]
            index = self.position_combo.findData(position)
            if index < 0:  # np. stare "bottom-left" z config.json
                label_key = POSITION_KEYS.get(position)
                self.position_combo.addItem(self._tr(label_key) if label_key else position, position)
                index = self.position_combo.count() - 1
            self.position_combo.setCurrentIndex(index)
            self.shape_combo.setCurrentIndex(
                max(0, self.shape_combo.findData(cfg.get("bar_shape", "island")))
            )
            self.off_x.set_value(cfg["offset_x"])
            self.off_y.set_value(cfg["offset_y"])

            for field in SIZE_KEYS:
                self.size_controls[field].set_limits(*self._size_limits(field))
            self._refresh_min_note()
            for field in SIZE_KEYS:
                self.size_controls[field].set_value(cfg[field])
            self._write_sizes(self._consistent_sizes(self._read_sizes()))

            self.chk_gaming.setChecked(bool(cfg.get("gaming_mode", False)))
            self.chk_fullscreen.setChecked(
                bool(cfg.get("fullscreen_hide", False)) and not self.chk_gaming.isChecked()
            )
            for name, check in self.gaming_stat_checks.items():
                check.setChecked(bool(cfg.get(f"gaming_show_{name}", True)))
            self._update_gaming_dependent()
            self.chk_notifications.setChecked(bool(cfg.get("notifications_enabled", True)))
            self.chk_popup.setChecked(bool(cfg.get("volume_brightness_popup", True)))

            self.chk_animated.setChecked(cfg["animated_eyes"])
            self.chk_notes.setChecked(cfg["eyes_to_notes"])
            self.chk_lyrics.setChecked(cfg["show_lyrics"])
            for key, check in self.module_checks.items():
                check.setChecked(cfg["modules"].get(key, False))
            self._update_eyes_dependent()

            self.city_edit.setText(cfg["weather_city"])
            self.tz_combo.setCurrentText(cfg["timezone"])

            self.key_edit.setText(cfg["gemini_api_key"])
            self.chk_updates.setChecked(bool(cfg.get("check_updates", True)))
            # stan autostartu bierzemy z rejestru - to on jest prawdą
            self.chk_autostart.setChecked(is_autostart_enabled() if winreg else cfg["autostart"])

            self._retranslate()
        finally:
            self._loading = previous

    # ------------------------------------------------------------ akcje
    def _on_language_changed(self, *_):
        if self._loading:
            return
        code = self.language_combo.currentData()
        if code in SUPPORTED_LANGS and code != self._lang:
            self._lang = code
            self._retranslate()

    def _update_eyes_dependent(self, *_):
        enabled = self.module_checks["eyes"].isChecked()
        self.chk_animated.setEnabled(enabled)
        self.chk_notes.setEnabled(enabled)

    # --- tryb gamingowy / pełny ekran (wzajemne wykluczanie)
    def _update_gaming_dependent(self):
        """Przełączniki FPS / CPS / TPS / GPU / RAM mają sens tylko przy trybie gamingowym."""
        enabled = self.chk_gaming.isChecked()
        for check in self.gaming_stat_checks.values():
            check.setEnabled(enabled)

    @staticmethod
    def _set_checked_silently(check, value):
        check.blockSignals(True)
        check.setChecked(value)
        check.blockSignals(False)

    def _on_gaming_toggled(self, checked):
        self._update_gaming_dependent()
        if checked and self.chk_fullscreen.isChecked():
            self._set_checked_silently(self.chk_fullscreen, False)

    def _on_fullscreen_toggled(self, checked):
        if checked and self.chk_gaming.isChecked():
            self._set_checked_silently(self.chk_gaming, False)
            self._update_gaming_dependent()

    def sync_mode_toggles(self, gaming_mode, fullscreen_hide):
        """Wywoływane przez main.py, gdy tryb gamingowy / ukrywanie w pełnym ekranie
        zmieniono poza oknem (menu paska) - przełączniki w oknie nadążają za nimi."""
        gaming = bool(gaming_mode)
        fullscreen = bool(fullscreen_hide) and not gaming
        self._set_checked_silently(self.chk_gaming, gaming)
        self._set_checked_silently(self.chk_fullscreen, fullscreen)
        self._update_gaming_dependent()

    # --- kształt paska (podgląd na żywo)
    def _update_shape_desc(self):
        shape = self.shape_combo.currentData()
        keys = SHAPE_KEYS.get(shape)
        self.shape_desc.setText(self._tr(keys[1]) if keys else "")

    def _on_shape_changed(self, *_):
        self._update_shape_desc()
        self._emit_shape()

    def _emit_preview(self, *_):
        if self._loading:
            return
        self.preview_changed.emit(
            self.position_combo.currentData(), self.off_x.value(), self.off_y.value()
        )

    def _emit_shape(self, *_):
        if self._loading:
            return
        shape = self.shape_combo.currentData()
        if shape in SHAPES:
            self.shape_changed.emit(shape)

    def _reset_offsets(self):
        self.off_x.set_value(0)
        self.off_y.set_value(0)

    # --- rozmiary paska na żywo
    def _read_sizes(self):
        return tuple(self.size_controls[field].value() for field in SIZE_KEYS)

    def _write_sizes(self, sizes):
        """Ustawia suwaki rozmiarów bez wywoływania sygnałów podglądu."""
        previous = self._syncing
        self._syncing = True
        try:
            for field, value in zip(SIZE_KEYS, sizes):
                self.size_controls[field].set_value(value)
        finally:
            self._syncing = previous

    @staticmethod
    def _consistent_sizes(sizes):
        """Rozwinięty pasek nie może być węższy niż zwinięty (jak w config.py)."""
        collapsed_w, collapsed_h, expanded_w = sizes
        return (collapsed_w, collapsed_h, max(expanded_w, collapsed_w))

    def _emit_size_preview(self, field, sizes):
        collapsed_w, collapsed_h, expanded_w = sizes
        if field in COLLAPSED_KEYS:
            self.collapsed_size_changed.emit(collapsed_w, collapsed_h)
        else:
            self.expanded_size_changed.emit(expanded_w)

    def _on_size_changed(self, field):
        """Każdy ruch suwaka od razu przekazuje odpowiedni rozmiar do main.py."""
        if self._loading or self._syncing:
            return
        sizes = self._read_sizes()
        fixed = self._consistent_sizes(sizes)
        if fixed != sizes:
            self._write_sizes(fixed)
        self._emit_size_preview(field, fixed)

    def _reset_sizes(self):
        """Przywraca domyślne rozmiary (= bezpieczne minima), przycięte do limitów
        zmierzonych przez pasek."""
        self._write_sizes(tuple(config.DEFAULT_CONFIG[field] for field in SIZE_KEYS))
        sizes = self._consistent_sizes(self._read_sizes())
        self._write_sizes(sizes)
        if not self._loading:
            self.collapsed_size_changed.emit(sizes[0], sizes[1])
            self.expanded_size_changed.emit(sizes[2])

    # --- klucz API
    def _refresh_key_toggle_text(self):
        visible = self.key_toggle.isChecked()
        self.key_toggle.setText(self._tr("gemini_key_hide" if visible else "gemini_key_show"))

    def _toggle_key_visibility(self, visible):
        self.key_edit.setEchoMode(QLineEdit.Normal if visible else QLineEdit.Password)
        self._refresh_key_toggle_text()

    def _show_api_help(self):
        ApiKeyHelpDialog(self._lang, self).exec()

    # --- eksport / import
    def _export_settings(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            self._tr("export_dialog_title"),
            str(Path.home() / EXPORT_DEFAULT_NAME),
            self._tr("file_filter_json"),
        )
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".json"
        if config.export_config(path):
            QMessageBox.information(self, self._tr("export_dialog_title"), self._tr("export_success"))
        else:
            QMessageBox.warning(self, self._tr("export_dialog_title"), self._tr("export_error"))

    def _import_settings(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            self._tr("import_dialog_title"),
            str(Path.home()),
            self._tr("file_filter_json"),
        )
        if not path:
            return
        if not config.import_config(path):
            QMessageBox.warning(
                self,
                self._tr("import_dialog_title"),
                f"{self._tr('import_error')}\n{self._tr('import_invalid_file')}",
            )
            return

        # import zapisał już config.json: odświeżamy okno, a main.py przeładowuje
        # konfigurację (rozmiary, pozycja i kształt) po sygnale saved
        self.cfg = config.load_config(force_reload=True)
        self._load_values()
        self.saved.emit()
        self.refresh_size_limits()  # pasek mógł się przebudować (inne zakładki -> inne minima)
        QMessageBox.information(self, self._tr("import_dialog_title"), self._tr("import_success"))

    # ------------------------------------------------------------ aktualizacje
    def _check_updates_now(self):
        """Przycisk „Sprawdź teraz": uruchamia wątek i pokazuje wynik w karcie."""
        if self._checker is not None and self._checker.isRunning():
            return
        self.update_download_btn.hide()
        self.update_status.setText(self._tr("update_checking"))
        self.update_check_btn.setEnabled(False)

        checker = UpdateChecker(self)
        checker.update_available.connect(self._on_update_available)
        checker.up_to_date.connect(self._on_up_to_date)
        checker.check_failed.connect(self._on_update_failed)
        checker.finished.connect(self._on_checker_finished)
        self._checker = checker
        checker.start()

    def _on_update_available(self, version, url, _notes):
        self._update_url = url or RELEASES_URL
        self.update_status.setText(self._tr("update_available", version=version))
        self.update_download_btn.show()

    def _on_up_to_date(self, _version):
        self.update_status.setText(self._tr("update_up_to_date"))

    def _on_update_failed(self, error_key):
        self.update_status.setText(self._tr(error_key))

    def _on_checker_finished(self):
        checker = self.sender()
        if checker is self._checker:
            self._checker = None
        self.update_check_btn.setEnabled(True)
        if checker is not None:
            checker.deleteLater()

    def _open_update_page(self):
        QDesktopServices.openUrl(QUrl(self._update_url))

    def _release_checker(self):
        """Okno się zamyka: działający wątek dokańcza zapytanie w tle (bez
        podpięcia do okna), a Qt nie niszczy go w trakcie pracy."""
        checker = self._checker
        self._checker = None
        if checker is None:
            return
        for signal in (
            checker.update_available,
            checker.up_to_date,
            checker.check_failed,
            checker.finished,
        ):
            try:
                signal.disconnect()
            except (RuntimeError, TypeError):
                pass
        if checker.isRunning():
            checker.setParent(None)
            _ORPHANED_CHECKERS.add(checker)

            def _cleanup(c=checker):
                _ORPHANED_CHECKERS.discard(c)
                c.deleteLater()

            checker.finished.connect(_cleanup)
        else:
            checker.deleteLater()

    def done(self, result):
        # po „Anuluj" DynamicBar sam przywraca zapisany rozmiar, pozycję i kształt
        # (czyści podgląd w _on_settings_closed), więc nie trzeba ich tu cofać
        self._release_checker()
        super().done(result)

    # ------------------------------------------------------------ zapis
    def _save(self):
        timezone = self.tz_combo.currentText().strip()
        if timezone:
            try:
                ZoneInfo(timezone)
            except Exception:
                QMessageBox.warning(
                    self,
                    self._tr("timezone_invalid_title"),
                    self._tr("timezone_invalid_text", timezone=timezone),
                )
                return

        cfg = config.load_config(force_reload=True)
        cfg["language"] = self.language_combo.currentData() or self._lang
        cfg["expand_mode"] = self.expand_combo.currentData()
        cfg["expand_trigger"] = cfg["expand_mode"]  # stary klucz trzymamy zgodny z nowym
        cfg["bar_position"] = self.position_combo.currentData()
        cfg["bar_shape"] = self.shape_combo.currentData() or "island"
        cfg["offset_x"] = self.off_x.value()
        cfg["offset_y"] = self.off_y.value()
        for field, value in zip(SIZE_KEYS, self._consistent_sizes(self._read_sizes())):
            cfg[field] = value
        gaming = self.chk_gaming.isChecked()
        cfg["gaming_mode"] = gaming
        cfg["fullscreen_hide"] = self.chk_fullscreen.isChecked() and not gaming
        for name, check in self.gaming_stat_checks.items():
            cfg[f"gaming_show_{name}"] = check.isChecked()
        cfg["notifications_enabled"] = self.chk_notifications.isChecked()
        cfg["volume_brightness_popup"] = self.chk_popup.isChecked()
        cfg["animated_eyes"] = self.chk_animated.isChecked()
        cfg["eyes_to_notes"] = self.chk_notes.isChecked()
        cfg["show_lyrics"] = self.chk_lyrics.isChecked()
        cfg["weather_city"] = self.city_edit.text().strip()
        cfg["timezone"] = timezone
        cfg["gemini_api_key"] = self.key_edit.text().strip()
        cfg["check_updates"] = self.chk_updates.isChecked()
        for key, check in self.module_checks.items():
            cfg["modules"][key] = check.isChecked()

        if winreg is not None:
            want = self.chk_autostart.isChecked()
            if want != is_autostart_enabled() and not set_autostart(want):
                QMessageBox.warning(
                    self,
                    self._tr("setting_autostart"),
                    self._tr("autostart_error"),
                )
            cfg["autostart"] = is_autostart_enabled()
        else:
            cfg["autostart"] = False

        if not config.save_config(cfg):
            QMessageBox.critical(
                self,
                self._tr("settings_save_error"),
                f"{config.get_config_path()}",
            )
            return

        self.saved.emit()
        self.accept()

    def _uninstall(self):
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle(self._tr("uninstall_confirm_title"))
        box.setText(self._tr("uninstall_confirm_text"))
        box.setInformativeText(self._tr("uninstall_confirm_info"))
        clear_check = QCheckBox(self._tr("uninstall_clear_settings"))
        box.setCheckBox(clear_check)
        confirm = box.addButton(self._tr("uninstall_button"), QMessageBox.DestructiveRole)
        cancel = box.addButton(self._tr("btn_cancel"), QMessageBox.RejectRole)
        box.setDefaultButton(cancel)
        box.exec()
        if box.clickedButton() is not confirm:
            return

        # main.py wyłącza obserwowanie pliku, żeby nie odtworzył config.json
        self.uninstall_started.emit()

        set_autostart(False)
        if clear_check.isChecked():
            clear_config_files()

        command = find_uninstall_command()
        launched = bool(command) and launch_detached(command)

        if not launched:
            # bezpieczny fallback: pokazujemy listę aplikacji i zamykamy program
            if sys.platform == "win32":
                QDesktopServices.openUrl(QUrl("ms-settings:appsfeatures"))
            QMessageBox.information(
                self,
                self._tr("uninstall_confirm_title"),
                self._tr("uninstall_fallback_text", app=config.APP_NAME),
            )

        QApplication.quit()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    dialog = SettingsDialog()
    dialog.show()
    sys.exit(app.exec())
