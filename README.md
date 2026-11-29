<div align="center">

# 🏝️ Dynamic Bar

**A floating, expandable bar for your Windows desktop — music, weather, clipboard, system controls, AI chat and in-game stats, all in one small pill.**

![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D4?logo=windows&logoColor=white)
![Architecture](https://img.shields.io/badge/arch-x64-555555)
![Languages](https://img.shields.io/badge/languages-English%20%7C%20Polski-brightgreen)

</div>

---

## ✨ What is Dynamic Bar?

Dynamic Bar is a small pill that floats on your screen, inspired by the Dynamic Island. In its **collapsed** state it stays out of your way, showing a pair of animated digital eyes, the current weather and the time. Hover over it (or click it) and it **smoothly expands** into a full panel with tabs for music, clipboard history, notifications, system controls, an AI assistant and more.

It also keeps you informed: USB devices, Wi-Fi, Bluetooth, airplane mode, Caps Lock / Num Lock and Windows notifications appear as short, animated alerts right on the bar.

---

## 💻 System requirements

| | |
|---|---|
| **Operating system** | Windows 10 (version 1809 or newer) or Windows 11 — 64-bit |
| **Internet connection** | Needed only for weather, live lyrics, the Gemini assistant and update checks |
| **Permissions** | Administrator rights are required only by the installer |
| **Optional** | MSI Afterburner (RTSS) or PresentMon for FPS in Gaming mode · an NVIDIA/AMD/Intel GPU for GPU usage · a DDC/CI-capable monitor for brightness control |

---

## 🚀 Getting started

1. Install Dynamic Bar using the installer.
2. On the first launch, **choose your language** (English or Polski). You can change it later in Settings.
3. The bar appears at the top center of your screen. Hover over it to expand it, or click it to **pin** it open.
4. Click the **⚙ gear icon** in the bar header (or right-click the bar / tray icon) to open Settings.

> 💡 You can enable **Start with Windows** in Settings → General, so the bar is always there when you sign in.

---

## 🎛️ Features

### 🫧 The bar itself

- **Expandable pill** — a compact collapsed view (eyes + weather + clock) that grows into a full panel with tabs.
- **Two expand modes** — expand **on mouse hover** or **on click**.
- **Pinning** — click the bar to pin it open; unpin it to let it collapse again.
- **Two shapes**
  - **Island** — a rounded pill floating with a gap from the screen edge.
  - **Notch** — a bar attached to the screen edge, with concave "shoulders" like a phone notch.
- **Six positions** — top / bottom × left / center / right, plus **X and Y pixel offsets** for fine-tuning.
- **Adjustable sizes** — set the width and height of the collapsed bar and the width of the expanded bar. The height of the expanded bar adapts automatically to the content of the current tab and animates smoothly.
- **Live preview** — position, shape and size changes in Settings are applied instantly, before you even press *Save*.
- **Smart minimum sizes** — the bar never gets too small to display its content correctly.
- **System tray icon** — open the bar, open Settings or quit the app from the tray.
- **Right-click menu** — expand, expand & pin, collapse & unpin, open Settings, reload the configuration, open the configuration folder, toggle system alerts, show a test alert, check for updates.

### 👀 Animated eyes

- Digital eyes on the collapsed bar that **blink, glance around and follow your mouse cursor**.
- When music is playing, the eyes **turn into dancing music notes** — and back again when the music stops. (Both behaviors can be switched off.)
- Eyes can be turned off completely if you prefer a cleaner look.

### 🕒 Clock & date

- Live clock and full date on the bar and in the *Clock* view.
- Choose any **time zone** (or use the system one automatically).
- **24-hour or 12-hour (AM/PM)** format.

### 🌤️ Weather

- Current weather for any city you choose — **no API key needed**.
- Shown as a small icon + temperature on the collapsed bar and as a larger card with description, *feels like* temperature, wind speed and humidity.
- **Celsius or Fahrenheit**.
- Automatic refresh every **5 to 180 minutes**, or click the weather card to refresh it instantly.

### 🎵 Music player

- Works with **anything that appears in the Windows media overlay**: Spotify, YouTube and other browser players (Chrome, Edge, Firefox), VLC, Windows Media Player and more.
- Shows **album art, title and artist**.
- **Previous / Play-Pause / Next** buttons and a **seek slider** (when the app supports seeking).
- **Live lyrics** — lyrics for the current track are fetched automatically, and for time-synced lyrics the **current line is highlighted and scrolled automatically**. Instrumental tracks and missing lyrics are handled gracefully. Can be turned off.
- The layout adapts to the bar width — from a full view with big cover art to a compact one.

### 📋 Clipboard history

- Remembers your **last 15 clipboard entries**, newest on top.
- Supports **text, files and folders** (with their names and system icons) and **images / screenshots** (with thumbnails, e.g. from `Win+Shift+S`).
- **Click any entry to copy it back** to the clipboard.
- One-click **Clear history** button.
- 🔒 **Privacy-friendly** — history is kept **only in memory** and never written to disk. Content flagged by password managers as "exclude from monitoring" is **never** recorded.

### 🔔 Notifications

- Captures **Windows notifications** and shows them on the bar as an expanded alert: app icon, app name and up to two lines of text.
- A dedicated **Notifications tab** keeps a history of recent notifications with app name, text, icon and time.
- **Dismiss single notifications (✕) or clear them all.** The bar grows with the list and scrolls when it gets long.
- Can be fully disabled — the tab then disappears.

### ⚡ System alerts

Short, animated alerts (about 3 seconds, queued if several arrive at once) for:

- 🔌 **USB** devices connected / disconnected (with the device name)
- 📶 **Wi-Fi** connected / disconnected / turned on or off
- 🔵 **Bluetooth** turned on or off
- ✈️ **Airplane mode** on / off
- ⌨️ **Caps Lock** and **Num Lock** on / off
- 🔔 **Windows notifications**
- ⬆️ **New version available** (click the alert to open the download page)

Each category can be switched on or off separately, or all at once with the main switch.

### 🎚️ System controls

A quick-access panel so you don't have to dig through Windows menus:

- **Output volume** slider + **mute** button
- **Microphone volume** slider + **mute** button
- **Audio output and input device switcher**
- **App mixer** — a separate volume slider and mute button for **every application** that is currently playing sound
- **Screen brightness** slider (for monitors that support DDC/CI and laptop displays)
- **Wi-Fi**, **Bluetooth** and **Airplane mode** toggles

Every control can be individually shown or hidden in Settings → Modules.

### 🔊 Volume & brightness popups

- When volume or brightness changes — via **media keys, Windows or any other app** — a compact popup slides out of the collapsed bar with an icon, a **draggable / clickable slider** and the value in %.
- The volume icon mutes / unmutes the sound.
- The popup hides itself after a moment of inactivity and never gets in the way of the expanded bar.

### 🤖 Gemini AI assistant

- Chat with **Google Gemini** straight from the bar — type a question, press **Enter** and get an answer rendered with Markdown formatting.
- **Copy answer** and **New chat** buttons.
- The bar stays open while you type or wait for an answer, and its height adapts to the length of the reply.
- Needs a **free API key** from [Google AI Studio](https://aistudio.google.com/apikey) — Settings explains step by step how to get one, and you can **test your key** with one click. The key is stored only on your computer.
- **Automatic model fallback** — if your preferred model is unavailable, overloaded or out of quota, other models are tried automatically. You can choose your own model and fallback list, or turn fallback off.
- **Clear, specific error messages** — wrong key, no permissions, rate limit, daily quota, no internet, and more, with details to help you fix the problem.

### 🎮 Gaming mode

Turn the bar into a gaming HUD. When a game is detected in the foreground, the bar smoothly transforms and shows the stats you choose:

| Stat | Description |
|---|---|
| **FPS** | Frames per second (requires MSI Afterburner / RTSS running, or PresentMon placed next to the app and Dynamic Bar run as administrator) |
| **CPS** | Left and right mouse clicks per second |
| **TPS** | Server ticks per second — read from the `/tps` command in Minecraft's log or from a `tps.txt` file in `%APPDATA%\DynamicBar` |
| **GPU** | Graphics card usage in % |
| **RAM** | Used / total system memory |

- **Automatic game detection** — recognizes popular games, Minecraft Java Edition, games from Steam / Epic / GOG / Riot libraries, common game engines and fullscreen 3D apps. Browsers and launchers are ignored.
- **Manual overrides** — add your own game `.exe` names to an *always a game* list or to an *ignore* list.
- **Doesn't get in your way** — in Gaming mode the bar expands **only on click**, never on hover, and nothing is injected into the game.
- Works over borderless and windowed games (exclusive fullscreen games cover all windows).
- Each stat can be shown or hidden individually.

### 🖥️ Hide in fullscreen

- Optionally **hides the bar automatically** (with a smooth fade) whenever an app runs fullscreen — a movie, a presentation or a game — and brings it back when you leave fullscreen.
- *Gaming mode* and *Hide in fullscreen* are mutually exclusive: turning one on turns the other off.

### 🌍 Languages

- **English** and **Polski** (Polish) — the whole interface, including alerts and error messages.
- Changeable at any time in Settings.

### 🔄 Updates

- Optionally checks **GitHub Releases** for a new version a few seconds after startup, and on demand from the menu or Settings.
- A new version shows up as an alert and a menu entry — one click takes you to the download.

---

## ⚙️ Settings

Open Settings with the ⚙ icon on the bar, the right-click menu or the tray icon.

| Tab | What you can do |
|---|---|
| **General** | Language, start with Windows, expand mode |
| **Appearance** | Bar shape (Island / Notch), animated eyes, eyes → notes |
| **Bar** | Position, X/Y offsets, collapsed and expanded sizes, volume & brightness popups, hide in fullscreen |
| **Modules** | Turn individual tabs and controls on or off — a disabled module disappears from the bar |
| **Weather & clock** | City, temperature unit, refresh interval, time zone, 12 / 24-hour clock |
| **Gemini AI** | API key (with show / hide and test), model and fallback options, how-to guide |
| **Notifications** | Capture Windows notifications and choose which system alerts you want |
| **Gaming mode** | Enable Gaming mode, choose stats, custom game lists |
| **Updates** | Automatic update check, check now |
| **Data** | **Export** and **import** all settings as a JSON file |
| **About** | Version, author, what's new, **uninstall** |

Settings are saved when you click **Save**. Language, position, shape and sizes are previewed live.

---

## 💾 Your data & privacy

- Your settings are stored in `%APPDATA%\DynamicBar\config.json`, so they **survive updates**.
- **Exporting settings never includes your Gemini API key**, and importing never overwrites your key with an empty one.
- The clipboard history lives only in memory.
- Internet is used only for: weather (Open-Meteo), lyrics (LRCLIB), Gemini (if you add a key) and update checks (GitHub). Everything else works fully offline.
- When uninstalling, you can choose whether to **keep or delete** your settings.

---

## ❓ Tips & troubleshooting

- **No FPS in Gaming mode?** Start MSI Afterburner with RivaTuner Statistics Server, or place PresentMon next to the app and run Dynamic Bar as administrator.
- **Brightness slider unavailable?** Your monitor probably doesn't support DDC/CI. Laptop screens are usually supported.
- **No Windows notifications showing up?** Make sure notification access is allowed in the Windows notification settings.
- **Bar not visible over a game?** Games in *exclusive fullscreen* cover every other window — switch the game to windowed or borderless mode.
- **Changed a setting by hand in `config.json`?** Use *Reload configuration* from the right-click menu.

---

## 📜 License & usage

You are **free to use and modify** the code of Dynamic Bar for your own needs.

However, you **may not publish it, in the original or a modified form, as your own work**. If you share a modified version, you must clearly credit the original author and the original project, and you may not claim the project as your own.

---

## 👤 Author

Created by **OskiEVER**.

If you like Dynamic Bar, consider leaving a ⭐ on the repository!
