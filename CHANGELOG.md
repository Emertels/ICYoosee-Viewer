# 📋 Changelog — ICYoosee Viewer

## v2.2.0 — 2026-12-29

### 🇧🇷 Português
- **Inicialização muito mais rápida no Windows (~30s → < 1s para abrir a janela):**
  - Imports pesados (`cv2`, `av`, `pygame`, `onvif`, `zeep`) removidos da abertura da janela (`import main_window`: **377 ms**, `MainWindow()`: **254 ms**, `.exe` congelado warm: **1,2 s**).
  - Novo cliente **`FastOnvifClient`** (`http.client` Keep-Alive, `TCP_NODELAY`, `WS-Security PasswordDigest`) substituindo `onvif-zeep`/WSDL.
  - PyInstaller otimizado com `--noupx` (`upx=False`) e exclusão de bibliotecas não utilizadas.
  - Vídeo RTSP **ICSee** inicia imediatamente em paralelo com metadados/Sofia; aba **Yoosee** inicia sob demanda (`ensure_started()` + `skip_render`).
  - `get_auto_tracking()` e `get_light_mode()` movidos para `ConnectWorker` (zero travamento de UI).
- **PTZ mais rápido e pareado (PC + Android):**
  - **ICSee (`~90 ms` vs `206–384 ms` antes):** ONVIF SOAP Keep-Alive (`TCP_NODELAY`) como primário com fallback **Sofia NetSDK (`34567`)** (`NONE` + `MD5 sofia_hash`).
  - **Yoosee seguro:** Timeout `PT3.0S` com heartbeat keep-alive a cada `1,8s` durante hold, parada `ContinuousMove(0,0)`, cancelamento por geração e feedback tátil (haptics) no Android.
  - Atalhos de teclado no **Yoosee** (PC) e parada PTZ automática se a janela perder o foco.
- **Correções de bugs & paridade:**
  - Filtro de **`💾 Gravações`** corrigido (`icsee` substring case-insensitive exibe `Gravacao_ICSee_*.mp4` corretamente), data/hora + tamanho e seek pausado.
  - `force_reconnect()` no `video_worker.py` (watchdog realmente recupera streams travados).
  - Gravador MP4 **Yoosee** (`YooseeRecorder`) movido para `QThread` com `bytesPerLine()` seguro.
  - Android: eliminada corrida ao trocar de aba, pré-checagem `401` apenas em caso de falha/botão **`🔌 Testar Login / Conexão`**, watchdog adaptativo (`6,5s` HD / `4,5s` SD), reconexão automática, `Semaphore(48)` na busca Wi-Fi, controles **🤖 Rastreamento Humano** e **💡 Iluminação** na aba ICSee via Sofia (`34567`), e menu **`🌐 Configurações Gerais`** (10 idiomas, Dicas, Limpar Dados/Cache, `v2.2.0`).
  - `i18n.py` expandido para **140 chaves × 10 idiomas** (`0` faltando, `0` desatualizadas) + `AppStrings.kt` com **10 idiomas** no Android.
  - PC: preservada capitalização de `user`, corrigido typo `audio_talker` → `talk_worker` no reset, botão **`🔌 Testar`** nas configurações ICSee e chave de autostart `ICYooseeViewer`.

---

### 🇺🇸 English
- **Much faster Windows startup (~30s → < 1s to open window):**
  - Removed heavy imports (`cv2`, `av`, `pygame`, `onvif`, `zeep`) from main startup (`import main_window`: **377 ms**, `MainWindow()`: **254 ms**, frozen `.exe` warm launch: **1.2s**).
  - Added zero-dependency **`FastOnvifClient`** (`http.client` Keep-Alive, `TCP_NODELAY`, `WS-Security PasswordDigest`) replacing `onvif-zeep`/WSDL.
  - Optimized PyInstaller with `--noupx` (`upx=False`) and excluded unused modules.
  - ICSee RTSP starts immediately in parallel with metadata/Sofia sync; **Yoosee** tab starts lazily (`ensure_started()` + `skip_render`).
  - Moved `get_auto_tracking()` and `get_light_mode()` into `ConnectWorker` (zero UI blocking).
- **Faster PTZ & PC ↔ Android parity:**
  - **ICSee (`~90 ms` vs `206–384 ms` before):** Keep-Alive ONVIF SOAP (`TCP_NODELAY`) primary with **Sofia NetSDK (`34567`)** fallback (`NONE` + `MD5 sofia_hash`).
  - **Safe Yoosee PTZ:** `PT3.0S` safety timeout with `1.8s` keep-alive heartbeat during hold, zero-velocity stop, generation-based cancellation, and Android haptics.
  - Active-tab keyboard routing for **Yoosee** (PC) and PTZ stop on window focus loss.
- **Bug fixes & parity:**
  - Fixed **`💾 Recordings`** filter (`icsee` case-insensitive substring shows `Gravacao_ICSee_*.mp4`), added timestamp + size and seek while paused.
  - Added `force_reconnect()` in `video_worker.py` so the watchdog actually recovers stalled streams.
  - Offloaded **Yoosee** MP4 recording (`YooseeRecorder`) to a `QThread` with safe `bytesPerLine()`.
  - Android: eliminated tab-switch double-connect race, deferred `401` probe to stall/manual **`🔌 Test Login`**, adaptive watchdog (`6.5s` HD / `4.5s` SD), auto-reconnect, `Semaphore(48)` Wi-Fi discovery, **🤖 Human Tracking** + **💡 Lighting** controls on ICSee via Sofia (`34567`), and **`🌐 General Settings`** (10 languages, Tips, Clear Cache, `v2.2.0`).
  - `i18n.py` expanded to **140 keys × 10 languages** (`0` missing, `0` stale) + `AppStrings.kt` (**10 languages**) on Android.
  - PC: preserved username case, fixed `audio_talker` → `talk_worker` typo, added **`🔌 Test`** button in ICSee settings, unified `ICYooseeViewer` autostart key.
