"""clipboard_manager.py - historia schowka dla DynamicBar (PySide6).

Elementy:
  * ClipEntry         - jeden wpis historii: tekst, lista plików/folderów albo obraz.
  * ClipboardHistory  - obserwuje QClipboard (sygnał dataChanged), trzyma
                        ostatnie MAX_ITEMS wpisów (najnowszy na górze) i umie
                        przywrócić wpis do schowka systemowego. Należy do
                        DynamicBar, więc przeżywa przebudowy zakładek.
  * ClipboardPanel    - zawartość zakładki „Schowek": lista (ikona + nazwa),
                        komunikat „Skopiowano!" i przycisk „Wyczyść historię".
                        Dopasowuje się do szerokości paska (skracanie nazw,
                        krótsze etykiety), a wysokość - do liczby wpisów
                        (preferred_height / sygnał height_changed).

Wszystkie napisy pochodzą z locales.py (funkcja tr -> język z config.json).

Uwagi:
  * Pliki/foldery skopiowane w Eksploratorze Windows przychodzą jako lista URL
    (CF_HDROP) - pokazujemy ich nazwy i systemowe ikony (QFileIconProvider).
  * Obrazy (np. zrzut ekranu z Win+Shift+S, „Kopiuj obraz" w przeglądarce)
    trafiają do historii z miniaturą. Gdy w schowku jest jednocześnie tekst
    (np. komórki z Excela), wygrywa tekst. Obrazów trzymamy najwyżej
    MAX_IMAGES, bo pełnowymiarowy zrzut z monitora 4K zajmuje ok. 30 MB RAM.
  * Zawartość oznaczona przez menedżery haseł jako wyłączona z monitorowania
    (ExcludeClipboardContentFromMonitorProcessing) nie trafia do historii.
  * Historia jest tylko w pamięci - nic nie jest zapisywane na dysk.
"""

import hashlib
from dataclasses import dataclass, field

from PySide6.QtCore import (
    QBuffer,
    QByteArray,
    QDir,
    QFileInfo,
    QIODevice,
    QMimeData,
    QObject,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QIcon,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileIconProvider,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QStyledItemDelegate,
    QVBoxLayout,
)

from locales import tr
from ui_adaptive import DEFAULT_WIDTH, AdaptivePanel, ElidedLabel, button_width
from widgets import BG_CARD, BORDER_SOFT, MAGENTA, MUTED, SKY, TEXT, VIOLET

MAX_ITEMS = 15
MAX_IMAGES = 5             # tyle obrazów naraz w historii (oszczędność pamięci)
MAX_IMAGE_PIXELS = 40_000_000  # większych obrazów (ponad ~8K) nie trzymamy
MAX_TEXT_CHARS = 200_000   # dłuższych tekstów nie trzymamy w historii
PREVIEW_CHARS = 400        # limit podglądu; do szerokości listy skraca go Qt
TOAST_MS = 1500            # czas wyświetlania „Skopiowano!"
ICON_SIZE = 26
MAX_VISIBLE_ROWS = 6       # powyżej tylu wpisów lista się przewija
MIN_VISIBLE_ROWS = 2       # tyle wierszy zostaje nawet na bardzo niskim pasku
LIST_CHROME = 10           # ramka 1 px + padding 4 px z góry i z dołu (PANEL_QSS)
EMPTY_MIN_HEIGHT = 72      # minimalna wysokość karty „historia jest pusta"
MAX_RETRIES = 4            # ponowienia, gdy aplikacja jeszcze „dopisuje" schowek

# Formaty, którymi menedżery haseł proszą, by nie zapisywać zawartości.
_EXCLUDE_FORMATS = (
    "ExcludeClipboardContentFromMonitorProcessing",
    'application/x-qt-windows-mime;value="ExcludeClipboardContentFromMonitorProcessing"',
)
_DROP_EFFECT_FORMAT = 'application/x-qt-windows-mime;value="Preferred DropEffect"'
_DROP_EFFECT_COPY = QByteArray(b"\x01\x00\x00\x00")

_PENDING = object()  # w schowku jest obraz, ale system jeszcze go nie udostępnił


