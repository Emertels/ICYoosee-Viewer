# 📷 ICYoosee Viewer (v2.2.0)

<p align="center">
 <a href="README.md">🇧🇷 Português</a> | <b>🇺🇸 English</b>
</p>

[![Release](https://img.shields.io/badge/Release-v2.2.0-blue.svg)](https://github.com/Emertels/ICYoosee-Viewer/releases)
[![Android APK](https://img.shields.io/badge/Android-ICYoosee__Viewer__v2.2.0.apk-3DDC84.svg)](https://github.com/Emertels/ICYoosee-Viewer/releases)
[![Python Version](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![GUI Framework](https://img.shields.io/badge/GUI-PyQt6-green.svg)](https://riverbankcomputing.com/software/pyqt/)
[![Streaming](https://img.shields.io/badge/Streaming-PyAV%20%2F%20LibVLC%20%2F%20RTSP-orange.svg)](https://opencv.org/)
[![Recording](https://img.shields.io/badge/Recording-Universal%20MP4-red.svg)](https://en.wikipedia.org/wiki/MP4_file_format)
[![Gamepad Support](https://img.shields.io/badge/Gamepad-DualSense%20%7C%20Xbox-purple.svg)](https://github.com/pygame-community/pygame-ce)
[![i18n](https://img.shields.io/badge/i18n-10%20Languages-success.svg)](#-key-features)
[![Build](https://img.shields.io/badge/Build-EXE%20%2B%20APK-blueviolet.svg)](https://github.com/Emertels/ICYoosee-Viewer/releases)
[![License](https://img.shields.io/badge/License-MIT-brightgreen.svg)](LICENSE)
[![OS](https://img.shields.io/badge/OS-Windows%2010%2F11%20%7C%20Android-0078D6.svg)](https://www.microsoft.com/windows)

> **📢 Project Rename Notice (v2.0.0):** **ICSee Desktop Viewer** has been renamed to **ICYoosee Viewer**! Starting with **v2.0.0**, the app unifies both **ICSee / Xiongmai** and **Yoosee / ONVIF** cameras into a single interface, now available for both **Windows (`ICYoosee Viewer.exe`)** and **Android (`ICYoosee Viewer.apk`)**.

A modern, lightweight, high-performance client for **Windows** and **Android** designed to view, record, and control **ICSee / Xiongmai (XM535 / dual lens)** security cameras and **Yoosee / ONVIF** cameras in real-time, **without web browsers** and without obsolete NPAPI/ActiveX plugins.

---

## 🚀 What's New in v2.2.0 — 2026-12-29 (Performance Boost, PTZ & Full Parity)

### ⚡ Ultra-Fast Windows Startup (~30s → < 1s to show window!)
- **Lazy heavy imports:** Removed `cv2` (`1.8s`), `av` (`2.7s`), `pygame` (`1.0s`), `onvif`, and `zeep` (`1.0s`) from main window startup. `import main_window` dropped from **~6.9s to 377 ms**, `MainWindow()` takes **254 ms**, and the frozen **`ICYoosee Viewer.exe`** now opens in **1.2s** (warm launch measured at `D:\_Meus\ICYoosee Viewer\ICYoosee Viewer.exe`, vs ~30s before)!
- **Dropped `onvif-zeep` & WSDL overhead:** Replaced with lightweight **`FastOnvifClient`** (stdlib `http.client` Keep-Alive with `TCP_NODELAY` and `WS-Security PasswordDigest`), removing ~2s of WSDL XML parsing per connection and stripping `lxml`/`zeep`/`wsdl` from the bundle.
- **Optimized PyInstaller build (`--noupx`):** Disabled UPX compression (`upx=False`) to eliminate slow Windows Defender scans on launch, and excluded unused packages (`tkinter`, `matplotlib`, `scipy`, `PIL`, `unittest`, `pytest`).
- **Instant First Frame (`auto_start` parallel):** ICSee RTSP stream starts immediately alongside metadata/Sofia sync; **Yoosee** tab starts lazily on first open (`ensure_started()` + `skip_render` when hidden).
- **Non-blocking connect:** Moved `get_auto_tracking()` and `get_light_mode()` off the UI thread into `ConnectWorker`.

### 🎮 Much Faster PTZ & Full PC ↔ Android Parity
- **ICSee (`~90 ms` vs `206–384 ms` before):** Both **`camera_manager.py`** (PC) and **`PtzController.kt`** (Android) now use **Keep-Alive ONVIF SOAP (`TCP_NODELAY`)** as primary (~90 ms measured on live hardware) with automatic **Sofia NetSDK TCP (`34567`)** fallback (`NONE` + `MD5 sofia_hash` auth).
- **Yoosee safety timeout & responsive hold:** Added **`PT3.0S`** safety timeout on continuous moves with a **`1.8s` keep-alive heartbeat** while held (PC + Android), zero-velocity stop (`ContinuousMove(0,0)`), generation-tracked coalescing queue (`_step_gen` / `taskGen`), and **haptic feedback** on Android.
- **Yoosee keyboard shortcuts (PC):** Arrow keys, `Space` (pause), `S` (photo), `R` (record MP4), `T` (always on top), and `F11` now route to the active tab, with automatic PTZ stop on window focus loss (`ActivationChange`).

### 🔧 Bug Fixes & Parity Upgrades (v2.2.0)
- **ICSee recordings filter fix (`sd_playback_panel.py`):** Fixed prefix bug that hid `Gravacao_ICSee_*.mp4` files (now case-insensitive substring match for `icsee`/`yoosee`), displays date/time + size, and supports seeking while paused.
- **Working stream watchdog (`video_worker.py`):** Added `force_reconnect()` so stalled streams actually recover even with the same RTSP URL.
- **Background Yoosee MP4 recorder (`YooseeRecorder`):** Offloaded `cv2.VideoWriter` to a `QThread` with safe `bytesPerLine()` stride handling and auto-resize.
- **More accurate ICSee connection on Android (`CameraConfig.kt` + `MainScreen.kt`):** Eliminated double-connect race condition on tab switch, removed pre-connect double RTSP session penalty (`401` check now runs automatically if first attempt stalls, plus manual **`🔌 Test Login / Connection`** button in **`⚙️`**), smart watchdog (`6.5s` HD / `4.5s` SD), and auto-reconnect on drop.
- **Reliable Wi-Fi Discovery (`CameraDiscovery.kt` + `camera_manager.py`):** Concurrent WS-Discovery + TCP scan with `Semaphore(48)` on Android (prevents `EMFILE` hiding Yoosee port `5000`), adds Sofia port `34567`, and auto-switches to the **Yoosee** tab when selected on PC.
- **ICSee Hardware Parity on Android:** Added native Sofia (`34567`) controls for **`🤖 Human Tracking`** and **`💡 Lighting (🌙 Night / 💡 Floodlight)`** on the Android ICSee tab.
- **Full 10-language i18n (PC + Android):** Expanded `i18n.py` to **140 keys** (`0` missing, `0` stale) covering General Settings, Tips & Shortcuts, top bar, **Yoosee**, **Recordings**, and connection test; added **`AppStrings.kt`** (all **10 languages**) + **`🌐 General Settings`** dialog (instant language switch, tips, clear cache, `v2.2.0`) on Android.
- **Additional PC fixes (`main_window.py`):** Stopped lowercasing usernames on save (fixes case-sensitive camera logins), fixed `audio_talker` → `talk_worker` typo on cache reset, added **`🔌 Test`** button in ICSee settings, and unified autostart registry key to `ICYooseeViewer`.

---

## 🚀 What's New in v2.1.0 (History)

### 🔧 Fixes & Parity in v2.1.0 (Windows + Android)
- **Camera Discovery & Connection Fixed (ICSee + Yoosee):**
  - **Android (`ICYoosee_Viewer_v2.1.0.apk`):** Fixed **ICSee / Xiongmai** RTSP URL format (`rtsp://IP:554/user=..._password=..._channel=0_stream=X.sdp?real_stream`) with **automatic fallback** to standard RTSP format if needed.
  - **Auto Tab Switching on Discovery (`🔍`):** Selecting a discovered Wi-Fi camera automatically detects **Yoosee (port `5000`)** vs **ICSee (port `8899`)**, switches to the right tab, and configures IP, ONVIF port, and stream paths.
  - **Windows (`camera_manager.py`):** `discover_cameras()` now parses the real ONVIF port from WS-Discovery responses and scans both **`8899` (ICSee)** and **`5000` (Yoosee)**, labeling each camera accurately. Sofia socket timeout lowered to `1.2s`.
- **Faster, More Responsive PTZ (PC + Android):**
  - **PC (`camera_manager.py` + `yoosee_panel.py`):** Coalesced sequential PTZ queue for both **ICSee** and **Yoosee** (drops stale queued moves on direction change/stop), proper `SOAPAction` header, and `0.9s` HTTP timeout on Yoosee for instant stopping.
  - **Android (`PtzController.kt` + `MainScreen.kt`):** Added native **Sofia NetSDK TCP client (port `34567`)** for **ICSee** (~60ms latency, matching PC parity and pan-axis polarity), ONVIF `8899` fallback without incompatible `<Timeout>`, direct `IPCProfilesToken0` for **Yoosee (port `5000`)**, and fixed stale closure state (`rememberUpdatedState`) in `PtzHoldButton` when switching tabs, speed, or PTZ inversion.
- **Unified Translations (`i18n.py`):** All **10 languages** (including Japanese, Chinese, and Korean) updated to **`ICYoosee Viewer v2.1.0`**.
- **Official Android App Icon:** **`ICYoosee_Viewer_v2.1.0.apk`** now ships with the **exact same official icon as the Windows version** (adaptive, round, and all densities `mdpi`–`xxxhdpi`), displaying properly during installation and on the home screen.
- **Android Stability, ICSee Auth & Safe-Area Fixes (v2.1.0 Update):**
  - **Fixed ANR / Freezes ("not responding"):** All blocking native **LibVLC** calls (`stop()`, `play()`, `Media` creation, volume, and pause) moved off the Main thread onto a serialized **`Dispatchers.IO`** queue with a `Mutex` and generation cancellation — tab switching and opening **`⚙️`** are now instant.
  - **First-Try ICSee Connection + Login Tester (`🔌 Test Login`):** Prioritized standard RTSP **Digest auth (`/stream0` and `/stream1` over TCP)** — proven stable in LibVLC — with automatic UDP and Xiongmai path fallbacks, instant pre-connect auth check (reports `401` immediately if username/password is wrong instead of hanging at `0%`), `autoCorrectEnabled = false` + `trim()` on credential fields, and a **`🔌 Testar Login / Conexão`** button inside settings (`⚙️`).
  - **More Accurate Wi-Fi Discovery (`🔍`) for Yoosee:** Increased TCP probe timeout (`650ms` + `800ms` retry) for ports `5000` (**Yoosee**), `8899` (**ICSee**), and `34567` (**Sofia**) so distant Yoosee cameras are properly labeled instead of falling back to `RTSP`.
  - **Status Bar Safe Area:** Added `statusBarsPadding()` to the top bar (and `navigationBarsPadding()` to scrollable controls) so **`ICYoosee Viewer`**, **`🔍`**, **`🔄`**, and **`⚙️`** never overlap the Android clock, Wi-Fi, or battery icons.
  - **Fixed Black Video Screen on Android (`TextureView` + surface-ready gate):** `VLCVideoLayout` now renders via **`TextureView` (`textureView = true`)** with `SURFACE_BEST_FIT` and delays `mediaPlayer.play()` until the video surface is attached (`videoSurfaceReady`), eliminating the black screen after connecting and making pinch-to-zoom and `180°` rotation work cleanly in Jetpack Compose.

---

## 🚀 What's New in v2.0.0 (History)

*(Includes all improvements from the former v1.1.0 + the major v2.0.0 unification)*

### 🔥 New in v2.0.0 (PC + Android)
- **ICSee + Yoosee Unification (`ICYoosee Viewer`):**
  - **Windows (`ICYoosee Viewer.exe`):** Unified tabbed interface (`📹 ICSee` as primary + `📷 Yoosee`), keeping 100% of original ICSee features intact.
  - **Android (`ICYoosee_Viewer_v2.0.0.apk`):** Completely overhauled Jetpack Compose app powered by **LibVLC** (hardware H.264/H.265 decoding), fully paired with the PC version: **`📹 ICSee`** (left/primary) and **`📷 Yoosee`** (right) tabs, **Wi-Fi auto-discovery (WS-Discovery + port 554)**, **persistent settings (`SharedPreferences`) with no hardcoded credentials**, **sequential PTZ queue (hold-to-move / quick step / speed slider)**, **ONVIF WS-Security Digest auth**, **pinch-to-zoom (1x–4x)**, **`180°` flip & `⇄ PTZ` invert**, **audio mute/unmute**, **pause/resume**, **landscape fullscreen**, and **camera reboot with confirmation**. *(The early `ICYoosee_Viewer_v1.0.0_BETA.apk` remains preserved in the `v1.0.0` release).*
  - **Security & Reliability (v2.0.0):** Removed hardcoded credentials from Android source code, disabled cloud backup (`allowBackup="false"`), updated `.gitignore` to exclude `config_yoosee.json` and `Capturas/`, added reboot confirmation dialog, seekbar + `📂 Open Folder` button in **`💾 Recordings`**, and cleaned up duplicate methods in `yoosee_panel.py`.
- **Full Yoosee Camera Support:**
  - Ultra-low latency RTSP streaming via **PyAV (UDP)** on PC and **LibVLC (TCP)** on Android.
  - **ONVIF PTZ Control (Port 5000):** Hold directional arrows for continuous rotation or tap for quick steps; 650 ms calibrated pulse on Android.
  - **180° Image Inversion & PTZ Flip (`🔄 180°` / `⇄ PTZ`):** Available on the top bar for both cameras (**ICSee** and **Yoosee**).
  - **Recordings Panel (`💾 Recordings`):** Built-in left-side playback panel filtered per camera (**ICSee** / **Yoosee**), for watching local `.mp4` recordings saved in **`Videos`** at **`1x`**, **`2x`**, and **`⏩ 5x`** without flicker. *(Note: ICSee `XM535` firmware does not expose the physical microSD card over ONVIF `Recording` or DVRIP `34567` on the local network — physical SD card playback is restricted to the official ICSee mobile app or a card reader).*
  - **General Settings (`⚙️ General`):** Dedicated top-right menu with instant auto-saving **Language**, **Start with Windows**, **Start Minimized**, and modal **🎮 Tips & Shortcuts** overlay.
  - **Digital Zoom (`Ctrl + Scroll`), Fullscreen (Double-click / `F11`), `📌 Pin` (Always on Top), `🔊 Listen Audio` (Yoosee), and Snapshot (`📸 Photo`).**

### ✨ Incorporated Improvements (from v1.1.0)
- **New Dark Clear Data & Cache Dialog (`Clear Data / Cache`):**
  - Modern dark modal dialog with crisp contrast and full **Yes / No** button translations across all 10 supported languages.
- **Full International Support (10 Languages):**
  - Portuguese (PT-BR), English (EN), Spanish (ES), French (FR), German (DE), Italian (IT), Japanese (JA), Mandarin (ZH), Russian (RU), and Korean (KO).
- **Stream Stability & Reconnection:** Enhanced stream error handling and real-time status updates.

<p align="center">
 <img src="assets/icsee_desktop_viewer_preview_censored.png" alt="Main Interface of ICYoosee Viewer with Side-by-Side Mode and Shortcuts Guide" width="95%">
</p>

---

## ✨ Key Features

- **🔍 Smart Auto-Discovery (WS-Discovery):** Automatic network scan using the **ONVIF WS-Discovery** standard and local subnet probe for instant detection of cameras with full names displayed without truncation.
- **⚡ Ultra-Low Latency Streaming:** Direct hardware decoding via **RTSP/FFmpeg** with instant hot-swapping between **Fluid SD (640x720)** and **Ultra HD (2304x2592)** streams.
- **🔊 Full Two-Way Audio (2-Way Intercom):**
 - **🔊 Listen Audio:** One-click to hear incoming audio captured by the camera's microphone in real time through PC speakers/headphones.
 - **🎙️ Talk to Camera (1-Click Continuous Intercom):** Click once to start hands-free continuous voice transmission from your PC microphone to the camera's external speaker (with 3.5x digital gain and soft limiting for outdoor clarity). Click again to stop—no holding down required!
- **🔎 Digital Zoom with `Ctrl` + Mouse Wheel:**
 - Smoothly zoom in up to **5.0x** at your cursor position using `Ctrl` + Mouse Scroll.
 - Pan and navigate freely by dragging with the left mouse button.
 - Double-click to instantly reset zoom back to 1.0x.
- **📐 Dual-Lens Intelligent Multi-View:**
 - **Normal Mode (Vertical):** Top lens (PTZ motorized) stacked over bottom lens (fixed panoramic).
 - **Side-by-Side Mode (Horizontal):** Both lenses rendered side-by-side in wide widescreen aspect ratio.
 - **Double Click / L2 & R2 Triggers:** Instantly expand either the top or bottom lens to full window with 2 quick clicks or gamepad triggers.
- **⏸️ Instant Video Pause & Resume:** Central D-Pad button (`⏸` / `▶`) or `Spacebar` with an elegant gold status overlay.
- **🎥 Universal MP4 Video Recorder with Auto PC Shutdown:**
 - Records directly to user's **Videos** folder with near-zero CPU overhead via background worker.
 - Duration selector: **Continuous (No limit)**, **15 min**, **30 min**, **1h**, **2h**, **4h**, **6h**, **8h**, **10h**, **12h**, and **24h**.
 - **Shut Down PC Option:** Automatically shuts down the computer with a 60s safety countdown when scheduled recording finishes.
- **🤖 Automatic Mode (Sofia AI Human Tracking):**
 - Low-latency asynchronous trigger via Sofia NetSDK protocol to detect and track persons in real time.
- **💡 Night Vision & Floodlight Illumination:**
 - **🌙 Night Mode:** Standard infrared night vision (black & white) with LED floodlights turned off.
 - **💡 Floodlight Mode:** Turns on powerful white LEDs to illuminate the area and record in full color in total darkness.
- **🔄 Remote Hardware Reboot:** One-click button to reboot the camera hardware over the network with scheduled auto-reconnect.
- **🎮 Full Native Gamepad & Controller Support:**
 - Complete plug-and-play support for **Sony PlayStation DualSense (PS5) / DualShock 4 (PS4)** and **Microsoft Xbox (Xbox Series X|S, Xbox One, and Xbox 360)** controllers.
 - Smooth and proportional analog rotation via the left thumbstick (Pan & Tilt).
- **💡 Built-in Tips Panel & Quick Controls Guide (`🎮 Tips` Button):**
 - Integrated expandable reference panel in the UI displaying all gamepad mappings (DualSense / Xbox Series X|S / Xbox) and keyboard & mouse shortcuts (pause/resume, snapshot, MP4 recording, SD/HD switch, fullscreen, and zoom).
- **🧹 Clear Cache / Data (Privacy & Factory Reset):**
 - Built-in button in Settings to purge saved passwords, camera IPs, and preferences with 1 click before sharing or moving PCs.
- **🌐 Native 10 Languages Support:**
 - Full multilingual UI available in **Portuguese (Brazil)**, **English**, **Spanish**, **French**, **German**, **Italian**, **Japanese**, **Simplified Chinese**, **Russian**, and **Korean**.
- **🪟 Start with Windows & Start Minimized:** Integrated Windows registry autostart support with option to launch directly to taskbar.
- **📦 100% :** Can be bundled as an autonomous `.exe` that runs directly from USB drives without Python installed.

---

## 📹 Camera Compatibility

| Camera Type | Discovery / Scanning | Video Streaming | PTZ Pan/Tilt Controls | Advanced Features (Audio, LEDs, AI Tracking) |
| :--- | :---: | :---: | :---: | :---: |
| **ICSee / Xiongmai / XMeye (XM535 / Sofia)** | ✅ Automatic (WS-Discovery + Sofia) | ✅ RTSP SD & Ultra HD | ✅ Ultra-fast Sofia (~60ms) | ✅ 100% Supported (2-Way Audio, LEDs, Human Tracking) |
| **Generic ONVIF Cameras (Hikvision, Dahua, Intelbras, Tapo, etc.)** | ✅ Automatic (WS-Discovery) | ✅ Standard ONVIF RTSP | ✅ ONVIF ContinuousMove | ⚠️ Depends on manufacturer ONVIF profile support |

> **Note:** The camera scanner uses the open **ONVIF WS-Discovery** standard (multicast `239.255.255.250:3702`). Any ONVIF-compliant IP camera will be discovered and can stream video. Proprietary hardware controls (white LED floodlights, 2-way audio talkback, and Sofia AI human tracking) are designed specifically for Xiongmai/ICSee chipsets.

---

## 🎮 Controls & Shortcuts Reference

| Action | Keyboard | Mouse / GUI | Sony DualSense (PS5) | Microsoft Xbox (Series X|S / One / 360) |
| :--- | :---: | :---: | :---: | :---: |
| **Pan / Tilt (Rotate)** | `↑` `↓` `←` `→` | D-Pad buttons (`▲` `▼` `◀` `▶`) | Left Analog / D-Pad | Left Analog / D-Pad |
| **Pause / Resume Camera** | `Space` | Center D-Pad button (`⏸` / `▶`) | Circle (`○`) | `B` button |
| **Expand Top / Left Lens** | — | Double-click on top/left lens | `L2` Trigger | `LT` Trigger |
| **Expand Bottom / Right Lens** | — | Double-click on bottom/right lens | `R2` Trigger | `RT` Trigger |
| **Digital Zoom at Cursor** | `Ctrl` + Scroll | `Ctrl` + Mouse Wheel (up to 5.0x) | — | — |
| **Pan / Navigate Zoomed View** | — | Click and drag with left mouse | — | — |
| **Reset Zoom to 1.0x** | — | Double-click on zoomed video | — | — |
| **Restore Both Lenses** | — | Double-click on unzoomed video | `L2` or `R2` | `LT` or `RT` |
| **Quick Rotation Turn** | — | `↶ Left` / `Right ↷` buttons | — | — |
| **Record Video (MP4)** | `R` | `🔴 Start` / `⏹️ Stop` button | — | — |
| **Snapshot (Photo)** | `S` | `📸 Photo` button | Triangle (`△`) | `Y` button |
| **Switch View (Normal / Side-by-Side)** | — | `⯀ Normal` / `⚏ Side-by-Side` | Square (`□`) | `X` button |
| **Fluid SD Quality (640x720)** | — | `⚡ SD` button | `L1` button | `LB` button |
| **Ultra HD Quality (2304x2592)** | — | `🌟 HD` button | `R1` button | `RB` button |
| **Open Tips Panel** | — | `🎮 Tips` button | — | — |
| **Always on Top** | `T` | `📌 Pin` button | — | — |
| **Full Screen** | `F11` | Covers Windows taskbar | — | — |

---

## 🚀 Installation and Execution

### Option 1: Standalone Version (Recommended for End Users)
1. Download the release package (`ICYoosee Viewer_v1.1.0_.zip`) from [Releases](https://github.com/Emertels/ICYoosee-Viewer/releases).
2. Extract and launch `ICYoosee Viewer.exe`.
3. Ready! Does not require Python or any external dependencies installed.

### Option 2: Running from Source (Developers)

#### Prerequisites
- **Windows 10 or 11 (64-bit)**
- **Python 3.10+**

#### Steps
```bash
# 1. Clone repository
git clone https://github.com/Emertels/ICYoosee-Viewer.git
cd ICYoosee-Viewer

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch application
python app.py
```

### Building the Package (.exe)
To compile your own standalone build:
```bash
python build_exe.py
```
The output directory will be created at `dist/ICYoosee Viewer/`.

---

## ⚙️ Configuration & Privacy

1. Click the **⚙️** icon at the top right to open settings.
2. Enter connection parameters:
  - **IP:** Camera IP address (e.g. `192.168.1.100`).
  - **Port:** Default `8899`.
  - **User:** Username (factory default: `admin`).
  - **Password:** Password configured on the camera (use `👁️` to reveal).
  - **Language:** Select from 10 available languages.
3. Click **💾 Save and Connect**.
4. **To Wipe Saved Data:** Use the **🧹 Clear Cache / Data** button to instantly restore clean defaults and purge stored passwords and IPs.

---

## 📁 Repository Structure

```text
ICYoosee-Viewer/
├── app.py         # Application entry point
├── main_window.py     # PyQt6 main GUI window, layouts, recording, canvas
├── camera_manager.py    # ONVIF/Sofia connection manager & RTSP builder
├── audio_manager.py    # Two-way intercom audio receiver & talker
├── i18n.py         # Multilingual engine supporting 10 languages
├── video_worker.py     # Dedicated OpenCV low-latency decoding thread
├── gamepad_worker.py    # DualSense & Xbox controller driver (pygame-ce)
├── build_exe.py      # Automated PyInstaller build script
├── config.example.json   # Clean default configuration template
├── Iniciar_Camera.bat   # Silent Windows launcher
├── Iniciar_Com_Console.bat # Debug console launcher
├── requirements.txt    # Python dependencies
├── LICENSE         # MIT Open Source License
├── README.md        # Portuguese presentation & guide
├── README.en.md      # English presentation & guide
├── MANUAL.md        # Detailed user manual (Portuguese)
├── MANUAL.en.md      # Detailed user manual (English)
├── AGENTS.md        # Developer & AI architecture specification (Portuguese)
└── AGENTS.en.md      # Developer & AI architecture specification (English)
```

---

## 📄 License

Distributed under the **MIT** License. See [LICENSE](LICENSE) for details.

---

## 👨‍💻 About the Author

Developed and maintained by **Emerson Teles** (known across developer and gaming communities as **Emertels**).

Tech enthusiast, gamer, systems maintenance specialist, and software translator/localizer for Brazilian Portuguese (PT-BR). Developer focused on practical system utilities, gaming tools, intelligent automation, and complete localization solutions that bring modern software to Portuguese-speaking audiences.

### 🛠️ Projects & Contributions

- [AI-Chat-Vault](https://github.com/Emertels/AI-Chat-Vault) — backup and precision recovery for local chats across 20+ agentic AI assistants.
- [Antigravity — Brazilian Portuguese Translation](https://github.com/Emertels/Antigravity-Traducao-PTBR) — Complete Portuguese localization of Google Antigravity Desktop.
- [Codex Router — Brazilian Portuguese Translation](https://github.com/Emertels/CodexRouter-Traducao-PTBR) — Complete translation and localization of Codex Router Control Center.
- [Cursor AI — Brazilian Portuguese Translation](https://github.com/Emertels/Cursor-Traducao-PTBR) — Deep and comprehensive localization of Cursor AI for Brazilian Portuguese.
- [Devin AI — Brazilian Portuguese Translation](https://github.com/Emertels/Devin-Traducao-PTBR) — Complete localization of Devin AI Desktop for Brazilian Portuguese.
- [GPU Tweak III — Brazilian Portuguese Translation](https://github.com/Emertels/GPU-Tweak-III-Traducao-PTBR) — Brazilian Portuguese localization and automated installer for ASUS GPU Tweak III.
- [ICYoosee Viewer](https://github.com/Emertels/ICYoosee-Viewer) — Modern and desktop application for viewing and controlling ICSee and ONVIF cameras on Windows.
- [Microsoft Photos Fix](https://github.com/Emertels/Microsoft-Photos-Fix) — Advanced PowerShell & C# fix restoring fast launch routes and wallpaper setting for Windows Photos app.
- [PSBBN-Translator](https://github.com/Emertels/PSBBN-Translator) — Multilingual localization suite for the PSBBN Definitive Project (PlayStation 2) across 40 languages.
- [Silent Hill: Homecoming — Brazilian Portuguese Translation](https://github.com/Emertels/Silent-Hill-Homecoming-Traducao-PTBR) — Complete translation and canonical revision for the PC version.
- [Suite-Emuladores](https://github.com/Emertels/Suite-Emuladores) — Autonomous PowerShell automation suite for downloading and updating 56 gaming emulators and frontends on Windows.
- [Xbox 360 Controller Calibration Tool](https://github.com/Emertels/Xbox-360-Controller-Calibration-Tool) — Open-source professional calibration software for Xbox 360 controllers on Windows.
- [ZCode — Brazilian Portuguese Translation](https://github.com/Emertels/ZCode-Traducao-PTBR) — Full Brazilian Portuguese localization for ZCode Desktop.

### 🌐 Connect with me & Official Communities

<div align="left">

[![GitHub](https://img.shields.io/badge/GitHub-Emertels-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/emertels)
[![Website](https://img.shields.io/badge/Website-Emerson_Teles-0070F3?style=for-the-badge&logo=googlechrome&logoColor=white)](https://emertels.github.io)
[![Discord](https://img.shields.io/badge/Discord-Emertels%20Server-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://emertels.github.io/discord)
[![X / Twitter](https://img.shields.io/badge/X_Twitter-@emertels-000000?style=for-the-badge&logo=x&logoColor=white)](https://x.com/emertels)
[![YouTube](https://img.shields.io/badge/YouTube-Emerson_Teles-FF0000?style=for-the-badge&logo=youtube&logoColor=white)](https://www.youtube.com/@emersonteles2379)
[![Telegram](https://img.shields.io/badge/Telegram-Aplicativos%20Mods-2CA5E0?style=for-the-badge&logo=telegram&logoColor=white)](https://t.me/apksmodsandroid)
[![Ko-fi](https://img.shields.io/badge/Ko--fi-Apoiar%20Projeto-FF5E5B?style=for-the-badge&logo=kofi&logoColor=white)](https://ko-fi.com/emertels)

</div>

