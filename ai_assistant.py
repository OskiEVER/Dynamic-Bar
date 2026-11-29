"""Asystent AI (Google Gemini) dla DynamicBar.

Zawartość zakładki „Gemini" w rozwiniętym pasku:
  * AIAssistantPanel - czat: pole pytania (Enter wysyła), fioletowo-niebieski
                       pasek ładowania, przewijana odpowiedź (Markdown) oraz
                       przyciski „Kopiuj odpowiedź" i „Nowy czat".
                       Bez klucza API pokazuje kartę z przyciskiem otwierającym
                       okno Ustawień.
  * GeminiWorker     - QThread wysyłający zapytanie do API Gemini (REST,
                       wyłącznie biblioteka standardowa: urllib - bez
                       dodatkowych zależności).

Układ dopasowuje się do szerokości paska (zawijanie i skracanie tekstów,
krótsze etykiety), a wysokość - do długości odpowiedzi, w granicach
VIEW_MIN_IDEAL..VIEW_MAX_IDEAL (preferred_height / sygnał height_changed).

Klucz API pochodzi z config.json (gemini_api_key); panel dostaje go od
modułu w main.py i odświeża po każdej zmianie konfiguracji (set_api_key
odświeża też teksty zgodnie z aktualnym językiem).

Modele (config.json, wszystkie pola opcjonalne):
  gemini_model            - preferowany model (pusty = GEMINI_MODEL),
  gemini_fallback_models  - modele zapasowe po przecinku (pusty = lista wbudowana),
  gemini_auto_fallback    - false = bez modeli zapasowych.
Zapytanie trafia najpierw do modelu preferowanego; gdy ten jest niedostępny (404),
przeciążony (500/503) albo wyczerpał limit (429), próbowany jest następny.
Błędy kluczy, uprawnień, rozliczeń i sieci kończą zapytanie od razu - zmiana
modelu by ich nie naprawiła. Model, który zwrócił 404, jest pomijany przez
kilkadziesiąt minut, żeby nie tracić czasu na każde kolejne pytanie.

Wątki: żądania HTTP idą wyłącznie w GeminiWorker (QThread); do interfejsu wracają
sygnałami z samymi typami prostymi (int/str), dostarczanymi kolejką zdarzeń.

Błędy: użytkownik widzi konkretny powód - osobne komunikaty dla braku klucza,
błędnego klucza, braku uprawnień, limitu minutowego, dziennej kwoty, wyczerpanych
środków, błędu sieci i błędu odpowiedzi API - razem ze szczegółami z serwera
(kod HTTP, status, treść błędu, model). Pełne szczegóły trafiają też do konsoli
i do pliku %APPDATA%\\DynamicBar\\gemini.log (klucz API jest z logów wycinany).

Wszystkie napisy (łącznie z komunikatami błędów i promptem systemowym)
pochodzą z locales.py.
"""

import errno
import html
import http.client
import json
import logging
import math
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QEvent, QRect, QRectF, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QTextCursor,
    QTextOption,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

import config
from locales import current_language, t, tr
from ui_adaptive import DEFAULT_WIDTH, AdaptivePanel, ElidedLabel, button_width
from widgets import BG_CARD, BG_DEEP, BORDER_SOFT, MUTED, SKY, TEXT

# --------------------------------------------------------------------------
# Ustawienia API
# --------------------------------------------------------------------------
# Adres i format żądania zgodne z REST API Gemini (v1beta):
#   POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent
#   nagłówki: Content-Type: application/json, x-goog-api-key: <klucz>
#   treść:    {"systemInstruction": {"parts": [{"text": ...}]},
#              "contents": [{"role": "user"|"model", "parts": [{"text": ...}]}],
#              "generationConfig": {...}}
#   odpowiedź: {"candidates": [{"content": {"parts": [{"text": ...}]}, "finishReason": ...}]}
#   błąd:      {"error": {"code": 404, "message": ..., "status": "NOT_FOUND", "details": [...]}}
#
# Modele (stan na listopad 2026, wg ai.google.dev/gemini-api/docs/deprecations):
#   gemini-3.8-flash       - aktualny model domyślny (GA),
#   gemini-3.6-flash       - poprzednia generacja, nadal wspierana,
#   gemini-3.5-flash-lite  - tańszy i szybszy, często ma wolny limit, gdy główny się wyczerpie,
#   gemini-2.5-flash-lite  - ostatnia deska ratunku (bez ogłoszonej daty wyłączenia).
# Celowo NIE ma tu gemini-2.5-flash ani gemini-2.5-pro: są wycofywane, dostępne
# tylko dla projektów z wcześniejszym użyciem (nowy klucz dostaje 404), a od
# 1 grudnia 2026 Google przekierowuje je na inne modele. Nie ma też aliasu
# „gemini-flash-latest”, który zmienia się bez ostrzeżenia.
# Parametry próbkowania (temperature, topP, topK) są w rodzinie Gemini 3
# przestarzałe, więc żądanie ich nie wysyła.
GEMINI_MODEL = "gemini-3.8-flash"
GEMINI_FALLBACK_MODELS = ("gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite")
API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
API_URL = API_BASE_URL + "/models/{model}:generateContent"
MODELS_URL = API_BASE_URL + "/models"
REQUEST_TIMEOUT = 90          # sekundy na jedno żądanie (modele „myślące” odpowiadają wolniej)
TOTAL_DEADLINE = 180          # sekundy na wszystkie próby (modele) razem
MIN_RETRY_TIME = 8            # nie zaczynamy kolejnej próby, jeśli zostało mniej sekund
LIST_MODELS_TIMEOUT = 10      # sekundy - diagnostyka, gdy żaden model nie istnieje
MODEL_SKIP_SECONDS = 1800     # tyle czasu pomijamy model, który zwrócił 404
# Błędy, po których warto spróbować innego modelu. Pozostałe (klucz, uprawnienia,
# rozliczenia, sieć, filtry bezpieczeństwa) kończą zapytanie od razu.
FALLBACK_KINDS = frozenset({"model_not_found", "rate_limit", "quota_daily", "server_500", "server_503"})
# Błędy, przy których pomaga zmiana klucza w ustawieniach (panel dopisuje podpowiedź).
KEY_PROBLEM_KINDS = frozenset(
    {"no_key", "bad_key", "key_rejected", "key_leaked", "key_restricted", "forbidden", "api_disabled"}
)
MAX_HISTORY_MESSAGES = 8      # ile ostatnich wiadomości (pytania + odpowiedzi) wysyłać jako kontekst
VIEW_MIN_HEIGHT = 56          # tyle zostaje na odpowiedź na bardzo niskim pasku
VIEW_MIN_IDEAL = 96           # preferowana wysokość pustego / krótkiego okna odpowiedzi
VIEW_MAX_IDEAL = 280          # powyżej odpowiedź się przewija
VIEW_CHROME_X = 18            # ramka 1 px + padding 8 px z obu stron (PANEL_QSS)
VIEW_CHROME_Y = 14            # ramka 1 px + padding 6 px z góry i z dołu
SCROLLBAR_WIDTH = 8           # szerokość pionowego paska przewijania (PANEL_QSS)
MIN_STATUS_WIDTH = 90         # tyle miejsca zostawiamy na status obok przycisków

