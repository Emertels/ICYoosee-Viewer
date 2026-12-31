"""
Local Recordings Playback Panel for ICYoosee Viewer (v2.2.0).
Features:
- Case-insensitive substring filter so BOTH 'Gravacao_ICSee_*.mp4' and 'ICSee_*.mp4' appear accurately.
- Lazy cv2 import so app startup stays fast.
- Full 10-language i18n reactivity via register_listener / unregister_listener.
- Draggable Seekbar with timestamp, Open Folder button, and 1x / 2x / 5x playback.
"""

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QSlider
)
from i18n import tr, register_listener, unregister_listener


def _format_time(seconds: float) -> str:
    s = max(0, int(seconds))
    m, sec = divmod(s, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{sec:02d}"
    return f"{m:02d}:{sec:02d}"


class SDPlaybackPanel(QFrame):
    frame_ready = pyqtSignal(QImage, int, int)
    playback_stopped = pyqtSignal()

    def __init__(self, parent=None, prefix_filter: str = ""):
        super().__init__(parent)
        self.prefix_filter = prefix_filter.strip()
        self.setStyleSheet("background-color: #162032; border-right: 1px solid #334155;")
        self.setFixedWidth(280)

        self.cap = None
        self.is_playing = False
        self.speed_mult = 1
        self.total_frames = 0
        self.current_frame_idx = 0
        self.fps = 20.0
        self._seeking = False

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._next_frame)

        self._init_ui()
        register_listener(self.update_ui_texts)
        self.update_ui_texts()
        self.refresh_list()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 10)
        layout.setSpacing(8)

        hdr_row = QHBoxLayout()
        self.lbl_title = QLabel()
        self.lbl_title.setStyleSheet("font-size: 13px; font-weight: bold; color: #38bdf8; border: none;")
        hdr_row.addWidget(self.lbl_title)
        hdr_row.addStretch()

        self.btn_folder = QPushButton("📂")
        self.btn_folder.setFixedSize(28, 26)
        self.btn_folder.clicked.connect(self._open_videos_folder)
        hdr_row.addWidget(self.btn_folder)

        self.btn_ref = QPushButton("🔄")
        self.btn_ref.setFixedSize(28, 26)
        self.btn_ref.clicked.connect(self.refresh_list)
        hdr_row.addWidget(self.btn_ref)
        layout.addLayout(hdr_row)

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("""
            QListWidget {
                background-color: #0f172a; color: #e2e8f0;
                border: 1px solid #334155; border-radius: 6px; font-size: 11px;
            }
            QListWidget::item { padding: 6px; border-bottom: 1px solid #1e293b; }
            QListWidget::item:selected { background-color: #0284c7; color: #ffffff; }
        """)
        self.list_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        layout.addWidget(self.list_widget, 1)

        self.seek_slider = QSlider(Qt.Orientation.Horizontal)
        self.seek_slider.setMinimum(0)
        self.seek_slider.setMaximum(0)
        self.seek_slider.setEnabled(False)
        self.seek_slider.setStyleSheet("""
            QSlider::groove:horizontal { background: #334155; height: 5px; border-radius: 2px; }
            QSlider::handle:horizontal { background: #38bdf8; width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; }
            QSlider::sub-page:horizontal { background: #0284c7; border-radius: 2px; }
        """)
        self.seek_slider.sliderPressed.connect(self._on_seek_pressed)
        self.seek_slider.sliderReleased.connect(self._on_seek_released)
        layout.addWidget(self.seek_slider)

        self.lbl_info = QLabel()
        self.lbl_info.setStyleSheet("font-size: 11px; color: #94a3b8; border: none;")
        self.lbl_info.setWordWrap(True)
        layout.addWidget(self.lbl_info)

        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(4)
        self.btn_play = QPushButton("▶")
        self.btn_play.clicked.connect(self.toggle_play)
        ctrl_row.addWidget(self.btn_play)

        self.btn_stop = QPushButton("⏹")
        self.btn_stop.clicked.connect(lambda: self.stop_playback(emit_signal=True))
        ctrl_row.addWidget(self.btn_stop)

        self.btn_1x = QPushButton("1x")
        self.btn_1x.setCheckable(True)
        self.btn_1x.setChecked(True)
        self.btn_1x.clicked.connect(lambda: self.set_speed(1))
        ctrl_row.addWidget(self.btn_1x)

        self.btn_2x = QPushButton("2x")
        self.btn_2x.setCheckable(True)
        self.btn_2x.clicked.connect(lambda: self.set_speed(2))
        ctrl_row.addWidget(self.btn_2x)

        self.btn_5x = QPushButton("⏩ 5x")
        self.btn_5x.setCheckable(True)
        self.btn_5x.clicked.connect(lambda: self.set_speed(5))
        ctrl_row.addWidget(self.btn_5x)

        for b in (self.btn_play, self.btn_stop, self.btn_1x, self.btn_2x, self.btn_5x):
            b.setStyleSheet(
                "QPushButton { background-color: #334155; color: white; border-radius: 4px; "
                "padding: 5px 6px; font-weight: bold; font-size: 11px; border: none; } "
                "QPushButton:hover { background-color: #475569; } "
                "QPushButton:checked { background-color: #0284c7; }"
            )

        layout.addLayout(ctrl_row)

    def update_ui_texts(self):
        self.lbl_title.setText(tr("btn_recordings", "💾 Gravações"))
        self.btn_folder.setToolTip(tr("sd_open_folder", "Abrir pasta Vídeos"))
        self.btn_ref.setToolTip(tr("sd_refresh", "Atualizar lista de gravações"))
        self.btn_play.setToolTip(tr("sd_play_tip", "Reproduzir / Pausar"))
        self.btn_stop.setToolTip(tr("sd_stop_tip", "Parar e voltar ao Ao Vivo"))
        self.btn_5x.setToolTip(tr("sd_5x_tip", "Avançar 5x mais rápido"))
        if not self.is_playing and self.cap is None:
            self.lbl_info.setText(tr("sd_hint", "Selecione uma gravação (2 cliques)"))

    def _open_videos_folder(self):
        videos_dir = Path.home() / "Videos"
        videos_dir.mkdir(exist_ok=True)
        try:
            if sys.platform == "win32":
                os.startfile(str(videos_dir))
            else:
                subprocess.Popen(["xdg-open", str(videos_dir)])
        except Exception as e:
            self.lbl_info.setText(f"⚠️ {e}")

    def refresh_list(self):
        self.list_widget.clear()
        videos_dir = Path.home() / "Videos"
        if not videos_dir.exists():
            return
        files = sorted(videos_dir.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
        if self.prefix_filter:
            needle = self.prefix_filter.lower()
            # Substring match catches both "Gravacao_ICSee_..." and "ICSee_..." / "Yoosee_..."
            files = [f for f in files if needle in f.name.lower()]
        if not files:
            empty_txt = tr("sd_empty", "Nenhuma gravação encontrada ({name})").replace("{name}", self.prefix_filter or "MP4")
            item = QListWidgetItem(empty_txt)
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.list_widget.addItem(item)
            return
        for f in files[:120]:
            st = f.stat()
            size_mb = st.st_size / (1024 * 1024)
            dt_str = datetime.fromtimestamp(st.st_mtime).strftime("%d/%m %H:%M")
            item = QListWidgetItem(f"🎬 {f.name}\n     {dt_str} • {size_mb:.1f} MB")
            item.setData(Qt.ItemDataRole.UserRole, str(f))
            self.list_widget.addItem(item)

    def _on_item_double_clicked(self, item: QListWidgetItem):
        path = item.data(Qt.ItemDataRole.UserRole)
        if path:
            self.start_file(path)

    def start_file(self, path: str):
        import cv2
        self.stop_playback(emit_signal=False)
        self.cap = cv2.VideoCapture(path)
        if not self.cap.isOpened():
            self.cap = None
            self.lbl_info.setText("⚠️ Erro ao abrir arquivo")
            return
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 20.0
        if self.fps <= 1.0 or self.fps > 120.0:
            self.fps = 20.0
        self.total_frames = max(0, int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0))
        self.current_frame_idx = 0
        self.seek_slider.setMaximum(max(0, self.total_frames - 1))
        self.seek_slider.setValue(0)
        self.seek_slider.setEnabled(self.total_frames > 1)
        self.is_playing = True
        self.btn_play.setText("⏸")
        self._update_time_label()
        self.timer.start(max(10, int(1000 / self.fps)))

    def _on_seek_pressed(self):
        self._seeking = True

    def _on_seek_released(self):
        self._seeking = False
        if self.cap and self.total_frames > 0:
            target = self.seek_slider.value()
            self.cap.set(1, target)  # cv2.CAP_PROP_POS_FRAMES == 1
            self.current_frame_idx = target
            self._update_time_label()
            if not self.is_playing:
                self._read_and_emit_current()

    def _update_time_label(self):
        cur_s = self.current_frame_idx / self.fps if self.fps > 0 else 0
        tot_s = self.total_frames / self.fps if self.fps > 0 else 0
        self.lbl_info.setText(f"▶ {_format_time(cur_s)} / {_format_time(tot_s)} ({self.speed_mult}x)")

    def set_speed(self, mult: int):
        self.speed_mult = mult
        self.btn_1x.setChecked(mult == 1)
        self.btn_2x.setChecked(mult == 2)
        self.btn_5x.setChecked(mult == 5)
        if self.is_playing:
            self._update_time_label()

    def toggle_play(self):
        if self.cap is None:
            cur = self.list_widget.currentItem()
            if cur and cur.data(Qt.ItemDataRole.UserRole):
                self.start_file(cur.data(Qt.ItemDataRole.UserRole))
            return
        self.is_playing = not self.is_playing
        self.btn_play.setText("⏸" if self.is_playing else "▶")
        if self.is_playing:
            self.timer.start(max(10, int(1000 / self.fps)))
        else:
            self.timer.stop()

    def stop_playback(self, emit_signal: bool = True):
        self.timer.stop()
        self.is_playing = False
        self.btn_play.setText("▶")
        if self.cap:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None
        self.seek_slider.setValue(0)
        self.seek_slider.setEnabled(False)
        self.total_frames = 0
        self.current_frame_idx = 0
        self.lbl_info.setText(tr("sd_hint", "Selecione uma gravação (2 cliques)"))
        if emit_signal:
            self.playback_stopped.emit()

    def _read_and_emit_current(self) -> bool:
        import cv2
        ret, frame = self.cap.read()
        if not ret or frame is None:
            return False
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, _ = rgb.shape
        q_img = QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
        self.frame_ready.emit(q_img, w, h)
        return True

    def _next_frame(self):
        if not self.cap or not self.is_playing:
            return
        for _ in range(max(0, self.speed_mult - 1)):
            self.cap.grab()
            self.current_frame_idx += 1
        if not self._read_and_emit_current():
            self.stop_playback(emit_signal=True)
            return
        self.current_frame_idx += 1
        if not self._seeking and self.total_frames > 0:
            self.seek_slider.blockSignals(True)
            self.seek_slider.setValue(min(self.current_frame_idx, self.total_frames - 1))
            self.seek_slider.blockSignals(False)
        self._update_time_label()

    def closeEvent(self, event):
        unregister_listener(self.update_ui_texts)
        self.stop_playback(emit_signal=False)
        super().closeEvent(event)