def _image_digest(image):
    """Krótki odcisk pikseli - pozwala porównywać obrazy bez porównywania pikseli."""
    hasher = hashlib.blake2b(digest_size=16)
    hasher.update(f"{image.width()}x{image.height()}:".encode("ascii"))
    try:
        hasher.update(image.constBits())
    except (TypeError, ValueError, BufferError):
        # rzadki przypadek: wiązanie nie udostępnia bufora - zakoduj do BMP
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.WriteOnly)
        image.save(buffer, "BMP")
        hasher.update(bytes(data))
    return hasher.hexdigest()


@dataclass(frozen=True)
class ClipEntry:
    kind: str                 # "text", "files" albo "image"
    text: str = ""
    paths: tuple = ()         # ścieżki w zapisie natywnym (C:\...)
    digest: str = ""          # odcisk obrazu
    size: tuple = ()          # (szerokość, wysokość) obrazu
    image: object = field(default=None, compare=False, repr=False)  # QImage

    def display_name(self):
        if self.kind == "image":
            width, height = self.size
            return tr("clip_entry_image", width=width, height=height)
        if self.kind == "files":
            first = QFileInfo(self.paths[0]).fileName() or self.paths[0]
            extra = len(self.paths) - 1
            return f"{first}  (+{extra})" if extra > 0 else first
        flat = " ".join(self.text.split())
        if len(flat) > PREVIEW_CHARS:
            flat = flat[: PREVIEW_CHARS - 1] + "…"
        return flat

    def tooltip(self):
        if self.kind == "image":
            width, height = self.size
            return tr("clip_tooltip_image", width=width, height=height)
        if self.kind == "files":
            return "\n".join(self.paths[:20]) + ("\n…" if len(self.paths) > 20 else "")
        return self.text[:600] + ("…" if len(self.text) > 600 else "")


