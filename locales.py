# -*- coding: utf-8 -*-
"""
locales.py — słownik tłumaczeń aplikacji DynamicBar (PL / EN).

Użycie:
    from locales import t, tr
    t("tab_music")                       # -> "Muzyka"        (domyślnie "pl")
    t("tab_music", "en")                 # -> "Music"
    t("update_available", "en", version="1.2.0")
    # -> "New version 1.2.0 is available on GitHub"

    tr("tab_music")                      # -> tłumaczenie w języku z config.json

Zasady:
- brak klucza w wybranym języku -> próba angielskiego -> w ostateczności sam klucz,
- teksty z {placeholderami} formatuje się przez t(key, lang, nazwa=wartość).
"""

DEFAULT_LANG = "pl"
SUPPORTED_LANGS = ("pl", "en")

# Klucz w config.json, pod którym zapisany jest wybrany język aplikacji.
CONFIG_LANGUAGE_KEY = "language"

# Nazwy języków wyświetlane zawsze we własnym języku (lista wyboru)
LANGUAGE_NAMES = {
    "pl": "Polski",
    "en": "English",
}

TRANSLATIONS = {
    # ==================================================================
    # POLSKI
    # ==================================================================
    "pl": {
        # ---------- Aplikacja ----------
        "app_name": "DynamicBar",
        "app_tagline": "Dynamiczny pasek systemowy",
        "tray_tooltip": "DynamicBar",
        "tray_open": "Otwórz pasek",
        "tray_settings": "Ustawienia",
        "tray_quit": "Zakończ",

        # ---------- Wybór języka ----------
        "lang_select_title": "Wybór języka",
        "lang_select_prompt": "Wybierz język aplikacji",
        "lang_select_hint": "Język możesz później zmienić w ustawieniach.",
        "lang_pl": "Polski",
        "lang_en": "Angielski",
        "lang_confirm": "Zatwierdź",
        "lang_changed": "Język został zmieniony",
        "lang_restart_hint": "Niektóre zmiany zadziałają po ponownym uruchomieniu aplikacji.",

        # ---------- Zakładki paska ----------
        "tab_home": "Start",
        "tab_music": "Muzyka",
        "tab_clipboard": "Schowek",
        "tab_system": "System",
        "tab_weather": "Pogoda",
        "tab_settings": "Ustawienia",

        # ---------- Pasek: przyciski, menu, komunikaty ----------
        "tab_clock": "Zegar",
        "tab_gemini": "Gemini",
        "bar_pin": "Przypnij",
        "bar_pinned": "Przypięty",
        "bar_no_modules": "Brak włączonych modułów.\nWłącz je w ustawieniach (⚙).",
        "menu_expand": "Rozwiń",
        "menu_expand_pin": "Rozwiń i przypnij",
        "menu_collapse_unpin": "Zwiń i odepnij",
        "menu_settings": "Ustawienia…",
        "menu_reload_config": "Przeładuj konfigurację",
        "menu_open_config_folder": "Otwórz folder konfiguracji",
        "menu_alerts": "Alerty systemowe",
        "menu_test_alert": "Pokaż testowy alert",
        "alert_test_message": "Testowy alert systemowy",

        # ---------- Okno ustawień: tytuły i sekcje ----------
        "settings_title": "Ustawienia DynamicBar",
        "settings_tab_general": "Ogólne",
        "settings_tab_appearance": "Wygląd",
        "settings_tab_bar": "Pasek",
        "settings_tab_modules": "Moduły",
        "settings_tab_weather": "Pogoda i zegar",
        "settings_tab_ai": "Gemini AI",
        "settings_tab_updates": "Aktualizacje",
        "settings_tab_data": "Dane",
        "settings_tab_about": "O programie",
        "settings_section_language": "Język",
        "settings_section_position": "Pozycja paska",
        "settings_section_size": "Rozmiary paska",
        "settings_section_eyes": "Oczka",
        "settings_section_media": "Odtwarzacz",
        "settings_section_live_texts": "Teksty na żywo",
        "settings_section_startup": "Uruchamianie",
        "settings_section_updates": "Aktualizacje",
        "settings_section_export": "Eksport i import ustawień",
        "settings_section_version": "Wersja",
        "settings_section_uninstall": "Odinstalowanie",
        "settings_section_gemini": "Klucz Gemini API",

        # ---------- Język (ustawienie) ----------
        "setting_language": "Język aplikacji",
        "setting_language_desc": "Język wszystkich napisów w programie.",

        # ---------- Tryb rozwijania ----------
        "setting_expand_mode": "Tryb rozwijania paska",
        "setting_expand_mode_desc": "Określa, kiedy pasek się rozwija.",
        "expand_mode_hover": "Po najechaniu myszką",
        "expand_mode_click": "Po kliknięciu",
        "expand_mode_always": "Zawsze rozwinięty",

        # ---------- Pozycja paska ----------
        "setting_position": "Pozycja paska",
        "position_top_center": "Góra — środek",
        "position_top_left": "Góra — lewo",
        "position_top_right": "Góra — prawo",
        "position_bottom_center": "Dół — środek",
        "setting_offset_x": "Przesunięcie X",
        "setting_offset_y": "Przesunięcie Y",
        "setting_offset_desc": "Przesunięcie paska względem wybranej pozycji (w pikselach).",

        # ---------- Ustawienia: dodatkowe ----------
        "position_bottom_left": "Dół — lewo",
        "position_bottom_right": "Dół — prawo",
        "module_eyes": "Oczka",
        "module_volume": "Głośność",
        "module_brightness": "Jasność",
        "module_wifi": "Wi-Fi",
        "module_bluetooth": "Bluetooth",
        "settings_section_bar": "Zachowanie paska",
        "settings_section_weather": "Pogoda i zegar",
        "settings_section_modules": "Moduły",
        "settings_section_system": "System",
        "settings_subtitle": "Zmiany zapiszą się po kliknięciu „Zapisz”. Język i rozmiary paska widać od razu.",
        "setting_offset_hint": "X: dodatni = w prawo, Y: dodatni = w dół. Zmiany widać od razu.",
        "setting_size_hint": "Zmiany widać od razu. Rozwinięty pasek nie może być węższy niż zwinięty, a jego wysokość dopasowuje się do zakładki.",
        "setting_timezone_hint": "Wybierz z listy lub wpisz, np. Europe/Warsaw.",
        "setting_modules_desc": "Wyłączony moduł znika z paska i z zakładek.",
        "timezone_invalid_title": "Strefa czasowa",
        "timezone_invalid_text": "Nie można wczytać strefy czasowej „{timezone}”.\n\nWpisz nazwę w formacie Kontynent/Miasto (np. Europe/Warsaw). Jeśli nazwa jest poprawna, w Windows może brakować pakietu tzdata (pip install tzdata).",
        "autostart_unavailable": "Autostart jest dostępny tylko w Windows.",
        "uninstall_confirm_info": "Zostanie usunięty wpis autostartu, a następnie uruchomiony deinstalator. Program zamknie się.",
        "uninstall_clear_settings": "Usuń także moje ustawienia (config.json, w tym klucz API)",
        "uninstall_fallback_text": "Nie znaleziono deinstalatora tej aplikacji.\n\nWpis autostartu został usunięty, a program zostanie teraz zamknięty. Aby usunąć go całkowicie, skasuj folder programu albo znajdź „{app}” w Ustawienia > Aplikacje.",
        "export_key_note": "Klucz Gemini API nie jest eksportowany. Import nie nadpisuje obecnego klucza pustym polem.",

        # ---------- Rozmiary paska ----------
        "setting_size_collapsed": "Rozmiar zminimalizowanego paska",
        "setting_size_expanded": "Rozmiar rozwiniętego paska",
        "setting_size_width": "Szerokość (X)",
        "setting_size_height": "Wysokość (Y)",
        "setting_collapsed_width": "Zminimalizowany — szerokość X",
        "setting_collapsed_height": "Zminimalizowany — wysokość Y",
        "setting_expanded_width": "Rozwinięty — szerokość X",
        "setting_size_unit": "px",
        "setting_size_reset": "Przywróć domyślne rozmiary",
        "setting_size_reset_done": "Przywrócono domyślne rozmiary paska",

        # ---------- Oczka ----------
        "setting_eyes": "Animowane oczka",
        "setting_eyes_desc": "Pokazuj cyfrowe oczka na zwiniętym pasku.",
        "setting_eyes_to_notes": "Oczka zamieniają się w nutki",
        "setting_eyes_to_notes_desc": "Gdy gra muzyka, oczka zmieniają się w tańczące nutki.",
        "eyes_state_idle": "Oczka: spoczynek",
        "eyes_state_notes": "Oczka: nutki",

        # ---------- Teksty na żywo ----------
        "setting_live_texts": "Teksty piosenek na żywo",
        "setting_live_texts_desc": "Wyświetlaj tekst odtwarzanego utworu w czasie rzeczywistym.",
        "live_texts_loading": "Wczytywanie tekstu…",
        "live_texts_not_found": "Nie znaleziono tekstu tego utworu",
        "live_texts_unavailable": "Teksty na żywo są wyłączone",
        "live_texts_error": "Nie udało się pobrać tekstu (sprawdź połączenie z internetem)",
        "live_texts_instrumental": "Utwór instrumentalny",

        # ---------- Moduły ----------
        "setting_modules": "Moduły paska",
        "module_clock": "Zegar i data",
        "module_weather": "Pogoda",
        "module_media": "Odtwarzacz muzyki",
        "module_clipboard": "Menedżer schowka",
        "module_system": "Sterowanie systemem",
        "module_gemini": "Asystent Gemini",
        "module_notifications": "Powiadomienia systemowe",

        # ---------- Pogoda i zegar ----------
        "setting_city": "Miasto pogody",
        "setting_city_desc": "Miasto, dla którego pobierana jest pogoda.",
        "setting_city_placeholder": "np. Kielce",
        "setting_timezone": "Strefa czasowa zegara",
        "setting_timezone_auto": "Automatyczna (systemowa)",
        "weather_loading": "Pobieranie pogody…",
        "weather_error": "Nie udało się pobrać pogody",
        "weather_city_not_found": "Nie znaleziono miasta: {city}",
        "weather_feels_like": "Odczuwalna: {temp}°C",
        "weather_wind": "Wiatr: {speed} km/h",
        "weather_humidity": "Wilgotność: {value}%",
        "clock_date_format": "%A, %d %B %Y",

        # ---------- Zegar i pogoda: teksty widżetów ----------
        "clock_date_long": "{weekday}, {day} {month} {year}",
        "clock_local_time": "Czas lokalny",
        "weekday_1": "Poniedziałek",
        "weekday_2": "Wtorek",
        "weekday_3": "Środa",
        "weekday_4": "Czwartek",
        "weekday_5": "Piątek",
        "weekday_6": "Sobota",
        "weekday_7": "Niedziela",
        "month_1": "stycznia",
        "month_2": "lutego",
        "month_3": "marca",
        "month_4": "kwietnia",
        "month_5": "maja",
        "month_6": "czerwca",
        "month_7": "lipca",
        "month_8": "sierpnia",
        "month_9": "września",
        "month_10": "października",
        "month_11": "listopada",
        "month_12": "grudnia",
        "weather_click_refresh": "Kliknij, aby odświeżyć",
        "weather_click_retry": "Kliknij, aby ponowić",
        "weather_no_connection": "Brak połączenia",
        "wmo_unknown": "Pogoda",
        "wmo_clear": "Bezchmurnie",
        "wmo_mostly_clear": "Prawie bezchmurnie",
        "wmo_partly_cloudy": "Częściowe zachmurzenie",
        "wmo_overcast": "Pochmurno",
        "wmo_fog": "Mgła",
        "wmo_rime_fog": "Mgła szronowa",
        "wmo_drizzle_light": "Lekka mżawka",
        "wmo_drizzle": "Mżawka",
        "wmo_drizzle_dense": "Gęsta mżawka",
        "wmo_freezing_drizzle": "Marznąca mżawka",
        "wmo_rain_light": "Lekki deszcz",
        "wmo_rain": "Deszcz",
        "wmo_rain_heavy": "Silny deszcz",
        "wmo_freezing_rain": "Marznący deszcz",
        "wmo_snow_light": "Lekki śnieg",
        "wmo_snow": "Śnieg",
        "wmo_snow_heavy": "Silny śnieg",
        "wmo_snow_grains": "Ziarna śnieżne",
        "wmo_showers": "Przelotny deszcz",
        "wmo_showers_violent": "Ulewa",
        "wmo_snow_showers": "Przelotny śnieg",
        "wmo_thunderstorm": "Burza",
        "wmo_thunderstorm_hail": "Burza z gradem",

        # ---------- Autostart ----------
        "setting_autostart": "Uruchamiaj z systemem Windows",
        "setting_autostart_desc": "DynamicBar włączy się automatycznie po zalogowaniu.",
        "autostart_enabled": "Autostart włączony",
        "autostart_disabled": "Autostart wyłączony",
        "autostart_error": "Nie udało się zmienić autostartu",

        # ---------- Aktualizacje ----------
        "setting_check_updates": "Sprawdzaj aktualizacje",
        "setting_check_updates_desc": "Przy starcie sprawdzaj, czy na GitHubie jest nowa wersja.",
        "update_check_now": "Sprawdź teraz",
        "update_checking": "Sprawdzanie aktualizacji…",
        "update_up_to_date": "Masz najnowszą wersję",
        "update_available": "Nowa wersja {version} jest dostępna na GitHubie",
        "update_available_short": "Dostępna aktualizacja",
        "update_download": "Pobierz",
        "update_later": "Później",
        "update_view_release": "Zobacz zmiany",
        "update_error": "Nie udało się sprawdzić aktualizacji",
        "update_no_internet": "Brak połączenia z internetem",

        # ---------- Eksport / import ----------
        "setting_export": "Eksportuj ustawienia",
        "setting_import": "Importuj ustawienia",
        "export_desc": "Zapisz wszystkie ustawienia do pliku JSON.",
        "import_desc": "Wczytaj ustawienia z pliku JSON.",
        "export_dialog_title": "Eksport ustawień",
        "import_dialog_title": "Import ustawień",
        "export_success": "Ustawienia wyeksportowano",
        "export_error": "Nie udało się wyeksportować ustawień",
        "import_success": "Ustawienia zaimportowano",
        "import_error": "Nie udało się zaimportować ustawień",
        "import_invalid_file": "Nieprawidłowy plik ustawień",
        "import_restart_hint": "Uruchom aplikację ponownie, aby zastosować ustawienia.",
        "file_filter_json": "Pliki JSON (*.json)",

        # ---------- Wersja ----------
        "version_label": "Wersja",
        "version_current": "Wersja: {version}",
        "version_about_author": "Autor: {author}",
        "version_whats_new": "Co nowego",
        "version_whats_new_title": "Nowości w wersji {version}",

        # ---------- Deinstalacja ----------
        "setting_uninstall": "Odinstaluj DynamicBar",
        "setting_uninstall_desc": "Całkowicie usuwa aplikację z komputera.",
        "uninstall_button": "Odinstaluj",
        "uninstall_confirm_title": "Odinstalowanie",
        "uninstall_confirm_text": "Czy na pewno chcesz całkowicie odinstalować DynamicBar?",
        "uninstall_keep_settings": "Zachowaj moje ustawienia",
        "uninstall_error": "Nie udało się uruchomić deinstalatora",
        "uninstall_not_found": "Nie znaleziono pliku deinstalatora",

        # ---------- Klucz Gemini + instrukcja ----------
        "gemini_key_label": "Klucz API Gemini",
        "gemini_key_placeholder": "Wklej tutaj swój klucz API",
        "gemini_key_show": "Pokaż klucz",
        "gemini_key_hide": "Ukryj klucz",
        "gemini_key_saved": "Klucz Gemini zapisany",
        "gemini_key_empty": "Klucz Gemini nie jest ustawiony",
        "gemini_key_invalid": "Klucz Gemini jest nieprawidłowy",
        "gemini_key_test": "Przetestuj klucz",
        "gemini_key_test_ok": "Klucz działa poprawnie",
        "gemini_key_test_fail": "Klucz nie działa",
        "gemini_howto_title": "Jak zdobyć darmowy klucz Gemini?",
        "gemini_howto_step1": "1. Wejdź na stronę aistudio.google.com/apikey i zaloguj się kontem Google.",
        "gemini_howto_step2": "2. Kliknij „Create API key” (Utwórz klucz API).",
        "gemini_howto_step3": "3. Wybierz projekt lub utwórz nowy, a następnie skopiuj wygenerowany klucz.",
        "gemini_howto_step4": "4. Wklej klucz w polu powyżej i kliknij „Zapisz”.",
        "gemini_howto_note": "Klucz jest przechowywany tylko na Twoim komputerze i nie powinien być nikomu udostępniany.",
        "gemini_open_site": "Otwórz stronę z kluczami",
        "gemini_thinking": "Gemini myśli…",
        "gemini_error": "Błąd połączenia z Gemini",
        "gemini_no_key": "Najpierw wprowadź klucz Gemini w ustawieniach",
        "gemini_ask_placeholder": "Zapytaj Gemini…",

        # ==============================================================
        # NOWE FUNKCJE (v1.2)
        # ==============================================================

        # ---------- Nowe zakładki i sekcje ustawień ----------
        "tab_notifications": "Powiadomienia",
        "tab_gaming": "Gaming",
        "tab_mixer": "Mikser",
        "settings_tab_notifications": "Powiadomienia",
        "settings_tab_gaming": "Tryb gamingowy",
        "settings_tab_audio": "Dźwięk",
        "settings_section_notifications": "Powiadomienia",
        "settings_section_gaming": "Tryb gamingowy",
        "settings_section_gaming_stats": "Statystyki w grze",
        "settings_section_fullscreen": "Tryb pełnoekranowy",
        "settings_section_shape": "Kształt paska",
        "settings_section_popup": "Popupy głośności i jasności",
        "settings_section_audio": "Dźwięk",
        "settings_section_sliders": "Rozmiary i suwaki",

        # ---------- Powiadomienia ----------
        "setting_notifications": "Powiadomienia",
        "setting_notifications_desc": "Przechwytuj powiadomienia Windows i pokazuj je na pasku oraz w zakładce Powiadomienia.",
        "notifications_enabled_msg": "Powiadomienia włączone",
        "notifications_disabled_msg": "Powiadomienia wyłączone",
        "notifications_disabled_hint": "Powiadomienia są wyłączone w ustawieniach",
        "notifications_empty": "Brak powiadomień",
        "notifications_clear_all": "Wyczyść wszystkie",
        "notifications_cleared": "Powiadomienia wyczyszczone",
        "notifications_dismiss": "Odrzuć",
        "notifications_from_app": "Z aplikacji: {app}",
        "notifications_count": "Powiadomienia: {count}",
        "notifications_just_now": "Przed chwilą",
        "notifications_minutes_ago": "{count} min temu",
        "notifications_hours_ago": "{count} godz. temu",
        "notifications_access_needed": "Zezwól aplikacji na dostęp do powiadomień w ustawieniach Windows",
        "notifications_open_windows_settings": "Otwórz ustawienia powiadomień Windows",
        "notifications_unsupported": "Odczyt powiadomień nie jest dostępny w tym systemie",

        # ---------- Tryb gamingowy ----------
        "setting_gaming_mode": "Tryb gamingowy",
        "setting_gaming_mode_desc": "Pokazuje na pasku statystyki gry: FPS, CPS, TPS, GPU i RAM.",
        "gaming_mode_enabled": "Tryb gamingowy włączony",
        "gaming_mode_disabled": "Tryb gamingowy wyłączony",
        "gaming_exclusive_note": "Tryb gamingowy i ukrywanie paska w pełnym ekranie wykluczają się — włączenie jednego automatycznie wyłącza drugie.",
        "gaming_fullscreen_hide_disabled": "Ukrywanie w pełnym ekranie zostało wyłączone",
        "setting_gaming_show_fps": "Pokaż FPS",
        "setting_gaming_show_fps_desc": "Liczba klatek na sekundę w aktywnej grze.",
        "setting_gaming_show_cps": "Pokaż CPS",
        "setting_gaming_show_cps_desc": "Liczba kliknięć myszą na sekundę.",
        "setting_gaming_show_tps": "Pokaż TPS",
        "setting_gaming_show_tps_desc": "Liczba tyknięć serwera na sekundę (np. w grach z serwerem).",
        "setting_gaming_show_gpu": "Pokaż użycie GPU",
        "setting_gaming_show_gpu_desc": "Obciążenie karty graficznej w procentach.",
        "setting_gaming_show_ram": "Pokaż użycie RAM",
        "setting_gaming_show_ram_desc": "Zajęta i dostępna pamięć operacyjna.",
        "gaming_fps": "FPS",
        "gaming_cps": "CPS",
        "gaming_tps": "TPS",
        "gaming_gpu": "GPU",
        "gaming_ram": "RAM",
        "gaming_fps_value": "FPS: {value}",
        "gaming_cps_value": "CPS: {value}",
        "gaming_tps_value": "TPS: {value}",
        "gaming_gpu_value": "GPU: {value}%",
        "gaming_ram_value": "RAM: {used} / {total} GB",
        "gaming_ram_percent": "RAM: {value}%",
        "gaming_no_game": "Nie wykryto gry",
        "gaming_no_stats": "Wszystkie statystyki są wyłączone w ustawieniach",
        "gaming_fps_unavailable": "FPS niedostępne",
        "gaming_tps_unavailable": "TPS niedostępne",
        "gaming_gpu_unavailable": "GPU niedostępne",
        "gaming_ram_unavailable": "RAM niedostępny",
        "gaming_game_detected": "Gra: {name}",
        "gaming_cps_detail": "Lewy: {left} · Prawy: {right}",
        "gaming_fps_hint": "Uruchom MSI Afterburner (RTSS) albo umieść PresentMon.exe obok programu i uruchom DynamicBar jako administrator.",
        "gaming_tps_hint": "TPS udostępnia tylko serwer: wpisz /tps w Minecrafcie (wymaga uprawnień) albo użyj pliku tps.txt.",

        # ---------- Tryb pełnoekranowy ----------
        "setting_fullscreen_hide": "Ukryj pasek w pełnym ekranie",
        "setting_fullscreen_hide_desc": "Gdy aplikacja działa na pełnym ekranie (np. film lub gra), pasek chowa się automatycznie.",
        "fullscreen_hide_enabled": "Ukrywanie w pełnym ekranie włączone",
        "fullscreen_hide_disabled": "Ukrywanie w pełnym ekranie wyłączone",
        "fullscreen_gaming_disabled": "Tryb gamingowy został wyłączony",
        "fullscreen_hidden_status": "Pasek ukryty (pełny ekran)",
        "fullscreen_detected": "Wykryto aplikację pełnoekranową",

        # ---------- Kształt paska: notch / island ----------
        "setting_bar_shape": "Kształt paska",
        "setting_bar_shape_desc": "Wybierz, jak wygląda pasek na ekranie.",
        "bar_shape_island": "Wyspa (Island)",
        "bar_shape_island_desc": "Zaokrąglona, pływająca wyspa z odstępem od krawędzi ekranu.",
        "bar_shape_notch": "Wycięcie (Notch)",
        "bar_shape_notch_desc": "Pasek przyklejony do krawędzi ekranu, jak wycięcie w telefonie.",
        "bar_shape_changed": "Zmieniono kształt paska",

        # ---------- Mikser aplikacji ----------
        "sys_mixer": "Mikser aplikacji",
        "sys_mixer_desc": "Ustaw osobną głośność dla każdej aplikacji.",
        "sys_mixer_master": "Głośność główna",
        "sys_mixer_empty": "Żadna aplikacja nie odtwarza teraz dźwięku",
        "sys_mixer_app_volume": "Głośność: {app}",
        "sys_mixer_app_value": "{app}: {value}%",
        "sys_mixer_mute_app": "Wycisz: {app}",
        "sys_mixer_unmute_app": "Włącz dźwięk: {app}",
        "sys_mixer_app_muted": "{app} wyciszona",
        "sys_mixer_app_unmuted": "{app}: dźwięk włączony",
        "sys_mixer_unavailable": "Mikser aplikacji jest niedostępny",
        "sys_mixer_error": "Nie udało się zmienić głośności aplikacji",
        "sys_mixer_unknown_app": "Nieznana aplikacja",

        # ---------- Wejście / wyjście audio ----------
        "sys_audio_output": "Wyjście audio",
        "sys_audio_input": "Wejście audio",
        "sys_audio_output_device": "Urządzenie wyjściowe",
        "sys_audio_input_device": "Urządzenie wejściowe",
        "sys_audio_device_default": "Domyślne",
        "sys_audio_switched": "Przełączono na: {name}",
        "sys_audio_switch_failed": "Nie udało się zmienić urządzenia audio",
        "sys_audio_no_output": "Brak urządzenia wyjściowego",
        "sys_audio_no_input": "Brak urządzenia wejściowego",
        "sys_audio_devices_unavailable": "Lista urządzeń audio jest niedostępna",

        # ---------- Głośność mikrofonu ----------
        "sys_mic_volume": "Głośność mikrofonu",
        "sys_mic_volume_value": "Mikrofon: {value}%",
        "sys_mic_unavailable": "Sterowanie mikrofonem jest niedostępne",
        "module_mic": "Mikrofon",
        "module_mixer": "Mikser aplikacji",
        "module_airplane": "Tryb samolotowy",
        "module_gaming": "Tryb gamingowy",

        # ---------- Wyciszenie wejścia / wyjścia ----------
        "sys_mute_output": "Wycisz wyjście",
        "sys_unmute_output": "Włącz wyjście",
        "sys_mute_input": "Wycisz wejście (mikrofon)",
        "sys_unmute_input": "Włącz wejście (mikrofon)",
        "sys_output_muted": "Wyjście wyciszone",
        "sys_output_unmuted": "Wyjście włączone",
        "sys_input_muted": "Mikrofon wyciszony",
        "sys_input_unmuted": "Mikrofon włączony",
        "sys_mute_error": "Nie udało się zmienić wyciszenia",

        # ---------- Tryb samolotowy (sterowanie) ----------
        "sys_airplane_desc": "Wyłącza wszystkie radia: Wi-Fi i Bluetooth.",
        "sys_airplane_enabled": "Tryb samolotowy włączony",
        "sys_airplane_disabled": "Tryb samolotowy wyłączony",
        "sys_airplane_error": "Nie udało się zmienić trybu samolotowego",
        "sys_airplane_unavailable": "Tryb samolotowy jest niedostępny na tym urządzeniu",

        # ---------- Popupy głośności i jasności ----------
        "setting_popup": "Popupy głośności i jasności",
        "setting_popup_desc": "Pokazuj małe okienko z poziomem po zmianie głośności lub jasności (np. klawiszami multimedialnymi).",
        "popup_volume": "Głośność",
        "popup_volume_value": "Głośność: {value}%",
        "popup_volume_muted": "Wyciszono",
        "popup_mic": "Mikrofon",
        "popup_mic_muted": "Mikrofon wyciszony",
        "popup_brightness": "Jasność",
        "popup_brightness_value": "Jasność: {value}%",
        "popup_enabled": "Popupy włączone",
        "popup_disabled": "Popupy wyłączone",

        # ---------- Rozmiary i suwaki ----------
        "setting_size_dynamic_height": "Wysokość rozwiniętego paska",
        "setting_size_dynamic_height_desc": "Dopasowuje się automatycznie do zawartości aktualnej zakładki.",
        "setting_size_dynamic_note": "Wysokość rozwiniętego paska nie jest ustawiana ręcznie — każda zakładka dobiera ją sama.",
        "setting_size_min_note": "Minimalne wartości: zwinięty {min_w} × {min_h} px, rozwinięty (szerokość) {min_exp_w} px.",
        "size_clamped": "Wartość poza dopuszczalnym zakresem — ustawiono {value} px",
        "slider_value": "{value} px",
        "slider_min": "min",
        "slider_max": "maks.",
        "slider_reset": "Przywróć domyślną",
        "slider_drag_hint": "Przeciągnij suwak, aby zmienić wartość",
        "slider_volume_label": "Poziom: {value}%",
        "slider_offset_label": "Przesunięcie: {value} px",

        # ---------- Przyciski i ogólne ----------
        "btn_ok": "OK",
        "btn_cancel": "Anuluj",
        "btn_save": "Zapisz",
        "btn_close": "Zamknij",
        "btn_apply": "Zastosuj",
        "btn_reset": "Resetuj",
        "btn_yes": "Tak",
        "btn_no": "Nie",
        "btn_browse": "Przeglądaj…",
        "btn_open": "Otwórz",
        "btn_back": "Wstecz",
        "btn_next": "Dalej",
        "btn_send": "Wyślij",
        "settings_saved": "Ustawienia zapisane",
        "settings_save_error": "Nie udało się zapisać ustawień",
        "settings_open_tooltip": "Ustawienia",

        # ---------- Statusy ----------
        "status_on": "Włączone",
        "status_off": "Wyłączone",
        "status_enabled": "Włączono",
        "status_disabled": "Wyłączono",
        "status_connected": "Połączono",
        "status_disconnected": "Rozłączono",
        "status_connecting": "Łączenie…",
        "status_loading": "Wczytywanie…",
        "status_ready": "Gotowe",
        "status_error": "Błąd",
        "status_unknown": "Nieznany",
        "status_unavailable": "Niedostępne",
        "status_saved": "Zapisano",
        "status_copied": "Skopiowano!",

        # ---------- Komunikaty systemowe: USB ----------
        "notif_usb_connected": "Podłączono urządzenie USB",
        "notif_usb_disconnected": "Odłączono urządzenie USB",
        "notif_usb_device": "Urządzenie USB: {name}",

        # ---------- Komunikaty systemowe: Wi-Fi ----------
        "notif_wifi_on": "Wi-Fi włączone",
        "notif_wifi_off": "Wi-Fi wyłączone",
        "notif_wifi_connected": "Połączono z siecią Wi-Fi: {name}",
        "notif_wifi_disconnected": "Rozłączono z siecią Wi-Fi",

        # ---------- Komunikaty systemowe: Bluetooth ----------
        "notif_bt_on": "Bluetooth włączony",
        "notif_bt_off": "Bluetooth wyłączony",
        "notif_bt_connected": "Połączono urządzenie Bluetooth: {name}",
        "notif_bt_disconnected": "Rozłączono urządzenie Bluetooth: {name}",

        # ---------- Komunikaty systemowe: tryb samolotowy ----------
        "notif_airplane_on": "Tryb samolotowy włączony",
        "notif_airplane_off": "Tryb samolotowy wyłączony",

        # ---------- Komunikaty systemowe: Caps Lock / Num Lock ----------
        "notif_caps_on": "Caps Lock włączony",
        "notif_caps_off": "Caps Lock wyłączony",
        "notif_num_on": "Num Lock włączony",
        "notif_num_off": "Num Lock wyłączony",

        # ---------- Komunikaty systemowe: bateria ----------
        "notif_battery_low": "Niski poziom baterii: {percent}%",
        "notif_charger_connected": "Podłączono zasilacz",
        "notif_charger_disconnected": "Odłączono zasilacz",

        # ---------- Komunikaty systemowe: dodatkowe (system_monitor.py) ----------
        "notif_usb_title": "USB",
        "notif_usb_connected_named": "Podłączono: {name}",
        "notif_usb_disconnected_named": "Odłączono: {name}",
        "notif_usb_unknown_device": "urządzenie USB",
        "notif_keyboard_title": "Klawiatura",
        "notif_default_app": "Powiadomienie",
        "notif_group_title": "Powiadomienia",
        "notif_more_count": "+{count} nowych powiadomień",

        # ---------- Sterowanie systemem ----------
        "sys_volume": "Głośność",
        "sys_brightness": "Jasność",
        "sys_wifi": "Wi-Fi",
        "sys_bluetooth": "Bluetooth",
        "sys_airplane": "Tryb samolotowy",
        "sys_mute": "Wycisz",
        "sys_unmute": "Włącz dźwięk",
        "sys_volume_value": "Głośność: {value}%",
        "sys_brightness_value": "Jasność: {value}%",
        "sys_brightness_unsupported": "Ten ekran nie obsługuje regulacji jasności",
        "sys_audio_unavailable": "Sterowanie głośnością jest niedostępne",
        "sys_toggle_error": "Nie udało się zmienić ustawienia systemowego",
        "sys_checking": "Sprawdzam…",
        "sys_audio_none": "Brak audio",
        "sys_audio_no_device": "Brak urządzenia audio",
        "sys_brightness_unavailable": "Niedostępna (monitor bez DDC/CI?)",
        "sys_brightness_set_failed": "Nie udało się ustawić jasności",
        "sys_radio_lib_missing": "Brak pakietu winrt/winsdk",
        "sys_radio_install_hint": "Zainstaluj pakiet winrt (lub winsdk), aby sterować radiami",
        "sys_radio_no_adapter": "Nie znaleziono adaptera",
        "sys_radio_access_denied": "Windows odmówił dostępu do radia",
        "sys_radio_change_denied": "Windows odmówił zmiany stanu radia",
        "sys_audio_lib_missing": "Brak pakietu pycaw",
        "sys_mic": "Mikrofon",
        "sys_mic_none": "Brak mikrofonu",

        # ---------- Odtwarzacz ----------
        "media_no_playing": "Nic nie jest odtwarzane",
        "media_unknown_title": "Nieznany tytuł",
        "media_unknown_artist": "Nieznany wykonawca",
        "media_previous": "Poprzedni",
        "media_play": "Odtwarzaj",
        "media_pause": "Pauza",
        "media_next": "Następny",
        "media_seek": "Przewiń",
        "media_unavailable": "Odtwarzacz niedostępny",
        "media_lib_missing": "Brak biblioteki WinRT",
        "media_install_hint": (
            "Zainstaluj: pip install winsdk\n"
            "lub winrt-runtime winrt-Windows.Media.Control winrt-Windows.Storage.Streams "
            "winrt-Windows.Foundation winrt-Windows.Foundation.Collections"
        ),
        "media_start_hint": "Uruchom Spotify, YouTube lub VLC",
        "media_no_seek": "Ta aplikacja nie obsługuje przewijania",

        # ---------- Schowek ----------
        "clip_title": "Historia schowka",
        "clip_empty": "Schowek jest pusty",
        "clip_clear": "Wyczyść historię",
        "clip_cleared": "Historia schowka wyczyszczona",
        "clip_copied": "Skopiowano!",
        "clip_type_text": "Tekst",
        "clip_type_file": "Plik",
        "clip_type_folder": "Folder",
        "clip_type_image": "Obraz",
        "clip_items_count": "Elementy: {count}",
        # clipboard_manager.py
        "clip_entry_image": "Obraz / zrzut ekranu  ·  {width} × {height}",
        "clip_tooltip_image": "Obraz {width} × {height} px\nKliknij, aby skopiować ponownie",
        "clip_empty_hint": "Historia jest pusta - skopiuj tekst, pliki lub zrzut ekranu (Win+Shift+S)",
        "clip_file_missing": "Pliku już nie ma",
        "clip_toast_cleared": "Wyczyszczono",
        "clip_clear_short": "Wyczyść",

        # ---------- Asystent Gemini (ai_assistant.py) ----------
        "ai_setup_title": "Połącz asystenta Gemini",
        "ai_setup_text": (
            "Aby zadawać pytania bezpośrednio z paska,\n"
            "wpisz swój klucz API Gemini w ustawieniach."
        ),
        "ai_setup_button": "⚙  Otwórz ustawienia",
        "ai_free_key_label": "Darmowy klucz:",
        "ai_view_placeholder": "Zapytaj Gemini o cokolwiek…\nEnter wysyła pytanie.",
        "ai_input_placeholder": "Napisz pytanie i naciśnij Enter…",
        "ai_copy_answer": "Kopiuj odpowiedź",
        "ai_new_chat": "Nowy czat",
        "ai_copy_short": "Kopiuj",
        "ai_new_chat_short": "Nowy",
        "ai_writing": "Gemini pisze odpowiedź…",
        "ai_status_thinking": "Myślę…",
        "ai_status_new_chat": "nowy czat",
        "ai_error_title": "Nie udało się uzyskać odpowiedzi",
        "ai_system_prompt": (
            "Jesteś asystentem wbudowanym w mały, rozwijany pasek DynamicBar na pulpicie. "
            "Odpowiadaj po polsku (chyba że użytkownik pisze w innym języku), zwięźle i konkretnie. "
            "Możesz używać prostego Markdownu: krótkie akapity, listy, `kod` tam, gdzie to potrzebne."
        ),
        # --- klucz API: brak / błędny / brak uprawnień ---
        "ai_err_no_key": "Brak klucza API Gemini. Wpisz go w ustawieniach aplikacji.",
        "ai_err_bad_key_chars": "Klucz API zawiera niedozwolone znaki (spacje, polskie litery lub cudzysłowy). Wklej go ponownie w ustawieniach.",
        "ai_err_key_rejected": "Klucz API jest nieprawidłowy lub wygasł – Gemini go nie rozpoznaje. Sprawdź go lub utwórz nowy w Google AI Studio.",
        "ai_err_key_leaked": "Google zablokowało ten klucz API, bo został zgłoszony jako wyciekły. Utwórz nowy klucz w Google AI Studio.",
        "ai_err_key_restricted": "Klucz API ma ograniczenia (np. do innych usług, adresów IP lub aplikacji), które blokują to zapytanie (403). Zmień ograniczenia klucza w Google Cloud.",
        "ai_err_forbidden": "Brak uprawnień do Gemini API (403): klucz nie ma dostępu do tego modelu lub projektu, projekt jest ograniczony albo wymaga rozliczeń lub obsługiwanego regionu.",
        "ai_err_api_disabled": "Generative Language API jest wyłączone w projekcie tego klucza (403). Włącz je w Google Cloud albo utwórz klucz w Google AI Studio.",
        "ai_err_precondition": "Gemini API nie jest dostępne dla tego konta lub regionu (400 FAILED_PRECONDITION). Sprawdź region i rozliczenia w Google AI Studio.",
        "ai_err_settings_hint": "Klucz API zmienisz w ustawieniach aplikacji.",
        # --- limity i kwoty ---
        "ai_err_rate_limit": "Przekroczono limit zapytań Gemini (429) – zbyt wiele zapytań w krótkim czasie.",
        "ai_err_quota_daily": "Wyczerpano dzienny limit (kwotę) Gemini dla tego klucza (429). Poczekaj na odnowienie limitu, włącz rozliczenia albo wybierz inny model.",
        "ai_err_credits": "Skończyły się środki prepaid na koncie Gemini API (402). Doładuj konto w Google AI Studio – ponawianie nic nie da.",
        "ai_err_retry_in": "Spróbuj ponownie za ok. {seconds} s.",
        # --- model ---
        "ai_err_bad_model": "Nieprawidłowa nazwa modelu „{model}” w konfiguracji (config.json: „gemini_model” lub „gemini_fallback_models”).",
        "ai_err_model_unavailable": "Model „{model}” nie istnieje, został wycofany albo nie jest dostępny dla tego klucza (404).",
        "ai_err_models_available": "Modele dostępne dla tego klucza: {models}.",
        "ai_err_model_hint": "Ustaw działający model w config.json („gemini_model”) albo własną listę modeli zapasowych w „gemini_fallback_models”.",
        "ai_err_attempts": "Wypróbowane modele:",
        # --- sieć ---
        "ai_err_timeout": "Upłynął limit czasu ({seconds} s) – serwer nie odpowiedział.",
        "ai_err_no_connection": "Nie można połączyć się z serwerem Gemini (brak internetu lub błąd DNS).",
        "ai_err_ssl": "Błąd szyfrowanego połączenia SSL/TLS. Sprawdź zegar systemowy, antywirus lub proxy.",
        "ai_err_ssl_cert": "Nie udało się zweryfikować certyfikatu serwera Gemini. Sprawdź zegar systemowy, antywirus lub proxy przechwytujące HTTPS.",
        "ai_err_connection": "Błąd połączenia z serwerem Gemini.",
        # --- odpowiedź / błąd po stronie API ---
        "ai_err_empty_prompt": "Pytanie jest puste.",
        "ai_err_bad_request": "Gemini odrzuciło zapytanie jako nieprawidłowe (400).",
        "ai_err_internal": "Wewnętrzny błąd serwera Gemini (500).",
        "ai_err_service_unavailable": "Model Gemini jest przeciążony lub chwilowo niedostępny (503).",
        "ai_err_gateway_timeout": "Serwer Gemini nie zdążył odpowiedzieć (504).",
        "ai_err_server": "Serwer Gemini zwrócił błąd {code}.",
        "ai_err_invalid_response": "Serwer zwrócił nieprawidłową odpowiedź (błąd parsowania JSON).",
        "ai_err_blocked_prompt": "Zapytanie zostało zablokowane przez filtry bezpieczeństwa Gemini.",
        "ai_err_no_answer": "Gemini nie zwróciło odpowiedzi.",
        "ai_err_blocked_answer": "Odpowiedź została zablokowana przez filtry bezpieczeństwa Gemini.",
        "ai_err_empty": "Gemini zwróciło pustą odpowiedź.",
        "ai_err_unexpected": "Nieoczekiwany błąd: {error}",
        "ai_err_log_hint": "Pełny log: {path}",
        "ai_status_model_used": "model: {model}",
    },

    # ==================================================================
    # ENGLISH
    # ==================================================================
    "en": {
        # ---------- App ----------
        "app_name": "DynamicBar",
        "app_tagline": "Dynamic system bar",
        "tray_tooltip": "DynamicBar",
        "tray_open": "Open bar",
        "tray_settings": "Settings",
        "tray_quit": "Quit",

        # ---------- Language selection ----------
        "lang_select_title": "Language selection",
        "lang_select_prompt": "Choose the application language",
        "lang_select_hint": "You can change the language later in settings.",
        "lang_pl": "Polish",
        "lang_en": "English",
        "lang_confirm": "Confirm",
        "lang_changed": "Language has been changed",
        "lang_restart_hint": "Some changes will take effect after restarting the application.",

        # ---------- Bar tabs ----------
        "tab_home": "Home",
        "tab_music": "Music",
        "tab_clipboard": "Clipboard",
        "tab_system": "System",
        "tab_weather": "Weather",
        "tab_settings": "Settings",

        # ---------- Bar: buttons, menu, messages ----------
        "tab_clock": "Clock",
        "tab_gemini": "Gemini",
        "bar_pin": "Pin",
        "bar_pinned": "Pinned",
        "bar_no_modules": "No modules are enabled.\nTurn them on in settings (⚙).",
        "menu_expand": "Expand",
        "menu_expand_pin": "Expand and pin",
        "menu_collapse_unpin": "Collapse and unpin",
        "menu_settings": "Settings…",
        "menu_reload_config": "Reload configuration",
        "menu_open_config_folder": "Open configuration folder",
        "menu_alerts": "System alerts",
        "menu_test_alert": "Show test alert",
        "alert_test_message": "Test system alert",

        # ---------- Settings window: titles and sections ----------
        "settings_title": "DynamicBar Settings",
        "settings_tab_general": "General",
        "settings_tab_appearance": "Appearance",
        "settings_tab_bar": "Bar",
        "settings_tab_modules": "Modules",
        "settings_tab_weather": "Weather & clock",
        "settings_tab_ai": "Gemini AI",
        "settings_tab_updates": "Updates",
        "settings_tab_data": "Data",
        "settings_tab_about": "About",
        "settings_section_language": "Language",
        "settings_section_position": "Bar position",
        "settings_section_size": "Bar sizes",
        "settings_section_eyes": "Eyes",
        "settings_section_media": "Player",
        "settings_section_live_texts": "Live lyrics",
        "settings_section_startup": "Startup",
        "settings_section_updates": "Updates",
        "settings_section_export": "Export and import settings",
        "settings_section_version": "Version",
        "settings_section_uninstall": "Uninstall",
        "settings_section_gemini": "Gemini API key",

        # ---------- Language (setting) ----------
        "setting_language": "Application language",
        "setting_language_desc": "Language of all texts in the program.",

        # ---------- Expand mode ----------
        "setting_expand_mode": "Bar expand mode",
        "setting_expand_mode_desc": "Defines when the bar expands.",
        "expand_mode_hover": "On mouse hover",
        "expand_mode_click": "On click",
        "expand_mode_always": "Always expanded",

        # ---------- Bar position ----------
        "setting_position": "Bar position",
        "position_top_center": "Top — center",
        "position_top_left": "Top — left",
        "position_top_right": "Top — right",
        "position_bottom_center": "Bottom — center",
        "setting_offset_x": "X offset",
        "setting_offset_y": "Y offset",
        "setting_offset_desc": "Bar offset relative to the selected position (in pixels).",

        # ---------- Settings: additional ----------
        "position_bottom_left": "Bottom — left",
        "position_bottom_right": "Bottom — right",
        "module_eyes": "Eyes",
        "module_volume": "Volume",
        "module_brightness": "Brightness",
        "module_wifi": "Wi-Fi",
        "module_bluetooth": "Bluetooth",
        "settings_section_bar": "Bar behavior",
        "settings_section_weather": "Weather and clock",
        "settings_section_modules": "Modules",
        "settings_section_system": "System",
        "settings_subtitle": "Changes are saved when you click “Save”. Language and bar size apply instantly.",
        "setting_offset_hint": "X: positive = right, Y: positive = down. Changes apply instantly.",
        "setting_size_hint": "Changes apply instantly. The expanded bar cannot be narrower than the collapsed one, and its height adapts to the tab.",
        "setting_timezone_hint": "Pick from the list or type, e.g. Europe/Warsaw.",
        "setting_modules_desc": "A disabled module disappears from the bar and its tabs.",
        "timezone_invalid_title": "Time zone",
        "timezone_invalid_text": "Could not load the time zone “{timezone}”.\n\nEnter a name in the Continent/City format (e.g. Europe/Warsaw). If the name is correct, Windows may be missing the tzdata package (pip install tzdata).",
        "autostart_unavailable": "Autostart is only available on Windows.",
        "uninstall_confirm_info": "The autostart entry will be removed and the uninstaller will start. The program will close.",
        "uninstall_clear_settings": "Also delete my settings (config.json, including the API key)",
        "uninstall_fallback_text": "The uninstaller for this application was not found.\n\nThe autostart entry has been removed and the program will now close. To remove it completely, delete the program folder or find “{app}” in Settings > Apps.",
        "export_key_note": "The Gemini API key is not exported. Importing never overwrites your current key with an empty one.",

        # ---------- Bar sizes ----------
        "setting_size_collapsed": "Minimized bar size",
        "setting_size_expanded": "Expanded bar size",
        "setting_size_width": "Width (X)",
        "setting_size_height": "Height (Y)",
        "setting_collapsed_width": "Minimized — width X",
        "setting_collapsed_height": "Minimized — height Y",
        "setting_expanded_width": "Expanded — width X",
        "setting_size_unit": "px",
        "setting_size_reset": "Restore default sizes",
        "setting_size_reset_done": "Default bar sizes restored",

        # ---------- Eyes ----------
        "setting_eyes": "Animated eyes",
        "setting_eyes_desc": "Show digital eyes on the collapsed bar.",
        "setting_eyes_to_notes": "Eyes turn into music notes",
        "setting_eyes_to_notes_desc": "When music is playing, the eyes turn into dancing notes.",
        "eyes_state_idle": "Eyes: idle",
        "eyes_state_notes": "Eyes: notes",

        # ---------- Live lyrics ----------
        "setting_live_texts": "Live song lyrics",
        "setting_live_texts_desc": "Display the lyrics of the current track in real time.",
        "live_texts_loading": "Loading lyrics…",
        "live_texts_not_found": "Lyrics for this track were not found",
        "live_texts_unavailable": "Live lyrics are turned off",
        "live_texts_error": "Could not fetch the lyrics (check your internet connection)",
        "live_texts_instrumental": "Instrumental track",

        # ---------- Modules ----------
        "setting_modules": "Bar modules",
        "module_clock": "Clock and date",
        "module_weather": "Weather",
        "module_media": "Music player",
        "module_clipboard": "Clipboard manager",
        "module_system": "System controls",
        "module_gemini": "Gemini assistant",
        "module_notifications": "System notifications",

        # ---------- Weather and clock ----------
        "setting_city": "Weather city",
        "setting_city_desc": "The city for which the weather is fetched.",
        "setting_city_placeholder": "e.g. Kielce",
        "setting_timezone": "Clock time zone",
        "setting_timezone_auto": "Automatic (system)",
        "weather_loading": "Fetching weather…",
        "weather_error": "Could not fetch the weather",
        "weather_city_not_found": "City not found: {city}",
        "weather_feels_like": "Feels like: {temp}°C",
        "weather_wind": "Wind: {speed} km/h",
        "weather_humidity": "Humidity: {value}%",
        "clock_date_format": "%A, %B %d, %Y",

        # ---------- Clock and weather: widget texts ----------
        "clock_date_long": "{weekday}, {month} {day}, {year}",
        "clock_local_time": "Local time",
        "weekday_1": "Monday",
        "weekday_2": "Tuesday",
        "weekday_3": "Wednesday",
        "weekday_4": "Thursday",
        "weekday_5": "Friday",
        "weekday_6": "Saturday",
        "weekday_7": "Sunday",
        "month_1": "January",
        "month_2": "February",
        "month_3": "March",
        "month_4": "April",
        "month_5": "May",
        "month_6": "June",
        "month_7": "July",
        "month_8": "August",
        "month_9": "September",
        "month_10": "October",
        "month_11": "November",
        "month_12": "December",
        "weather_click_refresh": "Click to refresh",
        "weather_click_retry": "Click to retry",
        "weather_no_connection": "No connection",
        "wmo_unknown": "Weather",
        "wmo_clear": "Clear sky",
        "wmo_mostly_clear": "Mostly clear",
        "wmo_partly_cloudy": "Partly cloudy",
        "wmo_overcast": "Overcast",
        "wmo_fog": "Fog",
        "wmo_rime_fog": "Rime fog",
        "wmo_drizzle_light": "Light drizzle",
        "wmo_drizzle": "Drizzle",
        "wmo_drizzle_dense": "Dense drizzle",
        "wmo_freezing_drizzle": "Freezing drizzle",
        "wmo_rain_light": "Light rain",
        "wmo_rain": "Rain",
        "wmo_rain_heavy": "Heavy rain",
        "wmo_freezing_rain": "Freezing rain",
        "wmo_snow_light": "Light snow",
        "wmo_snow": "Snow",
        "wmo_snow_heavy": "Heavy snow",
        "wmo_snow_grains": "Snow grains",
        "wmo_showers": "Rain showers",
        "wmo_showers_violent": "Violent rain showers",
        "wmo_snow_showers": "Snow showers",
        "wmo_thunderstorm": "Thunderstorm",
        "wmo_thunderstorm_hail": "Thunderstorm with hail",

        # ---------- Autostart ----------
        "setting_autostart": "Start with Windows",
        "setting_autostart_desc": "DynamicBar will start automatically after you sign in.",
        "autostart_enabled": "Autostart enabled",
        "autostart_disabled": "Autostart disabled",
        "autostart_error": "Could not change autostart",

        # ---------- Updates ----------
        "setting_check_updates": "Check for updates",
        "setting_check_updates_desc": "On startup, check whether a new version is available on GitHub.",
        "update_check_now": "Check now",
        "update_checking": "Checking for updates…",
        "update_up_to_date": "You have the latest version",
        "update_available": "New version {version} is available on GitHub",
        "update_available_short": "Update available",
        "update_download": "Download",
        "update_later": "Later",
        "update_view_release": "View changes",
        "update_error": "Could not check for updates",
        "update_no_internet": "No internet connection",

        # ---------- Export / import ----------
        "setting_export": "Export settings",
        "setting_import": "Import settings",
        "export_desc": "Save all settings to a JSON file.",
        "import_desc": "Load settings from a JSON file.",
        "export_dialog_title": "Export settings",
        "import_dialog_title": "Import settings",
        "export_success": "Settings exported",
        "export_error": "Could not export settings",
        "import_success": "Settings imported",
        "import_error": "Could not import settings",
        "import_invalid_file": "Invalid settings file",
        "import_restart_hint": "Restart the application to apply the settings.",
        "file_filter_json": "JSON files (*.json)",

        # ---------- Version ----------
        "version_label": "Version",
        "version_current": "Version: {version}",
        "version_about_author": "Author: {author}",
        "version_whats_new": "What's new",
        "version_whats_new_title": "What's new in version {version}",

        # ---------- Uninstall ----------
        "setting_uninstall": "Uninstall DynamicBar",
        "setting_uninstall_desc": "Completely removes the application from your computer.",
        "uninstall_button": "Uninstall",
        "uninstall_confirm_title": "Uninstall",
        "uninstall_confirm_text": "Are you sure you want to completely uninstall DynamicBar?",
        "uninstall_keep_settings": "Keep my settings",
        "uninstall_error": "Could not start the uninstaller",
        "uninstall_not_found": "Uninstaller file not found",

        # ---------- Gemini key + instructions ----------
        "gemini_key_label": "Gemini API key",
        "gemini_key_placeholder": "Paste your API key here",
        "gemini_key_show": "Show key",
        "gemini_key_hide": "Hide key",
        "gemini_key_saved": "Gemini key saved",
        "gemini_key_empty": "Gemini key is not set",
        "gemini_key_invalid": "Gemini key is invalid",
        "gemini_key_test": "Test key",
        "gemini_key_test_ok": "The key works correctly",
        "gemini_key_test_fail": "The key does not work",
        "gemini_howto_title": "How to get a free Gemini key?",
        "gemini_howto_step1": "1. Go to aistudio.google.com/apikey and sign in with your Google account.",
        "gemini_howto_step2": "2. Click \"Create API key\".",
        "gemini_howto_step3": "3. Choose a project or create a new one, then copy the generated key.",
        "gemini_howto_step4": "4. Paste the key in the field above and click \"Save\".",
        "gemini_howto_note": "The key is stored only on your computer and should not be shared with anyone.",
        "gemini_open_site": "Open the keys page",
        "gemini_thinking": "Gemini is thinking…",
        "gemini_error": "Gemini connection error",
        "gemini_no_key": "Enter your Gemini key in settings first",
        "gemini_ask_placeholder": "Ask Gemini…",

        # ==============================================================
        # NEW FEATURES (v1.2)
        # ==============================================================

        # ---------- New tabs and settings sections ----------
        "tab_notifications": "Notifications",
        "tab_gaming": "Gaming",
        "tab_mixer": "Mixer",
        "settings_tab_notifications": "Notifications",
        "settings_tab_gaming": "Gaming mode",
        "settings_tab_audio": "Audio",
        "settings_section_notifications": "Notifications",
        "settings_section_gaming": "Gaming mode",
        "settings_section_gaming_stats": "In-game stats",
        "settings_section_fullscreen": "Fullscreen mode",
        "settings_section_shape": "Bar shape",
        "settings_section_popup": "Volume and brightness popups",
        "settings_section_audio": "Audio",
        "settings_section_sliders": "Sizes and sliders",

        # ---------- Notifications ----------
        "setting_notifications": "Notifications",
        "setting_notifications_desc": "Capture Windows notifications and show them on the bar and in the Notifications tab.",
        "notifications_enabled_msg": "Notifications enabled",
        "notifications_disabled_msg": "Notifications disabled",
        "notifications_disabled_hint": "Notifications are turned off in settings",
        "notifications_empty": "No notifications",
        "notifications_clear_all": "Clear all",
        "notifications_cleared": "Notifications cleared",
        "notifications_dismiss": "Dismiss",
        "notifications_from_app": "From app: {app}",
        "notifications_count": "Notifications: {count}",
        "notifications_just_now": "Just now",
        "notifications_minutes_ago": "{count} min ago",
        "notifications_hours_ago": "{count} h ago",
        "notifications_access_needed": "Allow the app to access notifications in Windows settings",
        "notifications_open_windows_settings": "Open Windows notification settings",
        "notifications_unsupported": "Reading notifications is not available on this system",

        # ---------- Gaming mode ----------
        "setting_gaming_mode": "Gaming mode",
        "setting_gaming_mode_desc": "Shows game stats on the bar: FPS, CPS, TPS, GPU and RAM.",
        "gaming_mode_enabled": "Gaming mode enabled",
        "gaming_mode_disabled": "Gaming mode disabled",
        "gaming_exclusive_note": "Gaming mode and hiding the bar in fullscreen are mutually exclusive — turning one on automatically turns the other off.",
        "gaming_fullscreen_hide_disabled": "Hide in fullscreen has been turned off",
        "setting_gaming_show_fps": "Show FPS",
        "setting_gaming_show_fps_desc": "Frames per second in the active game.",
        "setting_gaming_show_cps": "Show CPS",
        "setting_gaming_show_cps_desc": "Mouse clicks per second.",
        "setting_gaming_show_tps": "Show TPS",
        "setting_gaming_show_tps_desc": "Server ticks per second (e.g. in games with a server).",
        "setting_gaming_show_gpu": "Show GPU usage",
        "setting_gaming_show_gpu_desc": "Graphics card load in percent.",
        "setting_gaming_show_ram": "Show RAM usage",
        "setting_gaming_show_ram_desc": "Used and available system memory.",
        "gaming_fps": "FPS",
        "gaming_cps": "CPS",
        "gaming_tps": "TPS",
        "gaming_gpu": "GPU",
        "gaming_ram": "RAM",
        "gaming_fps_value": "FPS: {value}",
        "gaming_cps_value": "CPS: {value}",
        "gaming_tps_value": "TPS: {value}",
        "gaming_gpu_value": "GPU: {value}%",
        "gaming_ram_value": "RAM: {used} / {total} GB",
        "gaming_ram_percent": "RAM: {value}%",
        "gaming_no_game": "No game detected",
        "gaming_no_stats": "All stats are turned off in settings",
        "gaming_fps_unavailable": "FPS unavailable",
        "gaming_tps_unavailable": "TPS unavailable",
        "gaming_gpu_unavailable": "GPU unavailable",
        "gaming_ram_unavailable": "RAM unavailable",
        "gaming_game_detected": "Game: {name}",
        "gaming_cps_detail": "Left: {left} · Right: {right}",
        "gaming_fps_hint": "Start MSI Afterburner (RTSS) or put PresentMon.exe next to the app and run DynamicBar as administrator.",
        "gaming_tps_hint": "Only the server knows TPS: type /tps in Minecraft (needs permission) or use the tps.txt file.",

        # ---------- Fullscreen mode ----------
        "setting_fullscreen_hide": "Hide the bar in fullscreen",
        "setting_fullscreen_hide_desc": "When an app runs fullscreen (e.g. a movie or a game), the bar hides automatically.",
        "fullscreen_hide_enabled": "Hide in fullscreen enabled",
        "fullscreen_hide_disabled": "Hide in fullscreen disabled",
        "fullscreen_gaming_disabled": "Gaming mode has been turned off",
        "fullscreen_hidden_status": "Bar hidden (fullscreen)",
        "fullscreen_detected": "Fullscreen application detected",

        # ---------- Bar shape: notch / island ----------
        "setting_bar_shape": "Bar shape",
        "setting_bar_shape_desc": "Choose how the bar looks on the screen.",
        "bar_shape_island": "Island",
        "bar_shape_island_desc": "A rounded, floating island with a gap from the screen edge.",
        "bar_shape_notch": "Notch",
        "bar_shape_notch_desc": "A bar attached to the screen edge, like a phone notch.",
        "bar_shape_changed": "Bar shape changed",

        # ---------- App mixer ----------
        "sys_mixer": "App mixer",
        "sys_mixer_desc": "Set a separate volume for each application.",
        "sys_mixer_master": "Master volume",
        "sys_mixer_empty": "No application is playing sound right now",
        "sys_mixer_app_volume": "Volume: {app}",
        "sys_mixer_app_value": "{app}: {value}%",
        "sys_mixer_mute_app": "Mute: {app}",
        "sys_mixer_unmute_app": "Unmute: {app}",
        "sys_mixer_app_muted": "{app} muted",
        "sys_mixer_app_unmuted": "{app} unmuted",
        "sys_mixer_unavailable": "The app mixer is unavailable",
        "sys_mixer_error": "Could not change the app volume",
        "sys_mixer_unknown_app": "Unknown application",

        # ---------- Audio input / output ----------
        "sys_audio_output": "Audio output",
        "sys_audio_input": "Audio input",
        "sys_audio_output_device": "Output device",
        "sys_audio_input_device": "Input device",
        "sys_audio_device_default": "Default",
        "sys_audio_switched": "Switched to: {name}",
        "sys_audio_switch_failed": "Could not change the audio device",
        "sys_audio_no_output": "No output device",
        "sys_audio_no_input": "No input device",
        "sys_audio_devices_unavailable": "The audio device list is unavailable",

        # ---------- Microphone volume ----------
        "sys_mic_volume": "Microphone volume",
        "sys_mic_volume_value": "Microphone: {value}%",
        "sys_mic_unavailable": "Microphone control is unavailable",
        "module_mic": "Microphone",
        "module_mixer": "App mixer",
        "module_airplane": "Airplane mode",
        "module_gaming": "Gaming mode",

        # ---------- Input / output mute ----------
        "sys_mute_output": "Mute output",
        "sys_unmute_output": "Unmute output",
        "sys_mute_input": "Mute input (microphone)",
        "sys_unmute_input": "Unmute input (microphone)",
        "sys_output_muted": "Output muted",
        "sys_output_unmuted": "Output unmuted",
        "sys_input_muted": "Microphone muted",
        "sys_input_unmuted": "Microphone unmuted",
        "sys_mute_error": "Could not change the mute state",

        # ---------- Airplane mode (control) ----------
        "sys_airplane_desc": "Turns off all radios: Wi-Fi and Bluetooth.",
        "sys_airplane_enabled": "Airplane mode turned on",
        "sys_airplane_disabled": "Airplane mode turned off",
        "sys_airplane_error": "Could not change airplane mode",
        "sys_airplane_unavailable": "Airplane mode is not available on this device",

        # ---------- Volume and brightness popups ----------
        "setting_popup": "Volume and brightness popups",
        "setting_popup_desc": "Show a small popup with the level after volume or brightness changes (e.g. with media keys).",
        "popup_volume": "Volume",
        "popup_volume_value": "Volume: {value}%",
        "popup_volume_muted": "Muted",
        "popup_mic": "Microphone",
        "popup_mic_muted": "Microphone muted",
        "popup_brightness": "Brightness",
        "popup_brightness_value": "Brightness: {value}%",
        "popup_enabled": "Popups enabled",
        "popup_disabled": "Popups disabled",

        # ---------- Sizes and sliders ----------
        "setting_size_dynamic_height": "Expanded bar height",
        "setting_size_dynamic_height_desc": "Adapts automatically to the content of the current tab.",
        "setting_size_dynamic_note": "The expanded bar height is not set manually — each tab chooses it on its own.",
        "setting_size_min_note": "Minimum values: collapsed {min_w} × {min_h} px, expanded (width) {min_exp_w} px.",
        "size_clamped": "Value out of the allowed range — set to {value} px",
        "slider_value": "{value} px",
        "slider_min": "min",
        "slider_max": "max",
        "slider_reset": "Restore default",
        "slider_drag_hint": "Drag the slider to change the value",
        "slider_volume_label": "Level: {value}%",
        "slider_offset_label": "Offset: {value} px",

        # ---------- Buttons and general ----------
        "btn_ok": "OK",
        "btn_cancel": "Cancel",
        "btn_save": "Save",
        "btn_close": "Close",
        "btn_apply": "Apply",
        "btn_reset": "Reset",
        "btn_yes": "Yes",
        "btn_no": "No",
        "btn_browse": "Browse…",
        "btn_open": "Open",
        "btn_back": "Back",
        "btn_next": "Next",
        "btn_send": "Send",
        "settings_saved": "Settings saved",
        "settings_save_error": "Could not save settings",
        "settings_open_tooltip": "Settings",

        # ---------- Statuses ----------
        "status_on": "On",
        "status_off": "Off",
        "status_enabled": "Enabled",
        "status_disabled": "Disabled",
        "status_connected": "Connected",
        "status_disconnected": "Disconnected",
        "status_connecting": "Connecting…",
        "status_loading": "Loading…",
        "status_ready": "Ready",
        "status_error": "Error",
        "status_unknown": "Unknown",
        "status_unavailable": "Unavailable",
        "status_saved": "Saved",
        "status_copied": "Copied!",

        # ---------- System messages: USB ----------
        "notif_usb_connected": "USB device connected",
        "notif_usb_disconnected": "USB device disconnected",
        "notif_usb_device": "USB device: {name}",

        # ---------- System messages: Wi-Fi ----------
        "notif_wifi_on": "Wi-Fi turned on",
        "notif_wifi_off": "Wi-Fi turned off",
        "notif_wifi_connected": "Connected to Wi-Fi network: {name}",
        "notif_wifi_disconnected": "Disconnected from Wi-Fi network",

        # ---------- System messages: Bluetooth ----------
        "notif_bt_on": "Bluetooth turned on",
        "notif_bt_off": "Bluetooth turned off",
        "notif_bt_connected": "Bluetooth device connected: {name}",
        "notif_bt_disconnected": "Bluetooth device disconnected: {name}",

        # ---------- System messages: airplane mode ----------
        "notif_airplane_on": "Airplane mode on",
        "notif_airplane_off": "Airplane mode off",

        # ---------- System messages: Caps Lock / Num Lock ----------
        "notif_caps_on": "Caps Lock on",
        "notif_caps_off": "Caps Lock off",
        "notif_num_on": "Num Lock on",
        "notif_num_off": "Num Lock off",

        # ---------- System messages: battery ----------
        "notif_battery_low": "Low battery: {percent}%",
        "notif_charger_connected": "Charger connected",
        "notif_charger_disconnected": "Charger disconnected",

        # ---------- System messages: extra (system_monitor.py) ----------
        "notif_usb_title": "USB",
        "notif_usb_connected_named": "Connected: {name}",
        "notif_usb_disconnected_named": "Disconnected: {name}",
        "notif_usb_unknown_device": "USB device",
        "notif_keyboard_title": "Keyboard",
        "notif_default_app": "Notification",
        "notif_group_title": "Notifications",
        "notif_more_count": "+{count} new notifications",

        # ---------- System controls ----------
        "sys_volume": "Volume",
        "sys_brightness": "Brightness",
        "sys_wifi": "Wi-Fi",
        "sys_bluetooth": "Bluetooth",
        "sys_airplane": "Airplane mode",
        "sys_mute": "Mute",
        "sys_unmute": "Unmute",
        "sys_volume_value": "Volume: {value}%",
        "sys_brightness_value": "Brightness: {value}%",
        "sys_brightness_unsupported": "This display does not support brightness control",
        "sys_audio_unavailable": "Volume control is unavailable",
        "sys_toggle_error": "Could not change the system setting",
        "sys_checking": "Checking…",
        "sys_audio_none": "No audio",
        "sys_audio_no_device": "No audio device",
        "sys_brightness_unavailable": "Unavailable (monitor without DDC/CI?)",
        "sys_brightness_set_failed": "Could not set the brightness",
        "sys_radio_lib_missing": "winrt/winsdk package is missing",
        "sys_radio_install_hint": "Install the winrt (or winsdk) package to control radios",
        "sys_radio_no_adapter": "Adapter not found",
        "sys_radio_access_denied": "Windows denied access to the radio",
        "sys_radio_change_denied": "Windows denied changing the radio state",
        "sys_audio_lib_missing": "pycaw package is missing",
        "sys_mic": "Microphone",
        "sys_mic_none": "No microphone",

        # ---------- Player ----------
        "media_no_playing": "Nothing is playing",
        "media_unknown_title": "Unknown title",
        "media_unknown_artist": "Unknown artist",
        "media_previous": "Previous",
        "media_play": "Play",
        "media_pause": "Pause",
        "media_next": "Next",
        "media_seek": "Seek",
        "media_unavailable": "Player unavailable",
        "media_lib_missing": "WinRT library is missing",
        "media_install_hint": (
            "Install: pip install winsdk\n"
            "or winrt-runtime winrt-Windows.Media.Control winrt-Windows.Storage.Streams "
            "winrt-Windows.Foundation winrt-Windows.Foundation.Collections"
        ),
        "media_start_hint": "Start Spotify, YouTube or VLC",
        "media_no_seek": "This app does not support seeking",

        # ---------- Clipboard ----------
        "clip_title": "Clipboard history",
        "clip_empty": "Clipboard is empty",
        "clip_clear": "Clear history",
        "clip_cleared": "Clipboard history cleared",
        "clip_copied": "Copied!",
        "clip_type_text": "Text",
        "clip_type_file": "File",
        "clip_type_folder": "Folder",
        "clip_type_image": "Image",
        "clip_items_count": "Items: {count}",
        # clipboard_manager.py
        "clip_entry_image": "Image / screenshot  ·  {width} × {height}",
        "clip_tooltip_image": "Image {width} × {height} px\nClick to copy again",
        "clip_empty_hint": "History is empty - copy text, files or a screenshot (Win+Shift+S)",
        "clip_file_missing": "The file no longer exists",
        "clip_toast_cleared": "Cleared",
        "clip_clear_short": "Clear",

        # ---------- Gemini assistant (ai_assistant.py) ----------
        "ai_setup_title": "Connect the Gemini assistant",
        "ai_setup_text": (
            "To ask questions straight from the bar,\n"
            "enter your Gemini API key in settings."
        ),
        "ai_setup_button": "⚙  Open settings",
        "ai_free_key_label": "Free key:",
        "ai_view_placeholder": "Ask Gemini anything…\nPress Enter to send.",
        "ai_input_placeholder": "Type a question and press Enter…",
        "ai_copy_answer": "Copy answer",
        "ai_new_chat": "New chat",
        "ai_copy_short": "Copy",
        "ai_new_chat_short": "New",
        "ai_writing": "Gemini is writing the answer…",
        "ai_status_thinking": "Thinking…",
        "ai_status_new_chat": "new chat",
        "ai_error_title": "Could not get an answer",
        "ai_system_prompt": (
            "You are an assistant built into DynamicBar, a small expandable bar on the desktop. "
            "Reply in English (unless the user writes in another language), concisely and to the point. "
            "You may use simple Markdown: short paragraphs, lists, `code` where needed."
        ),
        # --- API key: missing / invalid / no permission ---
        "ai_err_no_key": "No Gemini API key. Enter it in the app settings.",
        "ai_err_bad_key_chars": "The API key contains invalid characters (spaces, accented letters or quotes). Paste it again in settings.",
        "ai_err_key_rejected": "The API key is invalid or has expired - Gemini does not recognise it. Check it or create a new one in Google AI Studio.",
        "ai_err_key_leaked": "Google blocked this API key because it was reported as leaked. Create a new key in Google AI Studio.",
        "ai_err_key_restricted": "The API key has restrictions (e.g. to other services, IP addresses or apps) that block this request (403). Change the key restrictions in Google Cloud.",
        "ai_err_forbidden": "No permission to use the Gemini API (403): the key has no access to this model or project, the project is restricted, or it needs billing or a supported region.",
        "ai_err_api_disabled": "The Generative Language API is disabled in this key's project (403). Enable it in Google Cloud or create a key in Google AI Studio.",
        "ai_err_precondition": "The Gemini API is not available for this account or region (400 FAILED_PRECONDITION). Check region and billing in Google AI Studio.",
        "ai_err_settings_hint": "You can change the API key in the app settings.",
        # --- limits and quotas ---
        "ai_err_rate_limit": "Gemini request limit exceeded (429) - too many requests in a short time.",
        "ai_err_quota_daily": "The daily Gemini quota for this key is used up (429). Wait for the limit to reset, enable billing, or choose another model.",
        "ai_err_credits": "The Gemini API prepaid credits are used up (402). Add credits in Google AI Studio - retrying will not help.",
        "ai_err_retry_in": "Try again in about {seconds} s.",
        # --- model ---
        "ai_err_bad_model": "Invalid model name \"{model}\" in the configuration (config.json: \"gemini_model\" or \"gemini_fallback_models\").",
        "ai_err_model_unavailable": "The model \"{model}\" does not exist, was retired, or is not available for this key (404).",
        "ai_err_models_available": "Models available for this key: {models}.",
        "ai_err_model_hint": "Set a working model in config.json (\"gemini_model\") or your own fallback list in \"gemini_fallback_models\".",
        "ai_err_attempts": "Models tried:",
        # --- network ---
        "ai_err_timeout": "The request timed out ({seconds} s) - the server did not respond.",
        "ai_err_no_connection": "Cannot reach the Gemini server (no internet or DNS error).",
        "ai_err_ssl": "SSL/TLS connection error. Check the system clock, antivirus or proxy.",
        "ai_err_ssl_cert": "Could not verify the Gemini server certificate. Check the system clock, antivirus or an HTTPS-intercepting proxy.",
        "ai_err_connection": "Connection error with the Gemini server.",
        # --- API response / API-side error ---
        "ai_err_empty_prompt": "The question is empty.",
        "ai_err_bad_request": "Gemini rejected the request as invalid (400).",
        "ai_err_internal": "Internal Gemini server error (500).",
        "ai_err_service_unavailable": "The Gemini model is overloaded or temporarily unavailable (503).",
        "ai_err_gateway_timeout": "The Gemini server did not respond in time (504).",
        "ai_err_server": "The Gemini server returned error {code}.",
        "ai_err_invalid_response": "The server returned an invalid response (JSON parsing error).",
        "ai_err_blocked_prompt": "The request was blocked by Gemini safety filters.",
        "ai_err_no_answer": "Gemini returned no answer.",
        "ai_err_blocked_answer": "The answer was blocked by Gemini safety filters.",
        "ai_err_empty": "Gemini returned an empty answer.",
        "ai_err_unexpected": "Unexpected error: {error}",
        "ai_err_log_hint": "Full log: {path}",
        "ai_status_model_used": "model: {model}",
    },
}


