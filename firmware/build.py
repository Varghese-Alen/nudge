"""Builds the software of Nudge.   python build.py board|desk [arduino-cli]
board: the real Nudge board, makes nudge.uf2 (for updates over USB) and nudge.hex. desk: the XIAO desk test, makes nudge.hex.
Needs arduino-cli with "Seeed nRF52 Boards" 1.1.13 and "Adafruit GFX Library". The files land in firmware/out/<board or desk>."""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

here = pathlib.Path(__file__).resolve().parent
kind = sys.argv[1]
assert kind in ('board', 'desk'), __doc__
cli = sys.argv[2:] or ['arduino-cli']
work = pathlib.Path(os.environ.get('NUDGE_WORK', tempfile.gettempdir())) / ('nudge-' + kind)      # the board tools fail on spaces
assert ' ' not in str(work), 'set NUDGE_WORK to a folder without spaces'
for old in ('nudge', 'board'):                                  # the build folder stays: the next build is quicker
    shutil.rmtree(work / old, ignore_errors=True)
shutil.copytree(here / 'nudge', work / 'nudge')
shutil.copytree(here / 'board', work / 'board')
data = json.loads(subprocess.run(cli + ['config', 'dump', '--format', 'json'], check=True, capture_output=True, text=True).stdout)
data = pathlib.Path(data.get('config', data)['directories']['data'])
# the program would otherwise hold the names of folders on this computer
names = ' '.join(f'-fmacro-prefix-map={a}={b}' for d, b in ((data, 'tools'), (work, 'nudge')) for a in {str(d), d.as_posix()})
extra = [x for c in ('c', 'cpp') for x in ('--build-property', f'compiler.{c}.extra_flags={names}')]
if kind == 'board':
    for p in ('build.variant=nudge_a', 'build.variant.path=' + (work / 'board/nudge_a').as_posix(), 'build.usb_product="Nudge"', 'build.usb_manufacturer="Nudge"'):
        extra += ['--build-property', p]
subprocess.run(cli + ['compile', '-b', 'Seeeduino:nrf52:xiaonRF52840', *extra, '--build-path', str(work / 'build'), str(work / 'nudge')], check=True)
out = here / 'out' / kind
out.mkdir(parents=True, exist_ok=True)
hexfile = work / 'build/nudge.ino.hex'
shutil.copy(hexfile, out / 'nudge.hex')
if kind == 'board':
    tool = next(data.glob('packages/Seeeduino/hardware/nrf52/*/tools/uf2conv/uf2conv.py'))
    subprocess.run([sys.executable, '-W', 'ignore', str(tool), '-f', '0xADA52840', '-c', '-o', str(out / 'nudge.uf2'), str(hexfile)], check=True)
    # If the cable is pulled halfway, the starter must not start half a program. So the file first wipes the start of the old
    # program and writes the start of the new one last: without a start, Nudge stays a drive and the copy can be tried again.
    data = (out / 'nudge.uf2').read_bytes()
    blocks = [data[i:i + 512] for i in range(0, len(data), 512)]
    address = lambda b: int.from_bytes(b[12:16], 'little')
    page = [b for b in blocks if address(b) < 0x28000]
    assert address(page[0]) == 0x27000 and page == blocks[:16]
    blocks = [page[0][:32] + b'\xff' * 256 + page[0][288:]] + blocks[16:] + page
    (out / 'nudge.uf2').write_bytes(b''.join(b[:20] + i.to_bytes(4, 'little') + len(blocks).to_bytes(4, 'little') + b[28:] for i, b in enumerate(blocks)))
print('made', *(f'{f.name} {f.stat().st_size}' for f in sorted(out.iterdir())))