# --------------------------------------------------------------------------
# Historia + monitor schowka
# --------------------------------------------------------------------------
class ClipboardHistory(QObject):
    changed = Signal()  # historia się zmieniła (nowy wpis, czyszczenie)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []          # najnowszy na początku
        self._clipboard = None
        self._running = False
        self._expect = None       # wpis, który sami przed chwilą wstawiliśmy
        self._retries = 0

        # Windows potrafi zgłosić zmianę kilka razy pod rząd -> krótki debounce
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.timeout.connect(self._capture)

        self._expect_timer = QTimer(self)
        self._expect_timer.setSingleShot(True)
        self._expect_timer.setInterval(1500)
        self._expect_timer.timeout.connect(self._forget_expect)

    # ---------------------------------------------------------- cykl życia
    def start(self):
        if self._running:
            return
        self._clipboard = QGuiApplication.clipboard()
        self._clipboard.dataChanged.connect(self._schedule_capture)
        self._running = True
        self._capture()  # zapamiętaj to, co jest w schowku już teraz

    def stop(self):
        if not self._running:
            return
        self._debounce.stop()
        self._expect_timer.stop()
        try:
            self._clipboard.dataChanged.disconnect(self._schedule_capture)
        except (RuntimeError, TypeError):
            pass
        self._running = False

    # ---------------------------------------------------------- dostęp
    def items(self):
        return list(self._items)

    def clear(self):
        self._items.clear()
        self.changed.emit()

    # ---------------------------------------------------------- przechwytywanie
    def _schedule_capture(self):
        self._retries = 0
        self._debounce.start(40)

    def _forget_expect(self):
        self._expect = None

    def _retry_later(self, delay_ms):
        """Planuje ponowną próbę odczytu. False, gdy limit ponowień się wyczerpał."""
        if self._retries >= MAX_RETRIES:
            return False
        self._retries += 1
        self._debounce.start(delay_ms)
        return True

    def _capture(self):
        mime = self._clipboard.mimeData()
        # inna aplikacja może chwilowo blokować schowek -> kilka ponowień
        if (mime is None or not mime.formats()) and self._retry_later(100):
            return

        entry = self._read(mime)
        if entry is _PENDING:
            # np. Narzędzie do wycinania ogłasza obraz, zanim go wyrenderuje
            if self._retry_later(150):
                return
            entry = None
        self._retries = 0

        if entry is None:
            return
        if entry == self._expect:
            # to my przywróciliśmy wpis z listy - bez zmiany kolejności
            self._expect = None
            return
        self._push(entry)

    def _read(self, mime):
        if mime is None:
            return None
        for fmt in _EXCLUDE_FORMATS:
            if mime.hasFormat(fmt):
                return None

        if mime.hasUrls():
            paths = tuple(
                QDir.toNativeSeparators(url.toLocalFile())
                for url in mime.urls()
                if url.isLocalFile() and url.toLocalFile()
            )
            if paths:
                return ClipEntry("files", paths=paths)

        if mime.hasText():
            text = mime.text()
            if text.strip() and len(text) <= MAX_TEXT_CHARS:
                return ClipEntry("text", text=text)

        # obraz bez tekstu: zrzut ekranu (Win+Shift+S), „Kopiuj obraz" itp.
        if mime.hasImage():
            image = self._clipboard.image()
            if image.isNull():
                return _PENDING
            return self._image_entry(image)
        return None

    @staticmethod
    def _image_entry(image):
        width, height = image.width(), image.height()
        if width * height > MAX_IMAGE_PIXELS:
            return None
        # jeden format wewnętrzny: ten sam obraz odczytany ponownie ma ten sam odcisk
        if image.format() != QImage.Format_ARGB32:
            image = image.convertToFormat(QImage.Format_ARGB32)
        return ClipEntry(
            "image", digest=_image_digest(image), size=(width, height), image=image
        )

    def _push(self, entry):
        if entry in self._items:
            self._items.remove(entry)  # duplikat wędruje na górę
        self._items.insert(0, entry)

        # obrazy są ciężkie - zostaw tylko najnowsze MAX_IMAGES
        image_rows = [i for i, item in enumerate(self._items) if item.kind == "image"]
        for row in reversed(image_rows[MAX_IMAGES:]):
            del self._items[row]

        del self._items[MAX_ITEMS:]
        self.changed.emit()

    # ---------------------------------------------------------- przywracanie
    def restore(self, entry):
        """Wstawia wpis z powrotem do schowka systemowego."""
        if self._clipboard is None:
            self._clipboard = QGuiApplication.clipboard()
        self._expect = entry
        self._expect_timer.start()

        if entry.kind == "image":
            self._clipboard.setImage(entry.image)
            return

        mime = QMimeData()
        if entry.kind == "files":
            mime.setUrls([QUrl.fromLocalFile(path) for path in entry.paths])
            mime.setData(_DROP_EFFECT_FORMAT, _DROP_EFFECT_COPY)  # wklej jako kopię
        else:
            mime.setText(entry.text)
        self._clipboard.setMimeData(mime)


# --------------------------------------------------------------------------
# Panel (zakładka „Schowek")
# --------------------------------------------------------------------------
PANEL_QSS = f"""
QLabel#ClipTitle {{ color: {MUTED}; font-size: 10px; font-weight: 700; background: transparent; }}
QLabel#ClipToast {{ color: {SKY}; font-size: 12px; font-weight: 700; background: transparent; }}
QPushButton#ClipClear {{
    color: {MUTED}; background: transparent; border: 1px solid {BORDER_SOFT};
    border-radius: 11px; padding: 4px 12px; font-size: 11px;
}}
QPushButton#ClipClear:hover {{ color: #FFFFFF; border-color: {MAGENTA}; background: rgba(192, 38, 211, 0.25); }}
QPushButton#ClipClear:disabled {{ color: {BORDER_SOFT}; border-color: {BORDER_SOFT}; background: transparent; }}
QListWidget#ClipList {{
    background: {BG_CARD}; border: 1px solid {BORDER_SOFT}; border-radius: 12px;
    padding: 4px; outline: 0; color: {TEXT}; font-size: 12px;
}}
QListWidget#ClipList::item {{ padding: 3px 8px; border-radius: 8px; }}
QListWidget#ClipList::item:hover {{ background: rgba(139, 92, 246, 0.20); }}
QListWidget#ClipList::item:selected {{ background: rgba(139, 92, 246, 0.35); color: #FFFFFF; }}
QLabel#ClipEmpty {{
    background: {BG_CARD}; border: 1px solid {BORDER_SOFT}; border-radius: 12px;
    padding: 10px 14px; color: {MUTED}; font-size: 12px;
}}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER_SOFT}; border-radius: 4px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {VIOLET}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
"""


