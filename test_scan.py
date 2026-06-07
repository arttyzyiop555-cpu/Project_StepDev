import asyncio
from bleak import BleakScanner

async def scan():
    found = []
    def cb(d, ad):
        name = d.name or (ad.local_name if ad else '')
        if name and ('WT901' in name.upper() or 'BWT' in name.upper() or '901' in name.upper()):
            found.append(f'{name} ({d.address})')
            rssi = ad.rssi if ad else '?'
            print(f'  FOUND: {name} ({d.address}) RSSI={rssi}')
    scanner = BleakScanner(detection_callback=cb)
    await scanner.start()
    print('Scanning BLE 10 seconds...')
    await asyncio.sleep(10)
    await scanner.stop()
    if not found:
        print('  No WT901 devices found')
    return found

loop = asyncio.new_event_loop()
result = loop.run_until_complete(scan())
print(f'Done: {len(result)} device(s)')
for r in result:
    print(f'  {r}')
loop.close()
