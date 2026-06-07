import serial
import serial.tools.list_ports
import threading
import time
from dataclasses import dataclass
from data_parser import BWT901Parser

BAUD_RATES = [115200, 9600, 230400, 460800, 57600]

@dataclass
class SensorInfo:
    port: str
    name: str
    vid: str = ''
    pid: str = ''
    side: str = ''
    connected: bool = False

class SensorManager:
    def __init__(self, on_data=None):
        self.on_data = on_data
        self._sensors = {}
        self._threads = {}
        self._running = False

    @staticmethod
    def scan_ports():
        ports = []
        for p in serial.tools.list_ports.comports():
            ports.append(SensorInfo(
                port=p.device,
                name=p.description if p.description else p.device,
                vid=hex(p.vid) if p.vid else '',
                pid=hex(p.pid) if p.pid else '',
            ))
        return ports

    def connect(self, port: str, side: str, baudrate=115200):
        if port in self._sensors:
            return True, "Already connected"
        last_err = None
        rates_to_try = [baudrate] if baudrate else BAUD_RATES
        if baudrate and baudrate not in rates_to_try:
            rates_to_try = [baudrate] + [r for r in BAUD_RATES if r != baudrate]

        for br in rates_to_try:
            try:
                ser = serial.Serial(
                    port=port,
                    baudrate=br,
                    bytesize=serial.EIGHTBITS,
                    parity=serial.PARITY_NONE,
                    stopbits=serial.STOPBITS_ONE,
                    timeout=0.5,
                    write_timeout=0.5,
                )
                time.sleep(0.2)
                if ser.is_open:
                    parser = BWT901Parser()
                    self._sensors[port] = {
                        'serial': ser,
                        'parser': parser,
                        'side': side,
                        'baudrate': br,
                    }
                    return True, f"Connected at {br} baud"
            except Exception as e:
                last_err = e
                continue
        return False, f"Failed all baud rates: {last_err}"

    def disconnect(self, port: str):
        if port in self._sensors:
            try:
                self._sensors[port]['serial'].close()
            except:
                pass
            del self._sensors[port]
        if port in self._threads:
            try:
                self._threads[port].join(timeout=1)
            except:
                pass
            del self._threads[port]

    def disconnect_all(self):
        for port in list(self._sensors.keys()):
            self.disconnect(port)

    def start_streaming(self):
        self._running = True
        for port in self._sensors:
            if port not in self._threads or not self._threads[port].is_alive():
                t = threading.Thread(
                    target=self._read_loop,
                    args=(port,),
                    daemon=True
                )
                self._threads[port] = t
                t.start()

    def stop_streaming(self):
        self._running = False

    def _read_loop(self, port):
        sensor = self._sensors[port]
        ser = sensor['serial']
        parser = sensor['parser']
        side = sensor['side']

        while self._running:
            try:
                if ser.in_waiting > 0:
                    raw = ser.read(ser.in_waiting)
                    if raw:
                        parser.feed(raw)
                        packets = parser.get_packets()
                        for ptype, data in packets:
                            if self.on_data:
                                self.on_data(side, ptype, data)
                else:
                    time.sleep(0.01)
            except serial.SerialException as e:
                print(f"Serial error {port}: {e}")
                break
            except Exception as e:
                print(f"Error reading {port}: {e}")
                time.sleep(0.1)

    @property
    def connected_sensors(self):
        return list(self._sensors.keys())

    def get_baudrate(self, port):
        if port in self._sensors:
            return self._sensors[port].get('baudrate', '?')
        return '?'