def _text_icon():
    """Mała ikona „T" dla wpisów tekstowych."""
    pixmap = QPixmap(ICON_SIZE, ICON_SIZE)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(VIOLET))
    painter.drawRoundedRect(1, 1, ICON_SIZE - 2, ICON_SIZE - 2, 6, 6)
    painter.setPen(QColor("#FFFFFF"))
    font = QFont()
    font.setPixelSize(15)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignCenter, "T")
    painter.end()
    return QIcon(pixmap)


def _image_icon(image):
    """Kwadratowa, zaokrąglona miniatura obrazu (przycięta do środka)."""
    ratio = 2  # rysujemy w podwójnej rozdzielczości - ostrzej na ekranach HiDPI
    target = ICON_SIZE * ratio
    scaled = image.scaled(
        target, target, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
    )
    x = (scaled.width() - target) // 2
    y = (scaled.height() - target) // 2
    scaled = scaled.copy(x, y, target, target)

    pixmap = QPixmap(target, target)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    rect = QRectF(1, 1, target - 2, target - 2)
    path = QPainterPath()
    path.addRoundedRect(rect, 12, 12)
    painter.setClipPath(path)
    painter.drawImage(0, 0, scaled)
    painter.setClipping(False)
    painter.setPen(QPen(QColor(BORDER_SOFT), 2))
    painter.setBrush(Qt.NoBrush)
    painter.drawPath(path)
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return QIcon(pixmap)


