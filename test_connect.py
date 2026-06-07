import asyncio
import struct
import sys

TARGETS = {
    'left': ('C4:E8:42:92:B1:15', 'WT901BLE68'),
    'right': ('C8:E5:35:6D:27:A5', 'WT901BLE68'),
}

async def try_connect(address, name):
    from bleak import BleakClient
    print(f'\n=== Connecting to {name} ({address}) ===')
    client = BleakClient(address, timeout=15.0)
    try:
        await client.connect()
        print(f'  Connected: {client.is_connected}')
    except Exception as e:
        print(f'  Connect failed: {e}')
        return

    try:
        await client.get_services()
    except:
        pass

    notify_chars = []
    write_chars = []
    for svc in client.services:
        print(f'  Service: {svc.uuid}')
        for ch in svc.characteristics:
            props = ','.join(ch.properties)
            print(f'    Char: {ch.uuid} [{props}]')
            if 'notify' in ch.properties or 'indicate' in ch.properties:
                notify_chars.append(ch.uuid)
            if 'write' in ch.properties or 'write-without-response' in ch.properties:
                write_chars.append(ch.uuid)

    print(f'  Notify chars: {notify_chars}')
    print(f'  Write chars: {write_chars}')

    data_received = asyncio.Future()

    def handler(sender, data):
        raw = bytes(data)
        hex_str = ' '.join(f'{b:02X}' for b in raw[:30])
        print(f'  NOTIFY [{len(raw)}]: {hex_str}')
        if not data_received.done():
            data_received.set_result(True)

    for uuid in notify_chars:
        try:
            await client.start_notify(uuid, handler)
            print(f'  Subscribed: {uuid}')
        except Exception as e:
            print(f'  Subscribe failed {uuid}: {e}')

    # Try activation commands
    cmds = [
        bytearray([0xFF, 0xAA, 0x01, 0x00]),
        bytearray([0xFF, 0xAA, 0x04, 0x00]),
        bytearray([0xFF, 0xAA, 0x69, 0x88, 0xB5]),
        bytearray([0xFF, 0xAA, 0x00, 0x00]),
    ]
    for uuid in write_chars:
        print(f'  Sending cmds to {uuid}...')
        for cmd in cmds:
            try:
                await client.write_gatt_char(uuid, cmd)
                await asyncio.sleep(0.15)
                print(f'    Sent: {cmd.hex()}')
            except Exception as e:
                print(f'    Fail: {cmd.hex()} - {e}')

    print('  Waiting 5 seconds for data...')
    try:
        await asyncio.wait_for(data_received, timeout=5)
        print('  Data received via notification!')
    except asyncio.TimeoutError:
        print('  No notification data. Trying poll...')
        # Poll fallback
        for i in range(10):
            try:
                if notify_chars:
                    data = await client.read_gatt_char(notify_chars[0])
                    if data and len(data) > 0:
                        hex_str = ' '.join(f'{b:02X}' for b in data[:30])
                        print(f'  POLL[{i}]: {hex_str}')
                        break
            except:
                pass
            await asyncio.sleep(0.3)

    await client.disconnect()
    print(f'  Disconnected')

async def main():
    # Try connecting to first device
    addr = sys.argv[1] if len(sys.argv) > 1 else TARGETS['left'][0]
    name = TARGETS['left'][1]
    await try_connect(addr, name)

loop = asyncio.new_event_loop()
loop.run_until_complete(main())
loop.close()
