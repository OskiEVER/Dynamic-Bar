"""Widżety paska DynamicBar: oczka, zegar z datą i pogoda (Open-Meteo).

Moduł jest niezależny od main.py (nie importuje go), dzięki czemu main.py
może bezpiecznie importować stąd paletę kolorów i widżety.

Zawartość:
  * EyesWidget     - animowane cyfrowe oczka (mruganie, zerkanie, śledzenie kursora)
                     oraz skaczące nutki, gdy gra muzyka
  * ClockCard      - zegar i data na żywo dla wybranej strefy czasowej
  * WeatherService - pobieranie pogody z Open-Meteo w tle (bez klucza API)
  * WeatherIcon    - ikona pogody rysowana wektorowo (bez czcionek emoji)
  * WeatherBadge   - mały widżet (ikona + temperatura) do zwiniętej pigułki
  * WeatherCard    - większa karta pogody do zakładki "Pogoda"
  * GamingHud      - wskaźniki trybu gamingowego (FPS, CPS, TPS, GPU, RAM)
  * FitLabel       - jednoliniowa etykieta, która dopasowuje się do szerokości
                     (najpierw zmniejsza czcionkę, potem skraca tekst "…")

Układ: karty (zegar, pogoda) i HUD gamingowy dopasowują się do zmiennej szerokości
paska - czcionki i kafelki się zmniejszają, a w ostateczności teksty są skracane,
więc nic nie wychodzi poza obszar widżetu. Wysokość kart wynika wyłącznie z
zawartości (stałe wysokości linii), dlatego pasek o dynamicznej wysokości może ją
bezpiecznie pobrać z sizeHint() / minimumSizeHint().

Teksty pochodzą z locales.py (język z config.json -> "language").
"""

import json
import math
import random
import time
import urllib.parse
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