class _EntryDelegate(QStyledItemDelegate):
    """Wiersz zawsze mieści się w szerokości listy; długie nazwy są skracane."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if index.data(Qt.UserRole) == "files":
            # skracanie w środku zostawia widoczne rozszerzenie i licznik „(+N)"
            option.textElideMode = Qt.ElideMiddle

    def sizeHint(self, option, index):
        hint = super().sizeHint(option, index)
        return QSize(0, hint.height())  # szerokość narzuca lista, nie tekst


class _EntryList(QListWidget):
    """Lista o wysokości zależnej od liczby wpisów."""

    def ideal_height(self, max_rows=MAX_VISIBLE_ROWS):
        self.ensurePolished()
        rows = min(self.count(), max_rows)
        return sum(self.sizeHintForRow(row) for row in range(rows)) + LIST_CHROME

    def sizeHint(self):
        return QSize(super().sizeHint().width(), self.ideal_height())

    def minimumSizeHint(self):
        return QSize(0, self.ideal_height(MIN_VISIBLE_ROWS))


class ClipboardPanel(AdaptivePanel):
    def __init__(self, history, parent=None):
        super().__init__(parent)
        self.history = history
        self._icons = QFileIconProvider()
        self._icon_cache = {}
        self._text_icon = _text_icon()
        self._compact = False
        self.setStyleSheet(PANEL_QSS)

        self.title = ElidedLabel()
        self.title.setObjectName("ClipTitle")
        self.toast = QLabel("")
        self.toast.setObjectName("ClipToast")
        self.toast.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.clear_btn = QPushButton("")  # tekst ustawia _adapt() z locales
        self.clear_btn.setObjectName("ClipClear")
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.setFocusPolicy(Qt.NoFocus)
        self.clear_btn.clicked.connect(self._on_clear)

        top = QHBoxLayout()
        top.setContentsMargins(2, 0, 0, 0)
        top.setSpacing(8)
        top.addWidget(self.title, 1)  # tytuł oddaje miejsce komunikatowi i przyciskowi
        top.addWidget(self.toast)
        top.addWidget(self.clear_btn)
        self._top = top

        self.list = _EntryList()
        self.list.setObjectName("ClipList")
        self.list.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.setItemDelegate(_EntryDelegate(self.list))
        self.list.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        self.list.itemClicked.connect(self._on_item_clicked)

        self.empty = QLabel()
        self.empty.setObjectName("ClipEmpty")
        self.empty.setWordWrap(True)
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setMinimumHeight(EMPTY_MIN_HEIGHT)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addLayout(top)
        layout.addWidget(self.list)
        layout.addWidget(self.empty)
        layout.addStretch(1)  # nadmiar wysokości zostaje pod listą

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(lambda: self.toast.setText(""))

        self.history.changed.connect(self.refresh)
        self.refresh()

    def mousePressEvent(self, event):
        # kliknięcie w tło panelu nie powinno przypinać / odpinać paska
        event.accept()

    # ---------------------------------------------------------- rozmiary
    def _height_for(self, width):
        self.clear_btn.ensurePolished()
        top = self._top.sizeHint().height()
        if self.empty.isHidden():
            body = self.list.ideal_height()
        else:
            self.empty.ensurePolished()
            body = max(EMPTY_MIN_HEIGHT, self.empty.heightForWidth(width))
        return top + self.layout().spacing() + body

    def _title_text(self, key):
        count = len(self.history.items())
        return f"{tr(key).upper()}  ·  {count}/{MAX_ITEMS}"

    def _adapt(self, width):
        """Na wąskim pasku: krótszy tytuł i krótsza etykieta przycisku."""
        full_title = self._title_text("clip_title")
        self.title.ensurePolished()
        needed = (
            self.title.fontMetrics().horizontalAdvance(full_title)
            + button_width(self.clear_btn, tr("clip_clear"))
            + 2 * self._top.spacing() + 4
        )
        self._compact = needed > width
        self.clear_btn.setText(tr("clip_clear_short" if self._compact else "clip_clear"))
        self.clear_btn.setToolTip(tr("clip_clear") if self._compact else "")
        self.title.set_full_text(
            self._title_text("tab_clipboard") if self._compact else full_title
        )

    # ---------------------------------------------------------- lista
    def _icon_for(self, entry):
        if entry.kind == "text":
            return self._text_icon
        if entry.kind == "image":
            key = ("image", entry.digest)
            source = entry.image
        else:
            key = entry.paths[0]
            source = None
        icon = self._icon_cache.get(key)
        if icon is None:
            if entry.kind == "image":
                icon = _image_icon(source)
            else:
                icon = self._icons.icon(QFileInfo(key))
            self._icon_cache[key] = icon
            if len(self._icon_cache) > 64:  # nie rośnij bez końca
                self._icon_cache.pop(next(iter(self._icon_cache)))
        return icon

    def refresh(self):
        """Odbudowuje listę i wszystkie teksty (także po zmianie języka)."""
        entries = self.history.items()
        self.list.clear()
        for entry in entries:
            item = QListWidgetItem(self._icon_for(entry), entry.display_name())
            item.setData(Qt.UserRole, entry.kind)
            item.setToolTip(entry.tooltip())
            self.list.addItem(item)
        self.empty.setText(tr("clip_empty_hint"))
        self.empty.setVisible(not entries)
        self.list.setVisible(bool(entries))
        self.clear_btn.setEnabled(bool(entries))
        self._adapt(self.width() if self.testAttribute(Qt.WA_Resized) else DEFAULT_WIDTH)
        self.list.updateGeometry()
        self.refresh_height()

    def retranslate_ui(self):
        """Wywołaj po zmianie języka, jeśli panel nie jest budowany od nowa."""
        self.refresh()

    # ---------------------------------------------------------- akcje
    def _show_toast(self, text):
        self.toast.setText(text)
        self._toast_timer.start(TOAST_MS)

    def _on_item_clicked(self, item):
        entries = self.history.items()
        row = self.list.row(item)
        if not (0 <= row < len(entries)):
            return
        entry = entries[row]
        if entry.kind == "files" and not any(QFileInfo(p).exists() for p in entry.paths):
            self._show_toast(tr("clip_file_missing"))
            return
        self.history.restore(entry)
        self._show_toast(tr("clip_copied"))
        self.list.clearSelection()

    def _on_clear(self):
        self.history.clear()
        self._show_toast(tr("clip_toast_cleared"))