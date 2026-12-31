# 🤖 Arquitetura Técnica e Guia para Agentes de IA (AGENTS.md)

<p align="center">
 <b>🇧🇷 Português</b> | <a href="AGENTS.en.md">🇺🇸 English</a>
</p>

Este documento é o guia canônico para engenheiros de software, LLMs e agentes autônomos de IA responsáveis pela manutenção, depuração, teste ou expansão do projeto **ICYoosee Viewer**.

---

## 1. Visão Geral do Sistema

O aplicativo é um cliente desktop Windows assíncrono e orientada a eventos, desenvolvido em **Python 3.12**, **PyQt6**, **OpenCV (cv2)**, **onvif-zeep**, **pygame-ce** e **PyAudio**. Comunica-se diretamente com câmeras IP de segurança baseadas em chipsets Xiongmai / Sofia (especificamente a linha de lente dupla `XM535_X6E-WEQ_8M`), além de câmeras genéricas compatíveis com o padrão ONVIF.

```
+------------------------------------------------------------------------------------+
|                Thread Principal GUI PyQt6              |
|                 (main_window.py)                 |
|  +--------------------+ +----------------------+ +--------------------------+  |
|  | Top Bar Dinâmica  | | Painel Configurações | |  Canvas VideoWidget   |  |
|  | - Botões dinâmicos | | - IP / Porta / User | | - Slicer de Lente Dupla |  |
|  | - Alternar SD / HD | | - Ocultar/Exibir Senh| | - Zoom Digital (Ctrl+Wh) |  |
|  | - Layout ⯀ / ⚏   | | - Limpar Cache/Dados | | - Toasts Failsafe (3s/5s)|  |
|  | - 📸 Fotos     | | - 10 Idiomas Nativos | | - Flash de Obturador   |  |
|  +--------------------+ +----------------------+ +--------------------------+  |
|               |           | Painel Lateral ScrollArea|  |
|               |           | - D-Pad + Botão Pausar |  |
|               |           | - 🤖 Auto-Rastreamento |  |
|               |           | - 💡 Controle de Luz/LED|  |
|               |           | - 🔊 Ouvir / 🎙️ Falar  |  |
|               |           | - 🎥 Gravador MP4    |  |
+------------------------------------------------------------------------------------+
      |               |               ^
      | (PTZ rápido & Tracking)   | (Troca a quente de URL)   | (Quadros QImage)
      v               v               |
+---------------------+    +--------------------+    +---------------------+
|  CameraManager  |    |  VideoWorker   |    |  GamepadWorker  |
| (camera_manager.py) |    | (video_worker.py) |    | (gamepad_worker.py)|
| - Sofia TCP :34567 |    | - RTSP Porta 554  |    | - pygame-ce @ 25Hz |
| - ONVIF Porta 8899 |    | - cv2.VideoCapture |    | - DualSense / Xbox |
| - Detect.DetectTrack|    | - Hot-swap URL   |    | - Controle analógico|
| - OPPTZControl ~60ms|    | - Transporte TCP  |    | - Parada PTZ & Ação |
+---------------------+    +--------------------+    +---------------------+
      |
      +---------------------------+---------------------------+
      v              v              v
+---------------------+   +---------------------+   +---------------------+
|  VideoRecorder  |   | CameraAudioReceiver |   | CameraAudioTalker |
| (cv2.VideoWriter)  |   | (audio_manager.py) |   | (audio_manager.py) |
| - Codec mp4v    |   | - Sofia Porta 34567 |   | - Sofia Porta 34567 |
| - Fila de quadros  |   | - Saída PyAudio   |   | - Microfone PC + AGC|
| - Worker secundário |   | - G.711A / PCM16  |   | - TALK_CU_PU_DATA  |
+---------------------+   +---------------------+   +---------------------+
```

---

## 2. Perfil de Hardware e Protocolos Xiongmai

- **SoC:** Xiongmai XM535 (`XM535_X6E-WEQ_8M` ou compatíveis da linha Xiongmai/Sofia).
- **Arquitetura de Lentes:** Sensor Duplo.
 - Sensor 1 (Superior): Lente motorizada PTZ móvel.
 - Sensor 2 (Inferior): Lente fixa grande-angular panorâmica.
- **Composição de Vídeo:** O codificador de hardware multiplexa ambos os sensores em um único quadro empilhado verticalmente:
 - **Sub-stream (SD):** `640 x 720` (cada lente tem `640 x 360`).
 - **Main-stream (HD):** `2304 x 2592` (cada lente tem `2304 x 1296`).

### 2.1 Autenticação RTSP Xiongmai
Clientes ONVIF comuns solicitam a URL pelo método `GetStreamUri`. Contudo, ao definir senha na câmera pelo app móvel ICSee em **Configurações Avançadas > NVR/IPC**:
1. O serviço ONVIF na porta 8899 retorna uma URL desprotegida sem token:
  `rtsp://<ip>:554/channel=0_stream=0&onvif=0.sdp?real_stream`