from PySide6.QtCore import (
    QEvent,
    QObject,
    QPointF,
    QRectF,
    QRunnable,
    QSize,
    Qt,
    QThreadPool,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
    QTransform,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from config import get_setting
from locales import DEFAULT_LANG, SUPPORTED_LANGS, t

# --------------------------------------------------------------------------
# Paleta (współdzielona z main.py)
# --------------------------------------------------------------------------
BG_DEEP = "#0B0B0F"
BG_CARD = "#16161E"
BORDER_SOFT = "#262634"
VIOLET = "#8B5CF6"
MAGENTA = "#C026D3"
SKY = "#38BDF8"
TEXT = "#E7E7EE"
MUTED = "#8A8AA0"

CARD_QSS = (
    f"QFrame#Card {{ background: {BG_CARD}; border: 1px solid {BORDER_SOFT};"
    f" border-radius: 14px; }}"
)


def lerp(a, b, t):
    return a + (b - a) * t


def clamp(value, low, high):
    return max(low, min(high, value))


def current_language():
    """Język interfejsu z config.json ("pl" / "en"); pusty lub nieznany -> domyślny."""
    try:
        lang = str(get_setting("language", "") or "").strip().lower()
    except Exception:  # config jeszcze niegotowy / uszkodzony
        lang = ""
    return lang if lang in SUPPORTED_LANGS else DEFAULT_LANG


# --------------------------------------------------------------------------
# Pomocnicze funkcje czasu
# --------------------------------------------------------------------------
def make_timezone(name):
    """Zwraca ZoneInfo albo None (brak tzdata / zła nazwa -> czas lokalny)."""
    try:
        return ZoneInfo(name)
    except Exception:
        return None


def format_time(dt, use_24h=True, seconds=False):
    if use_24h:
        return dt.strftime("%H:%M:%S" if seconds else "%H:%M")
    hour = dt.hour % 12 or 12
    suffix = "AM" if dt.hour < 12 else "PM"
    text = f"{hour}:{dt.minute:02d}"
    if seconds:
        text += f":{dt.second:02d}"
    return f"{text} {suffix}"


def format_date(dt, lang=None):
    """Pełna data (dzień tygodnia, dzień, miesiąc, rok) w wybranym języku."""
    lang = lang or current_language()
    return t(
        "clock_date_long",
        lang,
        weekday=t(f"weekday_{dt.weekday() + 1}", lang),
        day=dt.day,
        month=t(f"month_{dt.month}", lang),
        year=dt.year,
    )


def format_date_pl(dt):
    """Zachowane dla zgodności wstecznej."""
    return format_date(dt, "pl")


def format_utc_offset(dt):
    offset = dt.utcoffset() if dt.tzinfo else dt.astimezone().utcoffset()
    if offset is None:
        return ""
    minutes = int(offset.total_seconds() // 60)
    sign = "+" if minutes >= 0 else "-"
    minutes = abs(minutes)
    return f"UTC{sign}{minutes // 60:02d}:{minutes % 60:02d}"


# --------------------------------------------------------------------------
# Etykieta dopasowująca się do szerokości
# --------------------------------------------------------------------------
class FitLabel(QLabel):
    """Jednoliniowa etykieta, która nigdy nie rozpycha układu i nie jest ucinana:

      1. gdy brakuje miejsca, zmniejsza czcionkę (od `max_px` do `min_px`),
      2. dopiero gdy to nie wystarcza, skraca tekst wielokropkiem (a pełny tekst
         trafia do podpowiedzi).

    Wysokość jest stała (liczona dla `max_px`), więc zmiana rozmiaru czcionki nie
    "skacze" układem, a wysokość kart da się policzyć z góry.
    """

    def __init__(self, text="", max_px=14, min_px=9, weight=QFont.Normal, color=TEXT, parent=None):
        super().__init__(parent)
        self._full = ""
        self._max_px = int(max_px)
        self._min_px = min(int(min_px), self._max_px)
        self._weight = weight
        self._px = self._max_px
        self.setStyleSheet(f"color: {color}; background: transparent;")
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setMinimumWidth(0)
        self.setFixedHeight(QFontMetrics(self._font_for(self._max_px)).height() + 1)
        self.set_full_text(text)

    def _font_for(self, pixels):
        font = QFont(self.font())
        font.setPixelSize(int(pixels))
        font.setWeight(self._weight)
        return font

    def full_text(self):
        return self._full

    def set_full_text(self, text):
        text = str(text or "").replace("\n", " ")
        if text == self._full and self.text():
            return
        self._full = text
        self._refit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refit()

    def _refit(self):
        available = max(1, self.contentsRect().width())
        text = self._full
        chosen = self._min_px
        for pixels in range(self._max_px, self._min_px - 1, -1):
            if QFontMetrics(self._font_for(pixels)).horizontalAdvance(text) <= available:
                chosen = pixels
                break
        font = self._font_for(chosen)
        if chosen != self._px or self.font().pixelSize() != chosen:
            self._px = chosen
            self.setFont(font)
        shown = QFontMetrics(font).elidedText(text, Qt.ElideRight, available)
        if shown != self.text():
            self.setText(shown)
        # podpowiedź tylko, gdy tekst został skrócony - inaczej przepuszczamy
        # podpowiedź rodzica (np. "Kliknij, aby odświeżyć")
        self.setToolTip(text if shown != text else "")


# --------------------------------------------------------------------------
# 1. Oczka
# --------------------------------------------------------------------------
def _build_note_path():
    """Ósemka (♪) w układzie współrzędnych o środku w (0, 0), wysokość ok. 16 px."""
    head = QPainterPath()
    head.addEllipse(QPointF(0.0, 0.0), 3.8, 2.9)
    transform = QTransform()
    transform.translate(-2.4, 5.2)
    transform.rotate(-22)
    head = transform.map(head)

    stem = QPainterPath()
    stem.addRoundedRect(QRectF(0.7, -7.8, 1.6, 13.0), 0.8, 0.8)

    flag = QPainterPath()
    flag.moveTo(1.9, -7.8)
    flag.cubicTo(2.2, -4.2, 7.0, -4.6, 6.0, 0.6)
    flag.cubicTo(5.6, -2.6, 3.6, -3.2, 1.9, -3.6)
    flag.closeSubpath()

    return head.united(stem).united(flag)


class EyesWidget(QWidget):
    """Dwoje świecących oczu: delikatne mruganie co kilka sekund, od czasu do
    czasu zerknięcie na bok, a gdy kursor jest blisko - patrzą w jego stronę.

    Gdy gra muzyka (set_music_playing(True)) i w configu włączone jest
    "eyes_to_notes", oczka płynnie przechodzą w fioletowo-niebieskie, lekko
    podskakujące nutki. Po zatrzymaniu muzyki nutki wracają do postaci oczek.

    Wyłączanie: config["modules"]["eyes"] = false ukrywa oczka,
    config["animated_eyes"] = false zostawia je statyczne.
    """

    EYE_W = 12.0
    EYE_H = 17.0
    GAP = 11.0
    BLINK_DURATION = 0.17  # sekundy
    FOLLOW_RADIUS = 650.0  # px - w tym promieniu oczy śledzą kursor (było 260, teraz 2,5x więcej)
    GLOW_RADIUS = 15.0

    NOTE_MORPH_SPEED = 7.0  # im więcej, tym szybsza przemiana oczek <-> nutki
    NOTE_HOP_HZ = 1.7  # podskoki nutki na sekundę
    NOTE_HOP_HEIGHT = 3.2  # px
    SETTINGS_POLL = 1.0  # s - jak często sprawdzać "eyes_to_notes" podczas muzyki

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(58, 30)
        self._animated = True
        self._look = QPointF(0, 0)
        self._idle_target = QPointF(0, 0)
        self._open = 1.0
        self._blink_start = None
        self._double_blink = False

        # nutki
        self._music_playing = False
        self._notes_enabled = bool(get_setting("eyes_to_notes", True))
        self._note_mix = 0.0  # 0 = oczka, 1 = nutki
        self._note_clock = 0.0
        self._next_settings_poll = 0.0
        self._note_path = _build_note_path()

        now = time.monotonic()
        self._last = now
        self._next_blink = now + random.uniform(2.0, 4.0)
        self._next_glance = now + random.uniform(1.5, 3.5)
        self._glance_end = 0.0

        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._step)
        self._apply_tooltip()

    # --- sterowanie ---
    def set_animated(self, animated):
        self._animated = bool(animated)
        if not self._animated:
            self._look = QPointF(0, 0)
            self._idle_target = QPointF(0, 0)
            self._open = 1.0
            self._blink_start = None
            self._glance_end = 0.0
        else:
            self._last = time.monotonic()
        self._sync_timer()
        self.update()

    def set_music_playing(self, playing):
        """Wywołuj przy zmianie stanu odtwarzacza (True = gra, False = pauza/stop)."""
        playing = bool(playing)
        if playing:
            self.refresh_settings()
        if playing != self._music_playing:
            self._music_playing = playing
        self._apply_tooltip()
        self._sync_timer()
        self.update()

    def refresh_settings(self):
        """Ponownie czyta opcję "eyes_to_notes" z config.json."""
        self._notes_enabled = bool(get_setting("eyes_to_notes", True))
        self._apply_tooltip()

    def _wants_notes(self):
        return self._music_playing and self._notes_enabled

    def _apply_tooltip(self):
        """Podpowiedź (i nazwa dla czytników ekranu) w języku aplikacji."""
        key = "eyes_state_notes" if self._wants_notes() else "eyes_state_idle"
        text = t(key, current_language())
        if text != self.toolTip():
            self.setToolTip(text)
            self.setAccessibleName(text)

    def _needs_timer(self):
        return self.isVisible() and (
            self._animated or self._music_playing or self._note_mix > 0.0
        )

    def _sync_timer(self):
        if self._needs_timer():
            if not self._timer.isActive():
                self._last = time.monotonic()
                self._timer.start()
        else:
            self._timer.stop()

    def showEvent(self, event):
        super().showEvent(event)
        self._last = time.monotonic()
        self.refresh_settings()
        self._sync_timer()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._timer.stop()

    # --- logika animacji ---
    def _eye_center(self, index):
        total = self.EYE_W * 2 + self.GAP
        left = (self.width() - total) / 2
        return QPointF(
            left + self.EYE_W / 2 + index * (self.EYE_W + self.GAP),
            self.height() / 2,
        )

    def _update_eyes(self, now, dt):
        """Zwraca (nowe spojrzenie, nowe otwarcie powiek)."""
        # -- dokąd patrzeć --
        cursor = QPointF(QCursor.pos())
        center = QPointF(self.mapToGlobal(self.rect().center()))
        dx, dy = cursor.x() - center.x(), cursor.y() - center.y()
        dist = math.hypot(dx, dy)

        if dist < self.FOLLOW_RADIUS:
            self._glance_end = 0.0
            self._idle_target = QPointF(0, 0)
            if dist > 0.5:
                strength = clamp(dist / 90.0, 0.0, 1.0)
                target = QPointF(dx / dist * strength, dy / dist * strength)
            else:
                target = QPointF(0, 0)
        else:
            if self._glance_end and now >= self._glance_end:
                # koniec zerknięcia - wracamy na środek
                self._glance_end = 0.0
                self._idle_target = QPointF(0, 0)
            elif not self._glance_end and now >= self._next_glance:
                direction = random.choice((-1.0, 1.0))
                self._idle_target = QPointF(direction, random.uniform(-0.3, 0.2))
                self._glance_end = now + random.uniform(0.7, 1.3)
                self._next_glance = self._glance_end + random.uniform(2.5, 6.0)
            target = self._idle_target

        k = 1.0 - math.exp(-dt * 12.0)
        new_look = QPointF(
            self._look.x() + (target.x() - self._look.x()) * k,
            self._look.y() + (target.y() - self._look.y()) * k,
        )

        # -- mruganie --
        new_open = 1.0
        if self._blink_start is None and now >= self._next_blink:
            self._blink_start = now
            self._next_blink = now + random.uniform(2.8, 6.0)
            self._double_blink = random.random() < 0.15
        if self._blink_start is not None:
            phase = (now - self._blink_start) / self.BLINK_DURATION
            if phase >= 1.0:
                if self._double_blink:
                    self._double_blink = False
                    self._blink_start = now
                    phase = 0.0
                else:
                    self._blink_start = None
                    phase = None
            if phase is not None:
                new_open = 1.0 - 0.93 * math.sin(math.pi * phase)

        return new_look, new_open

    def _step(self):
        now = time.monotonic()
        dt = min(0.1, now - self._last)
        self._last = now

        # opcja "eyes_to_notes" może się zmienić w trakcie muzyki
        if self._music_playing and now >= self._next_settings_poll:
            self._next_settings_poll = now + self.SETTINGS_POLL
            self.refresh_settings()

        if self._animated:
            new_look, new_open = self._update_eyes(now, dt)
        else:
            new_look, new_open = QPointF(0, 0), 1.0

        # -- przemiana oczka <-> nutka --
        target_mix = 1.0 if self._wants_notes() else 0.0
        new_mix = self._note_mix
        if new_mix != target_mix:
            new_mix += (target_mix - new_mix) * (1.0 - math.exp(-dt * self.NOTE_MORPH_SPEED))
            if abs(target_mix - new_mix) < 0.004:
                new_mix = target_mix
        if new_mix > 0.0:
            self._note_clock += dt
        else:
            self._note_clock = 0.0  # każda piosenka zaczyna skoki od początku

        moved = (
            abs(new_look.x() - self._look.x()) > 0.002
            or abs(new_look.y() - self._look.y()) > 0.002
        )
        changed = (
            moved
            or new_open != self._open
            or new_mix != self._note_mix
            or new_mix > 0.0
        )
        self._look = new_look
        self._open = new_open
        self._note_mix = new_mix

        if changed:
            self.update()

        if not self._needs_timer():
            self._timer.stop()

    # --- rysowanie ---
    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        mix = self._note_mix
        eased = mix * mix * (3.0 - 2.0 * mix)  # smoothstep - miękki start i koniec

        if eased < 0.999:
            self._paint_eyes(painter, 1.0 - eased, eased)
        if eased > 0.001:
            self._paint_notes(painter, eased)

    def _paint_eyes(self, painter, alpha, morph):
        """Oczka; `morph` (0..1) zwęża je i wygasza, gdy przechodzą w nutki."""
        painter.save()
        painter.setOpacity(alpha)

        openness = self._open
        squish = 1.0 + 0.10 * (1.0 - openness)  # przy mrugnięciu oko lekko się rozszerza
        shrink_w = 1.0 - 0.55 * morph
        shrink_h = 1.0 - 0.35 * morph
        look_x = self._look.x() * (1.0 - morph)
        look_y = self._look.y() * (1.0 - morph)

        for index in range(2):
            c = self._eye_center(index)
            c = QPointF(c.x() + look_x * 2.6, c.y() + look_y * 1.8)
            w = self.EYE_W * squish * shrink_w
            h = max(1.6, self.EYE_H * openness * shrink_h)
            rect = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)

            # subtelna poświata
            glow_r = self.GLOW_RADIUS
            glow = QRadialGradient(c, glow_r)
            glow.setColorAt(0.0, QColor(139, 92, 246, 95))
            glow.setColorAt(0.5, QColor(56, 189, 248, 38))
            glow.setColorAt(1.0, QColor(56, 189, 248, 0))
            painter.setPen(Qt.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(c, glow_r, glow_r * (0.6 + 0.4 * openness))

            # korpus oka: gradient niebieski -> fioletowy
            body = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            body.setColorAt(0.0, QColor("#7DD3FC"))
            body.setColorAt(1.0, QColor(VIOLET))
            painter.setBrush(body)
            radius = min(w, h) / 2
            painter.drawRoundedRect(rect, radius, radius)

            # refleksy - dodają życia, ale nie są przesadzone
            if openness > 0.5:
                hx = rect.left() + w * 0.34 + look_x * 0.8
                hy = rect.top() + h * 0.26 + look_y * 0.5
                painter.setBrush(QColor(255, 255, 255, 220))
                painter.drawEllipse(QRectF(hx - 1.8, hy - 1.8, 3.6, 3.6 * openness))
                painter.setBrush(QColor(255, 255, 255, 110))
                painter.drawEllipse(
                    QRectF(rect.right() - w * 0.42, rect.bottom() - h * 0.28, 1.8, 1.8 * openness)
                )

        painter.restore()

    def _paint_notes(self, painter, amount):
        """Dwie nutki, które na zmianę podskakują; `amount` (0..1) = stopień przemiany."""
        painter.save()
        painter.setOpacity(amount)
        painter.setPen(Qt.NoPen)

        scale = 0.55 + 0.45 * amount
        gradients = (("#7DD3FC", VIOLET), ("#A78BFA", "#38BDF8"))  # niebieski->fiolet / fiolet->niebieski

        for index in range(2):
            c = self._eye_center(index)
            phase = index * math.pi * 0.9  # nutki skaczą na przemian
            omega = 2.0 * math.pi * self.NOTE_HOP_HZ
            hop = abs(math.sin(self._note_clock * omega + phase))  # 0 = ziemia, 1 = szczyt skoku
            sway = math.sin(self._note_clock * omega * 0.5 + phase) * 7.0  # lekkie kołysanie (stopnie)
            land = (1.0 - hop) ** 3  # "ugięcie" tuż przy ziemi
            center = QPointF(c.x(), c.y() - self.NOTE_HOP_HEIGHT * hop * amount)

            # poświata
            glow = QRadialGradient(center, self.GLOW_RADIUS)
            glow.setColorAt(0.0, QColor(139, 92, 246, 90))
            glow.setColorAt(0.5, QColor(56, 189, 248, 36))
            glow.setColorAt(1.0, QColor(56, 189, 248, 0))
            painter.setBrush(glow)
            painter.drawEllipse(center, self.GLOW_RADIUS, self.GLOW_RADIUS * 0.85)

            # nutka
            painter.save()
            painter.translate(center)
            painter.rotate(sway)
            painter.scale(scale * (1.0 + 0.08 * land), scale * (1.0 - 0.12 * land))
            top_color, bottom_color = gradients[index]
            body = QLinearGradient(QPointF(0, -8.0), QPointF(0, 8.0))
            body.setColorAt(0.0, QColor(top_color))
            body.setColorAt(1.0, QColor(bottom_color))
            painter.setBrush(body)
            painter.drawPath(self._note_path)
            painter.restore()

        painter.restore()


# --------------------------------------------------------------------------
# 2. Zegar i data
# --------------------------------------------------------------------------
class ClockCard(QFrame):
    """Godzina z sekundami, pełna data w wybranym języku i nazwa strefy czasowej.
    Odświeża się tylko wtedy, gdy jest widoczna.

    Wszystkie napisy to FitLabel: przy wąskim pasku (albo długim formacie 12h
    "12:34:56 PM" / długiej dacie) czcionka się zmniejsza, a w ostateczności tekst
    jest skracany. Wysokość karty wynika z zawartości (minimum MIN_HEIGHT)."""

    MIN_HEIGHT = 120
    NARROW_WIDTH = 300  # poniżej tej szerokości marginesy są mniejsze

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setStyleSheet(CARD_QSS)

        self._tz = None
        self._tz_name = ""
        self._use_24h = True
        self._last_text = None
        self._lang = current_language()
        self._narrow = False

        self._time = FitLabel("--:--:--", 40, 18, QFont.Bold, SKY)
        self._date = FitLabel("—", 14, 10, QFont.DemiBold, TEXT)
        self._zone = FitLabel("", 11, 9, QFont.Normal, MUTED)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(18, 12, 18, 12)
        self._layout.setSpacing(0)
        self._layout.addWidget(self._time)
        self._layout.addWidget(self._date)
        self._layout.addSpacing(4)
        self._layout.addWidget(self._zone)
        self._layout.addStretch(1)
        self.setMinimumHeight(max(self.MIN_HEIGHT, self._layout.sizeHint().height()))

        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self.refresh)

    def configure(self, timezone, use_24h=True):
        self._tz_name = timezone or ""
        self._tz = make_timezone(self._tz_name) if self._tz_name else None
        self._use_24h = bool(use_24h)
        self._last_text = None
        self._lang = current_language()
        self.refresh()

    def now(self):
        return datetime.now(self._tz) if self._tz else datetime.now()

    def refresh(self):
        now = self.now()
        text = format_time(now, self._use_24h, seconds=True)
        if text != self._last_text:
            self._last_text = text
            self._time.set_full_text(text)
        self._date.set_full_text(format_date(now, self._lang))
        zone = self._tz_name if self._tz else t("clock_local_time", self._lang)
        offset = format_utc_offset(now)
        self._zone.set_full_text(f"{zone}  ·  {offset}" if offset else zone)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        narrow = event.size().width() < self.NARROW_WIDTH
        if narrow != self._narrow:
            self._narrow = narrow
            pad = 12 if narrow else 18
            self._layout.setContentsMargins(pad, 12, pad, 12)

    def showEvent(self, event):
        super().showEvent(event)
        self._lang = current_language()  # język mógł się zmienić od ostatniego pokazania
        self.refresh()
        self._timer.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._timer.stop()


