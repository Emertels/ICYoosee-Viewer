"""
Yoosee Camera Panel for ICYoosee Viewer.
Provides live RTSP video (via PyAV UDP), continuous hold-to-move ONVIF SOAP PTZ (port 5000),
Ctrl+Scroll digital zoom, double-click fullscreen, 180-degree image inversion,
HD/SD switching, Always on Top, and snapshot capture.
"""

import time
import json
import queue
import threading
import urllib.request
from pathlib import Path
from datetime import datetime

import av
import numpy as np
from PyQt6.QtCore import Qt, QThread, pyqtSignal, pyqtSlot, QTimer, QPointF
from PyQt6.QtGui import QImage, QPixmap, QColor, QFont, QPainter, QKeyEvent, QWheelEvent, QMouseEvent
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QFrame, QGridLayout
)


def _send_soap_move(ip: str, x: float, y: float, timeout_s: float = None, onvif_port: int = 5000):
    timeout_tag = f"<tptz:Timeout>PT{timeout_s:.1f}S</tptz:Timeout>" if timeout_s else ""
    envelope = f"""<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope" 
               xmlns:tptz="http://www.onvif.org/ver20/ptz/wsdl" 
               xmlns:tt="http://www.onvif.org/ver10/schema">
  <soap:Body>
    <tptz:ContinuousMove>
      <tptz:ProfileToken>IPCProfilesToken0</tptz:ProfileToken>
      <tptz:Velocity>
        <tt:PanTilt x="{x:.2f}" y="{y:.2f}"/>
      </tptz:Velocity>
      {timeout_tag}
    </tptz:ContinuousMove>
  </soap:Body>
</soap:Envelope>"""
    url = f"http://{ip}:{onvif_port}/onvif/ptz_service"
    req = urllib.request.Request(
        url,
        data=envelope.encode("utf-8"),
        headers={
            "Content-Type": "application/soap+xml; charset=utf-8; action=\"http://www.onvif.org/ver20/ptz/wsdl/ContinuousMove\"",
            "Connection": "close"
        }
    )
    with urllib.request.urlopen(req, timeout=0.9):
        pass


_ptz_queue: queue.Queue = queue.Queue()


def _ptz_queue_loop():
    while True:
        ip, direction, speed, timeout_s, onvif_port = _ptz_queue.get()
        try:
            x, y = 0.0, 0.0
            if direction == "up":
                y = speed
            elif direction == "down":
                y = -speed
            elif direction == "left":
                x = -speed
            elif direction == "right":
                x = speed

            _send_soap_move(ip, x, y, timeout_s=timeout_s if direction != "stop" else None, onvif_port=onvif_port)

            if timeout_s and direction != "stop" and timeout_s < 2.0:
                time.sleep(timeout_s)
                if _ptz_queue.empty():
                    _send_soap_move(ip, 0.0, 0.0, onvif_port=onvif_port)
        except Exception as e:
            print(f"[Yoosee PTZ] Error sending {direction} to {ip}:{onvif_port}: {e}")
        finally:
            _ptz_queue.task_done()


threading.Thread(target=_ptz_queue_loop, daemon=True).start()


def send_ptz_command(ip: str, direction: str, speed: float = 0.8, timeout_s: float = None, onvif_port: int = 5000):
    # Coalesce pending commands so stop & direction changes are always instantaneous
    while not _ptz_queue.empty():
        try:
            _ptz_queue.get_nowait()
            _ptz_queue.task_done()
        except queue.Empty:
            break
    _ptz_queue.put((ip, direction, speed, timeout_s, onvif_port))


