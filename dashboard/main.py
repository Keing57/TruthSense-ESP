import sys
import json
import time
import csv
import serial
import serial.tools.list_ports
from PyQt5.QtWidgets import QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QComboBox, QPushButton, QLabel, QSlider, QFileDialog, QListWidget, QInputDialog, QCheckBox, QMessageBox
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QPalette, QColor
import pyqtgraph as pg

class SerialThread(QThread):
    data_received = pyqtSignal(dict)
    connection_lost = pyqtSignal(str)

    def __init__(self, port="COM3", baudrate=115200):
        super().__init__()
        self.port = port
        self.baudrate = baudrate
        self.running = False
        self.serial_conn = None

    def run(self):
        self.running = True
        disconnect_detected = False
        error_msg = ""
        try:
            self.serial_conn = serial.Serial(self.port, self.baudrate, timeout=1)
            while self.running:
                if self.serial_conn and self.serial_conn.is_open:
                    try:
                        line = self.serial_conn.readline().decode("utf-8", errors="ignore").strip()
                    except (serial.SerialException, OSError) as e:
                        if self.running:
                            disconnect_detected = True
                            error_msg = str(e)
                        break
                    if line:
                        try:
                            data = json.loads(line)
                            if isinstance(data, dict):
                                self.data_received.emit(data)
                        except json.JSONDecodeError:
                            pass
        except (serial.SerialException, OSError) as e:
            if self.running:
                disconnect_detected = True
                error_msg = str(e)
        except Exception:
            pass
        finally:
            self.running = False
            if self.serial_conn:
                try:
                    if self.serial_conn.is_open:
                        self.serial_conn.close()
                except Exception:
                    pass
        if disconnect_detected:
            self.connection_lost.emit(error_msg)

    def stop(self):
        self.running = False
        if self.serial_conn:
            try:
                if self.serial_conn.is_open:
                    self.serial_conn.close()
            except Exception:
                pass
        self.wait()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TruthSense Polygraph")
        self.resize(1050, 650)
        self.setStyleSheet("""
            QMainWindow, QDialog, QMessageBox {
                background-color: #121212;
            }
            QWidget {
                color: #e0e0e0;
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                font-size: 13px;
            }
            QPushButton {
                background-color: #2a2a2a;
                color: #ffffff;
                border: 1px solid #3d3d3d;
                border-radius: 6px;
                padding: 8px 14px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #007acc;
                border-color: #0098ff;
            }
            QPushButton:pressed {
                background-color: #005999;
            }
            QPushButton:disabled {
                background-color: #1c1c1c;
                color: #555555;
                border-color: #282828;
            }
            QComboBox {
                background-color: #222222;
                color: #ffffff;
                border: 1px solid #3d3d3d;
                border-radius: 6px;
                padding: 6px 10px;
            }
            QComboBox:hover {
                border-color: #007acc;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
            }
            QComboBox QAbstractItemView {
                background-color: #222222;
                color: #ffffff;
                selection-background-color: #007acc;
                border: 1px solid #3d3d3d;
                border-radius: 4px;
            }
            QSlider::groove:horizontal {
                height: 6px;
                background: #2b2b2b;
                border-radius: 3px;
            }
            QSlider::sub-page:horizontal {
                background: #007acc;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #e0e0e0;
                width: 14px;
                margin-top: -4px;
                margin-bottom: -4px;
                border-radius: 7px;
            }
            QSlider::handle:horizontal:hover {
                background: #0098ff;
            }
            QCheckBox {
                color: #e0e0e0;
                font-size: 13px;
                font-weight: 600;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                background-color: #222222;
                border: 1px solid #3d3d3d;
                border-radius: 4px;
            }
            QCheckBox::indicator:hover {
                border-color: #007acc;
            }
            QCheckBox::indicator:checked {
                background-color: #007acc;
                border-color: #0098ff;
            }
            QListWidget {
                background-color: #1a1a1a;
                color: #e0e0e0;
                border: 1px solid #333333;
                border-radius: 6px;
                padding: 4px;
            }
            QListWidget::item {
                padding: 6px;
                border-radius: 4px;
            }
            QListWidget::item:hover {
                background-color: #282828;
            }
            QListWidget::item:selected {
                background-color: #007acc;
                color: #ffffff;
            }
            QLabel {
                color: #cccccc;
            }
        """)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        self.sidebar_widget = QWidget()
        self.sidebar_layout = QVBoxLayout(self.sidebar_widget)
        self.sidebar_layout.setAlignment(Qt.AlignTop)
        self.sidebar_widget.setFixedWidth(240)

        self.port_label = QLabel("COM Port:")
        self.port_combo = QComboBox()
        self.refresh_ports()

        self.connect_btn = QPushButton("Connect")
        self.connect_btn.clicked.connect(self.connect_serial)

        self.sensitivity_label = QLabel("Sensitivity: 20%")
        self.sensitivity_slider = QSlider(Qt.Horizontal)
        self.sensitivity_slider.setRange(5, 50)
        self.sensitivity_slider.setValue(20)
        self.sensitivity_slider.valueChanged.connect(self.update_sensitivity_label)

        self.recalibrate_btn = QPushButton("Recalibrate Baseline")
        self.recalibrate_btn.clicked.connect(self.recalibrate_baseline)

        self.mark_btn = QPushButton("Mark Question")
        self.mark_btn.setShortcut("Space")
        self.mark_btn.clicked.connect(self.mark_question)

        self.record_btn = QPushButton("Record Session")
        self.record_btn.clicked.connect(self.start_recording)

        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_recording)

        self.autoscroll_checkbox = QCheckBox("Auto-Scroll")
        self.autoscroll_checkbox.setChecked(True)
        self.autoscroll_checkbox.stateChanged.connect(self.on_autoscroll_changed)

        self.questions_label = QLabel("Questions:")
        self.questions_list = QListWidget()
        self.questions_list.itemClicked.connect(self.jump_to_question)

        self.sidebar_layout.addWidget(self.port_label)
        self.sidebar_layout.addWidget(self.port_combo)
        self.sidebar_layout.addWidget(self.connect_btn)
        self.sidebar_layout.addSpacing(15)
        self.sidebar_layout.addWidget(self.sensitivity_label)
        self.sidebar_layout.addWidget(self.sensitivity_slider)
        self.sidebar_layout.addSpacing(15)
        self.sidebar_layout.addWidget(self.recalibrate_btn)
        self.sidebar_layout.addSpacing(15)
        self.sidebar_layout.addWidget(self.mark_btn)
        self.sidebar_layout.addSpacing(15)
        self.sidebar_layout.addWidget(self.record_btn)
        self.sidebar_layout.addWidget(self.stop_btn)
        self.sidebar_layout.addSpacing(15)
        self.sidebar_layout.addWidget(self.autoscroll_checkbox)
        self.sidebar_layout.addSpacing(15)
        self.sidebar_layout.addWidget(self.questions_label)
        self.sidebar_layout.addWidget(self.questions_list)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)

        self.status_label = QLabel("STATUS: NORMAL")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("background-color: #1e1e1e; color: #00ffcc; font-size: 18px; font-weight: bold; padding: 10px; border-radius: 6px; border: 1px solid #333333;")

        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground("#161616")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.plot_widget.setMouseEnabled(x=True, y=True)
        self.plot_widget.getViewBox().setMouseMode(pg.ViewBox.PanMode)
        try:
            self.plot_widget.getViewBox().sigRangeChangedManually.connect(self.on_range_changed_manually)
        except Exception:
            pass
        self.plot_widget.getPlotItem().getAxis('bottom').setPen(pg.mkPen(color='#aaaaaa', width=1))
        self.plot_widget.getPlotItem().getAxis('left').setPen(pg.mkPen(color='#aaaaaa', width=1))
        self.plot_widget.getPlotItem().getAxis('bottom').setTextPen('#cccccc')
        self.plot_widget.getPlotItem().getAxis('left').setTextPen('#cccccc')
        self.plot_widget.addLegend()

        right_layout.addWidget(self.status_label)
        right_layout.addWidget(self.plot_widget, stretch=1)

        main_layout.addWidget(self.sidebar_widget)
        main_layout.addWidget(right_widget, stretch=1)

        self.window_size = 200
        self.data_filtered = []
        self.data_baseline = []
        self.current_baseline = 0
        self.manual_baseline = False
        self.updating_range = False

        self.recorded_session = []
        self.is_recording = False
        self.pending_question = None
        self.marker_lines = []
        self.question_positions = []

        pen_filtered = pg.mkPen(color=(0, 255, 100), width=3)
        pen_baseline = pg.mkPen(color=(255, 215, 0), width=2, style=Qt.DashLine)

        self.curve_filtered = self.plot_widget.plot([], pen=pen_filtered, name="Filtered")
        self.curve_baseline = self.plot_widget.plot([], pen=pen_baseline, name="Baseline")

        self.plot_widget.setXRange(0, self.window_size, padding=0)

        self.serial_thread = None

    def on_range_changed_manually(self, *args):
        if not self.updating_range and self.autoscroll_checkbox.isChecked():
            self.autoscroll_checkbox.setChecked(False)

    def on_autoscroll_changed(self, state):
        if self.autoscroll_checkbox.isChecked():
            if self.data_filtered:
                total = len(self.data_filtered)
                self.updating_range = True
                try:
                    self.plot_widget.setXRange(max(0, total - self.window_size), max(self.window_size, total), padding=0)
                finally:
                    self.updating_range = False

    def jump_to_question(self, item):
        row = self.questions_list.row(item)
        if 0 <= row < len(self.question_positions):
            q_pos = self.question_positions[row]
            self.autoscroll_checkbox.setChecked(False)
            self.updating_range = True
            try:
                self.plot_widget.setXRange(max(0, q_pos - 100), q_pos + 100, padding=0)
            finally:
                self.updating_range = False

    def mark_question(self):
        text, ok = QInputDialog.getText(self, "Question Asked", "Enter question:")
        if ok:
            pos = max(0, len(self.data_filtered) - 1)
            line = pg.InfiniteLine(pos=pos, angle=90, pen=pg.mkPen(color=(0, 150, 255), width=2))
            self.plot_widget.addItem(line)
            self.marker_lines.append(line)
            self.question_positions.append(pos)

            timestamp_str = time.strftime("%H:%M:%S")
            question_str = text if text else "Question"
            display_text = f"[{timestamp_str}] {question_str}"
            self.questions_list.addItem(display_text)

            if self.is_recording and self.recorded_session:
                self.recorded_session[-1]["notes"] = question_str
            else:
                self.pending_question = question_str

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space:
            self.mark_question()
        else:
            super().keyPressEvent(event)

    def start_recording(self):
        self.recorded_session = []
        self.is_recording = True
        self.pending_question = None
        self.record_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)

    def stop_recording(self):
        self.is_recording = False
        self.record_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        if self.recorded_session:
            file_path, _ = QFileDialog.getSaveFileName(self, "Save Session", "session.csv", "CSV Files (*.csv);;All Files (*)")
            if file_path:
                try:
                    with open(file_path, "w", newline="", encoding="utf-8") as f:
                        writer = csv.writer(f)
                        writer.writerow(["Idő", "Raw", "Filtered", "Baseline", "Notes/Events"])
                        for entry in self.recorded_session:
                            writer.writerow([
                                entry.get("timestamp", ""),
                                entry.get("raw", ""),
                                entry.get("filtered", ""),
                                entry.get("baseline", ""),
                                entry.get("notes", "")
                            ])
                except Exception:
                    pass

    def update_sensitivity_label(self, value):
        self.sensitivity_label.setText(f"Sensitivity: {value}%")

    def recalibrate_baseline(self):
        recent_data = self.data_filtered[-50:]
        if recent_data:
            new_baseline = sum(recent_data) / len(recent_data)
            self.current_baseline = new_baseline
            self.manual_baseline = True
            self.data_baseline = [new_baseline] * len(self.data_filtered)
            self.curve_baseline.setData(self.data_baseline)

    def refresh_ports(self):
        self.port_combo.clear()
        ports = serial.tools.list_ports.comports()
        for p in ports:
            self.port_combo.addItem(p.device)
        if self.port_combo.count() == 0:
            self.port_combo.addItem("COM3")

    def connect_serial(self):
        if self.serial_thread and self.serial_thread.isRunning():
            self.serial_thread.stop()
            self.connect_btn.setText("Connect")
            self.port_combo.setEnabled(True)
        else:
            port = self.port_combo.currentText()
            if not port:
                port = "COM3"
            self.serial_thread = SerialThread(port=port)
            self.serial_thread.data_received.connect(self.handle_data)
            self.serial_thread.connection_lost.connect(self.handle_connection_lost)
            self.serial_thread.start()
            self.connect_btn.setText("Disconnect")
            self.port_combo.setEnabled(False)

    def handle_connection_lost(self, error_msg):
        if self.serial_thread and self.serial_thread.isRunning():
            self.serial_thread.stop()
        self.connect_btn.setText("Connect")
        self.port_combo.setEnabled(True)
        self.refresh_ports()
        QMessageBox.warning(self, "Kapcsolati Hiba", "Megszakadt a kapcsolat a hardverrel!")

    def handle_data(self, data):
        filtered_val = data.get("filtered", data.get("raw", 0))
        if not self.manual_baseline:
            baseline_val = data.get("baseline", self.current_baseline)
            self.current_baseline = baseline_val
        else:
            baseline_val = self.current_baseline

        if self.is_recording:
            record_entry = dict(data)
            record_entry["timestamp"] = time.time()
            if self.pending_question:
                record_entry["notes"] = self.pending_question
                self.pending_question = None
            else:
                record_entry["notes"] = ""
            self.recorded_session.append(record_entry)

        self.data_filtered.append(filtered_val)
        self.data_baseline.append(baseline_val)

        self.curve_filtered.setData(self.data_filtered)
        self.curve_baseline.setData(self.data_baseline)

        if self.autoscroll_checkbox.isChecked():
            total = len(self.data_filtered)
            xmin = max(0, total - self.window_size)
            xmax = max(self.window_size, total)
            self.updating_range = True
            try:
                self.plot_widget.setXRange(xmin, xmax, padding=0)
            finally:
                self.updating_range = False

        threshold_pct = self.sensitivity_slider.value() / 100.0
        is_lie = False
        if self.current_baseline > 0:
            diff = abs(filtered_val - self.current_baseline)
            if diff >= (self.current_baseline * threshold_pct):
                is_lie = True

        if is_lie:
            self.status_label.setText("LIE DETECTED!")
            self.status_label.setStyleSheet("background-color: #d32f2f; color: #ffffff; font-size: 18px; font-weight: bold; padding: 10px; border-radius: 6px; border: 1px solid #ff4d4d;")
            self.plot_widget.setBackground("#3b1111")
        else:
            self.status_label.setText("STATUS: NORMAL")
            self.status_label.setStyleSheet("background-color: #1e1e1e; color: #00ffcc; font-size: 18px; font-weight: bold; padding: 10px; border-radius: 6px; border: 1px solid #333333;")
            self.plot_widget.setBackground("#161616")

    def closeEvent(self, event):
        if self.serial_thread and self.serial_thread.isRunning():
            self.serial_thread.stop()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(30, 30, 30))
    palette.setColor(QPalette.WindowText, Qt.white)
    palette.setColor(QPalette.Base, QColor(25, 25, 25))
    palette.setColor(QPalette.AlternateBase, QColor(35, 35, 35))
    palette.setColor(QPalette.Text, Qt.white)
    palette.setColor(QPalette.Button, QColor(35, 35, 35))
    palette.setColor(QPalette.ButtonText, Qt.white)
    app.setPalette(palette)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