# --------------------------------------------------------------------------
# 3. Pogoda (Open-Meteo)
# --------------------------------------------------------------------------
# Kody WMO -> (klucz tłumaczenia z locales.py, rodzaj ikony)
WEATHER_CODES = {
    0: ("wmo_clear", "clear"),
    1: ("wmo_mostly_clear", "partly"),
    2: ("wmo_partly_cloudy", "partly"),
    3: ("wmo_overcast", "cloud"),
    45: ("wmo_fog", "fog"),
    48: ("wmo_rime_fog", "fog"),
    51: ("wmo_drizzle_light", "drizzle"),
    53: ("wmo_drizzle", "drizzle"),
    55: ("wmo_drizzle_dense", "drizzle"),
    56: ("wmo_freezing_drizzle", "drizzle"),
    57: ("wmo_freezing_drizzle", "drizzle"),
    61: ("wmo_rain_light", "rain"),
    63: ("wmo_rain", "rain"),
    65: ("wmo_rain_heavy", "rain"),
    66: ("wmo_freezing_rain", "rain"),
    67: ("wmo_freezing_rain", "rain"),
    71: ("wmo_snow_light", "snow"),
    73: ("wmo_snow", "snow"),
    75: ("wmo_snow_heavy", "snow"),
    77: ("wmo_snow_grains", "snow"),
    80: ("wmo_showers", "rain"),
    81: ("wmo_showers", "rain"),
    82: ("wmo_showers_violent", "rain"),
    85: ("wmo_snow_showers", "snow"),
    86: ("wmo_snow_showers", "snow"),
    95: ("wmo_thunderstorm", "thunder"),
    96: ("wmo_thunderstorm_hail", "thunder"),
    99: ("wmo_thunderstorm_hail", "thunder"),
}


