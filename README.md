# 📷 ICYoosee Viewer (v2.2.0)

<p align="center">
 <b>🇧🇷 Português</b> | <a href="README.en.md">🇺🇸 English</a>
</p>

[![Release](https://img.shields.io/badge/Release-v2.2.0-blue.svg)](https://github.com/Emertels/ICYoosee-Viewer/releases)
[![Android APK](https://img.shields.io/badge/Android-ICYoosee__Viewer__v2.2.0.apk-3DDC84.svg)](https://github.com/Emertels/ICYoosee-Viewer/releases)
[![Python Version](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![GUI Framework](https://img.shields.io/badge/GUI-PyQt6-green.svg)](https://riverbankcomputing.com/software/pyqt/)
[![Streaming](https://img.shields.io/badge/Streaming-PyAV%20%2F%20LibVLC%20%2F%20RTSP-orange.svg)](https://opencv.org/)
[![Recording](https://img.shields.io/badge/Recording-Universal%20MP4-red.svg)](https://en.wikipedia.org/wiki/MP4_file_format)
[![Gamepad Support](https://img.shields.io/badge/Gamepad-DualSense%20%7C%20Xbox-purple.svg)](https://github.com/pygame-community/pygame-ce)
[![i18n](https://img.shields.io/badge/i18n-10%20Idiomas-success.svg)](#-principais-funcionalidades)
[![Build](https://img.shields.io/badge/Build-EXE%20%2B%20APK-blueviolet.svg)](https://github.com/Emertels/ICYoosee-Viewer/releases)
[![License](https://img.shields.io/badge/License-MIT-brightgreen.svg)](LICENSE)
[![OS](https://img.shields.io/badge/OS-Windows%2010%2F11%20%7C%20Android-0078D6.svg)](https://www.microsoft.com/windows)

> **📢 Mudança de Nome (v2.0.0):** O projeto **ICSee Desktop Viewer** agora se chama **ICYoosee Viewer**! A partir da versão **2.0.0**, o aplicativo foi unificado para suportar câmeras **ICSee / Xiongmai** e **Yoosee / ONVIF** em uma única interface, disponível tanto para **Windows (`ICYoosee Viewer.exe`)** quanto para **Android (`ICYoosee Viewer.apk`)**.

Um aplicativo moderno, ultraleve e de alto desempenho para **Windows** e **Android**, projetado para visualizar, gravar e controlar câmeras de segurança **ICSee / Xiongmai (XM535 / lentes duplas)** e câmeras **Yoosee / ONVIF** em tempo real, **sem precisar de navegador** e sem depender de plugins obsoletos.

---

## 🚀 Novidades da Versão 2.2.0 — 29/12/2026 (Boost de Desempenho, PTZ & Paridade Total)

### ⚡ Inicialização Ultrarrápida no Windows (~30s → < 1s para abrir a janela!)
- **Imports pesados sob demanda (Lazy Loading):** Removidos `cv2` (`1,8s`), `av` (`2,7s`), `pygame` (`1,0s`), `onvif` e `zeep` (`1,0s`) da abertura da janela principal. O tempo de `import main_window` caiu de **~6,9 s para 377 ms**, `MainWindow()` leva **254 ms**, e o executável congelado **`ICYoosee Viewer.exe`** abre em **1,2 s** (medido em `D:\_Meus\ICYoosee Viewer\ICYoosee Viewer.exe`, vs ~30 s antes)!
- **Remoção total de `onvif-zeep` e WSDL:** Substituído pelo novo cliente leve **`FastOnvifClient`** (stdlib `http.client` Keep-Alive com `TCP_NODELAY` e `WS-Security PasswordDigest`), eliminando ~2 s de parse de XML WSDL por conexão e removendo `lxml`/`zeep`/`wsdl` do executável.
- **Build PyInstaller otimizado (`--noupx`):** Desativada a compressão UPX (`upx=False`), que causava varreduras lentas do Windows Defender ao iniciar o `.exe`, além da exclusão de módulos não usados (`tkinter`, `matplotlib`, `scipy`, `PIL`, `unittest`, `pytest`).
- **Primeiro frame imediato (`auto_start` paralelo):** O vídeo RTSP da câmera ICSee começa a carregar imediatamente em paralelo com a consulta de metadados/Sofia, e a aba **Yoosee** só inicia o stream e a decodificação ao ser aberta (`ensure_started()` + `skip_render` na aba oculta).
- **Zero travamento de interface na conexão:** `get_auto_tracking()` e `get_light_mode()` saíram da thread da GUI e passaram a rodar em background dentro de `ConnectWorker`.

### 🎮 PTZ Muito Mais Rápido e Pareado (PC + Android)
- **ICSee (`~90 ms` vs `206–384 ms` anteriores):** Tanto **`camera_manager.py`** (PC) quanto **`PtzController.kt`** (Android) agora usam **ONVIF SOAP Keep-Alive (`TCP_NODELAY`)** como primário (~90 ms medidos na câmera real) com fallback automático para **Sofia NetSDK TCP (`34567`)** (com autenticação `NONE` + `MD5 sofia_hash`).
- **Yoosee sem giro infinito e com resposta imediata:** Adicionado **`PT3.0S`** de timeout de segurança em movimentos contínuos com **keep-alive a cada `1,8s`** enquanto o botão/tecla é segurado (PC + Android), parada por velocidade zero (`ContinuousMove(0,0)`), fila coalescente com cancelamento por geração (`_step_gen` / `taskGen`) e **feedback tátil (haptics)** no Android.
- **Atalhos de teclado no Yoosee (PC):** Setas direcionais, `Espaço` (pausar), `S` (foto), `R` (gravar MP4), `T` (fixar no topo) e `F11` agora funcionam automaticamente na aba ativa, com parada de segurança se a janela perder o foco (`ActivationChange`).

### 🔧 Correções de Bugs & Paridade PC ↔ Android (v2.2.0)
- **Gravações ICSee corrigidas (`sd_playback_panel.py`):** Corrigido o bug de filtro que escondia arquivos `Gravacao_ICSee_*.mp4` (agora usa busca por substring case-insensitive `icsee` / `yoosee`), exibe data/hora + tamanho e permite seek mesmo pausado.
- **Watchdog de vídeo funcional (`video_worker.py`):** Adicionado `force_reconnect()` para realmente reconectar fluxos travados mesmo com a mesma URL RTSP.
- **Gravador MP4 do Yoosee em background (`YooseeRecorder`):** Gravação movida para `QThread` separada com `bytesPerLine()` seguro e redimensionamento automático (elimina travamentos e perda de quadros).
- **Conexão ICSee mais precisa no Android (`CameraConfig.kt` + `MainScreen.kt`):** Eliminada a condição de corrida que reiniciava o player duas vezes ao trocar de aba, removida a pré-checagem dupla que atrasava logins válidos (o teste de `401` agora roda em background apenas se a tentativa inicial falhar, além do botão **`🔌 Testar Login / Conexão`** em **`⚙️`**), watchdog inteligente (`6,5s` HD / `4,5s` SD) e reconexão automática após quedas.
- **Descoberta Wi-Fi mais confiável (`CameraDiscovery.kt` + `camera_manager.py`):** WS-Discovery e varredura TCP agora rodam em paralelo com `Semaphore(48)` no Android (evita `EMFILE` que escondia a porta `5000` da Yoosee), incluindo porta `34567` (Sofia) e abertura automática da aba **Yoosee** quando selecionada no PC.
- **Paridade de Hardware ICSee no Android:** Novos controles nativos via Sofia (`34567`) para **`🤖 Rastreamento Humano (Auto-Tracking)`** e **`💡 Iluminação (🌙 Noturno / 💡 Iluminado)`** direto na aba ICSee do APK.
- **Traduções completas nos 10 idiomas (PC + Android):** `i18n.py` expandido para **140 chaves** (`0` vazias, `0` desatualizadas) cobrindo Configurações Gerais, Dicas e Atalhos, barra superior, **Yoosee**, **Gravações** e botão de teste; novo **`AppStrings.kt`** com todos os **10 idiomas** no Android + menu **`🌐 Configurações Gerais`** (idioma instantâneo, dicas, limpar dados/cache e versão `v2.2.0`).
- **Correções extras no PC (`main_window.py`):** Removido `.lower()` do nome de usuário ao salvar configurações (corrige usuários sensíveis a maiúsculas), corrigido typo `audio_talker` → `talk_worker` no reset de cache, adicionado botão **`🔌 Testar`** nas configurações ICSee e unificada chave de autostart para `ICYooseeViewer`.

---

## 🚀 Novidades da Versão 2.1.0 (Histórico)

### 🔧 Correções & Paridade v2.1.0 (Windows + Android)
- **Detecção e Conexão de Câmeras Corrigidas (ICSee + Yoosee):**
  - **Android (`ICYoosee_Viewer_v2.1.0.apk`):** Corrigido o formato de URL RTSP das câmeras **ICSee / Xiongmai** (`rtsp://IP:554/user=..._password=..._channel=0_stream=X.sdp?real_stream`) com **fallback automático** para formato RTSP padrão em caso de erro.
  - **Auto-seleção de Aba na Busca (`🔍`):** Ao tocar em uma câmera descoberta no Wi-Fi, o app identifica automaticamente se é **Yoosee (porta `5000`)** ou **ICSee (porta `8899`)**, alterna para a aba correta e preenche IP, porta ONVIF e paths de stream.
  - **Windows (`camera_manager.py`):** `discover_cameras()` agora extrai a porta real do cabeçalho WS-Discovery (`<XAddrs>`) e varre tanto **`8899` (ICSee)** quanto **`5000` (Yoosee)**, rotulando corretamente cada câmera sem confundir Yoosee com ICSee. Timeout de conexão Sofia reduzido para `1.2s`.
- **PTZ Muito Mais Responsivo (PC + Android):**
  - **PC (`camera_manager.py` + `yoosee_panel.py`):** Fila sequencial coalescente para **ICSee** e **Yoosee** (descarta comandos antigos pendentes ao mudar de direção ou soltar a seta), cabeçalho `SOAPAction` ONVIF e timeout reduzido (`0.9s` no Yoosee) para parada imediata e sem atrasos.
  - **Android (`PtzController.kt` + `MainScreen.kt`):** Novo cliente nativo **Sofia NetSDK TCP (porta `34567`)** para **ICSee** (~60ms, mesma paridade do PC com eixo horizontal calibrado), fallback ONVIF `8899` sem `<Timeout>` incompatível, `IPCProfilesToken0` direto no **Yoosee (porta `5000`)**, e correção de estado obsoleto (`rememberUpdatedState`) nos botões direcionais PTZ ao trocar de aba/velocidade/inversão.
- **Traduções Unificadas (`i18n.py`):** Todos os **10 idiomas** (incluindo Japonês, Mandarim e Coreano) atualizados para **`ICYoosee Viewer v2.1.0`**.
- **Ícone Oficial no Android:** O **`ICYoosee_Viewer_v2.1.0.apk`** agora usa o **mesmo ícone oficial da versão de Windows** (adaptativo, redondo e todas as densidades `mdpi` a `xxxhdpi`), aparecendo corretamente na instalação e na tela inicial.
- **Estabilidade, Conexão ICSee e Interface Android (Atualização v2.1.0):**
  - **Fim dos travamentos / ANR ("não respondendo"):** Todas as chamadas nativas bloqueantes do **LibVLC** (`stop()`, `play()`, criação de `Media`, volume e pausa) foram movidas para uma fila assíncrona em **`Dispatchers.IO`** com `Mutex` e descarte de conexões antigas — alternar abas ou tocar em **`⚙️`** agora é instantâneo.
  - **Conexão ICSee de primeira + Teste de Login (`🔌 Testar Login / Conexão`):** Priorizada a URL RTSP com autenticação **Digest (`/stream0` e `/stream1` em TCP)** — formato nativo estável no LibVLC — com fallback automático para UDP e formato Xiongmai, pré-checagem instantânea de login (informa imediatamente `401` se usuário/senha estiverem incorretos em vez de travar em `0%`), `autoCorrectEnabled = false` + `trim()` nos campos de credenciais e botão **`🔌 Testar Login / Conexão`** direto nas configurações (`⚙️`).
  - **Descoberta Wi-Fi (`🔍`) mais precisa para Yoosee:** Timeout de verificação ampliado (`650ms` + retry de `800ms`) nas portas `5000` (**Yoosee**), `8899` (**ICSee**) e `34567` (**Sofia**) para evitar que a câmera Yoosee longe do roteador apareça apenas como `RTSP`.
  - **Área segura da barra de status:** Adicionado `statusBarsPadding()` no topo (e `navigationBarsPadding()` na base) para que **`ICYoosee Viewer`**, **`🔍`**, **`🔄`** e **`⚙️`** não fiquem atrás do relógio, Wi-Fi ou bateria do Android.
  - **Correção da tela preta no vídeo Android (`TextureView` + superfície pronta):** `VLCVideoLayout` agora renderiza via **`TextureView` (`textureView = true`)** com `SURFACE_BEST_FIT` e o `mediaPlayer.play()` aguarda a superfície ficar pronta (`videoSurfaceReady`), eliminando a tela preta ao conectar e garantindo funcionamento perfeito de zoom, rotação `180°` e rolagem no Jetpack Compose.

---

## 🚀 Novidades da Versão 2.0.0 (Histórico)

*(Inclui todas as melhorias da antiga v1.1.0 + a grande unificação v2.0.0)*

### 🔥 Novidades v2.0.0 (PC + Android)
- **Unificação ICSee + Yoosee (`ICYoosee Viewer`):**
  - **Windows (`ICYoosee Viewer.exe`):** Nova interface unificada em abas (`📹 ICSee` como principal + `📷 Yoosee`), mantendo 100% dos recursos originais do ICSee intactos.
  - **Android (`ICYoosee_Viewer_v2.0.0.apk`):** Aplicativo totalmente reformulado em Jetpack Compose com **LibVLC** (decodificação H.264/H.265 por hardware), totalmente pareado com a versão de PC: abas **`📹 ICSee`** (esquerda/principal) e **`📷 Yoosee`** (direita), **busca automática de câmeras no Wi-Fi (WS-Discovery + porta 554)**, **configurações persistentes (`SharedPreferences`) sem credenciais fixas no código**, **controle PTZ com fila sequencial (segurar para girar / toque rápido / slider de velocidade)**, **autenticação WS-Security Digest ONVIF**, **zoom por pinça (1x–4x)**, **rotação `180°` e inversão `⇄ PTZ`**, **áudio**, **pausa/retomar**, **tela cheia paisagem** e **reiniciar câmera com confirmação**. *(A versão inicial `ICYoosee_Viewer_v1.0.0_BETA.apk` permanece preservada na release `v1.0.0`).*
  - **Segurança & Confiabilidade (v2.0.0):** Remoção de credenciais fixas no código-fonte Android, `allowBackup="false"`, `.gitignore` atualizado para ignorar `config_yoosee.json` e `Capturas/`, confirmação antes de reiniciar câmera, seekbar + botão `📂 Abrir Pasta` no painel **`💾 Gravações`**, e remoção de métodos duplicados no `yoosee_panel.py`.
- **Suporte Completo à Câmera Yoosee:**
  - Transmissão RTSP de baixíssima latência via **PyAV (UDP)** no PC e **LibVLC (TCP)** no Android.
  - **Controle PTZ ONVIF (Porta 5000):** Segure os botões direcionais para girar continuamente ou dê toques rápidos; no Android, pulso calibrado de 650 ms.
  - **Inversão de Imagem 180° e Direções PTZ (`🔄 180°` / `⇄ PTZ`):** Disponíveis na barra superior para ambas as câmeras (**ICSee** e **Yoosee**).
  - **Painel de Gravações (`💾 Gravações`):** Visualizador integrado no lado esquerdo do vídeo, filtrado por câmera (**ICSee** / **Yoosee**), para assistir às gravações `.mp4` salvas localmente na pasta **`Vídeos`** em **`1x`**, **`2x`** e **`⏩ 5x`** sem piscamento. *(Nota: câmeras ICSee `XM535` não expõem o cartão microSD físico via ONVIF `Recording` ou DVRIP `34567` na rede local — o acesso ao cartão físico é exclusivo do app oficial ICSee ou via leitor de cartão).*
  - **Configurações Gerais (`⚙️ Geral`):** Menu separado no canto superior direito com alteração automática e instantânea de **Idioma**, **Iniciar com o Windows**, **Iniciar Minimizado** e **🎮 Dicas e Atalhos** em janela sobreposta.
  - **Zoom Digital (`Ctrl + Scroll`), Tela Cheia (2 cliques / `F11`), `📌 Fixar` (Sempre no Topo), `🔊 Ouvir Áudio` (Yoosee) e Captura de Foto (`📸 Foto`).**

### ✨ Melhorias Incorporadas (da v1.1.0)
- **Novo Diálogo Escuro de Limpeza de Dados e Cache (`Limpar Dados / Cache`):**
  - Diálogo modal escuro, moderno, proporcional e com contraste perfeito.
  - Tradução completa dos botões de ação (**Sim / Não**) e mensagens informativas claras em todos os 10 idiomas suportados.
- **Suporte Internacional Completo (10 Idiomas):**
  - Português (PT-BR), Inglês (EN), Espanhol (ES), Francês (FR), Alemão (DE), Italiano (IT), Japonês (JA), Mandarim (ZH), Russo (RU) e Coreano (KO).
- **Estabilidade no Fluxo e Reconexão:** Tratamento aprimorado de erros de stream e status em tempo real.

<p align="center">
 <img src="assets/icsee_desktop_viewer_preview_censored.png" alt="Interface Principal do ICYoosee Viewer com Modo Lado a Lado e Guia de Dicas e Atalhos" width="95%">
</p>

---

## ✨ Principais Funcionalidades

- **🔍 Auto-Descoberta Inteligente (WS-Discovery):** Varredura automática via protocolo **ONVIF WS-Discovery** e varredura de sub-rede local para detecção instantânea das câmeras na rede local com nome completo sem cortes.
- **⚡ Transmissão de Baixíssima Latência:** Decodificação direta via **RTSP/FFmpeg** com alternância a quente (*hot-swap*) instantânea entre os fluxos **SD Fluido (640x720)** e **HD Ultra (2304x2592)**.
- **🔊 Áudio Bidirecional Completo (Intercomunicador 2-Way):**
 - **🔊 Ouvir Áudio:** Clique para escutar o áudio captado pelo microfone da câmera em tempo real através dos alto-falantes/fones do seu computador.
 - **🎙️ Falar na Câmera (Comunicação Contínua com 1 Clique):** Clique uma vez para ativar a transmissão contínua do seu microfone do PC diretamente para o alto-falante externo da câmera (com ganho digital 3.5x e soft limiting para alta clareza ao ar livre), e clique novamente para desativar. Não requer ficar segurando o botão.
- **🔎 Zoom Digital com `Ctrl` + Roda do Mouse:**
 - Aumente o zoom até **5.0x** suavemente em qualquer área do vídeo usando `Ctrl` + Scroll do mouse.
 - Navegue e arraste livremente com o botão esquerdo do mouse para inspecionar detalhes.
 - Dois cliques restauram a visão panorâmica total (1.0x).
- **📐 Visualização Inteligente de Lente Dupla (Dual-Lens):**
 - **Modo Normal (Vertical):** Lente superior (PTZ móvel) sobre a lente inferior (fixa/panorâmica).
 - **Modo Lado a Lado (Horizontal):** Ambas as lentes dispostas lado a lado em proporção panorâmica uniforme.
 - **2 Cliques no Mouse / Gatilhos L2 e R2:** Expanda individualmente a lente superior ou inferior para tela inteira com 2 cliques rápidos ou pelos gatilhos do controle.
- **⏸️ Pausar e Retomar Vídeo Instantaneamente:** Botão central no D-Pad (`⏸` / `▶`) ou tecla `Espaço` com overlay visual elegante.
- **🎥 Gravação de Vídeo Universal MP4 com Desligamento Automático do PC:**
 - Grava diretamente na pasta **Vídeos (`Videos`)** do usuário com zero sobrecarga de CPU.
 - Seletor de duração: **Ininterrupto (Sem limite)**, **15 min**, **30 min**, **1h**, **2h**, **4h**, **6h**, **8h**, **10h**, **12h** e **24h**.
 - **Opção Desligar PC ao finalizar:** Desliga automaticamente o computador com aviso de segurança de 60s ao término de gravações programadas.
- **🤖 Modo Automático (Rastreamento Humano Inteligente - Human Tracking):**
 - Acionamento assíncrono via protocolo de alta velocidade Sofia NetSDK para rastrear pessoas detectadas automaticamente no campo visual.
- **💡 Iluminação & Holofotes Noturnos:**
 - **🌙 Modo Noturno:** Visão noturna padrão por infravermelho (preto e branco) com holofotes desligados.
 - **💡 Modo Iluminado:** Acende os LEDs de luz branca da câmera para iluminar o ambiente e filmar em cores plenas no escuro.
- **🔄 Reiniciar Hardware Remotamente:** Botão para reiniciar o hardware da câmera remotamente via rede com reconexão automática após o reboot.
- **🎮 Suporte Nativo Total a Controles de Videogame (Gamepad):**
 - Suporte completo e plug-and-play para controles **Sony PlayStation DualSense (PS5) / DualShock 4 (PS4)** e controles **Microsoft Xbox (Xbox Series X|S, Xbox One e Xbox 360)**.
 - Giro analógico suave e proporcional via stick esquerdo (Pan & Tilt).
- **💡 Painel de Dicas & Guia Rápido de Atalhos (Botão `🎮 Dicas`):**
 - Painel integrado expansível na interface que lista instantaneamente todos os controles de Gamepad (DualSense / Xbox Series X|S / Xbox) e atalhos de Teclado & Mouse (pausar/retomar, capturar foto, gravar vídeo MP4, alternar SD/HD, tela cheia e zoom).
- **🧹 Limpar Dados / Cache (Privacidade & Reset de Fábrica):**
 - Botão integrado no painel de configurações para apagar senhas, IPs salvos e preferências locais em 1 clique, ideal antes de compartilhar ou migrar de computador.
- **🌐 10 Idiomas Nativos Integrados:**
 - Interface com tradução nativa completa para **Português (Brasil)**, **English**, **Español**, **Français**, **Deutsch**, **Italiano**, **日本語**, **简体中文**, **Русский** e **한국어**, selecionáveis a qualquer momento.
- **🪟 Iniciar com o Windows & Iniciar Minimizado:** Opção integrada no registro do Windows para inicialização automática silenciosa na bandeja/barra de tarefas.
- **📦 100% :** Pode ser empacotado em um executável autônomo `.exe` que roda direto de um pendrive ou partição sem necessidade de ter Python instalado.

---

## 📹 Compatibilidade de Câmeras

| Tipo de Câmera | Detecção / Descoberta | Transmissão de Vídeo | Controles PTZ | Recursos Avançados (Áudio, Luz, Rastreamento) |
| :--- | :---: | :---: | :---: | :---: |
| **Câmeras ICSee / Xiongmai / XMeye (XM535 / Sofia)** | ✅ Automática (WS-Discovery + Sofia) | ✅ RTSP SD & HD Ultra | ✅ Sofia Ultra-rápido (~60ms) | ✅ 100% Suportado (Áudio 2-Way, LEDs, Human Tracking) |
| **Câmeras ONVIF Genéricas (Intelbras, Hikvision, Dahua, Tapo, etc.)** | ✅ Automática (WS-Discovery) | ✅ RTSP ONVIF Padrão | ✅ ONVIF ContinuousMove | ⚠️ Depende dos perfis ONVIF do fabricante |

> **Nota:** O sistema faz a busca de câmeras na rede utilizando o padrão aberto **ONVIF WS-Discovery** (multicast `239.255.255.250:3702`). Qualquer câmera compatível com o padrão ONVIF será detectada e poderá ter seu vídeo transmitido. Os recursos proprietários (como acendimento de holofote LED, comando de áudio bidirecional e inteligência de rastreamento humano Sofia) são projetados especificamente para placas e SoCs Xiongmai/ICSee.

---

## 🎮 Tabela de Controles e Atalhos

| Ação | Teclado | Mouse / Interface | Sony DualSense (PS5) | Microsoft Xbox (Series X|S / One / 360) |
| :--- | :---: | :---: | :---: | :---: |
| **Girar Câmera (Pan / Tilt)** | `↑` `↓` `←` `→` | Botões D-Pad (`▲` `▼` `◀` `▶`) | Analógico Esquerdo / D-Pad | Analógico Esquerdo / D-Pad |
| **Pausar / Retomar Câmera** | `Espaço` | Botão Central D-Pad (`⏸` / `▶`) | Botão Círculo (`○`) | Botão `B` |
| **Ampliar Câmera Superior / Esquerda** | — | Dois cliques na câmera superior/esquerda | Gatilho `L2` | Gatilho `LT` |
| **Ampliar Câmera Inferior / Direita** | — | Dois cliques na câmera inferior/direita | Gatilho `R2` | Gatilho `RT` |
| **Zoom Digital no Ponto do Cursor** | `Ctrl` + Scroll | `Ctrl` + Roda do Mouse (até 5.0x) | — | — |
| **Mover / Navegar no Zoom (Pan)** | — | Clique e arraste com o botão esquerdo | — | — |
| **Redefinir Zoom para 1.0x** | — | Dois cliques no vídeo com zoom | — | — |
| **Restaurar Ambas as Lentes** | — | Dois cliques no vídeo sem zoom | `L2` ou `R2` | `LT` ou `RT` |
| **Giro Rápido (Toque Curto)** | — | Botões `↶ Esquerda` / `Direita ↷` | — | — |
| **Gravar Vídeo (MP4)** | `R` | Botão `🔴 Iniciar` / `⏹️ Interromper` | — | — |
| **Captura de Tela (Foto)** | `S` | Botão `📸 Foto` | Botão Triângulo (`△`) | Botão `Y` |
| **Alternar Visão (Normal / Lado a Lado)** | — | Botões `⯀ Normal` / `⚏ Lado a Lado` | Botão Quadrado (`□`) | Botão `X` |
| **Qualidade SD Fluido (640x720)** | — | Botão `⚡ SD` | Botão `L1` | Botão `LB` |
| **Qualidade HD Ultra (2304x2592)** | — | Botão `🌟 HD` | Botão `R1` | Botão `RB` |
| **Abrir Painel de Dicas** | — | Botão `🎮 Dicas` | — | — |
| **Fixar Janela no Topo** | `T` | Botão `📌 Fixar` | — | — |
| **Tela Cheia (Full Screen)** | `F11` | Oculta barra de tarefas do Windows | — | — |

---

## 🚀 Instalação e Execução

### Opção 1: Usando a Versão Portátil (Recomendado para Usuários)
1. Baixe ou acesse a pasta da versão (`dist/ICYoosee Viewer/` ou `ICYoosee Viewer_Portatil`).
2. Dê um duplo clique em `ICYoosee Viewer.exe`.
3. Pronto! Não requer instalação de Python, bibliotecas ou dependências.

### Opção 2: A Partir do Código Fonte (Desenvolvedores)

#### Pré-requisitos
- **Windows 10 ou 11 (64 bits)**
- **Python 3.10 ou superior**

#### Passos
```bash
# 1. Clonar o repositório
git clone https://github.com/seu-usuario/icsee-desktop-viewer.git
cd icsee-desktop-viewer

# 2. Instalar as dependências
pip install -r requirements.txt

# 3. Executar o aplicativo
python app.py
```

### Compilar a Versão (.exe)
Para gerar sua própria pasta independente:
```bash
python build_exe.py
```
O executável compilado com todos os componentes necessários será gerado na pasta `dist/ICYoosee Viewer/`.

---

## ⚙️ Configuração e Privacidade

1. Clique no ícone **⚙️** no canto superior direito para abrir as configurações.
2. Defina os campos de conexão:
  - **IP:** Endereço IP da câmera (ex: `192.168.1.100`).
  - **Porta:** Padrão `8899`.
  - **Usuário:** Nome do usuário (padrão de fábrica: `admin`).
  - **Senha:** Digite a senha cadastrada na câmera (use o botão `👁️` para verificar).
3. Clique em **💾 Salvar e Conectar**.
4. **Para Limpar Dados:** Utilize o botão **🧹 Limpar Dados / Cache** para restaurar instantaneamente as configurações para o padrão limpo de fábrica e apagar senhas e histórico salvos.

---

## 📁 Estrutura do Projeto

```text
icsee-desktop-viewer/
├── app.py         # Ponto de entrada da aplicação
├── main_window.py     # Janela principal PyQt6, gravação MP4, layouts e canvas
├── camera_manager.py    # Gerenciador de conexão ONVIF/Sofia e construtor RTSP
├── audio_manager.py    # Módulos de recepção e intercomunicação bidirecional (PyAudio/Sofia)
├── video_worker.py     # Thread de decodificação de vídeo em tempo real (OpenCV)
├── gamepad_worker.py    # Driver de entrada para controles DualSense e Xbox (pygame-ce)
├── build_exe.py      # Script automatizado para geração da versão 
├── config.example.json   # Modelo limpo de configuração para novos usuários
├── Iniciar_Camera.bat   # Inicializador silencioso para Windows
├── Iniciar_Com_Console.bat # Inicializador com console de depuração
├── requirements.txt    # Dependências do projeto
├── LICENSE         # Licença de código aberto MIT
├── README.md        # Apresentação do projeto e visão geral
├── MANUAL.md        # Manual de instruções detalhado
└── AGENTS.md        # Especificação técnica para desenvolvedores e agentes IA
```

---


## 👨‍💻 Sobre o Autor

Desenvolvido e mantido por **Emerson Teles** (conhecido na comunidade como **Emertels**).

Entusiasta de tecnologia, informática, jogos, manutenção de sistemas e tradução/localização de softwares para Português do Brasil (PT-BR). Desenvolvedor focado em utilitários práticos, ferramentas de produtividade, automação inteligente em PowerShell e soluções completas de localização técnica que aproximam ferramentas modernas do público brasileiro.

### 🛠️ Projetos & Contribuições

- [AI-Chat-Vault](https://github.com/Emertels/AI-Chat-Vault) — Backup e recuperação de conversas locais de 20+ ferramentas e assistentes de IA.
- [Antigravity — Tradução PT-BR](https://github.com/Emertels/Antigravity-Traducao-PTBR) — Localização completa do Antigravity para Português do Brasil.
- [Codex Router — Tradução PT-BR](https://github.com/Emertels/CodexRouter-Traducao-PTBR) — Pacote de tradução e localização do Codex Router Control Center em PT-BR.
- [Cursor AI — Tradução PT-BR](https://github.com/Emertels/Cursor-Traducao-PTBR) — Localização completa e profunda do Cursor AI para Português do Brasil.
- [Devin AI — Tradução PT-BR](https://github.com/Emertels/Devin-Traducao-PTBR) — Tradução e localização completa do Devin Desktop para Português do Brasil.
- [GPU Tweak III — Tradução PT-BR](https://github.com/Emertels/GPU-Tweak-III-Traducao-PTBR) — Tradução em português brasileiro e instalador automatizado para ASUS GPU Tweak III.
- [ICYoosee Viewer](https://github.com/Emertels/ICYoosee-Viewer) — Aplicativo desktop moderno e para visualização e controle de câmeras ICSee e ONVIF no Windows.
- [Microsoft Photos Fix](https://github.com/Emertels/Microsoft-Photos-Fix) — Solução definitiva em PowerShell e C# para rota de inicialização rápida e visualização no app Fotos do Windows.
- [PSBBN-Translator](https://github.com/Emertels/PSBBN-Translator) — Suíte corporativa de tradução e localização para o PSBBN Definitive Project (PlayStation 2) em 40 idiomas.
- [Silent Hill: Homecoming — Tradução PT-BR](https://github.com/Emertels/Silent-Hill-Homecoming-Traducao-PTBR) — Tradução e revisão completa do jogo para PC em português brasileiro.
- [Suite-Emuladores](https://github.com/Emertels/Suite-Emuladores) — Suíte inteligente em PowerShell para download e atualização autônoma de 56 emuladores e frontends no Windows.
- [Xbox 360 Controller Calibration Tool](https://github.com/Emertels/Xbox-360-Controller-Calibration-Tool) — Ferramenta profissional para calibração avançada de controles Xbox 360 no Windows.
- [ZCode — Tradução PT-BR](https://github.com/Emertels/ZCode-Traducao-PTBR) — Tradução e localização completa do ZCode Desktop para Português do Brasil.

### 🌐 Conecte-se comigo & Comunidades Oficiais

<div align="left">

[![GitHub](https://img.shields.io/badge/GitHub-Emertels-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/emertels)
[![Website](https://img.shields.io/badge/Website-Emerson_Teles-0070F3?style=for-the-badge&logo=googlechrome&logoColor=white)](https://emertels.github.io)
[![Discord](https://img.shields.io/badge/Discord-Emertels%20Server-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://emertels.github.io/discord)
[![X / Twitter](https://img.shields.io/badge/X_Twitter-@emertels-000000?style=for-the-badge&logo=x&logoColor=white)](https://x.com/emertels)
[![YouTube](https://img.shields.io/badge/YouTube-Emerson_Teles-FF0000?style=for-the-badge&logo=youtube&logoColor=white)](https://www.youtube.com/@emersonteles2379)
[![Telegram](https://img.shields.io/badge/Telegram-Aplicativos%20Mods-2CA5E0?style=for-the-badge&logo=telegram&logoColor=white)](https://t.me/apksmodsandroid)
[![Ko-fi](https://img.shields.io/badge/Ko--fi-Apoiar%20Projeto-FF5E5B?style=for-the-badge&logo=kofi&logoColor=white)](https://ko-fi.com/emertels)

</div>