def t(key, lang="pl", **kwargs):
    """
    Zwraca tłumaczenie klucza `key` w języku `lang` ("pl" lub "en").

    - Nieznany język  -> używa domyślnego ("pl").
    - Brak klucza w wybranym języku -> próbuje angielskiego.
    - Brak klucza wszędzie -> zwraca sam klucz (łatwo zauważyć brak tłumaczenia).
    - Dodatkowe argumenty nazwane formatują {placeholdery}, np.:
          t("update_available", "en", version="1.2.0")
    """
    if lang not in TRANSLATIONS:
        lang = DEFAULT_LANG

    text = TRANSLATIONS[lang].get(key)
    if text is None:
        text = TRANSLATIONS["en"].get(key, key)

    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            pass  # zostaw tekst bez formatowania zamiast wywalać aplikację
    return text


def current_language():
    """Zwraca język zapisany w config.json (domyślnie DEFAULT_LANG).

    Import configu jest leniwy - dzięki temu locales.py nie zależy od niego
    przy imporcie i nie powstają cykliczne zależności."""
    try:
        import config

        lang = config.get_setting(CONFIG_LANGUAGE_KEY, DEFAULT_LANG)
    except Exception:
        return DEFAULT_LANG
    return lang if lang in SUPPORTED_LANGS else DEFAULT_LANG


def tr(key, **kwargs):
    """Skrót: tłumaczenie klucza w aktualnym języku aplikacji."""
    return t(key, current_language(), **kwargs)


def get_language_names():
    """Zwraca {kod: nazwa własna} do listy wyboru języka."""
    return dict(LANGUAGE_NAMES)


def missing_keys():
    """Narzędzie deweloperskie: klucze, których brakuje w którymś języku."""
    pl_keys = set(TRANSLATIONS["pl"])
    en_keys = set(TRANSLATIONS["en"])
    return {
        "missing_in_en": sorted(pl_keys - en_keys),
        "missing_in_pl": sorted(en_keys - pl_keys),
    }


if __name__ == "__main__":
    print(missing_keys())
    print(t("tab_music"), "|", t("tab_music", "en"))
    print(t("update_available", "pl", version="1.2.0"))