def describe_weather(code, lang=None):
    """Zwraca (opis w wybranym języku, rodzaj ikony)."""
    key, kind = WEATHER_CODES.get(code, ("wmo_unknown", "cloud"))
    return t(key, lang or current_language()), kind


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
HTTP_TIMEOUT = 6


def _get_json(url, params):
    full_url = url + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(full_url, headers={"User-Agent": "DynamicBar/1.0"})
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def _geocode(city, lang):
    name = city.split(",")[0].strip()
    payload = _get_json(
        GEOCODING_URL, {"name": name, "count": 1, "language": lang, "format": "json"}
    )
    results = payload.get("results") or []
    if not results:
        raise LookupError(t("weather_city_not_found", lang, city=name))
    first = results[0]
    return {
        "name": first.get("name", name),
        "country": first.get("country_code", ""),
        "lat": first["latitude"],
        "lon": first["longitude"],
    }


def _fetch_current(geo, unit):
    payload = _get_json(
        FORECAST_URL,
        {
            "latitude": geo["lat"],
            "longitude": geo["lon"],
            "current": "temperature_2m,weather_code,is_day,wind_speed_10m",
            "temperature_unit": unit,
            "wind_speed_unit": "kmh",
            "timezone": "auto",
        },
    )
    current = payload.get("current")
    if not current:
        raise ValueError("Empty response from Open-Meteo")
    return current


def _friendly_error(exc, lang):
    if isinstance(exc, LookupError):
        return str(exc)  # komunikat jest już przetłumaczony w _geocode
    if isinstance(exc, OSError):  # URLError, timeout, brak sieci
        return t("weather_no_connection", lang)
    return t("weather_error", lang)


class _FetchSignals(QObject):
    done = Signal(int, object, object)
    error = Signal(int, str)


class _FetchTask(QRunnable):
    """Pobiera pogodę w puli wątków, żeby nie blokować interfejsu."""

    def __init__(self, token, city, unit, geo, signals, lang):
        super().__init__()
        self._token = token
        self._lang = lang
        self._city = city
        self._unit = unit
        self._geo = geo
        self._signals = signals

    def run(self):
        try:
            geo = self._geo or _geocode(self._city, self._lang)
            data = _fetch_current(geo, self._unit)
        except Exception as exc:  # noqa: BLE001 - każdy błąd sieci/JSON ma być obsłużony
            self._signals.error.emit(self._token, _friendly_error(exc, self._lang))
            return
        self._signals.done.emit(self._token, geo, data)


class WeatherService(QObject):
    """Jedno źródło pogody dla całego paska (pigułka i zakładka dzielą dane).

    Sygnały:
      updated(dict) - nowe dane: city, country, temperature, unit, wind, code,
                      is_day, description, kind, fetched_at
      failed(str)   - komunikat błędu (po minucie następuje ponowna próba)
    """

    updated = Signal(object)
    failed = Signal(str)

    RETRY_MS = 60_000

    def __init__(self, parent=None):
        super().__init__(parent)
        self.city = ""
        self.unit = "celsius"
        self.enabled = False
        self.last = None
        self._geo = {}
        self._token = 0

        self._signals = _FetchSignals(self)
        self._signals.done.connect(self._on_done)
        self._signals.error.connect(self._on_error)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._retry = QTimer(self)
        self._retry.setSingleShot(True)
        self._retry.setInterval(self.RETRY_MS)
        self._retry.timeout.connect(self.refresh)

    def configure(self, city, unit, refresh_minutes, enabled):
        city = (city or "").strip()
        unit = "fahrenheit" if unit == "fahrenheit" else "celsius"
        source_changed = city != self.city or unit != self.unit
        newly_enabled = bool(enabled) and not self.enabled

        self.city, self.unit, self.enabled = city, unit, bool(enabled)
        self._timer.setInterval(max(1, int(refresh_minutes)) * 60_000)

        if source_changed:
            self.last = None

        if not self.enabled or not self.city:
            self._timer.stop()
            self._retry.stop()
            self._token += 1  # odrzuć odpowiedzi w locie
            return

        if not self._timer.isActive():
            self._timer.start()
        if source_changed or newly_enabled:
            self.refresh()

    def refresh(self):
        if not self.enabled or not self.city:
            return
        self._retry.stop()
        self._token += 1
        geo = self._geo.get(self.city.lower())
        task = _FetchTask(self._token, self.city, self.unit, geo, self._signals, current_language())
        QThreadPool.globalInstance().start(task)

    @Slot(int, object, object)
    def _on_done(self, token, geo, current):
        if token != self._token:
            return  # nieaktualna odpowiedź (zmieniono miasto/jednostkę)
        self._geo[self.city.lower()] = geo
        code = int(current.get("weather_code", -1))
        description, kind = describe_weather(code)
        self.last = {
            "city": geo["name"],
            "country": geo["country"],
            "temperature": float(current["temperature_2m"]),
            "unit": "°F" if self.unit == "fahrenheit" else "°C",
            "wind": float(current.get("wind_speed_10m", 0.0)),
            "code": code,
            "is_day": bool(current.get("is_day", 1)),
            "description": description,
            "kind": kind,
            "fetched_at": datetime.now(),
        }
        self.updated.emit(self.last)

    @Slot(int, str)
    def _on_error(self, token, message):
        if token != self._token:
            return
        self.failed.emit(message)
        self._retry.start()