AI_VIOLET = "#8B5CF6"
AI_BLUE = "#3B82F6"


# --------------------------------------------------------------------------
# Logowanie (konsola + %APPDATA%\DynamicBar\gemini.log)
# --------------------------------------------------------------------------
LOGGER = logging.getLogger("dynamicbar.gemini")
LOG_FILENAME = "gemini.log"
LOG_PATH = None  # ustawiane w _setup_logging(); None = brak pliku logu
_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")


class _RedactFilter(logging.Filter):
    """Zasłania wszystko, co wygląda jak klucz API Google, zanim trafi do logu."""

    def filter(self, record):
        try:
            record.msg = _KEY_PATTERN.sub("AIza***", record.getMessage())
            record.args = ()
        except Exception:
            pass
        return True


def _setup_logging():
    global LOG_PATH
    if LOGGER.handlers:
        return
    LOGGER.setLevel(logging.DEBUG)
    LOGGER.propagate = False
    LOGGER.addFilter(_RedactFilter())
    formatter = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s")

    if sys.stderr is not None:  # pythonw.exe nie ma konsoli
        console = logging.StreamHandler(sys.stderr)
        console.setLevel(logging.INFO)
        console.setFormatter(formatter)
        LOGGER.addHandler(console)

    try:
        directory = config.get_config_dir()
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / LOG_FILENAME
        file_handler = RotatingFileHandler(
            path, maxBytes=512 * 1024, backupCount=2, encoding="utf-8"
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        LOGGER.addHandler(file_handler)
        LOG_PATH = str(path)
    except OSError as exc:
        LOGGER.warning("Nie można utworzyć pliku logu: %s", exc)


_setup_logging()


def configured_model():
    """Model preferowany z config.json (pole gemini_model); pusty = domyślny."""
    try:
        return str(config.get_setting("gemini_model", "") or "").strip()
    except Exception:
        return ""


def _split_models(value):
    return [part for part in re.split(r"[,;\s]+", str(value or "").strip("\"'")) if part]


def _strip_prefix(name):
    name = str(name or "").strip().strip("\"'")
    return name[len("models/"):] if name.startswith("models/") else name


def model_chain():
    """Modele do wypróbowania po kolei: preferowany, potem zapasowe.

    Czyta config.json, więc wołaj z wątku głównego i przekaż wynik workerowi.
    Nazwy nie są tu walidowane - robi to ask_gemini_ex (błąd trafi do użytkownika)."""
    chain = [_strip_prefix(configured_model() or GEMINI_MODEL)]
    try:
        auto = config.get_setting("gemini_auto_fallback", True)
        custom = _split_models(config.get_setting("gemini_fallback_models", ""))
    except Exception:
        auto, custom = True, []
    if auto is not False:
        chain.extend(_strip_prefix(name) for name in (custom or GEMINI_FALLBACK_MODELS))
    return list(dict.fromkeys(name for name in chain if name))


# --------------------------------------------------------------------------
# Komunikacja z Gemini
# --------------------------------------------------------------------------
class GeminiError(Exception):
    """Błąd z czytelnym komunikatem dla użytkownika.

    summary     - krótki opis w języku aplikacji (locales.py),
    detail      - szczegóły techniczne: kod HTTP, status i treść błędu z serwera,
                  model, adres URL, typ wyjątku (w kolejnych wierszach),
    http_status - kod HTTP, jeśli błąd pochodzi z odpowiedzi serwera,
    kind        - krótka etykieta rodzaju błędu (logika panelu, fallback, logi).
    str(błąd) = summary + "\n" + detail.
    """

    def __init__(self, summary, detail="", http_status=None, kind=""):
        super().__init__(summary)
        self.summary = summary
        self.detail = detail
        self.http_status = http_status
        self.kind = kind

    def __str__(self):
        return f"{self.summary}\n{self.detail}" if self.detail else self.summary


class GeminiCancelled(Exception):
    """Zapytanie przerwane przez użytkownika („Nowy czat”, zamknięcie programu)."""


def _clip(text, limit=300):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _clean_api_key(api_key, lang):
    key = str(api_key or "").strip().strip("\"'").strip()
    if not key:
        LOGGER.error("Brak klucza API Gemini")
        raise GeminiError(t("ai_err_no_key", lang), kind="no_key")
    if not key.isascii() or any(ch.isspace() for ch in key):
        LOGGER.error("Klucz API zawiera niedozwolone znaki (długość=%d)", len(key))
        raise GeminiError(t("ai_err_bad_key_chars", lang), kind="bad_key")
    return key


def _normalize_model(model, lang):
    name = _strip_prefix(model)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._\-]{0,63}", name):
        LOGGER.error("Nieprawidłowa nazwa modelu: %r", model)
        raise GeminiError(t("ai_err_bad_model", lang, model=_clip(model, 60)), kind="bad_model")
    return name


def _prepare_contents(contents, lang):
    """Porządkuje rozmowę przed wysłaniem (reguły Gemini 3): bez pustych wiadomości,
    bez dwóch tur tej samej roli z rzędu, bez „wstępnie wypełnionej” tury modelu
    na początku i z niepustym pytaniem użytkownika na końcu."""
    cleaned = []
    for item in contents or []:
        if not isinstance(item, dict):
            continue
        role = "model" if item.get("role") == "model" else "user"
        parts = item.get("parts") or []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
        if not text:
            continue
        if cleaned and cleaned[-1]["role"] == role:
            cleaned[-1]["parts"][0]["text"] += "\n\n" + text
        elif not cleaned and role == "model":
            continue
        else:
            cleaned.append({"role": role, "parts": [{"text": text}]})
    while cleaned and cleaned[-1]["role"] != "user":
        cleaned.pop()
    if not cleaned:
        raise GeminiError(t("ai_err_empty_prompt", lang), kind="empty_prompt")
    return cleaned


def _parse_retry_seconds(value):
    match = re.search(r"([\d.]+)\s*s", str(value or ""))
    if not match:
        return None
    try:
        return max(1, math.ceil(float(match.group(1))))
    except ValueError:
        return None


