"""Builds the starter program of Nudge, the part that makes Nudge a USB drive for updates.
python starter.py <Adafruit_nRF52_Bootloader 0.11.0> <nrfx 7a4c9d9> <tinyusb 9775e76> <bin folder of arm-none-eabi-gcc>
The three folders are the unpacked downloads, see docs/UPDATE.md. Run "build.py board" first.
Makes firmware/out/board/starter.hex, and first.hex: everything a new board needs in one file."""
import pathlib
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

here = pathlib.Path(__file__).resolve().parent
boot, nrfx, tiny, tools = (pathlib.Path(a).resolve() for a in sys.argv[1:5])
work, out = boot.parent / 'nudge-build', here / 'out/board'
shutil.rmtree(work, ignore_errors=True)
(work / 'board').mkdir(parents=True)
for f in (here / 'board/starter/nudge_a').iterdir():
    shutil.copy(f, work / 'board')
shutil.copy(boot / 'src/boards/feather_nrf52840_express/pinconfig.c', work / 'board')

# One change to the starter. Nudge's watchdog restarts it when the software hangs. If USB is in at that moment, become a drive. Without a computer on the other end the starter gives up after 3 s and starts Nudge as usual.
main = (boot / 'src/main.c').read_text(encoding='utf-8')
old = '  bool const uf2_dfu         = (gpregret == DFU_MAGIC_UF2_RESET);\n'
assert main.count(old) == 1
main = main.replace(old, '''  bool const dog = NRF_POWER->RESETREAS & POWER_RESETREAS_DOG_Msk;
  if (dog) NRF_POWER->RESETREAS = POWER_RESETREAS_DOG_Msk;  // writing 1 clears it, or the next restart would see it too
  bool const bitten = dog && (NRF_POWER->USBREGSTATUS & POWER_USBREGSTATUS_VBUSDETECT_Msk);
  bool const uf2_dfu         = (gpregret == DFU_MAGIC_UF2_RESET) || bitten;
''')
(work / 'main.c').write_text(main, encoding='utf-8')

SDK11, SDK, SOFT = boot / 'lib/sdk11/components', boot / 'lib/sdk/components', boot / 'lib/softdevice'
S140 = SOFT / 's140_nrf52_7.3.0'
USB = tiny / 'src'
sources = [work / 'main.c', work / 'board/pinconfig.c', nrfx / 'mdk/gcc_startup_nrf52840.S', nrfx / 'mdk/system_nrf52840.c']
sources += [nrfx / 'drivers/src' / f for f in ('nrfx_power.c', 'nrfx_nvmc.c')]
sources += [boot / 'src' / f for f in 'dfu_ble_svc.c dfu_init.c flash_nrf5x.c screen.c images.c boards/boards.c usb/msc_uf2.c usb/usb.c usb/usb_desc.c usb/uf2/ghostfat.c'.split()]
sources += [SDK11 / 'libraries/bootloader_dfu' / f for f in 'bootloader.c bootloader_settings.c bootloader_util.c dfu_transport_serial.c dfu_transport_ble.c dfu_single_bank.c'.split()]
sources += [SDK11 / f for f in 'ble/ble_services/ble_dfu/ble_dfu.c ble/ble_services/ble_dis/ble_dis.c drivers_nrf/pstorage/pstorage_raw.c'.split()]
sources += [SDK / 'libraries' / f for f in 'timer/app_timer.c scheduler/app_scheduler.c util/app_error.c util/app_util_platform.c crc16/crc16.c hci/hci_mem_pool.c hci/hci_slip.c hci/hci_transport.c util/nrf_assert.c'.split()]
sources += [USB / f for f in 'portable/nordic/nrf5x/dcd_nrf5x.c common/tusb_fifo.c device/usbd.c device/usbd_control.c class/cdc/cdc_device.c class/msc/msc_device.c tusb.c'.split()]
include = [work / 'board', boot / 'src', boot / 'src/boards', boot / 'src/cmsis/include', boot / 'src/usb', USB, nrfx, nrfx / 'mdk', nrfx / 'hal', nrfx / 'drivers/include', nrfx / 'drivers/src']
include += [SDK11 / f for f in 'libraries/bootloader_dfu libraries/bootloader_dfu/hci_transport drivers_nrf/pstorage ble/common ble/ble_services/ble_dfu ble/ble_services/ble_dis'.split()]
include += [SDK / f for f in 'libraries/timer libraries/scheduler libraries/crc16 libraries/util libraries/hci/config libraries/hci libraries/uart drivers_nrf/delay'.split()]
include += [SOFT / 'mbr/headers', S140 / 's140_nrf52_7.3.0_API/include']
define = '''SOFTDEVICE_PRESENT CONFIG_GPIO_AS_PINRESET __START=main __STARTUP_CLEAR_BSS NRF52840_XXAA S140 DFU_APP_DATA_RESERVED=40960
UF2_VERSION="0.11.0-nudge" BLEDIS_FW_VERSION="0.11.0-nudge" MK_BOOTLOADER_VERSION=2816 NDEBUG'''.split()
cpu = '-mthumb -mcpu=cortex-m4 -mfloat-abi=hard -mfpu=fpv4-sp-d16'.split()
flags = cpu + '-Os -ffunction-sections -fdata-sections -fsingle-precision-constant -fno-strict-aliasing -fno-builtin -fshort-enums -Wall -Wextra -Werror -Wundef -Wshadow -Wno-unused-parameter -Wno-expansion-to-defined -Wno-array-bounds'.split()
flags += ['-D' + d for d in define] + ['-I' + str(i) for i in include] + [f'-fmacro-prefix-map={p}={n}' for p, n in ((boot, 'starter'), (tiny, 'tinyusb'), (nrfx, 'nrfx'), (work, 'nudge'))]
gcc = str(tools / 'arm-none-eabi-gcc')