# --------------------------------------------------------------------------
# Ikona pogody (rysowana wektorowo w siatce 24x24)
# --------------------------------------------------------------------------
_SUN = QColor("#FBBF24")
_MOON = QColor("#C4B5FD")
_CLOUD = QColor("#B4BEF5")
_RAIN = QColor(SKY)
_SNOW = QColor("#E0F2FE")
_FOG = QColor("#9CA3C7")


def _cloud_path():
    path = QPainterPath()
    path.setFillRule(Qt.WindingFill)
    path.addRoundedRect(QRectF(3.5, 12.0, 17.0, 7.0), 3.5, 3.5)
    path.addEllipse(QPointF(9.0, 11.5), 4.0, 4.0)
    path.addEllipse(QPointF(14.0, 9.5), 5.0, 5.0)
    return path


def _draw_cloud(p, dx=0.0, dy=0.0, scale=1.0):
    p.save()
    p.translate(dx, dy)
    p.scale(scale, scale)
    p.setPen(Qt.NoPen)
    p.setBrush(_CLOUD)
    p.drawPath(_cloud_path())
    p.restore()


def _draw_sun(p, cx, cy, r):
    p.setPen(Qt.NoPen)
    p.setBrush(_SUN)
    p.drawEllipse(QPointF(cx, cy), r, r)
    pen = QPen(_SUN, 1.5)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    for i in range(8):
        a = i * math.pi / 4
        p.drawLine(
            QPointF(cx + math.cos(a) * (r + 1.9), cy + math.sin(a) * (r + 1.9)),
            QPointF(cx + math.cos(a) * (r + 3.7), cy + math.sin(a) * (r + 3.7)),
        )


def _draw_moon(p, cx, cy, r):
    disc = QPainterPath()
    disc.addEllipse(QPointF(cx, cy), r, r)
    cut = QPainterPath()
    cut.addEllipse(QPointF(cx + r * 0.55, cy - r * 0.35), r * 0.85, r * 0.85)
    p.setPen(Qt.NoPen)
    p.setBrush(_MOON)
    p.drawPath(disc.subtracted(cut))


def _draw_lines(p, color, segments, width=1.6):
    pen = QPen(color, width)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    for (x1, y1), (x2, y2) in segments:
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def draw_weather_icon(p, kind, is_day=True):
    """Rysuje ikonę w układzie 24x24 (painter musi być wcześniej przeskalowany)."""
    if kind == "clear":
        if is_day:
            _draw_sun(p, 12, 12, 4.4)
        else:
            _draw_moon(p, 12, 12, 7.0)
    elif kind == "partly":
        if is_day:
            _draw_sun(p, 8.5, 8.5, 3.2)
        else:
            _draw_moon(p, 8.5, 8.5, 5.0)
        _draw_cloud(p, 4.0, 5.0, 0.8)
    elif kind == "cloud":
        _draw_cloud(p, 0.0, 1.0)
    elif kind == "fog":
        _draw_cloud(p, 0.0, -3.0)
        _draw_lines(p, _FOG, [((4.5, 18.0), (19.5, 18.0)), ((7.0, 21.0), (17.0, 21.0))], 1.4)
    elif kind == "drizzle":
        _draw_cloud(p, 0.0, -2.5)
        _draw_lines(p, _RAIN, [((9.0, 18.0), (8.2, 20.2)), ((14.0, 18.0), (13.2, 20.2))])
    elif kind == "rain":
        _draw_cloud(p, 0.0, -2.5)
        _draw_lines(
            p, _RAIN,
            [((8.0, 17.8), (7.0, 21.2)), ((12.0, 17.8), (11.0, 21.2)), ((16.0, 17.8), (15.0, 21.2))],
        )
    elif kind == "snow":
        _draw_cloud(p, 0.0, -2.5)
        p.setPen(Qt.NoPen)
        p.setBrush(_SNOW)
        for x, y in ((8.0, 18.8), (12.0, 21.0), (16.0, 18.8)):
            p.drawEllipse(QPointF(x, y), 1.1, 1.1)
    elif kind == "thunder":
        _draw_cloud(p, 0.0, -2.5)
        bolt = QPolygonF(
            [
                QPointF(13.2, 14.0), QPointF(9.5, 19.2), QPointF(12.0, 19.2),
                QPointF(10.8, 23.0), QPointF(15.5, 17.3), QPointF(12.9, 17.3),
                QPointF(14.3, 14.0),
            ]
        )
        p.setPen(Qt.NoPen)
        p.setBrush(_SUN)
        p.drawPolygon(bolt)


