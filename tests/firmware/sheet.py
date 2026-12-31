"""Puts the pictures from ScreensTest next to each other in screens.png. Usage: python sheet.py <folder>"""
import glob, struct, sys, zlib
fs = sorted(glob.glob(sys.argv[1] + '/*.pgm')); cols = 7; g = 14
rows = (len(fs) + cols - 1) // cols; W = cols * (240 + g) + g; H = rows * (400 + g) + g
im = [bytearray([110]) * W for _ in range(H)]
for i, f in enumerate(fs):
    d = open(f, 'rb').read()[-96000:]; X = g + i % cols * (240 + g); Y = g + i // cols * (400 + g)
    for y in range(400): im[Y + y][X:X + 240] = d[y * 240:y * 240 + 240]
c = lambda t, b: struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
open(sys.argv[1] + '/screens.png', 'wb').write(b'\x89PNG\r\n\x1a\n' + c(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 0, 0, 0, 0))
    + c(b'IDAT', zlib.compress(b''.join(b'\0' + bytes(r) for r in im))) + c(b'IEND', b''))
