"""ui_adaptive.py - wspólne elementy paneli o zmiennej szerokości i wysokości.

  * ElidedLabel    - jednowierszowa etykieta, która skraca tekst „…" do
                     aktualnej szerokości (pełny tekst trafia do dymka).
  * AdaptivePanel  - baza zakładek paska: podaje wysokość potrzebną przy danej
                     szerokości i zgłasza jej zmiany sygnałem height_changed.
  * button_width   - szerokość przycisku dla dowolnego napisu (do wyboru
                     między pełną a krótką etykietą).

Użycie w main.py:
    panel.height_changed.connect(lambda _h: ...przelicz wysokość paska...)
    wysokosc = panel.preferred_height(szerokosc_zawartosci)
"""

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

# szerokość przyjmowana, zanim panel dostanie prawdziwy rozmiar
# (domyślny rozwinięty pasek 480 px minus marginesy)
DEFAULT_WIDTH = 456


def button_width(button, text):
    """Szerokość, jaką miałby przycisk `button` z napisem `text` (z uwzględnieniem QSS)."""
    button.ensurePolished()
    metrics = button.fontMetrics()
    padding = button.sizeHint().width() - metrics.horizontalAdvance(button.text())
    return max(0, padding) + metrics.horizontalAdvance(text)


class ElidedLabel(QLabel):
    """Etykieta, która nigdy nie rozpycha układu - za długi tekst jest skracany."""

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._full_text = ""
        self.setTextFormat(Qt.PlainText)  # np. pytanie użytkownika to nie HTML
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.set_full_text(text)

    def full_text(self):
        return self._full_text

    def set_full_text(self, text):
        self._full_text = " ".join(str(text).split())
        self._elide()
        self.updateGeometry()

    def sizeHint(self):
        hint = super().sizeHint()
        width = self.fontMetrics().horizontalAdvance(self._full_text)
        return QSize(width + 2, hint.height())

    def minimumSizeHint(self):
        return QSize(0, super().minimumSizeHint().height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.FontChange, QEvent.StyleChange):
            self._elide()

    def _elide(self):
        shown = self.fontMetrics().elidedText(
            self._full_text, Qt.ElideRight, max(0, self.contentsRect().width())
        )
        if shown != self.text():
            self.setText(shown)
        self.setToolTip(self._full_text if shown != self._full_text else "")


class AdaptivePanel(QWidget):
    """Baza zakładki, której wysokość zależy od zawartości i szerokości.

    Podklasa implementuje:
      _height_for(width)  - wysokość potrzebna przy tej szerokości,
      _adapt(width)       - (opcjonalnie) np. krótsze etykiety na wąskim pasku.
    """

    height_changed = Signal(int)  # nowa preferowana wysokość (px)
    MIN_WIDTH = 240               # poniżej tej szerokości nie gwarantujemy układu

    def __init__(self, parent=None):
        super().__init__(parent)
        self._reported_height = None
        self._height_timer = QTimer(self)  # skleja serię zmian w jeden sygnał
        self._height_timer.setSingleShot(True)
        self._height_timer.timeout.connect(self._report_height)

    # ---------------------------------------------------------- rozmiary
    def preferred_height(self, width=None):
        """Wysokość, przy której nic nie jest ucięte (dla podanej szerokości)."""
        if width is None:
            width = self.width() if self.testAttribute(Qt.WA_Resized) else DEFAULT_WIDTH
        self.ensurePolished()
        return self._height_for(max(int(width), self.MIN_WIDTH))

    def sizeHint(self):
        width = self.width() if self.testAttribute(Qt.WA_Resized) else DEFAULT_WIDTH
        return QSize(width, self.preferred_height(width))

    def minimumSizeHint(self):
        # własne minimum: długie etykiety nie mogą wymuszać szerszego paska
        height = self.layout().minimumSize().height() if self.layout() else 0
        return QSize(self.MIN_WIDTH, height)

    def refresh_height(self):
        """Wywołaj po każdej zmianie zawartości, która może zmienić wysokość."""
        self.updateGeometry()
        self._height_timer.start(0)

    def _report_height(self):
        height = self.preferred_height()
        if height != self._reported_height:
            self._reported_height = height
            self.updateGeometry()
            self.height_changed.emit(height)

    # ---------------------------------------------------------- zdarzenia
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self._adapt(event.size().width())
            self.refresh_height()

    # ---------------------------------------------------------- do nadpisania
    def _height_for(self, width):
        raise NotImplementedError

    def _adapt(self, width):
        pass
