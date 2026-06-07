import asyncio
import subprocess
import threading
import time
from data_parser import BWT901Parser

KNOWN_SERVICES = [
    "0000FFE0-0000-1000-8000-00805F9B34FB",
    "0000FFF0-0000-1000-8000-00805F9B34FB",
]
KNOWN_CHARS = [
    "0000FFE1-0000-1000-8000-00805F9B34FB",
    "0000FFF1-0000-1000-8000-00805F9B34FB",
    "000036F6-0000-1000-8000-00805F9B34FB",
]

class BWT901BLE:
    def __init__(self, address, name='', on_data=None, debug_callback=None):
        self.address = address
        self.name = name
        self.on_data = on_data
        self.debug_cb = debug_callback
        self.parser = BWT901Parser()
        self._client = None
        self._running = False
        self._loop = None
        self._thread = None
        self._char_uuid = None
        self._log_skip = 0

    def log(self, msg):
        if self.debug_cb:
            self.debug_cb(msg)

    def connect(self):
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        future = asyncio.run_coroutine_threadsafe(self._connect_ble(), self._loop)
        try:
            ok, msg = future.result(timeout=25)
            return ok, msg
        except Exception as e:
            return False, f"Timeout: {e}"

    def _run_loop(self):
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    async def _connect_ble(self):
        try:
            from bleak import BleakClient
        except ImportError:
            return False, "bleak not installed"

        self.log(f"Connecting to {self.name} ({self.address})...")
        try:
            self._client = BleakClient(self.address, timeout=15.0)
            await self._client.connect()
            self.log(f"  ✅ BLE connected")
        except Exception as e:
            return False, f"Connect failed: {e}"

        self.log(f"  Discovering services...")
        try:
            await self._client.get_services()
        except:
            pass

        notify_chars = []
        write_chars = []
        for svc in self._client.services:
            self.log(f"    Service: {svc.uuid}")
            for ch in svc.characteristics:
                props = ",".join(ch.properties)
                self.log(f"      Char: {ch.uuid} [{props}]")
                if 'notify' in ch.properties or 'indicate' in ch.properties:
                    notify_chars.append(ch.uuid)
                if 'write' in ch.properties or 'write-without-response' in ch.properties:
                    write_chars.append(ch.uuid)

        if not notify_chars:
            return False, "No notify/indicate characteristic found"

        # Subscribe to ALL notify characteristics
        for uuid in notify_chars:
            self.log(f"  Subscribing to {uuid}...")
            try:
                await self._client.start_notify(uuid, self._notification_handler)
                self.log(f"    ✅ Subscribed to {uuid}")
            except Exception as e:
                self.log(f"    ❌ Failed: {e}")

        # Activate: try different command sets
        activate_sets = [
            # Set 1: Standard WIT Motion rate commands
            [bytearray([0xFF, 0xAA, 0x01, 0x00]),
             bytearray([0xFF, 0xAA, 0x04, 0x00])],
            # Set 2: With unlock first
            [bytearray([0xFF, 0xAA, 0x69, 0x88, 0xB5]),
             bytearray([0xFF, 0xAA, 0x01, 0x00])],
            # Set 3: Simple test
            [bytearray([0x01]),
             bytearray([0x00])],
            # Set 4: Longer rate + save
            [bytearray([0xFF, 0xAA, 0x05, 0x00]),
             bytearray([0xFF, 0xAA, 0x00, 0x00])],
        ]

        for uuid in write_chars:
            svc_uuid = None
            for svc in self._client.services:
                for ch in svc.characteristics:
                    if ch.uuid == uuid:
                        svc_uuid = svc.uuid
                        break
            # Skip device info service (0x1800)
            if svc_uuid and '1800' in svc_uuid:
                continue
            self.log(f"  Trying commands on {uuid}...")
            for cmd_set in activate_sets:
                all_ok = True
                for cmd in cmd_set:
                    try:
                        await self._client.write_gatt_char(uuid, cmd)
                        await asyncio.sleep(0.15)
                    except:
                        all_ok = False
                        break
                if all_ok:
                    hex_cmds = ' '.join(c.hex() for c in cmd_set)
                    self.log(f"    ✅ Set: {hex_cmds}")
                    await asyncio.sleep(0.5)
            await asyncio.sleep(0.3)

        self.log(f"  ⏳ Waiting 2 seconds for data...")
        await asyncio.sleep(2.0)

        self._running = True
        # Store the first notify char for polling fallback
        if notify_chars:
            self._char_uuid = notify_chars[0]
        self.log(f"  ⏳ Listening for data...")

        # Poll for data as fallback (some devices don't send notifications)
        asyncio.create_task(self._poll_for_data())
        return True, f"Connected, subscribed {len(notify_chars)} char(s)"

    async def _poll_for_data(self):
        await asyncio.sleep(3)
        for attempt in range(50):
            if not self._running or not self._client:
                break
            try:
                data = await self._client.read_gatt_char(self._char_uuid)
                if data and len(data) > 0:
                    self.log(f"  📥 POLL({len(data)}): {' '.join(f'{b:02X}' for b in data)}")
                    self._notification_handler(self._char_uuid, data)
            except:
                pass
            await asyncio.sleep(0.2)

    def _notification_handler(self, sender, data):
        raw = bytes(data)
        self._log_skip += 1

        if len(raw) > 0 and self._log_skip % 50 == 0:
            hex_str = ' '.join(f'{b:02X}' for b in raw[:20])
            self.log(f"  [{self.name}] {hex_str}")

        parsed = False
        self.parser.feed(raw)
        packets = self.parser.get_packets()
        for ptype, sensor_data in packets:
            parsed = True
            if ptype == 0x51 and self._log_skip % 20 == 0:
                a = sensor_data.accel
                self.log(f"  {self.name}: X={a[0]:.1f} Y={a[1]:.1f} Z={a[2]:.1f} m/s²")
            if self.on_data:
                self.on_data(self.name, ptype, sensor_data)

        if not parsed and len(raw) >= 8 and raw[0] == 0x55:
            import struct
            off = 2  # skip 0x55 0x61 header
            if off + 6 <= len(raw):
                try:
                    ax = struct.unpack_from('<h', raw, off)[0] / 32768.0 * 16 * 9.81
                    ay = struct.unpack_from('<h', raw, off + 2)[0] / 32768.0 * 16 * 9.81
                    az = struct.unpack_from('<h', raw, off + 4)[0] / 32768.0 * 16 * 9.81
                    if abs(ax) < 160 and abs(ay) < 160 and abs(az) < 320:
                        self.log(f"  ✅ RAW ACCEL: X={ax:.2f} Y={ay:.2f} Z={az:.2f}")
                        class RawData: pass
                        d = RawData()
                        d.accel = (ax, ay, az)
                        d.gyro = (0, 0, 0)
                        d.angle = (0, 0, 0)
                        d.temperature = 0
                        if self.on_data:
                            self.on_data(self.name, 0x51, d)
                except:
                    pass

    def disconnect(self):
        self._running = False
        if self._loop and self._client:
            future = asyncio.run_coroutine_threadsafe(self._disconnect_ble(), self._loop)
            try:
                future.result(timeout=5)
            except:
                pass
        if self._loop:
            self._loop.call_soon_threadsafe(self._loop.stop)

    async def _disconnect_ble(self):
        if self._client and self._client.is_connected:
            try:
                if self._char_uuid:
                    await self._client.stop_notify(self._char_uuid)
            except:
                pass
            try:
                await self._client.disconnect()
            except:
                pass

    def is_connected(self):
        return self._running and self._client and self._client.is_connected