def _error_info(body):
    """Wyciąga z treści błędu: message, status, reason, retry_seconds, quota_ids, raw."""
    raw = body.decode("utf-8", "replace").strip() if body else ""
    info = {
        "message": "", "status": "", "reason": "",
        "retry_seconds": None, "quota_ids": [], "raw": raw,
    }
    try:
        parsed = json.loads(raw)
    except ValueError:
        # nie-JSON (np. HTML z proxy / zapory) - pokazujemy początek treści bez znaczników
        info["message"] = _clip(re.sub(r"<[^>]+>", " ", raw), 200)
        return info

    if isinstance(parsed, list) and parsed:
        parsed = parsed[0]
    error = parsed.get("error") if isinstance(parsed, dict) else None
    if isinstance(error, str):
        info["message"] = _clip(error)
    elif isinstance(error, dict):
        info["message"] = _clip(error.get("message", ""))
        info["status"] = str(error.get("status") or "")
        for item in error.get("details") or []:
            if not isinstance(item, dict):
                continue
            if item.get("reason") and not info["reason"]:
                info["reason"] = str(item["reason"])
            if item.get("retryDelay") and info["retry_seconds"] is None:
                info["retry_seconds"] = _parse_retry_seconds(item["retryDelay"])
            for violation in item.get("violations") or []:  # google.rpc.QuotaFailure
                if isinstance(violation, dict):
                    quota = str(violation.get("quotaId") or violation.get("quotaMetric") or "")
                    if quota:
                        info["quota_ids"].append(quota)
    elif isinstance(parsed, dict):
        info["message"] = _clip(raw, 200)
    return info


def _http_failure(code, body, lang, model):
    """Zamienia odpowiedź HTTP z błędem na GeminiError z konkretnym powodem."""
    info = _error_info(body)
    text = info["message"].lower()
    reason = info["reason"]
    key_bad = (
        reason in ("API_KEY_INVALID", "API_KEY_EXPIRED")
        or "api key not valid" in text
        or "api key expired" in text
        or "api_key_invalid" in text
    )
    with_endpoint = False
    kind = f"http_{code}"

    if key_bad or code == 401:
        summary, kind = t("ai_err_key_rejected", lang), "key_rejected"
    elif code == 402:
        summary, kind = t("ai_err_credits", lang), "credits"
    elif code == 403:
        if "leaked" in text:
            summary, kind = t("ai_err_key_leaked", lang), "key_leaked"
        elif reason == "SERVICE_DISABLED" or "has not been used in project" in text:
            summary, kind = t("ai_err_api_disabled", lang), "api_disabled"
        elif reason.startswith("API_KEY_") and reason.endswith("_BLOCKED"):
            summary, kind = t("ai_err_key_restricted", lang), "key_restricted"
        else:
            summary, kind = t("ai_err_forbidden", lang), "forbidden"
    elif code == 400 and info["status"] == "FAILED_PRECONDITION":
        summary, kind = t("ai_err_precondition", lang), "precondition"
    elif code == 400:
        summary, kind = t("ai_err_bad_request", lang), "bad_request"
    elif code == 404:
        summary, kind = t("ai_err_model_unavailable", lang, model=model), "model_not_found"
        with_endpoint = True
    elif code == 429:
        if any(("PerDay" in q or "Daily" in q) for q in info["quota_ids"]):
            summary, kind = t("ai_err_quota_daily", lang), "quota_daily"
        else:
            summary, kind = t("ai_err_rate_limit", lang), "rate_limit"
            if info["retry_seconds"]:
                summary += " " + t("ai_err_retry_in", lang, seconds=info["retry_seconds"])
    elif code == 500:
        summary, kind = t("ai_err_internal", lang), "server_500"
    elif code == 503:
        summary, kind = t("ai_err_service_unavailable", lang), "server_503"
    elif code == 504:
        summary, kind = t("ai_err_gateway_timeout", lang), "server_504"
    else:
        summary = t("ai_err_server", lang, code=code)

    head = f"HTTP {code}"
    if info["status"]:
        head += f" {info['status']}"
    if reason:
        head += f" ({reason})"
    if info["message"]:
        head += f": {info['message']}"
    second = f"Model: {model}"
    if info["quota_ids"]:
        second += " · Quota: " + _clip(", ".join(dict.fromkeys(info["quota_ids"])), 160)
    if with_endpoint:
        second += f" · URL: {API_URL.format(model=model)}"

    LOGGER.error(
        "Błąd HTTP %s status=%s reason=%s model=%s | wiadomość: %s | treść: %s",
        code, info["status"] or "-", reason or "-", model,
        info["message"] or "-", _clip(info["raw"], 2000) or "(pusta)",
    )
    return GeminiError(summary, f"{head}\n{second}", http_status=code, kind=kind)


# Kody „sieć niedostępna” (Linux / Windows WSAENETUNREACH, WSAEHOSTUNREACH).
_UNREACHABLE_ERRNOS = {errno.ENETUNREACH, errno.EHOSTUNREACH, 10051, 10065}


def _network_failure(exc, lang, model, timeout):
    """Zamienia wyjątek sieciowy (DNS, SSL, timeout, reset połączenia...) na GeminiError."""
    reason = exc.reason if isinstance(exc, urllib.error.URLError) else exc
    is_ssl = isinstance(reason, ssl.SSLError)
    if isinstance(reason, (socket.timeout, TimeoutError)) or (
        is_ssl and "timed out" in str(reason).lower()
    ):
        summary, kind = t("ai_err_timeout", lang, seconds=round(timeout)), "timeout"
    elif isinstance(reason, ssl.SSLCertVerificationError):
        summary, kind = t("ai_err_ssl_cert", lang), "ssl_cert"
    elif is_ssl:
        summary, kind = t("ai_err_ssl", lang), "ssl"
    elif isinstance(reason, socket.gaierror) or getattr(reason, "errno", None) in _UNREACHABLE_ERRNOS:
        summary, kind = t("ai_err_no_connection", lang), "dns"
    else:
        summary, kind = t("ai_err_connection", lang), "connection"

    detail = (
        f"{type(reason).__name__}: {_clip(reason) or '-'}\n"
        f"Model: {model} · URL: {API_URL.format(model=model)}"
    )
    LOGGER.error("Błąd sieci (%s) model=%s: %r", kind, model, reason)
    return GeminiError(summary, detail, kind=kind)


def _invalid_response(lang, model, problem, raw):
    snippet = _clip(raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw, 300)
    LOGGER.error("Nieprawidłowa odpowiedź (model=%s): %s | treść: %s", model, problem, snippet or "(pusta)")
    detail = f"{problem}\nModel: {model}"
    if snippet:
        detail += f"\n{snippet}"
    return GeminiError(t("ai_err_invalid_response", lang), detail, kind="invalid_response")


