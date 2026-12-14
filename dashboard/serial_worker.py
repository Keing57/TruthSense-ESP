import json
import math
import queue
import random
import time
import serial
from PyQt5.QtCore import QThread, pyqtSignal


class SerialThread(QThread):
    data_received = pyqtSignal(dict)
    status_received = pyqtSignal(dict)
    connected = pyqtSignal()
    connection_lost = pyqtSignal(str)

    def __init__(self, port="COM3", baudrate=115200):
        super().__init__()
        self.port = port
        self.baudrate = baudrate
        self.running = False
        self.serial_conn = None
        self.command_queue = queue.Queue()

    def send_command(self, cmd):
        if self.running and cmd:
            self.command_queue.put(str(cmd).strip())

    def _flush_commands(self, conn):
        while not self.command_queue.empty():
            try:
                cmd = self.command_queue.get_nowait()
                conn.write((cmd + "\n").encode("utf-8"))
                conn.flush()
            except queue.Empty:
                break

    def run(self):
        self.running = True
        disconnect_detected = False
        error_msg = ""
        conn = None
        try:
            conn = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=0.25,
                write_timeout=1.0,
                rtscts=False,
                dsrdtr=False,
            )
            try:
                conn.dtr = True
                conn.rts = False
            except Exception:
                pass
            self.serial_conn = conn
            self.connected.emit()

            while self.running:
                if not conn or not conn.is_open:
                    if self.running:
                        disconnect_detected = True
                        error_msg = "A soros port váratlanul bezárult."
                    break
                try:
                    self._flush_commands(conn)
                    raw_line = conn.readline()
                except (serial.SerialException, OSError) as e:
                    if self.running:
                        disconnect_detected = True
                        error_msg = str(e)
                    break

                if not raw_line:
                    continue

                line = raw_line.decode("utf-8", errors="ignore").strip()
                if not line:
                    continue

                try:
                    data = json.loads(line)
                    if isinstance(data, dict):
                        if "raw" in data or "filtered" in data:
                            self.data_received.emit(data)
                        elif "status" in data:
                            self.status_received.emit(data)
                except json.JSONDecodeError:
                    pass
        except (serial.SerialException, OSError) as e:
            if self.running:
                disconnect_detected = True
                error_msg = str(e)
        except Exception as e:
            if self.running:
                disconnect_detected = True
                error_msg = str(e)
        finally:
            self.running = False
            self.serial_conn = None
            if conn:
                try:
                    if conn.is_open:
                        conn.close()
                except Exception:
                    pass
        if disconnect_detected:
            self.connection_lost.emit(error_msg)

    def stop(self):
        self.running = False
        conn = self.serial_conn
        if conn:
            try:
                if conn.is_open:
                    conn.close()
            except Exception:
                pass
        if not self.wait(1500):
            self.terminate()
            self.wait(500)


class SimulatorThread(QThread):
    data_received = pyqtSignal(dict)
    status_received = pyqtSignal(dict)
    connected = pyqtSignal()
    connection_lost = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.running = False
        self.command_queue = queue.Queue()
        self.spike_energy = 0.0

    def send_command(self, cmd):
        if self.running and cmd:
            self.command_queue.put(str(cmd).strip().upper())

    def trigger_spike(self):
        self.spike_energy = 1.0

    def run(self):
        self.running = True
        self.connected.emit()

        baseline = 1850
        window = [baseline] * 20
        calibrating = True
        cal_start = time.monotonic()
        cal_duration = 2.0
        t = 0.0

        self.status_received.emit({"status": "calibrating", "progress": 0})

        while self.running:
            while not self.command_queue.empty():
                try:
                    cmd = self.command_queue.get_nowait()
                    if cmd == "RECAL":
                        calibrating = True
                        cal_start = time.monotonic()
                        self.spike_energy = 0.0
                        self.status_received.emit({"status": "calibrating", "progress": 0})
                    elif cmd == "SPIKE":
                        self.spike_energy = 1.0
                except queue.Empty:
                    break

            if calibrating:
                elapsed = time.monotonic() - cal_start
                progress = min(99, int((elapsed / cal_duration) * 100))
                self.status_received.emit({"status": "calibrating", "progress": progress})
                if elapsed >= cal_duration:
                    calibrating = False
                    baseline = random.randint(1780, 1940)
                    window = [baseline] * 20
                    self.status_received.emit({"status": "ready", "baseline": baseline})
                self.msleep(100)
                continue

            tonic = 28.0 * math.sin(t * 0.35) + 12.0 * math.sin(t * 0.11)
            noise = random.gauss(0, 14)
            spike = 0.0
            if self.spike_energy > 0.01:
                spike = 620.0 * self.spike_energy
                self.spike_energy *= 0.94
            else:
                self.spike_energy = 0.0

            raw_val = int(max(0, min(4095, baseline + tonic + noise + spike)))
            window.pop(0)
            window.append(raw_val)
            filtered_val = int(sum(window) / len(window))

            self.data_received.emit({
                "raw": raw_val,
                "filtered": filtered_val,
                "baseline": baseline,
            })

            t += 0.04
            self.msleep(40)

        self.running = False

    def stop(self):
        self.running = False
        self.wait(1000)