def _ps(script):
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-Command', script],
                           capture_output=True, text=True, timeout=10)
        return r.stdout.strip()
    except:
        return ''


def get_paired_ble_devices():
    ps = '''
    $devices = Get-CimInstance -Namespace "root/WMI" -Class "MSBT_Device" -ErrorAction Stop
    foreach ($d in $devices) {
        $addr = "{0:X12}" -f $d.BluetoothAddress
        $mac = ($addr -replace '(..)',':$1').Substring(1)
        $name = $d.Name -replace '[|]',''
        Write-Output "$name|$mac|$($d.Connected)"
    }
    '''
    out = _ps(ps)
    devices = []
    for line in out.strip().split('\n'):
        line = line.strip()
        if '|' not in line:
            continue
        parts = line.split('|')
        if len(parts) >= 2 and parts[0] and parts[1]:
            name = parts[0]
            addr = parts[1]
            connected = parts[2] if len(parts) >= 3 else 'False'
            if any(k in name.upper() for k in ['WT901', 'WIT', 'BWT', '901', 'MOTION', 'BLE']):
                devices.append({'name': name, 'address': addr, 'connected': connected == 'True'})
    return devices


async def _scan_ble_async(timeout=8):
    try:
        from bleak import BleakScanner
    except ImportError:
        return {'error': 'bleak not installed'}

    found = {}
    def callback(d, ad):
        name = d.name or ad.local_name or ''
        if any(k in name.upper() for k in ['WT901', 'WIT', 'BWT', 'MOTION', '901', 'BLE']):
            found[d.address] = {'name': name, 'address': d.address, 'rssi': ad.rssi if ad else 0}
            found[d.address]['adv_name'] = ad.local_name or ''

    scanner = BleakScanner(detection_callback=callback)
    await scanner.start()
    await asyncio.sleep(timeout)
    await scanner.stop()

    return {'devices': list(found.values())}