class WeatherIcon(QWidget):
    def __init__(self, size=48, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._kind = "cloud"
        self._is_day = True

    def set_condition(self, kind, is_day=True):
        self._kind = kind
        self._is_day = bool(is_day)
        self.update()

    def set_side(self, size):
        """Zmienia rozmiar ikony (np. w wąskim pasku)."""
        size = int(size)
        if size != self.width():
            self.setFixedSize(size, size)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.scale(self.width() / 24.0, self.height() / 24.0)
        draw_weather_icon(painter, self._kind, self._is_day)


def _format_temp(data):
    return f"{round(data['temperature'])}{data['unit']}"


class WeatherBadge(QWidget):
    """Mała ikona + temperatura do zwiniętej pigułki. Ukryta, dopóki nie ma danych."""

    def __init__(self, service, parent=None):
        super().__init__(parent)
        self._enabled = True
        self._has_data = False
        self._data = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self._icon = WeatherIcon(20)
        self._label = QLabel("")
        self._label.setStyleSheet(
            f"color: {TEXT}; font-size: 13px; font-weight: 700; background: transparent;"
        )
        layout.addWidget(self._icon)
        layout.addWidget(self._label)

        service.updated.connect(self.set_weather)
        if service.last:
            self.set_weather(service.last)
        else:
            self._refresh_visibility()

    def set_enabled(self, enabled):
        self._enabled = bool(enabled)
        self._refresh_visibility()

    def set_weather(self, data):
        self._has_data = bool(data)
        self._data = data or None
        if data:
            self._icon.set_condition(data["kind"], data["is_day"])
            self._label.setText(_format_temp(data))
            self.retranslate()
        self._refresh_visibility()

    def retranslate(self):
        """Odświeża podpowiedź po ewentualnej zmianie języka."""
        data = self._data
        if data:
            description = describe_weather(data["code"], current_language())[0]
            self.setToolTip(f"{data['city']}: {description}")

    def showEvent(self, event):
        super().showEvent(event)
        self.retranslate()

    def _refresh_visibility(self):
        self.setVisible(self._enabled and self._has_data)


class WeatherCard(QFrame):
    """Karta pogody do zakładki. Kliknięcie odświeża dane.

    Teksty to FitLabel (zmniejszają czcionkę / skracają się zamiast wychodzić poza
    kartę), a w wąskim pasku ikona i marginesy są mniejsze. Wysokość karty wynika z
    zawartości (minimum MIN_HEIGHT)."""

    MIN_HEIGHT = 110
    NARROW_WIDTH = 300

    def __init__(self, service, parent=None):
        super().__init__(parent)
        self._service = service
        self._error_shown = False
        self._narrow = False
        lang = current_language()
        self.setObjectName("Card")
        self.setStyleSheet(CARD_QSS)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(t("weather_click_refresh", lang))

        self._icon = WeatherIcon(64)
        self._temp = FitLabel("—", 34, 22, QFont.Bold, VIOLET)
        self._desc = FitLabel(t("weather_loading", lang), 14, 10, QFont.DemiBold, TEXT)
        self._meta = FitLabel(service.city, 11, 9, QFont.Normal, MUTED)

        info = QVBoxLayout()
        info.setSpacing(0)
        info.addStretch(1)
        info.addWidget(self._temp)
        info.addWidget(self._desc)
        info.addSpacing(3)
        info.addWidget(self._meta)
        info.addStretch(1)

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(18, 12, 18, 12)
        self._layout.setSpacing(16)
        self._layout.addWidget(self._icon, 0, Qt.AlignVCenter)
        self._layout.addLayout(info, 1)
        self.setMinimumHeight(max(self.MIN_HEIGHT, self._layout.sizeHint().height()))

        service.updated.connect(self.set_weather)
        service.failed.connect(self.set_error)
        if service.last:
            self.set_weather(service.last)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        narrow = event.size().width() < self.NARROW_WIDTH
        if narrow != self._narrow:
            self._narrow = narrow
            pad = 12 if narrow else 18
            self._layout.setContentsMargins(pad, 12, pad, 12)
            self._layout.setSpacing(10 if narrow else 16)
            self._icon.set_side(44 if narrow else 64)

    def set_city_hint(self, city):
        """Pokazuje nazwę miasta z configu, dopóki nie przyjdą dane."""
        if not self._service.last:
            self._meta.set_full_text(city)

    def set_weather(self, data):
        lang = current_language()
        self._error_shown = False
        self._icon.set_condition(data["kind"], data["is_day"])
        self._temp.set_full_text(_format_temp(data))
        self._desc.set_full_text(describe_weather(data["code"], lang)[0])
        place = data["city"] + (f", {data['country']}" if data["country"] else "")
        wind = t("weather_wind", lang, speed=f"{data['wind']:.0f}")
        self._meta.set_full_text(f"{place}  ·  {wind}  ·  {data['fetched_at']:%H:%M}")

    def set_error(self, message):
        self._error_shown = True
        self._desc.set_full_text(message)
        if not self._service.last:
            self._temp.set_full_text("—")
            retry = t("weather_click_retry", current_language())
            self._meta.set_full_text(f"{self._service.city}  ·  {retry}")

    def _retranslate(self):
        """Odświeża teksty po ewentualnej zmianie języka."""
        lang = current_language()
        self.setToolTip(t("weather_click_refresh", lang))
        if self._service.last:
            self.set_weather(self._service.last)
        elif not self._error_shown:
            self._desc.set_full_text(t("weather_loading", lang))

    def showEvent(self, event):
        super().showEvent(event)
        self._retranslate()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._service.refresh()
            event.accept()
        else:
            super().mousePressEvent(event)


# --------------------------------------------------------------------------
# 4. Tryb gamingowy
# --------------------------------------------------------------------------
GAMING_METRICS = ("fps", "cps", "tps", "gpu", "ram")


def _mix_color(first, second, amount, alpha=255):
    a, b = QColor(first), QColor(second)
    return QColor(
        round(lerp(a.red(), b.red(), amount)),
        round(lerp(a.green(), b.green(), amount)),
        round(lerp(a.blue(), b.blue(), amount)),
        alpha,
    )


def _ease_out_back(x, overshoot=1.4):
    x -= 1.0
    return 1.0 + (overshoot + 1.0) * x ** 3 + overshoot * x ** 2


class GamingHud(QWidget):
    """Rząd wskaźników w zwiniętym pasku, w stylu fioletowo-niebiesko-czarnym.

    Animacją wejścia i wyjścia steruje właściciel przez set_state(reveal, opacity):
    reveal 0..1 - kafelki wjeżdżają od dołu jeden po drugim (z lekkim „odbiciem"
    i przebłyskiem światła); wartość malejąca odtwarza animację wstecz.
    Wartości podaje set_stats() (słownik z GameMonitor); None pokazuje "—",
    a podpowiedź po najechaniu wyjaśnia dlaczego. Kliknięcia przechodzą do paska,
    a kursor „rączka" podpowiada, że w trakcie gry pasek rozwija dopiero kliknięcie.

    Dopasowanie do paska:
      * szerokość - gdy pasek jest węższy niż preferred_width(), kafelki zmniejszają
        się proporcjonalnie (do MIN_CHIP_SCALE), a napisy na nich dobierają
        czcionkę tak, by się mieściły; minimum_width() podaje szerokość, przy której
        wszystko jeszcze wygląda dobrze;
      * wysokość - kafelek nigdy nie jest wyższy niż widżet; przy niskim pasku
        (INLINE_BELOW) etykieta i wartość są rysowane w jednym wierszu."""

    CHIP_WIDTHS = {"fps": 60, "cps": 50, "tps": 54, "gpu": 60, "ram": 70}
    CHIP_GAP = 6
    SIDE_PADDING = 9
    MAX_CHIP_HEIGHT = 40
    MIN_CHIP_SCALE = 0.3      # twarda dolna granica skalowania kafelków
    COMFORT_CHIP_SCALE = 0.72  # tyle potrafimy zmniejszyć kafelki bez utraty czytelności
    INLINE_BELOW = 26         # kafelek niższy niż tyle: etykieta i wartość w jednym wierszu
    REVEAL_START = 0.44    # pierwszy kafelek rusza, gdy pasek ma już prawie pełną szerokość
    REVEAL_STAGGER = 0.22  # łączne opóźnienie ostatniego kafelka
    REVEAL_LENGTH = 0.34   # czas wejścia jednego kafelka

    def __init__(self, parent=None):
        super().__init__(parent)
        self._metrics = GAMING_METRICS
        self._lang = current_language()
        self._stats = {}
        self._game_name = ""
        self._reveal = 0.0
        self._opacity = 1.0
        self._side_inset = 0
        self._meters = {"gpu": 0.0, "ram": 0.0}  # płynnie dochodzą do celu
        self.setCursor(Qt.PointingHandCursor)  # sygnał: rozwija kliknięcie, nie najechanie

        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._step_meters)

    # --- sterowanie ---
    def set_metrics(self, metrics, lang=None):
        self._metrics = tuple(m for m in GAMING_METRICS if m in metrics)
        self.refresh_texts(lang)

    def refresh_texts(self, lang=None):
        self._lang = lang or current_language()
        self.update()

    def set_game_name(self, name):
        self._game_name = name or ""

    def set_side_inset(self, inset):
        self._side_inset = int(round(inset))
        self.update()

    def set_stats(self, stats):
        self._stats = dict(stats or {})
        if not self._timer.isActive() and self.isVisible():
            self._timer.start()
        self.update()

    def clear_stats(self):
        self._stats = {}
        self._meters = dict.fromkeys(self._meters, 0.0)
        self.update()

    def set_state(self, reveal, opacity):
        self._reveal = clamp(float(reveal), 0.0, 1.0)
        self._opacity = clamp(float(opacity), 0.0, 1.0)
        self.update()

    def _padding(self):
        return 2 * (self.SIDE_PADDING + self._side_inset)

    def _chips_total(self, scale=1.0):
        if not self._metrics:
            return 0.0
        total = sum(self.CHIP_WIDTHS[m] for m in self._metrics) * scale
        return total + self.CHIP_GAP * (len(self._metrics) - 1)

    def preferred_width(self):
        """Szerokość, przy której kafelki mają pełny rozmiar."""
        if not self._metrics:
            text = t("gaming_no_stats", self._lang)
            content = QFontMetrics(self._font(12)).horizontalAdvance(text) + 16
        else:
            content = self._chips_total()
        return int(content + self._padding())

    def minimum_width(self):
        """Najmniejsza sensowna szerokość (kafelki zmniejszone do COMFORT_CHIP_SCALE)."""
        if not self._metrics:
            return int(80 + self._padding())
        return int(self._chips_total(self.COMFORT_CHIP_SCALE) + self._padding())

    def minimumSizeHint(self):
        return QSize(self.minimum_width(), 20)

    def sizeHint(self):
        return QSize(self.preferred_width(), 36)

    # --- animacja słupków ---
    def _meter_target(self, metric):
        value = self._stats.get(metric)
        return 0.0 if value is None else clamp(value / 100.0, 0.0, 1.0)

    def _step_meters(self):
        moving = False
        for metric, current in self._meters.items():
            target = self._meter_target(metric)
            if abs(target - current) > 0.003:
                self._meters[metric] = current + (target - current) * 0.18
                moving = True
            else:
                self._meters[metric] = target
        self.update()
        if not moving:
            self._timer.stop()

    def showEvent(self, event):
        super().showEvent(event)
        self._lang = current_language()  # język mógł się zmienić, gdy HUD był ukryty
        self._timer.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._timer.stop()

    # --- układ i teksty ---
    def _chip_scale(self):
        """Współczynnik zmniejszenia kafelków, gdy widżet jest węższy niż trzeba."""
        if not self._metrics:
            return 1.0
        base = sum(self.CHIP_WIDTHS[m] for m in self._metrics)
        gaps = self.CHIP_GAP * (len(self._metrics) - 1)
        available = self.width() - self._padding() - gaps
        if base <= 0 or available >= base:
            return 1.0
        return clamp(available / base, self.MIN_CHIP_SCALE, 1.0)

    def chip_rects(self):
        """[(wskaźnik, QRectF)] - docelowe położenie kafelków (po przeskalowaniu)."""
        if not self._metrics:
            return []
        scale = self._chip_scale()
        widths = {m: self.CHIP_WIDTHS[m] * scale for m in self._metrics}
        total = sum(widths.values()) + self.CHIP_GAP * (len(self._metrics) - 1)
        # kafelek nigdy nie jest wyższy niż widżet (2 px zapasu na obrys)
        height = max(6.0, min(self.MAX_CHIP_HEIGHT, max(20, self.height() - 10), self.height() - 2))
        x = max(0.0, (self.width() - total) / 2.0)
        y = (self.height() - height) / 2.0
        rects = []
        for metric in self._metrics:
            rects.append((metric, QRectF(x, y, widths[metric], height)))
            x += widths[metric] + self.CHIP_GAP
        return rects

    def value_parts(self, metric):
        """(wartość, jednostka) do narysowania na kafelku."""
        value = self._stats.get(metric)
        if value is None:
            return "—", ""
        if metric == "tps":
            return f"{value:.1f}", ""
        if metric == "gpu":
            return f"{value:.0f}", "%"
        if metric == "ram":
            used = self._stats.get("ram_used")
            if used is None:
                return f"{value:.0f}", "%"
            return f"{used:.1f}", "GB"
        return f"{value:.0f}", ""

    def tooltip_for(self, metric):
        lang, stats = self._lang, self._stats
        lines = []
        missing = stats.get(metric) is None
        if self._game_name:
            lines.append(t("gaming_game_detected", lang, name=self._game_name))
        elif missing:
            lines.append(t("gaming_no_game", lang))
        if missing:
            if metric == "cps":
                lines.append(t("gaming_cps_value", lang, value="—"))
            else:
                lines.append(t(f"gaming_{metric}_unavailable", lang))
            if metric in ("fps", "tps"):
                lines.append(t(f"gaming_{metric}_hint", lang))
        elif metric == "ram":
            used, total = stats.get("ram_used"), stats.get("ram_total")
            if used is not None and total is not None:
                lines.append(t("gaming_ram_value", lang, used=f"{used:.1f}", total=f"{total:.1f}"))
            else:  # brak danych o GB - mamy tylko procent (spójnie z value_parts)
                lines.append(t("gaming_ram_percent", lang, value=f"{stats[metric]:.0f}"))
        elif metric == "cps":
            lines.append(t("gaming_cps_detail", lang, left=stats.get("cps_left", 0),
                           right=stats.get("cps_right", 0)))
        else:
            value, _ = self.value_parts(metric)
            lines.append(t(f"gaming_{metric}_value", lang, value=value))
        return "\n".join(lines)

    def event(self, event):
        if event.type() == QEvent.ToolTip:
            for metric, rect in self.chip_rects():
                if rect.contains(QPointF(event.pos())):
                    QToolTip.showText(event.globalPos(), self.tooltip_for(metric), self)
                    return True
            QToolTip.hideText()
            return True
        return super().event(event)

    # --- rysowanie ---
    def _font(self, pixels, weight=QFont.Bold):
        font = QFont(self.font())
        font.setPixelSize(max(1, int(pixels)))
        font.setWeight(weight)
        return font

    def _fit_px(self, text, start, minimum, max_width, weight=QFont.Bold, spacing=0.0):
        """Największy rozmiar czcionki (px) z przedziału [minimum, start], przy którym
        `text` mieści się w `max_width`."""
        minimum = int(minimum)
        size = max(int(start), minimum)
        while size > minimum:
            font = self._font(size, weight)
            if spacing:
                font.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
            if QFontMetrics(font).horizontalAdvance(text) <= max_width:
                break
            size -= 1
        return size

    def _fit_value(self, value, unit, start, max_width):
        """Jak _fit_px, ale dla pary wartość + (mniejsza) jednostka."""
        size = max(int(start), 8)
        while size > 8:
            value_font = self._font(size)
            unit_font = self._font(max(7, size - 5), QFont.DemiBold)
            width = QFontMetrics(value_font).horizontalAdvance(value)
            if unit:
                width += QFontMetrics(unit_font).horizontalAdvance(unit) + 2
            if width <= max_width:
                break
            size -= 1
        return size

    def paintEvent(self, _event):
        if self._opacity <= 0.0 or self._reveal <= 0.0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)

        if not self._metrics:
            painter.setOpacity(self._opacity * clamp((self._reveal - 0.4) / 0.6, 0.0, 1.0))
            available = max(1, self.width() - self._padding())
            text = t("gaming_no_stats", self._lang)
            font = self._font(self._fit_px(text, 12, 9, available))
            painter.setFont(font)
            painter.setPen(QColor(MUTED))
            text = QFontMetrics(font).elidedText(text, Qt.ElideRight, available)
            painter.drawText(self.rect(), Qt.AlignCenter, text)
            return

        rects = self.chip_rects()
        step = self.REVEAL_STAGGER / max(1, len(rects) - 1)
        left, right = rects[0][1].left(), rects[-1][1].right()
        sweep = clamp((self._reveal - 0.55) / 0.45, 0.0, 1.0)  # przebłysk lewo -> prawo
        sweep_x = lerp(left - 60.0, right + 60.0, sweep)

        for index, (metric, rect) in enumerate(rects):
            local = clamp(
                (self._reveal - self.REVEAL_START - index * step) / self.REVEAL_LENGTH,
                0.0, 1.0,
            )
            if local <= 0.0:
                continue
            eased = _ease_out_back(local)
            scale = 0.82 + 0.18 * eased
            painter.save()
            painter.setOpacity(self._opacity * clamp(local * 1.6, 0.0, 1.0))
            painter.translate(rect.center().x(), rect.center().y() + (1.0 - eased) * 16.0)
            painter.scale(scale, scale)
            painter.translate(-rect.center())
            accent = _mix_color("#A78BFA", SKY, index / max(1, len(rects) - 1))
            self._paint_chip(painter, metric, rect, accent, sweep_x if 0.0 < sweep < 1.0 else None)
            painter.restore()

    def _paint_chip(self, painter, metric, rect, accent, sweep_x):
        radius = min(10.0, rect.height() / 2.0)
        shape = QPainterPath()
        shape.addRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)

        body = QLinearGradient(rect.topLeft(), rect.bottomRight())
        body.setColorAt(0.0, QColor("#1B1438"))
        body.setColorAt(0.55, QColor("#0D0B1C"))
        body.setColorAt(1.0, QColor("#0A1426"))
        painter.fillPath(shape, body)

        if sweep_x is not None:
            shine = QLinearGradient(sweep_x - 34.0, 0.0, sweep_x + 34.0, 0.0)
            shine.setColorAt(0.0, QColor(125, 211, 252, 0))
            shine.setColorAt(0.5, QColor(167, 139, 250, 110))
            shine.setColorAt(1.0, QColor(125, 211, 252, 0))
            painter.fillPath(shape, shine)

        border = QLinearGradient(rect.topLeft(), rect.bottomRight())
        border.setColorAt(0.0, QColor(139, 92, 246, 190))
        border.setColorAt(1.0, QColor(56, 189, 248, 120))
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(border, 1.0))
        painter.drawPath(shape)

        label = t(f"gaming_{metric}", self._lang)
        value, unit = self.value_parts(metric)
        if rect.height() < self.INLINE_BELOW:
            self._paint_inline(painter, rect, accent, label, value, unit)
        else:
            self._paint_stacked(painter, rect, accent, label, value, unit)

        if metric in self._meters and rect.height() >= 22:
            track = QRectF(rect.left() + 9.0, rect.bottom() - 4.0, rect.width() - 18.0, 2.0)
            if track.width() > 4.0:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(255, 255, 255, 28))
                painter.drawRoundedRect(track, 1.0, 1.0)
                fill_width = track.width() * self._meters[metric]
                if fill_width > 0.5:
                    gradient = QLinearGradient(track.topLeft(), track.topRight())
                    gradient.setColorAt(0.0, QColor(VIOLET))
                    gradient.setColorAt(1.0, QColor(SKY))
                    painter.setBrush(gradient)
                    painter.drawRoundedRect(
                        QRectF(track.left(), track.top(), fill_width, track.height()), 1.0, 1.0)

    def _paint_stacked(self, painter, rect, accent, label, value, unit):
        """Etykieta nad wartością (normalny, wysoki kafelek)."""
        label_size = clamp(rect.height() * 0.25, 8.0, 10.0)
        value_size = clamp(rect.height() * 0.43, 11.0, 17.0)
        inner = max(4.0, rect.width() - 8.0)
        label_rect = QRectF(rect.left(), rect.top() + rect.height() * 0.05,
                            rect.width(), rect.height() * 0.36)
        value_rect = QRectF(rect.left(), rect.top() + rect.height() * 0.37,
                            rect.width(), rect.height() * 0.50)

        label_px = self._fit_px(label, label_size, 7, inner, spacing=0.8)
        label_font = self._font(label_px)
        label_font.setLetterSpacing(QFont.AbsoluteSpacing, 0.8)
        painter.setFont(label_font)
        painter.setPen(accent)
        painter.drawText(label_rect, Qt.AlignCenter, label)

        value_px = self._fit_value(value, unit, value_size, inner)
        value_font = self._font(value_px)
        unit_font = self._font(max(7, value_px - 5), QFont.DemiBold)
        value_width = QFontMetrics(value_font).horizontalAdvance(value)
        unit_width = QFontMetrics(unit_font).horizontalAdvance(unit) + 2 if unit else 0
        x = rect.center().x() - (value_width + unit_width) / 2.0
        metrics = QFontMetrics(value_font)
        baseline = value_rect.center().y() + (metrics.ascent() - metrics.descent()) / 2.0
        painter.setFont(value_font)
        painter.setPen(QColor(MUTED if value == "—" else "#F5F3FF"))
        painter.drawText(QPointF(x, baseline), value)
        if unit:
            painter.setFont(unit_font)
            painter.setPen(QColor(MUTED))
            painter.drawText(QPointF(x + value_width + 2, baseline), unit)

    def _paint_inline(self, painter, rect, accent, label, value, unit):
        """Etykieta i wartość w jednym wierszu (niski pasek / wąski kafelek).
        Gdy nawet przy najmniejszej czcionce się nie mieści - znika etykieta."""
        inner = max(4.0, rect.width() - 8.0)
        size = int(clamp(rect.height() * 0.48, 8.0, 13.0))
        show_label = True
        while True:
            label_font = self._font(max(7, size - 3))
            label_font.setLetterSpacing(QFont.AbsoluteSpacing, 0.5)
            value_font = self._font(size)
            unit_font = self._font(max(7, size - 3), QFont.DemiBold)
            label_width = QFontMetrics(label_font).horizontalAdvance(label) + 4 if show_label else 0
            value_width = QFontMetrics(value_font).horizontalAdvance(value)
            unit_width = QFontMetrics(unit_font).horizontalAdvance(unit) + 2 if unit else 0
            total = label_width + value_width + unit_width
            if total <= inner:
                break
            if size > 8:
                size -= 1
            elif show_label:
                show_label = False
            else:
                break

        x = rect.center().x() - total / 2.0
        metrics = QFontMetrics(value_font)
        baseline = rect.center().y() + (metrics.ascent() - metrics.descent()) / 2.0
        if show_label:
            painter.setFont(label_font)
            painter.setPen(accent)
            painter.drawText(QPointF(x, baseline), label)
            x += label_width
        painter.setFont(value_font)
        painter.setPen(QColor(MUTED if value == "—" else "#F5F3FF"))
        painter.drawText(QPointF(x, baseline), value)
        if unit:
            painter.setFont(unit_font)
            painter.setPen(QColor(MUTED))
            painter.drawText(QPointF(x + value_width + 2, baseline), unit)
