# -*- coding: utf-8 -*-
"""
update_checker.py — sprawdzanie aktualizacji DynamicBar przez GitHub API.

Wątek (QThread) odpytuje:
    https://api.github.com/repos/OskiEVER/Dynamic-Bar/releases/latest
porównuje tag najnowszego wydania z APP_VERSION (config.py) i emituje
jeden z sygnałów:

    update_available(version, url, notes)  - jest nowsza wersja
    up_to_date(version)                    - masz najnowszą wersję
    check_failed(error_key)                - błąd; error_key to klucz
                                             z locales.py ("update_no_internet"
                                             albo "update_error")

Przykład użycia (np. w main.py):

    from update_checker import UpdateChecker
    from locales import t

    self._update_checker = UpdateChecker(self)
    self._update_checker.update_available.connect(self._on_update_available)
    self._update_checker.check_failed.connect(self._on_update_failed)
    self._update_checker.start()

    def _on_update_available(self, version, url, notes):
        lang = config.get_setting("language") or "pl"
        self.show_alert(t("update_available", lang, version=version))
        # url -> https://github.com/OskiEVER/Dynamic-Bar/releases

    def _on_update_failed(self, error_key):
        lang = config.get_setting("language") or "pl"
        print(t(error_key, lang))
"""

import json
import re
import socket
import urllib.error
import urllib.request

from PySide6.QtCore import QThread, Signal

from config import APP_NAME, APP_VERSION

GITHUB_API_URL = "https://api.github.com/repos/OskiEVER/Dynamic-Bar/releases/latest"
RELEASES_URL = "https://github.com/OskiEVER/Dynamic-Bar/releases"
REQUEST_TIMEOUT = 10  # sekundy

# Klucze błędów odpowiadają kluczom w locales.py.
ERROR_NO_INTERNET = "update_no_internet"
ERROR_GENERIC = "update_error"

_VERSION_RE = re.compile(r"^\s*[vV]?(\d+(?:\.\d+)*)")


def parse_version(text):
    """Zamienia tekst typu 'v1.2.0' lub '1.2.0-beta' na krotkę liczb (1, 2, 0).

    Zwraca None, gdy nie da się odczytać wersji.
    """
    if not isinstance(text, str):
        return None
    match = _VERSION_RE.match(text)
    if not match:
        return None
    return tuple(int(part) for part in match.group(1).split("."))


def is_newer(latest, current):
    """True, gdy wersja `latest` jest wyższa niż `current` (np. 1.2.0 > 1.1.0).

    Krótsze wersje są dopełniane zerami, więc 1.2 == 1.2.0.
    """
    latest_parts = parse_version(latest)
    current_parts = parse_version(current)
    if latest_parts is None or current_parts is None:
        return False
    length = max(len(latest_parts), len(current_parts))
    latest_parts += (0,) * (length - len(latest_parts))
    current_parts += (0,) * (length - len(current_parts))
    return latest_parts > current_parts


class UpdateChecker(QThread):
    """Jednorazowe sprawdzenie, czy na GitHubie jest nowsze wydanie."""

    # (najnowsza wersja, link do wydań, opis zmian)
    update_available = Signal(str, str, str)
    # (aktualna wersja)
    up_to_date = Signal(str)
    # (klucz błędu z locales.py)
    check_failed = Signal(str)

    def __init__(self, parent=None, current_version=APP_VERSION):
        super().__init__(parent)
        self._current_version = current_version

    def run(self):
        try:
            release = self._fetch_latest_release()
        except urllib.error.HTTPError as error:
            # 404 = repozytorium nie ma jeszcze żadnego wydania,
            # 403/429 = limit zapytań GitHuba.
            if error.code == 404:
                if not self.isInterruptionRequested():
                    self.up_to_date.emit(self._current_version)
            else:
                self._emit_failure(ERROR_GENERIC)
            return
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError):
            self._emit_failure(ERROR_NO_INTERNET)
            return
        except (OSError, ValueError, json.JSONDecodeError):
            self._emit_failure(ERROR_GENERIC)
            return

        if self.isInterruptionRequested():
            return

        if not isinstance(release, dict):
            self._emit_failure(ERROR_GENERIC)
            return

        tag = release.get("tag_name") or release.get("name") or ""
        latest = parse_version(tag)
        if latest is None:
            self._emit_failure(ERROR_GENERIC)
            return

        latest_text = ".".join(str(part) for part in latest)

        if is_newer(tag, self._current_version):
            notes = release.get("body") or ""
            self.update_available.emit(latest_text, RELEASES_URL, str(notes))
        else:
            self.up_to_date.emit(self._current_version)

    def _fetch_latest_release(self):
        request = urllib.request.Request(
            GITHUB_API_URL,
            headers={
                "Accept": "application/vnd.github+json",
                # GitHub API wymaga nagłówka User-Agent.
                "User-Agent": "{}/{}".format(APP_NAME, self._current_version),
            },
        )
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return json.loads(response.read().decode("utf-8"))

    def _emit_failure(self, error_key):
        if not self.isInterruptionRequested():
            self.check_failed.emit(error_key)

    def stop(self):
        """Prosi wątek o zakończenie (np. przy zamykaniu aplikacji)."""
        self.requestInterruption()
        self.wait(REQUEST_TIMEOUT * 1000 + 1000)


if __name__ == "__main__":
    # Szybki test bez GUI: python update_checker.py
    print("1.2.0 > 1.1.0:", is_newer("v1.2.0", "1.1.0"))
    print("1.1.0 > 1.1.0:", is_newer("v1.1.0", "1.1.0"))
    print("1.10.0 > 1.9.5:", is_newer("1.10.0", "1.9.5"))
    print("1.2 > 1.2.0:", is_newer("1.2", "1.2.0"))