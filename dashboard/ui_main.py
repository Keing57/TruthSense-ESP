import csv
import time
from collections import deque
import serial.tools.list_ports
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QShortcut,
    QSlider,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QKeySequence
import pyqtgraph as pg
from serial_worker import SerialThread, SimulatorThread


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TruthSense Polygraph")
        self.resize(1240, 740)
        self.setMinimumSize(960, 620)
        self.setStyleSheet("""
            QMainWindow, QDialog, QMessageBox {
                background-color: #121418;
            }
            QWidget {
                color: #e4e7ec;
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                font-size: 13px;
            }
            QFrame#panelCard {
                background-color: #181b20;
                border: 1px solid #262b33;
                border-radius: 8px;
            }
            QFrame#metricCard {
                background-color: #181b20;
                border: 1px solid #262b33;
                border-radius: 8px;
            }
            QLabel#sectionTitle {
                color: #8b949e;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 0.8px;
            }
            QLabel#metricTitle {
                color: #8b949e;
                font-size: 11px;
                font-weight: 600;
            }
            QLabel#metricValue {
                color: #f0f6fc;
                font-size: 18px;
                font-weight: 700;
            }
            QLabel#metricSub {
                color: #8b949e;
                font-size: 11px;
            }
            QPushButton {
                background-color: #242933;
                color: #f0f6fc;
                border: 1px solid #343b48;
                border-radius: 6px;
                padding: 8px 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1f6feb;
                border-color: #388bfd;
            }
            QPushButton:pressed {
                background-color: #1158c7;
            }
            QPushButton:disabled {
                background-color: #191c22;
                color: #555c68;
                border-color: #232730;
            }
            QPushButton#primaryBtn {
                background-color: #1f6feb;
                border-color: #388bfd;
            }
            QPushButton#primaryBtn:hover {
                background-color: #388bfd;
            }
            QPushButton#dangerBtn {
                background-color: #b62324;
                border-color: #da3633;
            }
            QPushButton#dangerBtn:hover {
                background-color: #da3633;
            }
            QComboBox {
                background-color: #1e2229;
                color: #f0f6fc;
                border: 1px solid #343b48;
                border-radius: 6px;
                padding: 6px 10px;
            }
            QComboBox:hover {
                border-color: #388bfd;
            }
            QComboBox::drop-down {
                border: none;
                width: 22px;
            }
            QComboBox QAbstractItemView {
                background-color: #1e2229;
                color: #f0f6fc;
                selection-background-color: #1f6feb;
                border: 1px solid #343b48;
                border-radius: 4px;
            }
            QSlider::groove:horizontal {
                height: 6px;
                background: #262b33;
                border-radius: 3px;
            }
            QSlider::sub-page:horizontal {
                background: #1f6feb;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #f0f6fc;
                width: 14px;
                margin-top: -4px;
                margin-bottom: -4px;
                border-radius: 7px;
            }
            QSlider::handle:horizontal:hover {
                background: #58a6ff;
            }
            QCheckBox {
                color: #e4e7ec;
                font-size: 12px;
                font-weight: 600;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                background-color: #1e2229;
                border: 1px solid #343b48;
                border-radius: 4px;
            }
            QCheckBox::indicator:hover {
                border-color: #388bfd;
            }
            QCheckBox::indicator:checked {
                background-color: #1f6feb;
                border-color: #58a6ff;
            }
            QListWidget {
                background-color: #14171c;
                color: #e4e7ec;
                border: 1px solid #262b33;
                border-radius: 6px;
                padding: 4px;
            }
            QListWidget::item {
                padding: 6px;
                border-radius: 4px;
            }
            QListWidget::item:hover {
                background-color: #242933;
            }
            QListWidget::item:selected {
                background-color: #1f6feb;
                color: #ffffff;
            }
            QProgressBar {
                background-color: #181b20;
                border: 1px solid #262b33;
                border-radius: 5px;
                text-align: center;
                color: #f0f6fc;
                font-size: 11px;
                font-weight: 700;
                height: 16px;
            }
            QProgressBar::chunk {
                background-color: #00d285;
                border-radius: 4px;
            }
            QScrollArea {
                border: none;
                background-color: transparent;
            }
        """)

        self.window_size = 250
        self.max_history = 15000
        self.sample_counter = 0

        self.data_x = deque(maxlen=self.max_history)
        self.data_raw = deque(maxlen=self.max_history)
        self.data_filtered = deque(maxlen=self.max_history)
        self.data_baseline = deque(maxlen=self.max_history)
        self.data_upper = deque(maxlen=self.max_history)
        self.data_lower = deque(maxlen=self.max_history)

        self.current_baseline = 0.0
        self.manual_baseline = False
        self.updating_range = False
        self.is_connected = False
        self.is_calibrating = False
        self.is_simulator = False

        self.recorded_session = []
        self.is_recording = False
        self.record_start_time = 0.0
        self.pending_question = None
        self.marker_lines = []
        self.question_positions = []

        self.last_sample_ts = None
        self.sample_rate_hz = 0.0
        self.last_beep_ts = 0.0

        self.worker_thread = None

        self._build_ui()
        self.refresh_ports()
        self._set_disconnected_status()

        self.space_shortcut = QShortcut(QKeySequence(Qt.Key_Space), self)
        self.space_shortcut.setContext(Qt.WindowShortcut)
        self.space_shortcut.activated.connect(self.mark_question)

        self.rec_timer = QTimer(self)
        self.rec_timer.timeout.connect(self._update_recording_timer)
        self.rec_timer.start(500)

    def _build_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(12)

        sidebar_scroll = QScrollArea()
        sidebar_scroll.setWidgetResizable(True)
        sidebar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sidebar_scroll.setFixedWidth(285)

        sidebar_container = QWidget()
        sidebar_layout = QVBoxLayout(sidebar_container)
        sidebar_layout.setContentsMargins(0, 0, 4, 0)
        sidebar_layout.setSpacing(10)

        conn_card = QFrame()
        conn_card.setObjectName("panelCard")
        conn_layout = QVBoxLayout(conn_card)
        conn_layout.setSpacing(8)
        conn_title = QLabel("KAPCSOLAT")
        conn_title.setObjectName("sectionTitle")
        conn_layout.addWidget(conn_title)

        port_row = QHBoxLayout()
        port_row.setSpacing(6)
        self.port_combo = QComboBox()
        self.port_combo.setFocusPolicy(Qt.NoFocus)
        self.refresh_btn = QPushButton("↻")
        self.refresh_btn.setFixedWidth(36)
        self.refresh_btn.setToolTip("Portok frissítése")
        self.refresh_btn.setFocusPolicy(Qt.NoFocus)
        self.refresh_btn.clicked.connect(self.refresh_ports)
        port_row.addWidget(self.port_combo, stretch=1)
        port_row.addWidget(self.refresh_btn)
        conn_layout.addLayout(port_row)

        self.connect_btn = QPushButton("Csatlakozás")
        self.connect_btn.setObjectName("primaryBtn")
        self.connect_btn.setFocusPolicy(Qt.NoFocus)
        self.connect_btn.clicked.connect(self.toggle_connection)
        conn_layout.addWidget(self.connect_btn)

        self.spike_btn = QPushButton("Teszt stressz-reakció")
        self.spike_btn.setFocusPolicy(Qt.NoFocus)
        self.spike_btn.setEnabled(False)
        self.spike_btn.clicked.connect(self.trigger_sim_spike)
        conn_layout.addWidget(self.spike_btn)

        sidebar_layout.addWidget(conn_card)

        cal_card = QFrame()
        cal_card.setObjectName("panelCard")
        cal_layout = QVBoxLayout(cal_card)
        cal_layout.setSpacing(8)
        cal_title = QLabel("ÉRZÉKELÉS ÉS KALIBRÁCIÓ")
        cal_title.setObjectName("sectionTitle")
        cal_layout.addWidget(cal_title)

        self.sensitivity_label = QLabel("Érzékenység küszöb: 15%")
        self.sensitivity_slider = QSlider(Qt.Horizontal)
        self.sensitivity_slider.setRange(5, 50)
        self.sensitivity_slider.setValue(15)
        self.sensitivity_slider.setFocusPolicy(Qt.NoFocus)
        self.sensitivity_slider.valueChanged.connect(self.update_sensitivity_label)
        cal_layout.addWidget(self.sensitivity_label)
        cal_layout.addWidget(self.sensitivity_slider)

        window_row = QHBoxLayout()
        window_label = QLabel("Időablak:")
        self.window_combo = QComboBox()
        self.window_combo.setFocusPolicy(Qt.NoFocus)
        self.window_combo.addItem("10 mp (250 minta)", 250)
        self.window_combo.addItem("20 mp (500 minta)", 500)
        self.window_combo.addItem("40 mp (1000 minta)", 1000)
        self.window_combo.currentIndexChanged.connect(self.on_window_size_changed)
        window_row.addWidget(window_label)
        window_row.addWidget(self.window_combo, stretch=1)
        cal_layout.addLayout(window_row)

        self.adaptive_checkbox = QCheckBox("Adaptív alapszint (Auto)")
        self.adaptive_checkbox.setChecked(True)
        self.adaptive_checkbox.setFocusPolicy(Qt.NoFocus)
        self.adaptive_checkbox.stateChanged.connect(self.on_adaptive_changed)
        cal_layout.addWidget(self.adaptive_checkbox)

        self.recalibrate_btn = QPushButton("Alapszint kalibrálása")
        self.recalibrate_btn.setFocusPolicy(Qt.NoFocus)
        self.recalibrate_btn.clicked.connect(self.recalibrate_baseline)
        cal_layout.addWidget(self.recalibrate_btn)

        sidebar_layout.addWidget(cal_card)

        ctrl_card = QFrame()
        ctrl_card.setObjectName("panelCard")
        ctrl_layout = QVBoxLayout(ctrl_card)
        ctrl_layout.setSpacing(8)
        ctrl_title = QLabel("MUNKAMENET")
        ctrl_title.setObjectName("sectionTitle")
        ctrl_layout.addWidget(ctrl_title)

        self.mark_btn = QPushButton("Kérdés jelölése (Space)")
        self.mark_btn.setFocusPolicy(Qt.NoFocus)
        self.mark_btn.clicked.connect(self.mark_question)
        ctrl_layout.addWidget(self.mark_btn)

        rec_row = QHBoxLayout()
        rec_row.setSpacing(6)
        self.record_btn = QPushButton("Felvétel")
        self.record_btn.setFocusPolicy(Qt.NoFocus)
        self.record_btn.clicked.connect(self.start_recording)
        self.stop_btn = QPushButton("Mentés")
        self.stop_btn.setObjectName("dangerBtn")
        self.stop_btn.setFocusPolicy(Qt.NoFocus)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_recording)
        rec_row.addWidget(self.record_btn)
        rec_row.addWidget(self.stop_btn)
        ctrl_layout.addLayout(rec_row)

        self.clear_btn = QPushButton("Grafikon törlése")
        self.clear_btn.setFocusPolicy(Qt.NoFocus)
        self.clear_btn.clicked.connect(self.clear_session_data)
        ctrl_layout.addWidget(self.clear_btn)

        self.autoscroll_checkbox = QCheckBox("Automatikus görgetés")
        self.autoscroll_checkbox.setChecked(True)
        self.autoscroll_checkbox.setFocusPolicy(Qt.NoFocus)
        self.autoscroll_checkbox.stateChanged.connect(self.on_autoscroll_changed)
        ctrl_layout.addWidget(self.autoscroll_checkbox)

        self.show_raw_checkbox = QCheckBox("Nyers jel mutatása")
        self.show_raw_checkbox.setChecked(True)
        self.show_raw_checkbox.setFocusPolicy(Qt.NoFocus)
        self.show_raw_checkbox.stateChanged.connect(self.on_visibility_changed)
        ctrl_layout.addWidget(self.show_raw_checkbox)

        self.show_band_checkbox = QCheckBox("Küszöbsáv mutatása")
        self.show_band_checkbox.setChecked(True)
        self.show_band_checkbox.setFocusPolicy(Qt.NoFocus)
        self.show_band_checkbox.stateChanged.connect(self.on_visibility_changed)
        ctrl_layout.addWidget(self.show_band_checkbox)

        self.sound_checkbox = QCheckBox("Hangjelzés riasztáskor")
        self.sound_checkbox.setChecked(False)
        self.sound_checkbox.setFocusPolicy(Qt.NoFocus)
        ctrl_layout.addWidget(self.sound_checkbox)

        sidebar_layout.addWidget(ctrl_card)

        q_card = QFrame()
        q_card.setObjectName("panelCard")
        q_layout = QVBoxLayout(q_card)
        q_layout.setSpacing(6)
        q_title = QLabel("JELÖLT KÉRDÉSEK")
        q_title.setObjectName("sectionTitle")
        q_layout.addWidget(q_title)

        self.questions_list = QListWidget()
        self.questions_list.setMinimumHeight(140)
        self.questions_list.setFocusPolicy(Qt.NoFocus)
        self.questions_list.itemClicked.connect(self.jump_to_question)
        q_layout.addWidget(self.questions_list)

        sidebar_layout.addWidget(q_card, stretch=1)

        sidebar_scroll.setWidget(sidebar_container)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)

        self.status_label = QLabel("NINCS KAPCSOLAT")
        self.status_label.setAlignment(Qt.AlignCenter)

        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(10)

        self.val_signal_lbl, self.sub_signal_lbl, card_signal = self._create_metric_card("SZŰRT JEL", "--", "Nyers: --")
        self.val_base_lbl, self.sub_base_lbl, card_base = self._create_metric_card("ALAPSZINT", "--", "Mód: Adaptív")
        self.val_dev_lbl, self.sub_dev_lbl, card_dev = self._create_metric_card("ELTÉRÉS", "0.0%", "Küszöb: 15%")
        self.val_rec_lbl, self.sub_rec_lbl, card_rec = self._create_metric_card("MINTAVÉTEL / FELVÉTEL", "0.0 Hz", "Készenlét")

        metrics_row.addWidget(card_signal)
        metrics_row.addWidget(card_base)
        metrics_row.addWidget(card_dev)
        metrics_row.addWidget(card_rec)

        stress_row = QHBoxLayout()
        stress_row.setSpacing(8)
        stress_lbl = QLabel("Reakció intenzitás:")
        stress_lbl.setStyleSheet("color: #8b949e; font-size: 12px; font-weight: 600;")
        self.stress_bar = QProgressBar()
        self.stress_bar.setRange(0, 100)
        self.stress_bar.setValue(0)
        self.stress_bar.setFormat("%p% (küszöbhöz viszonyítva)")
        stress_row.addWidget(stress_lbl)
        stress_row.addWidget(self.stress_bar, stretch=1)

        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground("#14171c")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.22)
        self.plot_widget.setMouseEnabled(x=True, y=True)
        self.plot_widget.getViewBox().setMouseMode(pg.ViewBox.PanMode)
        self.plot_widget.getViewBox().sigRangeChangedManually.connect(self.on_range_changed_manually)
        self.plot_widget.getPlotItem().getAxis("bottom").setPen(pg.mkPen(color="#555c68", width=1))
        self.plot_widget.getPlotItem().getAxis("left").setPen(pg.mkPen(color="#555c68", width=1))
        self.plot_widget.getPlotItem().getAxis("bottom").setTextPen("#9aa4b2")
        self.plot_widget.getPlotItem().getAxis("left").setTextPen("#9aa4b2")
        self.plot_widget.setLabel("bottom", "Minták (25 Hz)")
        self.plot_widget.setLabel("left", "ADC érték (0-4095)")
        self.plot_widget.addLegend(offset=(10, 10))

        self.curve_raw = self.plot_widget.plot(
            [],
            pen=pg.mkPen(color=(79, 195, 247, 110), width=1.5),
            name="Nyers",
        )
        self.curve_filtered = self.plot_widget.plot(
            [],
            pen=pg.mkPen(color=(0, 230, 130), width=2.5),
            name="Szűrt",
        )
        self.curve_baseline = self.plot_widget.plot(
            [],
            pen=pg.mkPen(color=(255, 213, 79), width=2, style=Qt.DashLine),
            name="Alapszint",
        )
        self.curve_upper = self.plot_widget.plot(
            [],
            pen=pg.mkPen(color=(255, 82, 82, 130), width=1.2, style=Qt.DotLine),
            name="Felső küszöb",
        )
        self.curve_lower = self.plot_widget.plot(
            [],
            pen=pg.mkPen(color=(255, 82, 82, 130), width=1.2, style=Qt.DotLine),
            name="Alsó küszöb",
        )

        self.plot_widget.setXRange(0, self.window_size, padding=0)
        self.plot_widget.setYRange(0, 4095, padding=0.04)

        right_layout.addWidget(self.status_label)
        right_layout.addLayout(metrics_row)
        right_layout.addLayout(stress_row)
        right_layout.addWidget(self.plot_widget, stretch=1)

        main_layout.addWidget(sidebar_scroll)
        main_layout.addWidget(right_widget, stretch=1)

    def _create_metric_card(self, title, value, sub):
        card = QFrame()
        card.setObjectName("metricCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(2)
        title_lbl = QLabel(title)
        title_lbl.setObjectName("metricTitle")
        val_lbl = QLabel(value)
        val_lbl.setObjectName("metricValue")
        sub_lbl = QLabel(sub)
        sub_lbl.setObjectName("metricSub")
        layout.addWidget(title_lbl)
        layout.addWidget(val_lbl)
        layout.addWidget(sub_lbl)
        return val_lbl, sub_lbl, card

    def _set_disconnected_status(self):
        self.status_label.setText("NINCS KAPCSOLAT — Válassz COM portot vagy Szimulátort")
        self.status_label.setStyleSheet(
            "background-color: #181b20; color: #9aa4b2; font-size: 16px; font-weight: 700; "
            "padding: 10px; border-radius: 8px; border: 1px solid #262b33;"
        )
        self.plot_widget.setBackground("#14171c")

    def _set_calibrating_status(self, progress):
        self.status_label.setText(f"KALIBRÁLÁS FOLYAMATBAN... ({progress}%) — Tartsd nyugodtan az ujjaidat")
        self.status_label.setStyleSheet(
            "background-color: #1c2536; color: #58a6ff; font-size: 16px; font-weight: 700; "
            "padding: 10px; border-radius: 8px; border: 1px solid #388bfd;"
        )
        self.plot_widget.setBackground("#14171c")

    def refresh_ports(self):
        current_data = self.port_combo.currentData()
        self.port_combo.clear()
        ports = sorted(serial.tools.list_ports.comports(), key=lambda p: p.device)
        for p in ports:
            desc = p.description if p.description else p.device
            self.port_combo.addItem(f"{p.device} — {desc}", p.device)
        self.port_combo.addItem("Szimulátor (Teszt mód)", "SIMULATOR")

        if current_data:
            idx = self.port_combo.findData(current_data)
            if idx >= 0:
                self.port_combo.setCurrentIndex(idx)

    def toggle_connection(self):
        if self.worker_thread and self.worker_thread.isRunning():
            self.disconnect_worker()
            return

        port = self.port_combo.currentData()
        if not port:
            port = self.port_combo.currentText()
        if not port:
            QMessageBox.warning(self, "Hiányzó port", "Nincs kiválasztott soros port.")
            return

        self.manual_baseline = False
        self.is_calibrating = False
        self.last_sample_ts = None
        self.sample_rate_hz = 0.0

        if port == "SIMULATOR":
            self.is_simulator = True
            self.worker_thread = SimulatorThread()
        else:
            self.is_simulator = False
            self.worker_thread = SerialThread(port=port, baudrate=115200)

        self.worker_thread.connected.connect(self.on_worker_connected)
        self.worker_thread.data_received.connect(self.handle_data)
        self.worker_thread.status_received.connect(self.handle_status)
        self.worker_thread.connection_lost.connect(self.handle_connection_lost)
        self.worker_thread.start()

        self.connect_btn.setText("Csatlakozás...")
        self.connect_btn.setEnabled(False)
        self.port_combo.setEnabled(False)
        self.refresh_btn.setEnabled(False)

    def on_worker_connected(self):
        self.is_connected = True
        self.connect_btn.setEnabled(True)
        self.connect_btn.setText("Leválasztás")
        self.connect_btn.setObjectName("dangerBtn")
        self.connect_btn.style().unpolish(self.connect_btn)
        self.connect_btn.style().polish(self.connect_btn)
        self.spike_btn.setEnabled(self.is_simulator)
        self.status_label.setText("CSATLAKOZVA — Várakozás az adatokra...")
        self.status_label.setStyleSheet(
            "background-color: #162621; color: #00e682; font-size: 16px; font-weight: 700; "
            "padding: 10px; border-radius: 8px; border: 1px solid #00a86b;"
        )

    def disconnect_worker(self):
        if self.worker_thread:
            if self.worker_thread.isRunning():
                self.worker_thread.stop()
            self.worker_thread = None
        self.is_connected = False
        self.is_calibrating = False
        self.is_simulator = False
        self.connect_btn.setEnabled(True)
        self.connect_btn.setText("Csatlakozás")
        self.connect_btn.setObjectName("primaryBtn")
        self.connect_btn.style().unpolish(self.connect_btn)
        self.connect_btn.style().polish(self.connect_btn)
        self.port_combo.setEnabled(True)
        self.refresh_btn.setEnabled(True)
        self.spike_btn.setEnabled(False)
        self._set_disconnected_status()

    def handle_connection_lost(self, error_msg):
        self.disconnect_worker()
        self.refresh_ports()
        detail = f"\n\nRészletek: {error_msg}" if error_msg else ""
        QMessageBox.warning(
            self,
            "Kapcsolati hiba",
            f"Megszakadt vagy sikertelen a kapcsolat a hardverrel!{detail}",
        )

    def trigger_sim_spike(self):
        if self.is_simulator and self.worker_thread and self.worker_thread.isRunning():
            self.worker_thread.send_command("SPIKE")

    def handle_status(self, status_data):
        state = status_data.get("status", "")
        if state == "calibrating":
            self.is_calibrating = True
            progress = int(status_data.get("progress", 0))
            self._set_calibrating_status(progress)
        elif state == "ready":
            self.is_calibrating = False
            self.manual_baseline = False
            if "baseline" in status_data:
                self.current_baseline = float(status_data["baseline"])

    def on_window_size_changed(self, idx):
        val = self.window_combo.currentData()
        if val:
            self.window_size = int(val)
            self._apply_autoscroll()

    def on_adaptive_changed(self, state):
        mode = "Adaptív" if self.adaptive_checkbox.isChecked() else "Fix"
        self.sub_base_lbl.setText(f"Mód: {mode}")

    def on_visibility_changed(self, state):
        self.curve_raw.setVisible(self.show_raw_checkbox.isChecked())
        show_band = self.show_band_checkbox.isChecked()
        self.curve_upper.setVisible(show_band)
        self.curve_lower.setVisible(show_band)

    def on_range_changed_manually(self, *args):
        if not self.updating_range and self.autoscroll_checkbox.isChecked():
            self.autoscroll_checkbox.setChecked(False)

    def on_autoscroll_changed(self, state):
        if self.autoscroll_checkbox.isChecked():
            self._apply_autoscroll()

    def _apply_autoscroll(self):
        if not self.autoscroll_checkbox.isChecked():
            return
        if self.data_x:
            latest_x = self.data_x[-1]
            xmin = max(0, latest_x - self.window_size)
            xmax = max(self.window_size, latest_x)
        else:
            xmin = 0
            xmax = self.window_size
        self.updating_range = True
        try:
            self.plot_widget.setXRange(xmin, xmax, padding=0)
        finally:
            self.updating_range = False

    def jump_to_question(self, item):
        row = self.questions_list.row(item)
        if 0 <= row < len(self.question_positions):
            q_pos = self.question_positions[row]
            self.autoscroll_checkbox.setChecked(False)
            half_win = max(50, self.window_size // 2)
            self.updating_range = True
            try:
                self.plot_widget.setXRange(max(0, q_pos - half_win), q_pos + half_win, padding=0)
            finally:
                self.updating_range = False

    def mark_question(self):
        captured_pos = max(0, self.sample_counter - 1)
        captured_time = time.strftime("%H:%M:%S")
        captured_record_idx = len(self.recorded_session) - 1 if self.is_recording else -1

        text, ok = QInputDialog.getText(self, "Kérdés jelölése", "Add meg a feltett kérdést:")
        if not ok:
            return

        q_num = len(self.question_positions) + 1
        question_str = text.strip() if text and text.strip() else f"Kérdés #{q_num}"

        line = pg.InfiniteLine(
            pos=captured_pos,
            angle=90,
            pen=pg.mkPen(color=(56, 139, 253), width=2),
            label=f"K{q_num}",
            labelOpts={"position": 0.92, "color": "#58a6ff"},
        )
        self.plot_widget.addItem(line)
        self.marker_lines.append(line)
        self.question_positions.append(captured_pos)

        self.questions_list.addItem(f"[{captured_time}] K{q_num}: {question_str}")
        self.questions_list.scrollToBottom()

        if self.is_recording:
            if 0 <= captured_record_idx < len(self.recorded_session):
                existing = self.recorded_session[captured_record_idx].get("notes", "")
                if existing:
                    self.recorded_session[captured_record_idx]["notes"] = f"{existing}; K{q_num}: {question_str}"
                else:
                    self.recorded_session[captured_record_idx]["notes"] = f"K{q_num}: {question_str}"
            else:
                self.pending_question = f"K{q_num}: {question_str}"

    def start_recording(self):
        self.recorded_session.clear()
        self.is_recording = True
        self.record_start_time = time.monotonic()
        self.pending_question = None
        self.record_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self._update_recording_timer()

    def stop_recording(self):
        self.is_recording = False
        self.record_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.sub_rec_lbl.setText("Készenlét")

        if not self.recorded_session:
            QMessageBox.information(self, "Üres felvétel", "Nem érkezett rögzített adat a felvétel alatt.")
            return

        default_name = time.strftime("truthsense_%Y%m%d_%H%M%S.csv")
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Munkamenet mentése",
            default_name,
            "CSV Fájlok (*.csv);;Minden fájl (*)",
        )
        if not file_path:
            return

        try:
            with open(file_path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow([
                    "Időbélyeg",
                    "Eltelt idő (mp)",
                    "Nyers ADC",
                    "Szűrt ADC",
                    "Alapszint",
                    "Eltérés (%)",
                    "Állapot",
                    "Megjegyzés / Kérdés",
                ])
                for entry in self.recorded_session:
                    writer.writerow([
                        entry.get("time_str", ""),
                        entry.get("elapsed_sec", ""),
                        entry.get("raw", ""),
                        entry.get("filtered", ""),
                        entry.get("baseline", ""),
                        entry.get("deviation_pct", ""),
                        entry.get("state", ""),
                        entry.get("notes", ""),
                    ])
            QMessageBox.information(
                self,
                "Sikeres mentés",
                f"A munkamenet sikeresen elmentve ({len(self.recorded_session)} minta):\n{file_path}",
            )
        except Exception as e:
            QMessageBox.critical(
                self,
                "Mentési hiba",
                f"Nem sikerült elmenteni a CSV fájlt:\n{e}",
            )

    def _update_recording_timer(self):
        self.val_rec_lbl.setText(f"{self.sample_rate_hz:.1f} Hz")
        if self.is_recording:
            elapsed = int(time.monotonic() - self.record_start_time)
            mins, secs = divmod(elapsed, 60)
            self.sub_rec_lbl.setText(f"● REC {mins:02d}:{secs:02d} ({len(self.recorded_session)})")
            self.sub_rec_lbl.setStyleSheet("color: #ff6b6b; font-size: 11px; font-weight: 700;")
        else:
            self.sub_rec_lbl.setStyleSheet("color: #8b949e; font-size: 11px;")

    def update_sensitivity_label(self, value):
        self.sensitivity_label.setText(f"Érzékenység küszöb: {value}%")
        self.sub_dev_lbl.setText(f"Küszöb: {value}%")
        self._recompute_threshold_bands()

    def _recompute_threshold_bands(self):
        if not self.data_baseline:
            return
        threshold_pct = self.sensitivity_slider.value() / 100.0
        self.data_upper.clear()
        self.data_lower.clear()
        for b in self.data_baseline:
            margin = max(b, 50.0) * threshold_pct
            self.data_upper.append(min(4095.0, b + margin))
            self.data_lower.append(max(0.0, b - margin))
        self.curve_upper.setData(list(self.data_x), list(self.data_upper))
        self.curve_lower.setData(list(self.data_x), list(self.data_lower))

    def recalibrate_baseline(self):
        if self.worker_thread and self.worker_thread.isRunning():
            self.worker_thread.send_command("RECAL")

        if self.data_filtered:
            recent = list(self.data_filtered)[-50:]
            new_baseline = sum(recent) / len(recent)
            self.current_baseline = new_baseline
            self.manual_baseline = True
            self.val_base_lbl.setText(f"{new_baseline:.0f}")

    def clear_session_data(self):
        if self.is_recording:
            reply = QMessageBox.question(
                self,
                "Aktív felvétel",
                "Jelenleg felvétel fut. Biztosan törlöd a grafikont?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return

        self.sample_counter = 0
        self.data_x.clear()
        self.data_raw.clear()
        self.data_filtered.clear()
        self.data_baseline.clear()
        self.data_upper.clear()
        self.data_lower.clear()

        for line in self.marker_lines:
            self.plot_widget.removeItem(line)
        self.marker_lines.clear()
        self.question_positions.clear()
        self.questions_list.clear()

        self.curve_raw.setData([], [])
        self.curve_filtered.setData([], [])
        self.curve_baseline.setData([], [])
        self.curve_upper.setData([], [])
        self.curve_lower.setData([], [])
        self.plot_widget.setXRange(0, self.window_size, padding=0)

    def handle_data(self, data):
        now = time.monotonic()
        if self.last_sample_ts is not None:
            dt = now - self.last_sample_ts
            if 0.005 < dt < 2.0:
                inst_hz = 1.0 / dt
                self.sample_rate_hz = inst_hz if self.sample_rate_hz == 0.0 else (0.85 * self.sample_rate_hz + 0.15 * inst_hz)
        self.last_sample_ts = now

        raw_val = float(data.get("raw", data.get("filtered", 0)))
        filtered_val = float(data.get("filtered", raw_val))
        hw_baseline = float(data.get("baseline", filtered_val))

        if self.current_baseline <= 0.0:
            self.current_baseline = hw_baseline if hw_baseline > 0 else filtered_val
        elif not self.manual_baseline and not self.adaptive_checkbox.isChecked():
            self.current_baseline = hw_baseline

        threshold_pct = self.sensitivity_slider.value() / 100.0
        denom = max(self.current_baseline, 50.0)
        signed_dev_pct = ((filtered_val - self.current_baseline) / denom) * 100.0
        abs_dev_ratio = abs(filtered_val - self.current_baseline) / denom
        is_lie = abs_dev_ratio >= threshold_pct

        if self.adaptive_checkbox.isChecked() and not is_lie:
            self.current_baseline = (0.996 * self.current_baseline) + (0.004 * filtered_val)

        baseline_val = self.current_baseline
        margin = max(baseline_val, 50.0) * threshold_pct
        upper_val = min(4095.0, baseline_val + margin)
        lower_val = max(0.0, baseline_val - margin)

        weak_signal = raw_val <= 15 or raw_val >= 4080
        state_str = "GYENGE_JEL" if weak_signal else ("STRESSZ" if is_lie else "NYUGODT")

        if self.is_recording:
            note = ""
            if self.pending_question:
                note = self.pending_question
                self.pending_question = None
            self.recorded_session.append({
                "time_str": time.strftime("%Y-%m-%d %H:%M:%S"),
                "elapsed_sec": f"{now - self.record_start_time:.3f}",
                "raw": int(round(raw_val)),
                "filtered": round(filtered_val, 1),
                "baseline": round(baseline_val, 1),
                "deviation_pct": f"{signed_dev_pct:+.2f}",
                "state": state_str,
                "notes": note,
            })

        x_val = self.sample_counter
        self.sample_counter += 1

        self.data_x.append(x_val)
        self.data_raw.append(raw_val)
        self.data_filtered.append(filtered_val)
        self.data_baseline.append(baseline_val)
        self.data_upper.append(upper_val)
        self.data_lower.append(lower_val)

        x_list = list(self.data_x)
        if self.show_raw_checkbox.isChecked():
            self.curve_raw.setData(x_list, list(self.data_raw))
        self.curve_filtered.setData(x_list, list(self.data_filtered))
        self.curve_baseline.setData(x_list, list(self.data_baseline))
        if self.show_band_checkbox.isChecked():
            self.curve_upper.setData(x_list, list(self.data_upper))
            self.curve_lower.setData(x_list, list(self.data_lower))

        self._apply_autoscroll()

        self.val_signal_lbl.setText(f"{filtered_val:.0f}")
        self.sub_signal_lbl.setText(f"Nyers: {raw_val:.0f}")
        self.val_base_lbl.setText(f"{baseline_val:.0f}")
        mode_text = "Adaptív" if self.adaptive_checkbox.isChecked() else "Fix"
        self.sub_base_lbl.setText(f"Mód: {mode_text}")

        self.val_dev_lbl.setText(f"{signed_dev_pct:+.1f}%")
        if is_lie:
            self.val_dev_lbl.setStyleSheet("color: #ff6b6b; font-size: 18px; font-weight: 700;")
        elif abs_dev_ratio >= threshold_pct * 0.65:
            self.val_dev_lbl.setStyleSheet("color: #ffd54f; font-size: 18px; font-weight: 700;")
        else:
            self.val_dev_lbl.setStyleSheet("color: #00e682; font-size: 18px; font-weight: 700;")

        bar_pct = min(100, int((abs_dev_ratio / max(threshold_pct, 0.01)) * 100))
        self.stress_bar.setValue(bar_pct)
        if bar_pct >= 100:
            self.stress_bar.setStyleSheet(
                "QProgressBar::chunk { background-color: #ef4444; border-radius: 4px; }"
            )
        elif bar_pct >= 65:
            self.stress_bar.setStyleSheet(
                "QProgressBar::chunk { background-color: #f59e0b; border-radius: 4px; }"
            )
        else:
            self.stress_bar.setStyleSheet(
                "QProgressBar::chunk { background-color: #00d285; border-radius: 4px; }"
            )

        if self.is_calibrating:
            return

        if weak_signal:
            self.status_label.setText("FIGYELEM: GYENGE VAGY TELÍTETT JEL — Ellenőrizd az elektródákat!")
            self.status_label.setStyleSheet(
                "background-color: #33270d; color: #ffd54f; font-size: 16px; font-weight: 700; "
                "padding: 10px; border-radius: 8px; border: 1px solid #f59e0b;"
            )
            self.plot_widget.setBackground("#1a1710")
        elif is_lie:
            self.status_label.setText("STRESSZ / ELTÉRÉS ÉSZLELVE!")
            self.status_label.setStyleSheet(
                "background-color: #b62324; color: #ffffff; font-size: 18px; font-weight: 800; "
                "padding: 10px; border-radius: 8px; border: 1px solid #ff6b6b;"
            )
            self.plot_widget.setBackground("#2b1114")
            if self.sound_checkbox.isChecked() and (now - self.last_beep_ts >= 1.2):
                self.last_beep_ts = now
                QApplication.beep()
        else:
            self.status_label.setText("ÁLLAPOT: NYUGODT")
            self.status_label.setStyleSheet(
                "background-color: #162621; color: #00e682; font-size: 16px; font-weight: 700; "
                "padding: 10px; border-radius: 8px; border: 1px solid #00a86b;"
            )
            self.plot_widget.setBackground("#14171c")

    def cleanup(self):
        if hasattr(self, "rec_timer") and self.rec_timer.isActive():
            self.rec_timer.stop()
        if self.worker_thread:
            if self.worker_thread.isRunning():
                self.worker_thread.stop()
            self.worker_thread = None
        self.recorded_session.clear()
        self.data_x.clear()
        self.data_raw.clear()
        self.data_filtered.clear()
        self.data_baseline.clear()
        self.data_upper.clear()
        self.data_lower.clear()

    def closeEvent(self, event):
        if self.is_recording and self.recorded_session:
            reply = QMessageBox.question(
                self,
                "Aktív felvétel",
                "Aktív felvétel van folyamatban. Szeretnéd elmenteni kilépés előtt?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
                QMessageBox.Yes,
            )
            if reply == QMessageBox.Cancel:
                event.ignore()
                return
            if reply == QMessageBox.Yes:
                self.stop_recording()
        self.cleanup()
        event.accept()
