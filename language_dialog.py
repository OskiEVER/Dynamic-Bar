# -*- coding: utf-8 -*-
"""
language_dialog.py — okno wyboru języka aplikacji DynamicBar (PySide6).

Okno pokazuje się, gdy:
  * klucz "language" w config.json jest pusty (pierwsze uruchomienie), albo
  * program uruchomiono z argumentem linii poleceń `--choose-lang`
    (używanym przy aktualizacji).

Wybór jest zapisywany w config.json (przez config.set_setting), a okno
zamyka się samo.

Użycie w main.py (przed utworzeniem paska):

    from language_dialog import run_language_dialog_if_needed

    app = QApplication(sys.argv)
    lang = run_language_dialog_if_needed()   # zwraca aktualny kod języka
    ...

Test samodzielny:  python language_dialog.py --choose-lang
"""

import sys

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

import config
from locales import DEFAULT_LANG, LANGUAGE_NAMES, SUPPORTED_LANGS, t

CHOOSE_LANG_FLAG = "--choose-lang"

# Paleta fioletowo-niebieska
COLOR_BG_TOP = "#1b1537"
COLOR_BG_BOTTOM = "#10163a"
COLOR_BORDER = "#4b3f9e"
COLOR_ACCENT_A = "#8b5cf6"   # fiolet
COLOR_ACCENT_B = "#3b82f6"   # niebieski
COLOR_TEXT = "#f1ecff"
COLOR_TEXT_DIM = "#a9a3d6"

STYLESHEET = f"""
QFrame#card {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 {COLOR_BG_TOP}, stop:1 {COLOR_BG_BOTTOM});
    border: 1px solid {COLOR_BORDER};
    border-radius: 22px;
}}
QLabel {{
    background: transparent;
    color: {COLOR_TEXT};
}}
QLabel#title {{
    font-size: 21px;
    font-weight: 700;
}}
QLabel#subtitle {{
    font-size: 13px;
    color: {COLOR_TEXT_DIM};
}}
QLabel#hint {{
    font-size: 11px;
    color: {COLOR_TEXT_DIM};
}}
QLabel#badge {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 {COLOR_ACCENT_A}, stop:1 {COLOR_ACCENT_B});
    color: white;
    border-radius: 12px;
    font-size: 13px;
    font-weight: 800;
}}
QLabel#langName {{
    font-size: 17px;
    font-weight: 600;
}}
QPushButton#langButton {{
    background-color: rgba(139, 92, 246, 0.12);
    border: 1px solid rgba(139, 92, 246, 0.45);
    border-radius: 16px;
    text-align: left;
}}
QPushButton#langButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 rgba(139, 92, 246, 0.45),
                stop:1 rgba(59, 130, 246, 0.45));
    border: 1px solid {COLOR_ACCENT_B};
}}
QPushButton#langButton:pressed {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 rgba(139, 92, 246, 0.75),
                stop:1 rgba(59, 130, 246, 0.75));
}}
QPushButton#langButton:focus {{
    border: 1px solid {COLOR_ACCENT_B};
}}
QPushButton#langButton[current="true"] {{
    border: 1px solid {COLOR_ACCENT_A};
    background-color: rgba(139, 92, 246, 0.28);
}}
QPushButton#closeButton {{
    background: transparent;
    color: {COLOR_TEXT_DIM};
    border: none;
    border-radius: 14px;
    font-size: 16px;
}}
QPushButton#closeButton:hover {{
    background-color: rgba(255, 255, 255, 0.10);
    color: white;
}}
"""


class LanguageButton(QPushButton):
    """Duży przycisk wyboru języka: odznaka z kodem + nazwa własna języka."""

    def __init__(self, code, parent=None):
        super().__init__(parent)
        self.code = code
        self.setObjectName("langButton")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(64)
        self.setFocusPolicy(Qt.StrongFocus)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 0, 18, 0)
        layout.setSpacing(14)

        badge = QLabel(code.upper())
        badge.setObjectName("badge")
        badge.setAlignment(Qt.AlignCenter)
        badge.setFixedSize(40, 28)
        badge.setAttribute(Qt.WA_TransparentForMouseEvents)

        name = QLabel(LANGUAGE_NAMES.get(code, code))
        name.setObjectName("langName")
        name.setAttribute(Qt.WA_TransparentForMouseEvents)

        layout.addWidget(badge)
        layout.addWidget(name, 1)

    def set_current(self, is_current):
        self.setProperty("current", bool(is_current))
        self.style().unpolish(self)
        self.style().polish(self)