class YooseeVideoThread(QThread):
    frame_ready = pyqtSignal(QImage, int, int)
    audio_ready = pyqtSignal(bytes, int)
    status_changed = pyqtSignal(str)
    fps_updated = pyqtSignal(float)

    def __init__(self, ip: str, port: int, quality: str, invert_180: bool, user: str = "", password: str = ""):
        super().__init__()
        self.ip = ip
        self.port = port
        self.quality = quality
        self.invert_180 = invert_180
        self.user = user
        self.password = password
        self.listen_audio = False
        self.running = False
        self.switch_requested = False
        self.next_quality = None

    def set_invert(self, invert: bool):
        self.invert_180 = invert

    def switch_quality(self, new_quality: str):
        self.next_quality = new_quality
        self.switch_requested = True

    def stop(self):
        self.running = False
        self.wait(2000)

    def run(self):
        self.running = True
        while self.running:
            stream_path = "onvif1" if self.quality == "main" else "onvif2"
            if self.password:
                from urllib.parse import quote
                u = quote(self.user or "admin", safe="")
                p = quote(self.password, safe="")
                rtsp_url = f"rtsp://{u}:{p}@{self.ip}:{self.port}/{stream_path}"
            else:
                rtsp_url = f"rtsp://{self.ip}:{self.port}/{stream_path}"
            self.status_changed.emit(f"🟡 Conectando ({self.quality.upper()})...")

            container = None
            try:
                container = av.open(
                    rtsp_url,
                    options={
                        "rtsp_transport": "udp",
                        "fflags": "nobuffer",
                        "flags": "low_delay",
                        "max_delay": "500000",
                        "timeout": "4000000"
                    }
                )
                self.status_changed.emit("🟢 Ao Vivo")
            except Exception as e:
                self.status_changed.emit(f"⚠️ Erro ao conectar: {e}")
                time.sleep(2.0)
                continue

            frame_count = 0
            start_time = time.time()

            resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
            try:
                for packet in container.demux():
                    if not self.running:
                        break
                    if self.switch_requested:
                        self.switch_requested = False
                        if self.next_quality:
                            self.quality = self.next_quality
                            self.next_quality = None
                            break

                    if packet.stream.type == "video":
                        for frame in packet.decode():
                            w, h = frame.width, frame.height
                            arr = frame.to_rgb().to_ndarray()

                            if self.invert_180:
                                arr = np.ascontiguousarray(np.rot90(arr, 2))

                            q_img = QImage(arr.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
                            self.frame_ready.emit(q_img, w, h)

                            frame_count += 1
                            elapsed = time.time() - start_time
                            if elapsed >= 1.0:
                                self.fps_updated.emit(frame_count / elapsed)
                                frame_count = 0
                                start_time = time.time()
                    elif packet.stream.type == "audio" and self.listen_audio:
                        try:
                            for aframe in packet.decode():
                                for rframe in resampler.resample(aframe):
                                    pcm = bytes(rframe.planes[0])
                                    if pcm:
                                        self.audio_ready.emit(pcm, rframe.sample_rate)
                        except Exception:
                            pass
            except Exception:
                if self.running:
                    self.status_changed.emit("⚠️ Conexão perdida. Reconectando...")
            finally:
                if container:
                    try:
                        container.close()
                    except Exception:
                        pass

            if self.running and not self.switch_requested:
                time.sleep(1.0)


class YooseeDisplayWidget(QWidget):
    double_clicked = pyqtSignal()
    zoom_changed = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pixmap: QPixmap = None
        self.status_msg = "Carregando câmera Yoosee..."
        self.toast_msg = ""
        self.toast_timer = QTimer(self)
        self.toast_timer.setSingleShot(True)
        self.toast_timer.timeout.connect(self._clear_toast)

        self.zoom_factor = 1.0
        self.pan_offset = QPointF(0, 0)
        self._dragging = False
        self._last_mouse_pos = QPointF()

    def set_frame(self, q_img: QImage):
        self.pixmap = QPixmap.fromImage(q_img)
        self.update()

    def set_status(self, msg: str):
        self.status_msg = msg
        self.update()

    def show_toast(self, msg: str, duration_ms=2500):
        self.toast_msg = msg
        self.toast_timer.start(duration_ms)
        self.update()

    def _clear_toast(self):
        self.toast_msg = ""
        self.update()

    def reset_zoom(self):
        self.zoom_factor = 1.0
        self.pan_offset = QPointF(0, 0)
        self.zoom_changed.emit(1.0)
        self.update()

    def wheelEvent(self, event: QWheelEvent):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta > 0:
                self.zoom_factor = min(4.0, self.zoom_factor + 0.25)
            elif delta < 0:
                self.zoom_factor = max(1.0, self.zoom_factor - 0.25)
            if self.zoom_factor == 1.0:
                self.pan_offset = QPointF(0, 0)
            self.zoom_changed.emit(self.zoom_factor)
            self.show_toast(f"Zoom: {self.zoom_factor:.2f}x", 1200)
            self.update()
            event.accept()
        else:
            super().wheelEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit()
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton and self.zoom_factor > 1.0:
            self._dragging = True
            self._last_mouse_pos = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._dragging and self.zoom_factor > 1.0:
            delta = event.position() - self._last_mouse_pos
            self._last_mouse_pos = event.position()
            self.pan_offset += delta
            self.update()
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#090d16"))

        if self.pixmap and not self.pixmap.isNull():
            base_scaled = self.pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            zw = int(base_scaled.width() * self.zoom_factor)
            zh = int(base_scaled.height() * self.zoom_factor)
            if self.zoom_factor > 1.0:
                draw_pix = self.pixmap.scaled(zw, zh, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            else:
                draw_pix = base_scaled

            x = (self.width() - draw_pix.width()) // 2 + int(self.pan_offset.x())
            y = (self.height() - draw_pix.height()) // 2 + int(self.pan_offset.y())
            painter.drawPixmap(x, y, draw_pix)
        else:
            painter.setPen(QColor("#94a3b8"))
            painter.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.status_msg)

        if self.toast_msg:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
            metrics = painter.fontMetrics()
            tw = metrics.horizontalAdvance(self.toast_msg) + 28
            th = metrics.height() + 14
            bx = (self.width() - tw) // 2
            by = self.height() - th - 24
            painter.setBrush(QColor(15, 23, 42, 220))
            painter.setPen(QColor("#38bdf8"))
            painter.drawRoundedRect(bx, by, tw, th, 8, 8)
            painter.setPen(QColor("#ffffff"))
            painter.drawText(bx, by, tw, th, Qt.AlignmentFlag.AlignCenter, self.toast_msg)


class YooseePanel(QWidget):
    def __init__(self, base_dir: Path, parent=None):
        super().__init__(parent)
        self.base_dir = base_dir
        self.config_file = base_dir / "config_yoosee.json"
        self.captures_dir = base_dir / "Capturas"
        self.captures_dir.mkdir(exist_ok=True)
        self.config = self.load_config()

        self.video_thread = None
        self.current_frame = None
        self.is_recording = False
        self.is_paused = False
        self.is_sd_playing = False
        self.video_writer = None
        self.init_ui()
        self.start_camera()

    def load_config(self) -> dict:
        if self.config_file.exists():
            try:
                return json.loads(self.config_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"ip": "192.168.1.156", "port": 554, "quality": "main", "invert_180": False}

    def save_config(self):
        try:
            self.config_file.write_text(json.dumps(self.config, indent=2), encoding="utf-8")
        except Exception:
            pass

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Top Bar (matching ICSee style with blue checked states)
        top_bar = QFrame()
        top_bar.setStyleSheet("""
            QFrame { background-color: #1e293b; border-bottom: 1px solid #334155; }
            QPushButton {
                background-color: #334155; color: #cbd5e1;
                border: 1px solid #475569; border-radius: 5px;
                padding: 5px 10px; font-weight: bold; font-size: 12px;
            }
            QPushButton:hover { background-color: #475569; color: #ffffff; }
            QPushButton:checked {
                background-color: #0284c7; color: #ffffff;
                border: 1px solid #38bdf8;
            }
        """)
        top_bar.setFixedHeight(48)
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(12, 6, 12, 6)
        top_layout.setSpacing(8)

        lbl_cam = QLabel("📷 Yoosee (ONVIF / RTSP)")
        lbl_cam.setStyleSheet("color: #f8fafc; font-weight: bold; font-size: 13px;")
        top_layout.addWidget(lbl_cam)

        top_layout.addStretch()

        self.btn_recordings = QPushButton("💾 Gravações")
        self.btn_recordings.setCheckable(True)
        self.btn_recordings.setToolTip("Acessar Gravações (Pasta Vídeos) com avanço 1x / 2x / 5x")
        self.btn_recordings.toggled.connect(self.toggle_recordings_panel)
        top_layout.addWidget(self.btn_recordings)

        self.btn_sd = QPushButton("⚡ SD")
        self.btn_sd.setCheckable(True)
        self.btn_sd.setChecked(self.config.get("quality", "main") == "sub")
        self.btn_sd.clicked.connect(lambda: self.set_quality("sub"))
        top_layout.addWidget(self.btn_sd)

        self.btn_hd = QPushButton("🌟 HD")
        self.btn_hd.setCheckable(True)
        self.btn_hd.setChecked(self.config.get("quality", "main") == "main")
        self.btn_hd.clicked.connect(lambda: self.set_quality("main"))
        top_layout.addWidget(self.btn_hd)

        self.btn_ontop = QPushButton("📌 Fixar")
        self.btn_ontop.setCheckable(True)
        self.btn_ontop.clicked.connect(self.toggle_always_on_top)
        top_layout.addWidget(self.btn_ontop)

        self.btn_photo = QPushButton("📸 Foto")
        self.btn_photo.clicked.connect(self.take_photo)
        top_layout.addWidget(self.btn_photo)

        self.btn_invert = QPushButton("🔄 180°")
        self.btn_invert.setCheckable(True)
        self.btn_invert.setChecked(self.config.get("invert_180", False))
        self.btn_invert.setToolTip("Inverter Imagem 180° (Cabeça para baixo)")
        self.btn_invert.toggled.connect(self.toggle_invert)
        top_layout.addWidget(self.btn_invert)

        self.btn_invert_ptz = QPushButton("⇄ PTZ")
        self.btn_invert_ptz.setCheckable(True)
        self.btn_invert_ptz.setChecked(self.config.get("invert_ptz", False))
        self.btn_invert_ptz.setToolTip("Inverter Direções PTZ (Setas)")
        self.btn_invert_ptz.toggled.connect(lambda c: (self.config.update({"invert_ptz": c}), self.save_config()))
        top_layout.addWidget(self.btn_invert_ptz)

        self.btn_settings = QPushButton("⚙️")
        self.btn_settings.setCheckable(True)
        self.btn_settings.setToolTip("Configurações da Câmera Yoosee")
        self.btn_settings.clicked.connect(self.toggle_settings_drawer)
        top_layout.addWidget(self.btn_settings)

        main_layout.addWidget(top_bar)

        # Collapsible Settings Drawer (matching ICSee)
        self.settings_drawer = QFrame()
        self.settings_drawer.setStyleSheet("background-color: #162032; border-bottom: 1px solid #334155;")
        self.settings_drawer.setVisible(False)
        drawer_layout = QHBoxLayout(self.settings_drawer)
        drawer_layout.setContentsMargins(12, 8, 12, 8)
        drawer_layout.setSpacing(10)

        input_style = "background-color: #0f172a; color: #f8fafc; border: 1px solid #475569; border-radius: 4px; padding: 4px 8px;"

        drawer_layout.addWidget(QLabel("IP:"))
        self.edit_ip = QLineEdit(self.config.get("ip", "192.168.1.156"))
        self.edit_ip.setFixedWidth(120)
        self.edit_ip.setStyleSheet(input_style)
        drawer_layout.addWidget(self.edit_ip)

        drawer_layout.addWidget(QLabel("Porta:"))
        self.edit_port = QLineEdit(str(self.config.get("port", 554)))
        self.edit_port.setFixedWidth(60)
        self.edit_port.setStyleSheet(input_style)
        drawer_layout.addWidget(self.edit_port)

        drawer_layout.addWidget(QLabel("Usuário:"))
        self.edit_user = QLineEdit(self.config.get("user", "admin"))
        self.edit_user.setFixedWidth(90)
        self.edit_user.setStyleSheet(input_style)
        drawer_layout.addWidget(self.edit_user)

        drawer_layout.addWidget(QLabel("Senha:"))
        self.edit_pass = QLineEdit(self.config.get("password", ""))
        self.edit_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit_pass.setFixedWidth(100)
        self.edit_pass.setStyleSheet(input_style)
        drawer_layout.addWidget(self.edit_pass)

        drawer_layout.addStretch()

        self.btn_connect = QPushButton("💾 Salvar e Conectar")
        self.btn_connect.setStyleSheet("background-color: #0284c7; color: white; border: none; border-radius: 5px; padding: 6px 14px; font-weight: bold;")
        self.btn_connect.clicked.connect(self.on_reconnect_clicked)
        drawer_layout.addWidget(self.btn_connect)

        main_layout.addWidget(self.settings_drawer)

        # Middle Area (Video + Right PTZ Panel)
        mid_widget = QWidget()
        mid_layout = QHBoxLayout(mid_widget)
        mid_layout.setContentsMargins(0, 0, 0, 0)
        mid_layout.setSpacing(0)

        self.video_widget = YooseeDisplayWidget()
        self.video_widget.double_clicked.connect(self.toggle_fullscreen)
        mid_layout.addWidget(self.video_widget, 1)

        self.ptz_panel = QFrame()
        self.ptz_panel.setStyleSheet("background-color: #1e293b; border-left: 1px solid #334155;")
        self.ptz_panel.setFixedWidth(255)
        ptz_layout = QVBoxLayout(self.ptz_panel)
        ptz_layout.setContentsMargins(12, 12, 12, 10)
        ptz_layout.setSpacing(8)

        lbl_ptz = QLabel("🎮 Controle de Giro (PTZ)")
        lbl_ptz.setStyleSheet("font-size: 13px; font-weight: bold; color: #f8fafc;")
        lbl_ptz.setAlignment(Qt.AlignmentFlag.AlignLeft)
        ptz_layout.addWidget(lbl_ptz)

        lbl_hold = QLabel("Setas do teclado ou botões!")
        lbl_hold.setStyleSheet("font-size: 11px; color: #94a3b8;")
        ptz_layout.addWidget(lbl_hold)

        grid = QGridLayout()
        grid.setSpacing(6)

        dpad_style = """
            QPushButton {
                background-color: #162032; color: #38bdf8;
                border: 1px solid #334155; border-radius: 8px;
                font-size: 16px; font-weight: bold;
            }
            QPushButton:hover { background-color: #24334d; border-color: #38bdf8; }
            QPushButton:pressed { background-color: #0284c7; color: #ffffff; }
        """
        btn_up = QPushButton("▲")
        btn_up.setFixedSize(56, 46)
        btn_up.setStyleSheet(dpad_style)
        btn_up.pressed.connect(lambda: self.ptz_move("up"))
        btn_up.released.connect(self.ptz_stop)
        grid.addWidget(btn_up, 0, 1)

        btn_left = QPushButton("◀")
        btn_left.setFixedSize(56, 46)
        btn_left.setStyleSheet(dpad_style)
        btn_left.pressed.connect(lambda: self.ptz_move("left"))
        btn_left.released.connect(self.ptz_stop)
        grid.addWidget(btn_left, 1, 0)

        self.btn_pause = QPushButton("⏸")
        self.btn_pause.setFixedSize(56, 46)
        self.btn_pause.setCheckable(True)
        self.btn_pause.setToolTip("Pausar / Retomar Vídeo")
        self.btn_pause.setStyleSheet(dpad_style + "QPushButton:checked { background-color: #0284c7; color: #ffffff; }")
        self.btn_pause.toggled.connect(self.toggle_pause)
        grid.addWidget(self.btn_pause, 1, 1)

        btn_right = QPushButton("▶")
        btn_right.setFixedSize(56, 46)
        btn_right.setStyleSheet(dpad_style)
        btn_right.pressed.connect(lambda: self.ptz_move("right"))
        btn_right.released.connect(self.ptz_stop)
        grid.addWidget(btn_right, 1, 2)

        btn_down = QPushButton("▼")
        btn_down.setFixedSize(56, 46)
        btn_down.setStyleSheet(dpad_style)
        btn_down.pressed.connect(lambda: self.ptz_move("down"))
        btn_down.released.connect(self.ptz_stop)
        grid.addWidget(btn_down, 2, 1)

        ptz_layout.addLayout(grid)

        # Speed Slider (matching ICSee)
        from PyQt6.QtWidgets import QSlider, QComboBox, QCheckBox
        lbl_speed = QLabel("Velocidade do Giro:")
        lbl_speed.setStyleSheet("font-size: 11px; color: #cbd5e1;")
        ptz_layout.addWidget(lbl_speed)
        self.slider_speed = QSlider(Qt.Orientation.Horizontal)
        self.slider_speed.setMinimum(2)
        self.slider_speed.setMaximum(10)
        self.slider_speed.setValue(8)
        ptz_layout.addWidget(self.slider_speed)

        speed_labels = QHBoxLayout()
        lbl_slow = QLabel("Lento 🐢")
        lbl_slow.setStyleSheet("font-size: 10px; color: #94a3b8;")
        lbl_fast = QLabel("Rápido 🐇")
        lbl_fast.setStyleSheet("font-size: 10px; color: #94a3b8;")
        speed_labels.addWidget(lbl_slow)
        speed_labels.addStretch()
        speed_labels.addWidget(lbl_fast)
        ptz_layout.addLayout(speed_labels)

        lbl_quick = QLabel("Dar um toque (Giro rápido):")
        lbl_quick.setStyleSheet("font-size: 11px; color: #cbd5e1; font-weight: bold;")
        ptz_layout.addWidget(lbl_quick)

        quick_row = QHBoxLayout()
        quick_left = QPushButton("⮌ Esquerda")
        quick_left.clicked.connect(lambda: self.ptz_pulse("left"))
        quick_right = QPushButton("Direita ⮎")
        quick_right.clicked.connect(lambda: self.ptz_pulse("right"))
        quick_row.addWidget(quick_left)
        quick_row.addWidget(quick_right)
        ptz_layout.addLayout(quick_row)

        # Recording Box (MP4) with Duration & Auto-Shutdown
        rec_box = QFrame()
        rec_box.setStyleSheet("background-color: #0f172a; border: 1px solid #334155; border-radius: 6px; padding: 6px;")
        rec_layout = QVBoxLayout(rec_box)
        rec_layout.setSpacing(5)
        lbl_rec = QLabel("🎥 Gravação de Vídeo (MP4):")
        lbl_rec.setStyleSheet("font-size: 11px; font-weight: bold; color: #f8fafc; border: none;")
        rec_layout.addWidget(lbl_rec)

        dur_row = QHBoxLayout()
        lbl_dur = QLabel("Duração:")
        lbl_dur.setStyleSheet("font-size: 11px; color: #94a3b8; border: none;")
        dur_row.addWidget(lbl_dur)
        self.combo_rec_dur = QComboBox()
        self.combo_rec_dur.addItem("Sem limite (Manual)", 0)
        self.combo_rec_dur.addItem("15 minutos", 15 * 60)
        self.combo_rec_dur.addItem("30 minutos", 30 * 60)
        self.combo_rec_dur.addItem("1 hora", 60 * 60)
        self.combo_rec_dur.addItem("2 horas", 2 * 60 * 60)
        self.combo_rec_dur.addItem("4 horas", 4 * 60 * 60)
        self.combo_rec_dur.addItem("8 horas", 8 * 60 * 60)
        dur_row.addWidget(self.combo_rec_dur, 1)
        rec_layout.addLayout(dur_row)

        self.btn_record = QPushButton("🔴 Iniciar Gravação")
        self.btn_record.setStyleSheet("background-color: #0284c7; color: white; border: none; border-radius: 5px; padding: 6px; font-weight: bold;")
        self.btn_record.clicked.connect(self.toggle_recording)
        rec_layout.addWidget(self.btn_record)

        self.chk_shutdown = QCheckBox("Desligar PC ao concluir")
        self.chk_shutdown.setStyleSheet("font-size: 11px; color: #cbd5e1; border: none;")
        self.chk_shutdown.setVisible(False)
        rec_layout.addWidget(self.chk_shutdown)

        lbl_vid_folder = QLabel("📁 Salva na pasta Vídeos")
        lbl_vid_folder.setStyleSheet("font-size: 10px; color: #94a3b8; border: none;")
        rec_layout.addWidget(lbl_vid_folder)
        ptz_layout.addWidget(rec_box)

        # Audio Box
        audio_box = QFrame()
        audio_box.setStyleSheet("background-color: #0f172a; border: 1px solid #334155; border-radius: 6px; padding: 6px;")
        audio_layout = QVBoxLayout(audio_box)
        audio_layout.setSpacing(5)
        lbl_aud = QLabel("🎙️ Áudio da Câmera:")
        lbl_aud.setStyleSheet("font-size: 11px; font-weight: bold; color: #f8fafc; border: none;")
        audio_layout.addWidget(lbl_aud)
        self.btn_listen = QPushButton("🔊 Ouvir Áudio")
        self.btn_listen.setCheckable(True)
        self.btn_listen.setStyleSheet("QPushButton { background-color: #162032; color: #f8fafc; border: 1px solid #334155; border-radius: 5px; padding: 6px; font-weight: bold; } QPushButton:checked { background-color: #0284c7; border-color: #38bdf8; }")
        self.btn_listen.toggled.connect(self.toggle_audio)
        audio_layout.addWidget(self.btn_listen)
        ptz_layout.addWidget(audio_box)

        # Reboot Camera button (red outline matching ICSee)
        self.btn_reboot = QPushButton("🔄 Reiniciar Câmera")
        self.btn_reboot.setStyleSheet("""
            QPushButton {
                background-color: #162032; color: #f87171;
                border: 1px solid #ef4444; border-radius: 5px;
                padding: 6px; font-weight: bold; font-size: 11px;
            }
            QPushButton:hover { background-color: #7f1d1d; color: #ffffff; }
        """)
        self.btn_reboot.clicked.connect(self.reboot_camera)
        ptz_layout.addWidget(self.btn_reboot)

        ptz_layout.addStretch()

        self.btn_hide_controls = QPushButton("Esconder Controles ▶")
        self.btn_hide_controls.setStyleSheet("background: transparent; color: #38bdf8; border: none; font-size: 11px; text-decoration: underline;")
        self.btn_hide_controls.clicked.connect(self.toggle_controls_panel)
        ptz_layout.addWidget(self.btn_hide_controls, alignment=Qt.AlignmentFlag.AlignCenter)

        mid_layout.addWidget(self.ptz_panel)

        # Floating Show Controls button when hidden
        self.btn_show_controls = QPushButton("◀ Mostrar Controles")
        self.btn_show_controls.setStyleSheet("background-color: #1e293b; color: #38bdf8; border: 1px solid #334155; padding: 6px 10px; font-weight: bold;")
        self.btn_show_controls.setVisible(False)
        self.btn_show_controls.clicked.connect(self.toggle_controls_panel)
        mid_layout.addWidget(self.btn_show_controls)

        main_layout.addWidget(mid_widget, 1)

        # Status Bar
        status_bar = QFrame()
        status_bar.setStyleSheet("background-color: #0f172a; border-top: 1px solid #1e293b;")
        status_bar.setFixedHeight(26)
        status_layout = QHBoxLayout(status_bar)
        status_layout.setContentsMargins(12, 0, 12, 0)

        self.lbl_status = QLabel("Iniciando...")
        self.lbl_status.setStyleSheet("color: #38bdf8; font-weight: bold; font-size: 11px;")
        status_layout.addWidget(self.lbl_status)
        status_layout.addStretch()
        self.lbl_fps = QLabel("FPS: --")
        self.lbl_fps.setStyleSheet("color: #94a3b8; font-size: 11px;")
        status_layout.addWidget(self.lbl_fps)
        main_layout.addWidget(status_bar)

    def _adjust_direction(self, direction: str) -> str:
        if not self.btn_invert_ptz.isChecked():
            return direction
        return {"up": "down", "down": "up", "left": "right", "right": "left"}.get(direction, direction)

    def ptz_move(self, direction: str):
        ip = self.edit_ip.text().strip()
        speed = self.slider_speed.value() / 10.0 if hasattr(self, "slider_speed") else 0.8
        send_ptz_command(ip, self._adjust_direction(direction), speed=speed, timeout_s=8.0)

    def ptz_pulse(self, direction: str):
        ip = self.edit_ip.text().strip()
        speed = self.slider_speed.value() / 10.0 if hasattr(self, "slider_speed") else 0.8
        send_ptz_command(ip, self._adjust_direction(direction), speed=speed, timeout_s=0.5)

    def toggle_recordings_panel(self, checked: bool):
        if not hasattr(self, "sd_panel"):
            from sd_playback_panel import SDPlaybackPanel
            self.sd_panel = SDPlaybackPanel(self, prefix_filter="Yoosee")
            self.sd_panel.frame_ready.connect(self._on_sd_frame)
            self.sd_panel.playback_stopped.connect(self._on_sd_stopped)
            self.video_widget.parentWidget().layout().insertWidget(0, self.sd_panel)
        self.sd_panel.setVisible(checked)
        if checked:
            self.sd_panel.refresh_list()
        else:
            self.sd_panel.stop_playback(emit_signal=False)

    def _on_sd_frame(self, q_img: QImage, w: int, h: int):
        self.is_sd_playing = True
        self.video_widget.set_frame(q_img)

    def _on_sd_stopped(self):
        self.is_sd_playing = False
        self.video_widget.show_toast("▶ Voltando ao Ao Vivo", 1500)

    def toggle_pause(self, paused: bool):
        self.is_paused = paused
        self.btn_pause.setText("▶" if paused else "⏸")
        self.video_widget.show_toast("⏸ Vídeo Pausado" if paused else "▶ Vídeo Retomado")

    def toggle_controls_panel(self):
        vis = not self.ptz_panel.isVisible()
        self.ptz_panel.setVisible(vis)
        self.btn_show_controls.setVisible(not vis)

    def reboot_camera(self):
        from PyQt6.QtWidgets import QMessageBox
        reply = QMessageBox.question(
            self,
            "Reiniciar Câmera Yoosee",
            "Deseja realmente reiniciar a câmera Yoosee agora?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        ip = self.edit_ip.text().strip()
        def _do_reboot():
            soap = """<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope" xmlns:tds="http://www.onvif.org/ver10/device/wsdl">
  <soap:Body><tds:SystemReboot/></soap:Body>
</soap:Envelope>"""
            try:
                req = urllib.request.Request(
                    f"http://{ip}:5000/onvif/device_service",
                    data=soap.encode("utf-8"),
                    headers={"Content-Type": "application/soap+xml; charset=utf-8", "Connection": "close"}
                )
                urllib.request.urlopen(req, timeout=2.0)
            except Exception as e:
                print(f"[Yoosee Reboot] {e}")
        threading.Thread(target=_do_reboot, daemon=True).start()
        self.video_widget.show_toast("🔄 Reiniciando câmera Yoosee...", 3500)

    def ptz_stop(self):
        ip = self.edit_ip.text().strip()
        send_ptz_command(ip, "stop")

    def toggle_audio(self, enabled: bool):
        try:
            if enabled:
                if self.current_frame is None:
                    self.btn_listen.blockSignals(True)
                    self.btn_listen.setChecked(False)
                    self.btn_listen.blockSignals(False)
                    self.video_widget.show_toast("⚠️ Câmera desconectada", 2000)
                    return

                from PyQt6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices
                dev = QMediaDevices.defaultAudioOutput()
                if dev.isNull():
                    self.btn_listen.blockSignals(True)
                    self.btn_listen.setChecked(False)
                    self.btn_listen.blockSignals(False)
                    self.video_widget.show_toast("⚠️ Nenhum dispositivo de áudio encontrado", 2500)
                    return

                fmt = QAudioFormat()
                fmt.setSampleRate(16000)
                fmt.setChannelCount(1)
                fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
                self._audio_sink = QAudioSink(dev, fmt, self)
                self._audio_io = self._audio_sink.start()
                if self.video_thread:
                    self.video_thread.listen_audio = True
                self.video_widget.show_toast("🔊 Áudio ativado")
            else:
                if self.video_thread:
                    self.video_thread.listen_audio = False
                if hasattr(self, "_audio_sink") and self._audio_sink:
                    try:
                        self._audio_sink.stop()
                    except Exception:
                        pass
                    self._audio_sink = None
                    self._audio_io = None
                self.video_widget.show_toast("🔇 Áudio mudo")
        except Exception as e:
            print(f"[Yoosee Audio] Error: {e}")
            self.btn_listen.blockSignals(True)
            self.btn_listen.setChecked(False)
            self.btn_listen.blockSignals(False)
            if self.video_thread:
                self.video_thread.listen_audio = False
            self.video_widget.show_toast("⚠️ Erro ao iniciar áudio", 2000)

    @pyqtSlot(bytes, int)
    def on_audio(self, pcm: bytes, rate: int):
        try:
            if hasattr(self, "_audio_io") and self._audio_io:
                self._audio_io.write(pcm)
        except Exception:
            pass

    def toggle_recording(self):
        if not self.is_recording:
            import cv2
            videos_dir = Path.home() / "Videos"
            videos_dir.mkdir(exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            out_path = str(videos_dir / f"Yoosee_{ts}.mp4")
            w = self.current_frame.width() if self.current_frame else 1920
            h = self.current_frame.height() if self.current_frame else 1080
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            self.video_writer = cv2.VideoWriter(out_path, fourcc, 15.0, (w, h))
            self.is_recording = True
            self.btn_record.setText("⏹ Parar Gravação")
            self.btn_record.setStyleSheet("background-color: #ef4444; color: white; border: none; border-radius: 5px; padding: 6px; font-weight: bold;")
            self.video_widget.show_toast(f"Gravando em Vídeos/Yoosee_{ts}.mp4")

            dur_sec = self.combo_rec_dur.currentData()
            if dur_sec and dur_sec > 0:
                self._rec_timer = QTimer(self)
                self._rec_timer.setSingleShot(True)
                self._rec_timer.timeout.connect(self._on_recording_timeout)
                self._rec_timer.start(dur_sec * 1000)
        else:
            if hasattr(self, "_rec_timer") and self._rec_timer:
                self._rec_timer.stop()
                self._rec_timer = None
            self.is_recording = False
            if self.video_writer:
                self.video_writer.release()
                self.video_writer = None
            self.btn_record.setText("🔴 Iniciar Gravação")
            self.btn_record.setStyleSheet("background-color: #0284c7; color: white; border: none; border-radius: 5px; padding: 6px; font-weight: bold;")
            self.video_widget.show_toast("Gravação salva na pasta Vídeos!")

    def _on_recording_timeout(self):
        if self.is_recording:
            self.toggle_recording()

    def reset_zoom(self):
        self.video_widget.reset_zoom()
        self.video_widget.show_toast("Zoom resetado (1.0x)", 1200)

    def toggle_always_on_top(self):
        win = self.window()
        if win:
            on_top = self.btn_ontop.isChecked()
            win.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on_top)
            win.show()

    def toggle_fullscreen(self):
        win = self.window()
        if win:
            if win.isFullScreen():
                win.showNormal()
            else:
                win.showFullScreen()

    def toggle_invert(self):
        inv = self.btn_invert.isChecked()
        self.config["invert_180"] = inv
        self.save_config()
        if self.video_thread:
            self.video_thread.set_invert(inv)
        self.video_widget.show_toast("Imagem invertida (180°)" if inv else "Imagem normal")

    def set_quality(self, q: str):
        self.config["quality"] = q
        self.btn_hd.setChecked(q == "main")
        self.btn_sd.setChecked(q == "sub")
        self.save_config()
        if self.video_thread:
            self.video_thread.switch_quality(q)

    def take_photo(self):
        if self.current_frame is None:
            return
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = self.captures_dir / f"Yoosee_{ts}.png"
        self.current_frame.save(str(filepath))
        self.video_widget.show_toast(f"Foto salva: {filepath.name}")

    def toggle_settings_drawer(self):
        self.settings_drawer.setVisible(self.btn_settings.isChecked())

    def on_reconnect_clicked(self):
        self.config["ip"] = self.edit_ip.text().strip()
        try:
            self.config["port"] = int(self.edit_port.text().strip())
        except Exception:
            self.config["port"] = 554
        self.config["user"] = self.edit_user.text().strip()
        self.config["password"] = self.edit_pass.text()
        self.save_config()
        self.start_camera()

    def start_camera(self):
        if self.video_thread:
            self.video_thread.stop()
        self.video_thread = YooseeVideoThread(
            self.config.get("ip", "192.168.1.156"),
            int(self.config.get("port", 554)),
            self.config.get("quality", "main"),
            self.config.get("invert_180", False),
            self.config.get("user", "admin"),
            self.config.get("password", "")
        )
        self.video_thread.frame_ready.connect(self.on_frame)
        self.video_thread.audio_ready.connect(self.on_audio)
        self.video_thread.status_changed.connect(self.on_status)
        self.video_thread.fps_updated.connect(self.on_fps)
        self.video_thread.start()

    @pyqtSlot(QImage, int, int)
    def on_frame(self, img: QImage, w: int, h: int):
        if self.is_paused or getattr(self, "is_sd_playing", False):
            return
        self.current_frame = img
        self.video_widget.set_frame(img)
        if self.is_recording and self.video_writer is not None:
            import cv2
            ptr = img.bits()
            ptr.setsize(img.sizeInBytes())
            arr = np.frombuffer(ptr, np.uint8).reshape((h, w, 3))
            bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
            self.video_writer.write(bgr)

    @pyqtSlot(str)
    def on_status(self, msg: str):
        self.lbl_status.setText(msg)
        self.video_widget.set_status(msg)

    @pyqtSlot(float)
    def on_fps(self, fps: float):
        self.lbl_fps.setText(f"FPS: {fps:.1f}")

    def closeEvent(self, event):
        if hasattr(self, "_audio_sink") and self._audio_sink:
            try:
                self._audio_sink.stop()
            except Exception:
                pass
            self._audio_sink = None
            self._audio_io = None
        if self.video_writer:
            try:
                self.video_writer.release()
            except Exception:
                pass
            self.video_writer = None
        if hasattr(self, "sd_panel") and self.sd_panel:
            self.sd_panel.stop_playback(emit_signal=False)
        if self.video_thread:
            self.video_thread.stop()
        super().closeEvent(event)