def one(i_f):
    i, f = i_f
    o = work / f'{i}.o'
    return o, subprocess.run([gcc, *flags, '-c', str(f), '-o', str(o)], capture_output=True, text=True)


with ThreadPoolExecutor(4) as pool:
    done = list(pool.map(one, enumerate(sources)))
bad = [r.stderr for _, r in done if r.returncode]
if bad:
    sys.exit('\n'.join(b[:1500] for b in bad))
elf = work / 'starter.elf'
subprocess.run([gcc, *cpu, '-Os', *(str(o) for o, _ in done), '-Wl,--gc-sections', '-Wl,--print-memory-usage', f'-Wl,--script={boot / "linker/nrf52840.ld"}',
                '-L' + str(boot / 'linker'), '-L' + str(nrfx / 'mdk'), '-nostartfiles', '--specs=nosys.specs', '--specs=nano.specs', f'-Wl,-Map={work / "starter.map"}', '-o', str(elf)], check=True)
out.mkdir(parents=True, exist_ok=True)
subprocess.run([str(tools / 'arm-none-eabi-objcopy'), '-Oihex', str(elf), str(out / 'starter.hex')], check=True)


def read(path):
    """a hex file as {address: byte}"""
    mem, base = {}, 0
    for line in path.read_text().split():
        b = bytes.fromhex(line[1:])
        assert line[0] == ':' and sum(b) & 255 == 0 and len(b) == b[0] + 5, path
        if b[3] == 0:
            mem.update((base + b[1]*256 + b[2] + i, v) for i, v in enumerate(b[4:-1]))
        elif b[3] == 2:
            base = int.from_bytes(b[4:6], 'big') << 4
        elif b[3] == 4:
            base = int.from_bytes(b[4:6], 'big') << 16
    return mem


def write(mem, path):
    rec = lambda a, kind, d: ':' + (lambda b: b + bytes([-sum(b) & 255]))(bytes([len(d), a >> 8 & 255, a & 255, kind]) + d).hex().upper()
    lines, high, keys, i = [], None, sorted(mem), 0
    while i < len(keys):
        a, d = keys[i], bytearray()
        while i < len(keys) and keys[i] == a + len(d) and len(d) < 16 and keys[i] >> 16 == a >> 16:
            d.append(mem[keys[i]])
            i += 1
        if a >> 16 != high:
            high = a >> 16
            lines.append(rec(0, 4, high.to_bytes(2, 'big')))
        lines.append(rec(a, 0, bytes(d)))
    path.write_text('\n'.join(lines + [':00000001FF', '']))


# Everything in one file: Nordic's Bluetooth part, Nudge, the starter, and the mark that says "there is good software".
whole = {}
for part in (read(S140 / 's140_nrf52_7.3.0_softdevice.hex'), read(out / 'nudge.hex'), read(out / 'starter.hex'), dict(zip(range(0xFF000, 0xFF008), b'\x01\0\0\0\0\0\0\0'))):
    assert not whole.keys() & part.keys(), 'two parts want the same place'
    whole.update(part)
write(whole, out / 'first.hex')
assert read(out / 'first.hex') == whole
starts = [a for a in sorted(whole) if a - 1 not in whole]
print('first.hex:', ', '.join(f'{a:#x}' for a in starts))