def scan_ble_devices():
    loop = asyncio.new_event_loop()
    try:
        result = loop.run_until_complete(_scan_ble_async())
        return result
    finally:
        loop.close()


class AutoConnector:
    def __init__(self, on_sensor_data=None, debug_callback=None):
        self.on_sensor_data = on_sensor_data
        self.debug_cb = debug_callback
        self.connections = {}

    def log(self, msg):
        if self.debug_cb:
            self.debug_cb(msg)

    def scan_and_connect(self):
        result = {'left': None, 'right': None, 'error': '', 'devices': []}

        self.log("=== Auto Connect (BLE) ===")

        # Method 1: Scan BLE
        self.log("[1] Scanning BLE 8 seconds...")
        scan = scan_ble_devices()
        all_devices = scan.get('devices', [])
        if all_devices:
            self.log(f"  Found via BLE scan: {len(all_devices)}")
            for d in all_devices:
                self.log(f"    {d['name']} ({d['address']}) RSSI:{d.get('rssi','?')}")

        # Method 2: Check Windows paired list
        self.log("[2] Checking Windows paired devices...")
        paired = get_paired_ble_devices()
        if paired:
            self.log(f"  Found via Windows: {len(paired)}")
            for d in paired:
                self.log(f"    {d['name']} ({d['address']})")

        # Merge: prefer BLE scan addresses, add paired as fallback
        seen = set()
        merged = []
        # First add connected paired devices (most likely to work)
        for d in paired:
            if d.get('connected') and d['address'] not in seen:
                seen.add(d['address'])
                merged.append(d)
        # Then add BLE scan results
        for d in all_devices:
            if d['address'] not in seen:
                seen.add(d['address'])
                merged.append(d)
        # Then add non-connected paired devices
        for d in paired:
            if not d.get('connected') and d['address'] not in seen:
                seen.add(d['address'])
                merged.append(d)

        result['devices'] = merged

        if not merged:
            result['error'] = 'ไม่พบ WT901BLE68'
            self.log("  ❌ ไม่พบอุปกรณ์")
            self.log("  💡 เปิด WT901BLE68 (กดปุ่มค้าง 3 วิ)")
            self.log("  💡 เช็คว่า Bluetooth เปิดอยู่")
            return result

        # Connect
        self.log(f"\n[3] Connecting {len(merged)} device(s)...")
        connected = 0
        for i, d in enumerate(merged):
            side = 'left' if i == 0 else 'right'
            name = d.get('name') or d.get('adv_name', 'WT901')
            addr = d['address']

            self.log(f"\n  Connecting {side}: {name} ({addr})...")

            bt = BWT901BLE(
                addr, name,
                on_data=lambda s, pt, da, side=side: self._on_data(side, pt, da),
                debug_callback=lambda msg: self.log(f"    {msg}")
            )
            ok, msg = bt.connect()
            if ok:
                self.connections[addr] = bt
                result[side] = name
                connected += 1
                self.log(f"  ✅ {side} connected!")
            else:
                self.log(f"  ❌ {side}: {msg}")

        if connected == 0:
            result['error'] = 'เชื่อมต่อ BLE ไม่ได้'
            self.log("\n  💡 ลอง: ปิด WT901BLE แล้วเปิดใหม่")
            self.log("  💡 ลบ Bluetooth device > เพิ่มใหม่")
            self.log("  💡 แล้วกด Auto Connect อีกครั้ง")
        else:
            self.log(f"\n✅ Connected {connected} device(s)")

        return result

    def _on_data(self, side, ptype, data):
        if self.on_sensor_data:
            self.on_sensor_data(side, ptype, data)

    def disconnect_all(self):
        for bt in self.connections.values():
            try:
                bt.disconnect()
            except:
                pass
        self.connections.clear()