2. Conexões RTSP padrão com cabeçalhos HTTP Digest ou Basic resultam em `401 Unauthorized` ou reset de socket pelo firmware.
3. **Solução implementada:** O firmware Xiongmai requer as credenciais inseridas diretamente como parâmetros na URL RTSP:
  ```text
  rtsp://<ip>:554/user=<user>_password=<pass>_channel=0_stream=<0|1>.sdp?real_stream
  ```
  - `stream=0`: Main-stream (HD Ultra).
  - `stream=1`: Sub-stream (SD Fluido).

### 2.2 Protocolo Sofia NetSDK (Porta TCP 34567)
Enquanto o vídeo trafega via RTSP na porta 554, todos os comandos de controle PTZ, inteligência de rastreamento de pessoas, controle dos refletores de LED e intercomunicação de áudio operam via protocolo binário Sofia NetSDK na porta TCP 34567:
- **Cabeçalho:** 20 bytes iniciados por `\xff\x00\x00\x00`.
- **Campos estruturais:**
 - `0x00`: Byte Mágico (`0xFF`)
 - `0x04`: Session ID (atribuído no login `LOGIN_REQ 1000`)
 - `0x08`: Número de Sequência
 - `0x0c`: ID da Mensagem (`1436` para PTZ, `1040` para Configurações)
 - `0x10`: Tamanho do Payload (uint32 little-endian)
 - `0x14`: Conteúdo JSON formatado

### 2.3 Protocolo de Áudio Bidirecional (Talkback)
1. **Sessão:** Autentica conexão socket na porta 34567.
2. **Reivindicação de Canal:** `TALK_CLAIM` (`msg_id=1434`) reserva o canal de áudio da câmera.
3. **Início da Transmissão:** `TALK_REQ` (`msg_id=1430`) inicia o streaming.
4. **Envio de Quadros de Voz:** `TALK_CU_PU_DATA` (`msg_id=1432`):
  - Subcabeçalho de 8 bytes: `\x00\x00\x01\xfa\x0e\x02@\x01`
  - Quadros codificados em G.711A (PCMA) (8000 Hz, 16 bits mono, 320 bytes por quadro de 40ms).
  - Ganho digital via software (3.5x com soft limiter) para assegurar clareza e audibilidade mesmo em ambientes abertos e ruidosos.

---

## 3. Divisão de Módulos

### 3.1 `camera_manager.py`
- `SofiaClient`: Cliente socket TCP de alta velocidade (~60ms de latência de comando).
- `CameraManager`: Descoberta ONVIF, enumeração de perfis, controle PTZ, rastreamento humano e alternância de modos de iluminação noturna/holofote.

### 3.2 `video_worker.py`
- Thread dedicada `QThread` encapsulando `cv2.VideoCapture`.
- Decodificação eficiente para `QImage` (RGB888).
- Troca de fluxo sem vazamento de memória ou travamento de interface.

### 3.3 `audio_manager.py`
- `CameraAudioReceiver`: Escuta o microfone da câmera e reproduz nas caixas de som do PC.
- `CameraTalkWorker`: Captura o microfone do computador, aplica ganho digital e transmite continuamente ao alto-falante externo da câmera.

### 3.4 `i18n.py`
- Motor de internacionalização com 10 idiomas nativos: `pt`, `en`, `es`, `fr`, `de`, `it`, `ja`, `zh`, `ru`, `ko`.
- Padrão de ouvintes reativos que atualiza a interface dinamicamente sem necessidade de reiniciar.

### 3.5 `gamepad_worker.py`
- Coleta de eventos assíncrona em 25Hz via `pygame-ce`.
- Suporte a DualSense (PS5), DualShock 4 (PS4), Xbox e genéricos DirectInput/XInput.

### 3.6 `main_window.py`
- Interface principal PyQt6.
- Renderização canvas com divisão inteligente de lente dupla, zoom digital de até 5.0x e navegação suave.
- Botão "Limpar Dados / Cache" para remoção total de dados locais.

---

## 4. Esquema de Configuração (`config.json`)

```json
{
 "ip": "192.168.1.10",
 "port": 8899,
 "user": "admin",
 "password": "",
 "quality": "sub",
 "layout_mode": "vertical",
 "speed": 0.5,
 "invert_x": true,
 "invert_y": false,
 "always_on_top": false,
 "start_with_windows": false,
 "start_minimized": false,
 "window_width": 960,
 "window_height": 560,
 "lang": "pt"
}
```

---

## 5. Diretrizes de Segurança e Privacidade

- **Nunca comitar `config.json`**: O arquivo contém IPs e senhas pessoais e deve permanecer no `.gitignore`.
- **Use `config.example.json`**: Fornece o modelo limpo para novos usuários.
- **Limpeza de Cache**: O botão na interface restaura instantaneamente os padrões seguros e remove credenciais salvas.