class LanguageDialog(QDialog):
    """Bezramkowe okno wyboru języka (Polski / English)."""

    def __init__(self, current_lang="", parent=None):
        super().__init__(parent)
        self.selected_language = None
        self._current_lang = current_lang if current_lang in SUPPORTED_LANGS else ""
        # Zamknięcie bez wyboru jest możliwe tylko wtedy, gdy język już ustawiono
        # (np. przy aktualizacji). Przy pierwszym uruchomieniu wybór jest wymagany.
        self._can_cancel = bool(self._current_lang)
        self._drag_offset = None

        self.setWindowTitle(
            f"{t('lang_select_title', 'pl')} / {t('lang_select_title', 'en')}"
        )
        self.setWindowFlags(
            Qt.Dialog | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setStyleSheet(STYLESHEET)

        self._build_ui()
        self.setFixedSize(self.sizeHint())
        self._center_on_screen()

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 24)  # miejsce na cień

        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(400)
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(80, 50, 200, 150))
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)

        root = QVBoxLayout(card)
        root.setContentsMargins(28, 20, 28, 22)
        root.setSpacing(0)

        # Pasek z przyciskiem zamknięcia (tylko gdy wolno zamknąć okno)
        top = QHBoxLayout()
        top.addStretch(1)
        if self._can_cancel:
            close_btn = QPushButton("✕")
            close_btn.setObjectName("closeButton")
            close_btn.setCursor(Qt.PointingHandCursor)
            close_btn.setFixedSize(28, 28)
            close_btn.clicked.connect(self.reject)
            top.addWidget(close_btn)
        else:
            top.addSpacing(28)
        root.addLayout(top)

        # Nagłówek dwujęzyczny
        title = QLabel(t("lang_select_prompt", "pl"))
        title.setObjectName("title")
        title.setAlignment(Qt.AlignCenter)
        title.setWordWrap(True)
        root.addWidget(title)

        subtitle = QLabel(t("lang_select_prompt", "en"))
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignCenter)
        root.addWidget(subtitle)
        root.addSpacing(22)

        # Przyciski języków
        self._buttons = []
        for index, code in enumerate(SUPPORTED_LANGS):
            button = LanguageButton(code)
            button.set_current(code == self._current_lang)
            button.clicked.connect(lambda _checked=False, c=code: self._choose(c))
            self._buttons.append(button)
            root.addWidget(button)
            if index < len(SUPPORTED_LANGS) - 1:
                root.addSpacing(12)
        root.addSpacing(18)

        # Podpowiedź dwujęzyczna
        hint = QLabel(
            f"{t('lang_select_hint', 'pl')}\n{t('lang_select_hint', 'en')}"
        )
        hint.setObjectName("hint")
        hint.setAlignment(Qt.AlignCenter)
        hint.setWordWrap(True)
        root.addWidget(hint)

        # Domyślnie fokus na aktualnym (lub pierwszym) języku
        focus_index = (
            SUPPORTED_LANGS.index(self._current_lang) if self._current_lang else 0
        )
        self._buttons[focus_index].setFocus()

    def _center_on_screen(self):
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        self.move(
            area.center().x() - self.width() // 2,
            area.center().y() - self.height() // 2,
        )

    # --------------------------------------------------------------- logika
    def _choose(self, code):
        """Zapisuje wybór w config.json i zamyka okno."""
        if code not in SUPPORTED_LANGS:
            code = DEFAULT_LANG
        # Gdy zapis się nie uda, program i tak działa w wybranym języku
        # w bieżącej sesji (okno zapyta ponownie przy następnym starcie).
        config.set_setting("language", code)
        self.selected_language = code
        self.accept()

    # -------------------------------------------------- zachowanie okna
    def reject(self):
        if self._can_cancel:
            super().reject()

    def closeEvent(self, event):
        if self._can_cancel or self.selected_language:
            event.accept()
        else:
            event.ignore()

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key_Left, Qt.Key_Up, Qt.Key_Right, Qt.Key_Down):
            focused = self.focusWidget()
            if focused in self._buttons:
                step = -1 if key in (Qt.Key_Left, Qt.Key_Up) else 1
                nxt = (self._buttons.index(focused) + step) % len(self._buttons)
                self._buttons[nxt].setFocus()
                return
        if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            focused = self.focusWidget()
            if isinstance(focused, LanguageButton):
                focused.click()
                return
        super().keyPressEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        # Płynne pojawianie się okna
        self.setWindowOpacity(0.0)
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(220)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        self._fade.start()
        self.raise_()
        self.activateWindow()

    # Przeciąganie okna myszką (okno nie ma paska tytułu)
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_offset = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)


# ---------------------------------------------------------------------------
# Funkcje pomocnicze używane przez resztę aplikacji
# ---------------------------------------------------------------------------

def needs_language_choice(argv=None):
    """True, gdy trzeba pokazać okno wyboru języka:
    brak (lub niepoprawny) język w config.json albo flaga --choose-lang."""
    if argv is None:
        argv = sys.argv[1:]
    if CHOOSE_LANG_FLAG in argv:
        return True
    current = config.get_setting("language", "")
    return not isinstance(current, str) or current not in SUPPORTED_LANGS


def get_current_language():
    """Zwraca zapisany kod języka (lub język domyślny, gdy brak)."""
    current = config.get_setting("language", "")
    if isinstance(current, str) and current in SUPPORTED_LANGS:
        return current
    return DEFAULT_LANG


def ask_language(parent=None):
    """Pokazuje okno i zwraca wybrany kod języka (albo None, gdy zamknięto
    okno bez wyboru — możliwe tylko, gdy język był już ustawiony)."""
    current = config.get_setting("language", "")
    dialog = LanguageDialog(current if isinstance(current, str) else "", parent)
    if dialog.exec() == QDialog.Accepted:
        return dialog.selected_language
    return None


def run_language_dialog_if_needed(argv=None, parent=None):
    """Główna funkcja dla main.py: w razie potrzeby pokazuje okno wyboru
    języka i zwraca aktualny kod języka ("pl" / "en").

    Tworzy QApplication, jeśli jeszcze nie istnieje."""
    if QApplication.instance() is None:
        QApplication(sys.argv if argv is None else [sys.argv[0], *argv])

    if needs_language_choice(argv):
        chosen = ask_language(parent)
        if chosen:
            return chosen
    return get_current_language()


if __name__ == "__main__":
    application = QApplication.instance() or QApplication(sys.argv)
    application.setFont(QFont("Segoe UI", 10))
    result = run_language_dialog_if_needed()
    print("Wybrany język:", result)
    print("Zapisano w:", config.get_config_path())