def _list_generate_models(api_key):
    """Diagnostyka po 404: modele z generateContent dostępne dla tego klucza.
    Działa „best effort" - każdy błąd daje pustą listę."""
    request = urllib.request.Request(
        MODELS_URL + "?pageSize=1000",
        headers={"x-goog-api-key": api_key, "Accept": "application/json"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=LIST_MODELS_TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        LOGGER.warning("Nie udało się pobrać listy modeli: %r", exc)
        return []

    skip = ("tts", "image", "embed", "live", "audio", "robotics", "transcribe", "omni", "veo", "imagen")
    items = data.get("models") if isinstance(data, dict) else None
    names = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        name = _strip_prefix(item.get("name", ""))
        methods = item.get("supportedGenerationMethods") or []
        if (
            "generateContent" in methods
            and name.startswith("gemini")
            and not any(word in name for word in skip)
        ):
            names.append(name)
    names = sorted(set(names), reverse=True)[:8]
    LOGGER.info("Modele z generateContent dostępne dla klucza: %s", ", ".join(names) or "(brak)")
    return names


def _extract_text(data, lang, model):
    """Wyciąga tekst odpowiedzi z candidates[].content.parts[].text (bez „myśli”)."""
    candidates = data.get("candidates") or []
    if not candidates or not isinstance(candidates[0], dict):
        feedback = data.get("promptFeedback") or {}
        block = feedback.get("blockReason")
        if block:
            detail = f"blockReason: {block}"
            if feedback.get("blockReasonMessage"):
                detail += f" – {_clip(feedback['blockReasonMessage'])}"
            LOGGER.error("Zapytanie zablokowane (model=%s): %s", model, detail)
            raise GeminiError(t("ai_err_blocked_prompt", lang), f"{detail}\nModel: {model}", kind="blocked")
        snippet = _clip(json.dumps(data, ensure_ascii=False), 300)
        LOGGER.error("Odpowiedź bez 'candidates' (model=%s): %s", model, snippet)
        raise GeminiError(t("ai_err_no_answer", lang), f"{snippet}\nModel: {model}", kind="no_answer")

    candidate = candidates[0]
    parts = (candidate.get("content") or {}).get("parts") or []
    text = "".join(
        part.get("text", "")
        for part in parts
        if isinstance(part, dict) and not part.get("thought")
    ).strip()
    finish = candidate.get("finishReason") or "-"
    if text:
        if finish not in ("STOP", "-"):
            LOGGER.warning("Odpowiedź zakończona z finishReason=%s (model=%s)", finish, model)
        return text

    detail = f"finishReason: {finish}"
    if candidate.get("finishMessage"):
        detail += f" – {_clip(candidate['finishMessage'])}"
    detail += f"\nModel: {model}"
    LOGGER.error("Pusta odpowiedź (model=%s, finishReason=%s)", model, finish)
    if finish in ("SAFETY", "RECITATION", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII"):
        raise GeminiError(t("ai_err_blocked_answer", lang), detail, kind="blocked")
    raise GeminiError(t("ai_err_empty", lang), detail, kind="empty")


def _generate(api_key, contents, model, timeout, lang):
    """Jedno żądanie generateContent dla jednego modelu. Rzuca GeminiError."""
    url = API_URL.format(model=model)
    payload = {
        "systemInstruction": {"parts": [{"text": t("ai_system_prompt", lang)}]},
        "contents": contents,
        # bez generationConfig: temperature/topP/topK są w Gemini 3 przestarzałe
    }
    data_bytes = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data_bytes,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            # klucz w nagłówku, a nie w adresie URL - nie trafi do komunikatów błędów
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    LOGGER.info(
        "Żądanie POST %s (wiadomości=%d, %d B, timeout=%.0f s)",
        url, len(contents), len(data_bytes), timeout,
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read()
        except Exception:
            body = b""
        raise _http_failure(exc.code, body, lang, model) from None
    except (OSError, http.client.HTTPException) as exc:  # URLError, SSL, timeout, reset...
        raise _network_failure(exc, lang, model, timeout) from None

    LOGGER.info("Odpowiedź HTTP OK po %.1f s (%d B)", time.monotonic() - started, len(raw))

    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:  # JSONDecodeError dziedziczy po ValueError
        raise _invalid_response(lang, model, f"{type(exc).__name__}: {exc}", raw) from None
    if not isinstance(data, dict):
        raise _invalid_response(lang, model, f"oczekiwano obiektu JSON, jest: {type(data).__name__}", raw)
    if isinstance(data.get("error"), dict):  # błąd w treści odpowiedzi 200
        code = data["error"].get("code")
        raise _http_failure(code if isinstance(code, int) else 500, raw, lang, model)
    return _extract_text(data, lang, model)


# Modele, które zwróciły 404 dla danego klucza: {(hash klucza, model): moment, do którego pomijamy}.
_UNAVAILABLE_MODELS = {}
# Ważność błędów przy wyborze komunikatu, gdy zawiodło kilka modeli: im wyżej, tym bardziej
# „prawdziwa” przyczyna (limit ważniejszy niż przeciążenie, a to ważniejsze niż 404 jednego modelu).
_FAILURE_RANK = {"model_not_found": 0, "server_500": 1, "server_503": 1, "rate_limit": 2, "quota_daily": 3}


def _first_line(error):
    return (error.detail or error.summary).split("\n", 1)[0]


def _combine_failures(attempts, api_key, lang):
    """Składa jeden błąd z nieudanych prób. Nic nie jest ukrywane: komunikat pochodzi
    od najpoważniejszej przyczyny, a szczegóły wymieniają każdy model i jego błąd."""
    first_name, first = attempts[0]
    # błąd spoza listy fallbacków (np. zły klucz) przerwał łańcuch i jest ostatni - on rządzi
    last = attempts[-1][1]
    if last.kind not in FALLBACK_KINDS:
        chosen = last
    else:
        chosen = max((err for _, err in attempts), key=lambda e: _FAILURE_RANK.get(e.kind, 0))

    names = [name for name, _ in attempts]
    all_missing = all(err.kind == "model_not_found" for _, err in attempts)

    if len(attempts) == 1 and not all_missing:
        return first
    if len(attempts) == 1:
        detail_lines = [first.detail] if first.detail else []
        summary = first.summary
    else:
        detail_lines = [t("ai_err_attempts", lang)]
        detail_lines += [f"{name} → {_first_line(err)}" for name, err in attempts]
        summary = chosen.summary
        if all_missing:
            summary = t("ai_err_model_unavailable", lang, model=" / ".join(names))

    if all_missing:  # żaden model nie istnieje dla tego klucza - pokaż, co jest dostępne
        available = _list_generate_models(api_key)
        if available:
            detail_lines.append(t("ai_err_models_available", lang, models=", ".join(available)))
        detail_lines.append(t("ai_err_model_hint", lang))
        return GeminiError(
            summary, "\n".join(detail_lines), http_status=404, kind="models_exhausted"
        )
    return GeminiError(summary, "\n".join(detail_lines), http_status=chosen.http_status, kind=chosen.kind)


def ask_gemini_ex(api_key, contents, models=None, timeout=REQUEST_TIMEOUT, lang=None, should_stop=None):
    """Wysyła rozmowę do Gemini i zwraca (tekst odpowiedzi, użyty model).

    models=None  -> model_chain() z config.json (preferowany + zapasowe),
    models=[...] -> dokładnie te modele, po kolei,
    should_stop  -> funkcja bez argumentów; gdy zwróci True, rzucany jest GeminiCancelled.
    Rzuca GeminiError (komunikat w języku `lang`, szczegóły techniczne w .detail);
    ten sam komunikat trafia do logu konsoli i pliku w AppData."""
    lang = lang or current_language()
    key = _clean_api_key(api_key, lang)
    contents = _prepare_contents(contents, lang)
    names = list(dict.fromkeys(_normalize_model(m, lang) for m in (models or model_chain())))

    # model, który niedawno zwrócił 404 dla tego klucza, pomijamy (chyba że to wszystko, co mamy)
    now = time.monotonic()
    key_id = hash(key)
    candidates = [m for m in names if _UNAVAILABLE_MODELS.get((key_id, m), 0) <= now] or names

    started = time.monotonic()
    attempts = []  # [(model, GeminiError)]
    for index, name in enumerate(candidates):
        if should_stop and should_stop():
            raise GeminiCancelled()
        remaining = TOTAL_DEADLINE - (time.monotonic() - started)
        if attempts and remaining < MIN_RETRY_TIME:
            LOGGER.warning("Koniec czasu na kolejne próby (zostało %.0f s) - przerywam", remaining)
            break
        try:
            text = _generate(key, contents, name, max(5.0, min(timeout, remaining)), lang)
        except GeminiError as exc:
            attempts.append((name, exc))
            if exc.kind == "model_not_found":
                _UNAVAILABLE_MODELS[(key_id, name)] = time.monotonic() + MODEL_SKIP_SECONDS
            if exc.kind not in FALLBACK_KINDS or index + 1 >= len(candidates):
                break
            LOGGER.warning("Model %s: %s - próbuję %s", name, exc.kind, candidates[index + 1])
            continue
        if attempts:
            LOGGER.warning(
                "Użyto modelu zapasowego %s (wcześniej: %s)",
                name, ", ".join(f"{n}={e.kind}" for n, e in attempts),
            )
        return text, name

    for name in names:  # każdy model zawiódł - następne pytanie ma spróbować od nowa
        if (key_id, name) in _UNAVAILABLE_MODELS and all(e.kind == "model_not_found" for _, e in attempts):
            _UNAVAILABLE_MODELS.pop((key_id, name), None)
    raise _combine_failures(attempts, key, lang)


def ask_gemini(api_key, contents, model=None, timeout=REQUEST_TIMEOUT, lang=None):
    """Zgodna wstecz nakładka na ask_gemini_ex: zwraca sam tekst odpowiedzi.

    model=None -> preferowany + zapasowe z config.json; model="..." -> tylko ten model."""
    text, _used = ask_gemini_ex(
        api_key, contents, models=[model] if model else None, timeout=timeout, lang=lang
    )
    return text


# Wątki żyją niezależnie od panelu (panel może zostać przebudowany w trakcie
# zapytania), więc trzymamy je tutaj aż do zakończenia.
_ACTIVE_WORKERS = set()


class GeminiWorker(QThread):
    """Wysyła jedno zapytanie do Gemini w osobnym wątku (interfejs nie jest blokowany).

    Do wątku głównego wracają tylko typy proste (int/str) - bez obiektów Qt i bez
    wyjątków - więc dostarczanie sygnałów kolejką zdarzeń jest bezpieczne."""

    succeeded = Signal(int, str, str)       # (id zapytania, tekst odpowiedzi, użyty model)
    failed = Signal(int, str, str, str)     # (id zapytania, rodzaj błędu, komunikat, szczegóły)

    def __init__(self, request_id, api_key, contents, lang=None, models=None, model=None):
        super().__init__()
        self._request_id = request_id
        self._api_key = api_key
        self._contents = contents
        # język i modele ustalamy w wątku głównym - wątek roboczy nie czyta konfiguracji
        self._lang = lang or current_language()
        self._models = list(models) if models else ([model] if model else model_chain())
        _ACTIVE_WORKERS.add(self)
        self.finished.connect(self._cleanup)

    def cancel(self):
        """Prosi o przerwanie: wynik zostanie odrzucony, a kolejne modele nie będą próbowane.
        Trwające żądanie HTTP kończy się samo (timeout) - nie da się go bezpiecznie ubić."""
        self.requestInterruption()

    def run(self):
        try:
            text, used = ask_gemini_ex(
                self._api_key, self._contents, models=self._models, lang=self._lang,
                should_stop=self.isInterruptionRequested,
            )
        except GeminiCancelled:
            LOGGER.info("Zapytanie %d przerwane", self._request_id)
        except GeminiError as exc:
            self.failed.emit(self._request_id, exc.kind, exc.summary, exc.detail)
        except Exception as exc:  # nieoczekiwany błąd nie może zabić aplikacji
            LOGGER.exception("Nieoczekiwany wyjątek w wątku Gemini")
            self.failed.emit(
                self._request_id, "unexpected",
                t("ai_err_unexpected", self._lang, error=f"{type(exc).__name__}: {exc}"), "",
            )
        else:
            if not self.isInterruptionRequested():
                self.succeeded.emit(self._request_id, text, used)

    def _cleanup(self):
        _ACTIVE_WORKERS.discard(self)
        self.deleteLater()


def shutdown_workers():
    """Zatrzymuje trwające zapytania przy zamykaniu programu."""
    workers = list(_ACTIVE_WORKERS)
    for worker in workers:
        try:
            worker.cancel()
        except RuntimeError:  # obiekt C++ już usunięty
            pass
    deadline = time.monotonic() + 1.0
    for worker in workers:
        try:
            if not worker.wait(max(0, int((deadline - time.monotonic()) * 1000))):
                # ostatnia deska ratunku: wątek tkwi w blokującym odczycie z sieci
                LOGGER.warning("Wątek Gemini nie zakończył się w czasie - wymuszam zatrzymanie")
                worker.terminate()
                worker.wait(500)
        except RuntimeError:
            pass


# --------------------------------------------------------------------------
# Animacja ładowania
# --------------------------------------------------------------------------
class LoadingBar(QWidget):
    """Cienki pasek z fioletowo-niebieskim „przelewającym się" gradientem."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(4)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._active = False
        self._timer = QTimer(self)
        self._timer.setInterval(25)
        self._timer.timeout.connect(self.update)

    def set_active(self, active):
        self._active = bool(active)
        if self._active:
            self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = QRectF(self.rect())
        radius = rect.height() / 2
        track = QPainterPath()
        track.addRoundedRect(rect, radius, radius)
        painter.fillPath(track, QColor(255, 255, 255, 18))
        if not self._active:
            return

        painter.setClipPath(track)
        phase = (time.monotonic() * 0.9) % 2.0
        pos = phase if phase <= 1.0 else 2.0 - phase
        eased = 0.5 - 0.5 * math.cos(math.pi * pos)

        seg = rect.width() * 0.4
        x = -seg / 2 + eased * rect.width()
        gradient = QLinearGradient(x, 0, x + seg, 0)
        violet_clear, violet = QColor(AI_VIOLET), QColor(AI_VIOLET)
        blue, blue_clear = QColor(AI_BLUE), QColor(AI_BLUE)
        violet_clear.setAlpha(0)
        blue_clear.setAlpha(0)
        gradient.setColorAt(0.0, violet_clear)
        gradient.setColorAt(0.3, violet)
        gradient.setColorAt(0.7, blue)
        gradient.setColorAt(1.0, blue_clear)
        painter.fillRect(QRectF(x, 0, seg, rect.height()), gradient)


# --------------------------------------------------------------------------
# Okno odpowiedzi
# --------------------------------------------------------------------------
class AnswerView(QTextBrowser):
    """Przeglądarka odpowiedzi, która zna wysokość swojej zawartości."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hint = ""
        self.setObjectName("AiView")
        self.setOpenExternalLinks(True)
        # długie adresy i „słowa" bez spacji łamią się zamiast wystawać
        self.setWordWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        self.setMinimumHeight(VIEW_MIN_HEIGHT)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)

    def set_hint(self, text):
        """Tekst zastępczy pustego okna. Rysujemy go sami, bo placeholder Qt
        pokazuje tylko pierwszy wiersz i nie zawija długich linii."""
        self._hint = text
        self.viewport().update()
        self.updateGeometry()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._hint and self.document().isEmpty():
            margin = int(self.document().documentMargin())
            painter = QPainter(self.viewport())
            painter.setPen(QColor(MUTED))
            painter.drawText(
                self.viewport().rect().adjusted(margin, margin, -margin, -margin),
                Qt.TextWordWrap,
                self._hint,
            )

    def set_answer(self, markdown):
        self.setMarkdown(markdown)
        self._wrap_code_blocks()
        self.verticalScrollBar().setValue(0)

    def ideal_height(self, width):
        """Wysokość mieszcząca całą treść przy szerokości `width` (z limitami)."""
        self.ensurePolished()
        text_width = max(1, width - VIEW_CHROME_X)
        if self.document().isEmpty():
            margin = int(self.document().documentMargin())
            bounds = self.fontMetrics().boundingRect(
                QRect(0, 0, max(1, text_width - 2 * margin), 10_000),
                Qt.TextWordWrap,
                self._hint,
            )
            content = bounds.height() + 2 * margin
        else:
            # mierzymy na kopii - nie ruszamy układu widocznego dokumentu
            copy = self.document().clone()
            copy.setDefaultFont(self.document().defaultFont())
            copy.setDefaultTextOption(self.document().defaultTextOption())
            # z zapasem na pasek przewijania: inaczej Qt, który pokazał go przy
            # niższym oknie, mógłby go już nie schować po powiększeniu
            narrow = max(1, text_width - SCROLLBAR_WIDTH)
            copy.setTextWidth(narrow)
            content = math.ceil(copy.size().height())
            if copy.size().width() > text_width + 1:  # np. szeroka tabela
                content += self.horizontalScrollBar().sizeHint().height()
        return max(VIEW_MIN_IDEAL, min(VIEW_MAX_IDEAL, content + VIEW_CHROME_Y))

    def sizeHint(self):
        width = self.width() if self.testAttribute(Qt.WA_Resized) else DEFAULT_WIDTH
        return QSize(width, self.ideal_height(width))

    def _wrap_code_blocks(self):
        """Markdown blokuje łamanie wierszy w blokach kodu - włączamy je z powrotem."""
        block = self.document().begin()
        while block.isValid():
            block_format = block.blockFormat()
            if block_format.nonBreakableLines():
                block_format.setNonBreakableLines(False)
                QTextCursor(block).setBlockFormat(block_format)
            block = block.next()


# --------------------------------------------------------------------------
# Panel czatu
# --------------------------------------------------------------------------
PANEL_QSS = f"""
QTextBrowser#AiView {{
    background: {BG_CARD}; color: {TEXT}; border: 1px solid {BORDER_SOFT};
    border-radius: 12px; padding: 6px 8px; font-size: 13px;
    selection-background-color: rgba(139, 92, 246, 0.55);
}}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 6px 2px 6px 0; }}
QScrollBar::handle:vertical {{
    background: rgba(139, 92, 246, 0.55); border-radius: 3px; min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{ background: {AI_BLUE}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 0 6px 2px 6px; }}
QScrollBar::handle:horizontal {{
    background: rgba(139, 92, 246, 0.55); border-radius: 3px; min-width: 24px;
}}
QScrollBar::handle:horizontal:hover {{ background: {AI_BLUE}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}
QLineEdit#AiInput {{
    background: {BG_DEEP}; color: {TEXT}; border: 1px solid {BORDER_SOFT};
    border-radius: 14px; padding: 6px 12px; font-size: 13px;
    selection-background-color: rgba(139, 92, 246, 0.55);
}}
QLineEdit#AiInput:focus {{ border: 1px solid {AI_VIOLET}; }}
QLabel#AiStatus {{ color: {MUTED}; font-size: 11px; background: transparent; }}
QPushButton#AiBtn {{
    color: {MUTED}; background: transparent; border: 1px solid {BORDER_SOFT};
    border-radius: 11px; padding: 3px 10px; font-size: 11px;
}}
QPushButton#AiBtn:hover {{ color: #FFFFFF; border-color: {SKY}; }}
QPushButton#AiBtn:disabled {{ color: rgba(255, 255, 255, 0.25); border-color: rgba(255, 255, 255, 0.08); }}
QPushButton#AiPrimary {{
    color: #FFFFFF; border: none; border-radius: 14px; padding: 6px 16px;
    font-size: 12px; font-weight: 700;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {AI_VIOLET}, stop:1 {AI_BLUE});
}}
QPushButton#AiPrimary:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #A78BFA, stop:1 #60A5FA);
}}
QPushButton#AiPrimary:disabled {{ background: rgba(255, 255, 255, 0.08); color: {MUTED}; }}
QFrame#AiSetupCard {{
    background: {BG_CARD}; border: 1px solid {BORDER_SOFT}; border-radius: 16px;
}}
QLabel#AiSetupIcon {{ color: {AI_VIOLET}; font-size: 26px; background: transparent; }}
QLabel#AiSetupTitle {{ color: {TEXT}; font-size: 15px; font-weight: 700; background: transparent; }}
QLabel#AiSetupText {{ color: {MUTED}; font-size: 12px; background: transparent; }}
"""


class AIAssistantPanel(AdaptivePanel):
    """Czat z Gemini do osadzenia w zakładce paska.

    api_key        - klucz z config.json (może być pusty),
    open_settings  - funkcja otwierająca okno Ustawień (przycisk w karcie braku klucza).
    """

    focus_released = Signal()  # pole tekstowe straciło fokus / zapytanie się skończyło

    def __init__(self, api_key="", open_settings=None, parent=None):
        super().__init__(parent)
        self._api_key = (api_key or "").strip()
        self._open_settings = open_settings
        self._history = []          # [{"role": "user"|"model", "parts": [{"text": ...}]}]
        self._request_id = 0
        self._worker = None
        self._loading = False
        self._last_answer = ""
        self._question = ""
        self._primary_model = ""    # model, od którego zaczęło się ostatnie zapytanie
        self._used_model = ""       # model, który faktycznie odpowiedział
        self._status_state = "idle"  # idle | thinking | done | error | new
        self._compact = False       # True = krótkie etykiety przycisków

        self.setObjectName("AiPanel")
        self.setStyleSheet(PANEL_QSS)

        self._copy_timer = QTimer(self)
        self._copy_timer.setSingleShot(True)
        self._copy_timer.timeout.connect(self._reset_copy_label)

        # ukryta strona nie wpływa na rozmiar panelu (inaczej niż w QStackedLayout)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self._setup_page = self._build_setup_page()
        self._chat_page = self._build_chat_page()
        root.addWidget(self._setup_page)
        root.addWidget(self._chat_page)
        self._refresh_page()
        self.retranslate_ui()

    # ---------------------------------------------------------- budowa UI
    def _build_setup_page(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setObjectName("AiSetupCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        icon = QLabel("✦")
        icon.setObjectName("AiSetupIcon")
        icon.setAlignment(Qt.AlignCenter)

        self._setup_title = QLabel()
        self._setup_title.setObjectName("AiSetupTitle")
        self._setup_title.setAlignment(Qt.AlignCenter)
        self._setup_title.setWordWrap(True)

        self._setup_text = QLabel()
        self._setup_text.setObjectName("AiSetupText")
        self._setup_text.setAlignment(Qt.AlignCenter)
        self._setup_text.setWordWrap(True)

        self._setup_button = QPushButton()
        self._setup_button.setObjectName("AiPrimary")
        self._setup_button.setCursor(Qt.PointingHandCursor)
        self._setup_button.setFocusPolicy(Qt.NoFocus)
        self._setup_button.clicked.connect(self._on_open_settings)

        self._setup_link = QLabel()
        self._setup_link.setObjectName("AiSetupText")
        self._setup_link.setTextFormat(Qt.RichText)
        self._setup_link.setOpenExternalLinks(True)
        self._setup_link.setAlignment(Qt.AlignCenter)
        self._setup_link.setWordWrap(True)

        layout.addStretch(1)
        layout.addWidget(icon)
        layout.addWidget(self._setup_title)
        layout.addWidget(self._setup_text)
        layout.addSpacing(4)
        layout.addWidget(self._setup_button, 0, Qt.AlignHCenter)
        layout.addWidget(self._setup_link)
        layout.addStretch(1)
        self._setup_card = card
        outer.addWidget(card)
        return page

    def _build_chat_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.view = AnswerView()
        self.view.textChanged.connect(self._on_view_changed)
        layout.addWidget(self.view, 1)

        actions = QHBoxLayout()
        actions.setSpacing(6)
        self.status = ElidedLabel()
        self.status.setObjectName("AiStatus")
        self.copy_btn = QPushButton()
        self.copy_btn.setObjectName("AiBtn")
        self.copy_btn.setCursor(Qt.PointingHandCursor)
        self.copy_btn.setFocusPolicy(Qt.NoFocus)
        self.copy_btn.setEnabled(False)
        self.copy_btn.clicked.connect(self._copy_answer)
        self.clear_btn = QPushButton()
        self.clear_btn.setObjectName("AiBtn")
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.setFocusPolicy(Qt.NoFocus)
        self.clear_btn.clicked.connect(self._new_chat)
        actions.addWidget(self.status, 1)
        actions.addWidget(self.copy_btn)
        actions.addWidget(self.clear_btn)
        layout.addLayout(actions)
        self._actions = actions

        self.loader = LoadingBar()
        layout.addWidget(self.loader)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.input = QLineEdit()
        self.input.setObjectName("AiInput")
        self.input.returnPressed.connect(self._send)
        self.input.installEventFilter(self)
        self.send_btn = QPushButton()
        self.send_btn.setObjectName("AiPrimary")
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.setFocusPolicy(Qt.NoFocus)
        self.send_btn.clicked.connect(self._send)
        row.addWidget(self.input, 1)
        row.addWidget(self.send_btn)
        layout.addLayout(row)
        self._input_row = row
        self._chat_layout = layout
        return page

    # ---------------------------------------------------------- teksty (locales)
    def retranslate_ui(self):
        """Ustawia wszystkie stałe napisy panelu w aktualnym języku aplikacji."""
        # karta „brak klucza"
        self._setup_title.setText(tr("ai_setup_title"))
        self._setup_text.setText(tr("ai_setup_text"))
        self._setup_button.setText(tr("ai_setup_button"))
        self._setup_link.setText(
            f'{html.escape(tr("ai_free_key_label"))} '
            f'<a href="https://aistudio.google.com/apikey" '
            f'style="color:{SKY};">aistudio.google.com/apikey</a>'
        )
        # czat
        self.view.set_hint(tr("ai_view_placeholder"))
        self.input.setPlaceholderText(tr("ai_input_placeholder"))
        self.send_btn.setText(tr("btn_send"))
        self._adapt(self.width() if self.testAttribute(Qt.WA_Resized) else DEFAULT_WIDTH)
        self._render_status()
        self.refresh_height()

    def _render_status(self):
        state = self._status_state
        if state == "thinking":
            text = f"✦ {tr('ai_status_thinking')} · {self._question}"
        elif state == "done":
            text = f"✦ {self._question}"
            if self._used_model and self._used_model != self._primary_model:
                # odpowiedział model zapasowy - nie ukrywamy tego przed użytkownikiem
                text = f"✦ {tr('ai_status_model_used', model=self._used_model)} · {self._question}"
        elif state == "error":
            text = f"✦ {tr('status_error')}"
        elif state == "new":
            text = f"✦ {tr('tab_gemini')} · {tr('ai_status_new_chat')}"
        else:
            text = f"✦ {tr('tab_gemini')}"
        self.status.set_full_text(text)

    # ---------------------------------------------------------- rozmiary
    def _height_for(self, width):
        if self._chat_page.isHidden():
            self._setup_card.ensurePolished()
            for child in self._setup_card.findChildren(QWidget):
                child.ensurePolished()
            layout = self._setup_card.layout()
            layout.invalidate()
            return layout.totalHeightForWidth(width - 2) + 2  # 2 px to ramka karty
        for widget in (self.status, self.copy_btn, self.clear_btn, self.input, self.send_btn):
            widget.ensurePolished()
        return (
            self.view.ideal_height(width)
            + self._actions.sizeHint().height()
            + self.loader.minimumHeight()
            + self._input_row.sizeHint().height()
            + 3 * self._chat_layout.spacing()
        )

    def _adapt(self, width):
        """Na wąskim pasku przyciski pod odpowiedzią dostają krótsze etykiety."""
        copied = button_width(self.copy_btn, tr("status_copied"))
        needed = (
            max(button_width(self.copy_btn, tr("ai_copy_answer")), copied)
            + button_width(self.clear_btn, tr("ai_new_chat"))
            + MIN_STATUS_WIDTH
            + 2 * self._actions.spacing()
        )
        self._compact = needed > width
        self.clear_btn.setText(tr("ai_new_chat_short" if self._compact else "ai_new_chat"))
        self.clear_btn.setToolTip(tr("ai_new_chat") if self._compact else "")
        self.copy_btn.setToolTip(tr("ai_copy_answer") if self._compact else "")
        if self._copy_timer.isActive():
            self.copy_btn.setText(tr("status_copied"))
        else:
            self._reset_copy_label()
        # stała szerokość: „Skopiowano!" nie przesuwa sąsiednich elementów
        label = "ai_copy_short" if self._compact else "ai_copy_answer"
        self.copy_btn.setMinimumWidth(0)
        self.copy_btn.setMinimumWidth(
            max(button_width(self.copy_btn, tr(label)),
                button_width(self.copy_btn, tr("status_copied")))
        )

    def _on_view_changed(self):
        self.view.updateGeometry()
        self.refresh_height()

    # ---------------------------------------------------------- API panelu
    def set_api_key(self, api_key):
        """Wywoływane przy zmianie konfiguracji; przełącza kartę „brak klucza"
        i odświeża teksty (język mógł się zmienić)."""
        self._api_key = (api_key or "").strip()
        self._refresh_page()
        self.retranslate_ui()

    def is_loading(self):
        return self._loading

    def input_has_focus(self):
        return self.input.hasFocus()

    def focus_input(self):
        if self._api_key:
            self.input.setFocus()

    # ---------------------------------------------------------- zdarzenia
    def eventFilter(self, obj, event):
        if obj is self.input:
            if event.type() == QEvent.MouseButtonPress:
                # okno typu Tool nie aktywuje się samo - bez tego nie da się pisać
                self.window().activateWindow()
                self.input.setFocus()
            elif event.type() == QEvent.FocusOut:
                QTimer.singleShot(0, self.focus_released.emit)
        return super().eventFilter(obj, event)

    def mousePressEvent(self, event):
        # kliknięcie w tło panelu nie powinno przypinać / odpinać paska
        event.accept()

    # ---------------------------------------------------------- logika
    def _refresh_page(self):
        has_key = bool(self._api_key)
        self._setup_page.setVisible(not has_key)
        self._chat_page.setVisible(has_key)
        self.refresh_height()

    def _on_open_settings(self):
        if callable(self._open_settings):
            self._open_settings()

    def _set_loading(self, loading):
        self._loading = bool(loading)
        self.loader.set_active(self._loading)
        self.send_btn.setEnabled(not self._loading)

    def _send(self):
        if self._loading:
            return
        question = self.input.text().strip()
        if not question:
            return
        if not self._api_key:
            self._refresh_page()
            return

        self.input.clear()
        self._question = question
        self._request_id += 1
        contents = self._history + [{"role": "user", "parts": [{"text": question}]}]

        self._last_answer = ""
        self.copy_btn.setEnabled(False)
        self._reset_copy_label()
        self.view.setHtml(
            f'<p style="color:{MUTED};">{html.escape(tr("ai_writing"))}</p>'
        )
        self._status_state = "thinking"
        self._render_status()
        self._set_loading(True)

        # konfigurację czytamy tutaj, w wątku głównym - worker dostaje gotową listę modeli
        chain = model_chain()
        self._primary_model = chain[0] if chain else ""
        self._used_model = ""
        worker = GeminiWorker(
            self._request_id, self._api_key, contents,
            lang=current_language(), models=chain,
        )
        # kolejka zdarzeń: sloty zawsze wykonują się w wątku interfejsu
        worker.succeeded.connect(self._on_success, Qt.QueuedConnection)
        worker.failed.connect(self._on_failure, Qt.QueuedConnection)
        self._worker = worker
        worker.start()

    def _on_success(self, request_id, text, model=""):
        if request_id != self._request_id:
            return  # odpowiedź na unieważnione zapytanie (np. po „Nowy czat")
        self._worker = None
        self._used_model = model
        self._history.append({"role": "user", "parts": [{"text": self._question}]})
        self._history.append({"role": "model", "parts": [{"text": text}]})
        del self._history[:-MAX_HISTORY_MESSAGES]

        self._last_answer = text
        self.view.set_answer(text)
        self.copy_btn.setEnabled(True)
        self._status_state = "done"
        self._render_status()
        self._set_loading(False)
        self.focus_released.emit()

    def _on_failure(self, request_id, kind, summary, detail):
        if request_id != self._request_id:
            return
        self._worker = None
        self._used_model = ""
        self._last_answer = ""
        details = [line.strip() for line in str(detail).split("\n") if line.strip()]
        if kind in KEY_PROBLEM_KINDS:
            details.append(tr("ai_err_settings_hint"))
        if LOG_PATH:
            details.append(tr("ai_err_log_hint", path=LOG_PATH))
        body = f'<p style="color:#F87171;"><b>{html.escape(tr("ai_error_title"))}</b></p>'
        body += f'<p style="color:{TEXT};">{html.escape(summary)}</p>'
        body += "".join(
            f'<p style="color:{MUTED};font-size:11px;">{html.escape(line)}</p>'
            for line in details
        )
        self.view.setHtml(body)
        self.copy_btn.setEnabled(False)
        self._status_state = "error"
        self._render_status()
        self.input.setText(self._question)  # można od razu spróbować ponownie
        self._set_loading(False)
        self.focus_released.emit()

    def _copy_answer(self):
        if not self._last_answer:
            return
        QGuiApplication.clipboard().setText(self._last_answer)
        self.copy_btn.setText(tr("status_copied"))
        self._copy_timer.start(1500)

    def _reset_copy_label(self):
        self.copy_btn.setText(tr("ai_copy_short" if self._compact else "ai_copy_answer"))

    def _cancel_worker(self):
        """Prosi trwające zapytanie o przerwanie (wynik i tak zostałby odrzucony)."""
        worker, self._worker = self._worker, None
        if worker is not None:
            try:
                worker.cancel()
            except RuntimeError:  # obiekt C++ workera został już usunięty
                pass

    def _new_chat(self):
        self._request_id += 1  # unieważnia ewentualne trwające zapytanie
        self._cancel_worker()
        self._used_model = ""
        self._history.clear()
        self._last_answer = ""
        self._question = ""
        self.view.clear()
        self.copy_btn.setEnabled(False)
        self._reset_copy_label()
        self._set_loading(False)
        self._status_state = "new"
        self._render_status()
        self.input.setFocus()


if __name__ == "__main__":
    # Szybki test samego panelu, bez całego paska.
    import sys

    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    panel = AIAssistantPanel(
        config.get_setting("gemini_api_key", ""),
        open_settings=lambda: print("Tu otworzyłoby się okno ustawień"),
    )
    panel.setStyleSheet(PANEL_QSS + f"QWidget#AiPanel {{ background: {BG_DEEP}; }}")
    panel.resize(456, panel.preferred_height(456))
    panel.height_changed.connect(lambda h: panel.resize(panel.width(), h))
    panel.show()
    code = app.exec()
    shutdown_workers()
    sys.exit(code)