## Limitação Conhecida (Cartão SD Físico)
- O firmware ICSee `XM535` não expõe o serviço ONVIF `Recording`/`Search`/`Replay` na porta `8899` (`Device doesn't support service: recording`). A porta Sofia/DVRIP `34567` **está aberta** e é utilizada para Rastreamento Humano, iluminação LED, áudio bidirecional e fallback de PTZ, mas não expõe reprodução do microSD físico. Portanto, o painel **`💾 Gravações`** (`sd_playback_panel.py`) reproduz apenas gravações `.mp4` locais da pasta `Vídeos` (filtro substring case-insensitive `icsee` / `yoosee`).


## Arquitetura v2.0.0 (PC + Android)
- **`yoosee_panel.py`:** Aba Yoosee unificada com PyAV UDP, fila sequencial ONVIF PTZ (porta 5000), inversão 180°, `⇄ PTZ`, zoom `Ctrl + Scroll`, gravação MP4 com duração e áudio ao vivo (`QAudioSink`). Suporta autenticação RTSP via `user`/`password` (URL-encoded).
- **`sd_playback_panel.py`:** Painel lateral esquerdo **`💾 Gravações`** com filtro por câmera (`ICSee` / `Yoosee`), barra de progresso (seekbar), botão **`📂 Abrir Pasta`** e reprodução `1x` / `2x` / `5x`.
- **`.gitignore`:** Ignora `config.json`, `config_yoosee.json` e `Capturas/` para não expor credenciais ou fotos locais.
- **Android APK (`ICYoosee_Viewer_v2.0.0.apk`):** Projeto Jetpack Compose + LibVLC (`CameraConfig.kt`, `PtzController.kt`, `CameraDiscovery.kt`, `MainScreen.kt`), sem credenciais fixas no código, com `allowBackup="false"`, descoberta automática no Wi-Fi, PTZ sequencial com WS-Security Digest, zoom por pinça e controles pareados com o PC.


## Melhorias v2.1.0 (Descoberta, Conexão & PTZ)
- **Descoberta Corrigida (`camera_manager.py`):** WS-Discovery extrai a porta real do cabeçalho `<XAddrs>` e a varredura TCP cobre `8899` (ICSee) e `5000` (Yoosee).
- **PTZ Coalescente (PC + Android):** `camera_manager.py`, `yoosee_panel.py` e `PtzController.kt` descartam comandos antigos pendentes ao mudar direção/parar, com `SOAPAction` e timeouts menores (`0.9s`).
- **Android RTSP Xiongmai + Fallback:** `CameraConfig.kt` usa o formato nativo `user=..._password=..._channel=0_stream=X.sdp?real_stream` para ICSee, com fallback automático em `MainScreen.kt` e troca automática de aba no `DiscoveryDialog`.
- **i18n:** Todos os 10 idiomas unificados em `ICYoosee Viewer v2.1.0`.


## Arquitetura e Melhorias v2.2.0 — 29/12/2026 (Desempenho, PTZ & Paridade)
- **Zero `onvif-zeep` (`camera_manager.py`):** Novo **`FastOnvifClient`** persistente (`http.client` Keep-Alive, `TCP_NODELAY`, `WS-Security PasswordDigest`), derrubando o tempo de PTZ ICSee para **`~90 ms`** (3× mais rápido que Sofia `206–384 ms`) e eliminando ~1s de import + ~2s de parse WSDL.
- **Lazy Loading & Startup Ultrarrápido (`main_window.py`, `video_worker.py`, `yoosee_panel.py`, `sd_playback_panel.py`, `build_exe.py`):** Imports de `cv2`, `av` e `pygame` adiados (`import main_window`: **377 ms**, `MainWindow()`: **254 ms**, `.exe` congelado warm: **1,2 s**); `upx=False` e exclusões limpas no PyInstaller; `auto_start()` inicia RTSP em paralelo ao `ConnectWorker` (que também consulta tracking/luz fora da GUI); aba Yoosee inicia sob demanda (`ensure_started()` + `skip_render`).
- **PTZ Yoosee Seguro (`yoosee_panel.py` & `PtzController.kt`):** Keep-alive a cada `1,8s` durante hold com timeout de segurança `PT3.0S`, parada por `ContinuousMove(0,0)`, cancelamento por geração (`_step_gen` / `taskGen`) e haptics no Android.
- **Android v2.2.0 (`android/`):** Novo `AppStrings.kt` (10 idiomas), `Semaphore(48)` em `CameraDiscovery.kt`, Sofia `34567` com `NONE`+`MD5` para Auto-Tracking e Holofotes LED na aba ICSee, fim da condição de corrida ao trocar abas, watchdog adaptativo (`6,5s` HD / `4,5s` SD), reconexão automática, `TextureView` e menu **`🌐 Configurações Gerais`**.
- **Correções PC:** Filtro substring `icsee` em `sd_playback_panel.py`, `force_reconnect()` em `video_worker.py`, `YooseeRecorder` em `QThread` com `bytesPerLine()`, roteamento de teclado por aba, parada PTZ em `ActivationChange`, `talk_worker` no reset de cache, `user` case-sensitive preservado, chave autostart `ICYooseeViewer`, `test_rtsp_auth()` nos botões **`🔌 Testar`** e **140 chaves** completas em `i18n.py`.
