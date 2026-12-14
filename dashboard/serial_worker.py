import json
import serial
from PyQt5.QtCore import QThread, pyqtSignal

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
                self.serial_conn = None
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
        if not self.wait(1500):
            self.terminate()
            self.wait(500)
