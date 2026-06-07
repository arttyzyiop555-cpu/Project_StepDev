import struct
from collections import deque
from enum import IntEnum

ACCEL_SCALE = 16.0 * 9.81 / 32768.0
GYRO_SCALE = 2000.0 / 32768.0
ANGLE_SCALE = 180.0 / 32768.0

class PacketType(IntEnum):
    TIME = 0x50
    ACCEL = 0x51
    GYRO = 0x52
    ANGLE = 0x53
    MAG = 0x54
    QUAT = 0x59
    COMBINED = 0x61  # WT901BLE68 combined accel+gyro+angle packet (20 bytes)

class SensorData:
    def __init__(self):
        self.accel = (0.0, 0.0, 0.0)
        self.gyro = (0.0, 0.0, 0.0)
        self.angle = (0.0, 0.0, 0.0)
        self.temperature = 0.0
        self.timestamp = 0

class BWT901Parser:
    HEADER = 0x55

    def __init__(self):
        self._buffer = bytearray()
        self._packets = deque()

    def feed(self, data: bytes):
        self._buffer.extend(data)
        while True:
            packet = self._try_extract()
            if packet is None:
                break
            self._packets.append(packet)

    def _try_extract(self):
        if len(self._buffer) < 2:
            return None
        if self._buffer[0] != self.HEADER:
            idx = self._buffer.find(self.HEADER, 1)
            if idx == -1:
                self._buffer.clear()
            else:
                self._buffer = self._buffer[idx:]
            return None

        ptype = self._buffer[1]
        if ptype not in (0x50, 0x51, 0x52, 0x53, 0x54, 0x59, 0x61):
            self._buffer = self._buffer[2:]
            return None
        pkt_len = {0x50: 11, 0x51: 11, 0x52: 11, 0x53: 11, 0x54: 11, 0x59: 13, 0x61: 20}.get(ptype, 11)

        if len(self._buffer) < pkt_len:
            return None

        raw = bytes(self._buffer[:pkt_len])
        self._buffer = self._buffer[pkt_len:]

        # Combined 0x61 packets have no checksum byte (BLE transport handles it)
        if ptype != 0x61 and not self._checksum_valid(raw):
            return None

        return self._parse(raw, ptype)

    def _checksum_valid(self, raw: bytes) -> bool:
        return sum(raw[:-1]) & 0xFF == raw[-1]

    def _parse(self, raw: bytes, ptype: int):
        data = SensorData()
        if ptype == PacketType.ACCEL:
            ax, ay, az, tl, th = struct.unpack_from('<hhhBB', raw, 2)
            data.accel = (ax * ACCEL_SCALE, ay * ACCEL_SCALE, az * ACCEL_SCALE)
            data.temperature = (th << 8 | tl) / 100.0
        elif ptype == PacketType.GYRO:
            wx, wy, wz, tl, th = struct.unpack_from('<hhhBB', raw, 2)
            data.gyro = (wx * GYRO_SCALE, wy * GYRO_SCALE, wz * GYRO_SCALE)
            data.temperature = (th << 8 | tl) / 100.0
        elif ptype == PacketType.ANGLE:
            rl, pt, yw, tl, th = struct.unpack_from('<hhhBB', raw, 2)
            data.angle = (rl * ANGLE_SCALE, pt * ANGLE_SCALE, yw * ANGLE_SCALE)
            data.temperature = (th << 8 | tl) / 100.0
        elif ptype == PacketType.COMBINED:
            ax, ay, az, wx, wy, wz, rl, pt, yw = struct.unpack_from('<hhhhhhhhh', raw, 2)
            data.accel = (ax * ACCEL_SCALE, ay * ACCEL_SCALE, az * ACCEL_SCALE)
            data.gyro = (wx * GYRO_SCALE, wy * GYRO_SCALE, wz * GYRO_SCALE)
            data.angle = (rl * ANGLE_SCALE, pt * ANGLE_SCALE, yw * ANGLE_SCALE)
            return (PacketType.ACCEL, data)  # return as ACCEL so downstream handles it
        return (ptype, data)

    def get_packets(self):
        packets = []
        while self._packets:
            packets.append(self._packets.popleft())
        return packets
