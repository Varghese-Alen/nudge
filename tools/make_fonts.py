"""Turns Inter into one-colour letters for the device. Needs Pillow.
Usage: python make_fonts.py <folder with Inter-Bold.ttf, Inter-Medium.ttf and InterDisplay-Bold.ttf> <output .h>"""
import sys
from PIL import Image, ImageDraw, ImageFont

# height in pixels, font file, space taken out between letters (share of the height)
SIZES = [(24, 'Inter-Bold.ttf', 0), (24, 'Inter-Medium.ttf', 0), (35, 'Inter-Bold.ttf', 0.012), (47, 'InterDisplay-Bold.ttf', 0.005),
         (70, 'InterDisplay-Bold.ttf', 0.012), (94, 'InterDisplay-Bold.ttf', 0.018)]
out = ['// Inter as one-colour letters. Made by tools/make_fonts.py; do not edit by hand.',
       '// Copyright (c) 2016 The Inter Project Authors (https://github.com/rsms/inter)',
       '// Licensed under the SIL Open Font License 1.1: docs/licences/Inter-OFL.txt', '#pragma once', '#include <Adafruit_GFX.h>', '']
for px, file, tight in SIZES:
    name = f'Inter{px}' + ('Medium' if 'Medium' in file else '')
    font = ImageFont.truetype(f'{sys.argv[1]}/{file}', px)
    data, glyphs = bytearray(), []
    for code in range(32, 127):
        im = Image.new('L', (px * 2, px * 2))
        ImageDraw.Draw(im).text((px // 2, px * 3 // 2), chr(code), 255, font=font, anchor='ls')
        im = im.point(lambda v: 255 if v >= 128 else 0)
        x0, y0, x1, y1 = im.getbbox() or (px // 2, px * 3 // 2, px // 2, px * 3 // 2)
        bits = ''.join('1' if im.getpixel((x, y)) else '0' for y in range(y0, y1) for x in range(x0, x1))
        bits += '0' * (-len(bits) % 8)
        step = round(font.getlength(chr(code)) - px * tight)
        g = (len(data), x1 - x0, y1 - y0, step, x0 - px // 2, y0 - px * 3 // 2)
        assert g[0] < 65536 and max(g[1:4]) < 256 and min(g[4:]) >= -128, (px, chr(code), g)
        glyphs.append(g)
        data += bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8))
    out.append(f'const uint8_t {name}Bits[] PROGMEM = {{')
    out += ['  ' + ','.join(f'0x{b:02X}' for b in data[i:i + 24]) + ',' for i in range(0, len(data), 24)]
    out.append(f'}};\nconst GFXglyph {name}Glyphs[] PROGMEM = {{')
    out += ['  {%d, %d, %d, %d, %d, %d},' % g for g in glyphs]
    out.append(f'}};\nconst GFXfont {name} PROGMEM = {{(uint8_t *){name}Bits, (GFXglyph *){name}Glyphs, 32, 126, {round(px * 1.21)}}};\n')
    print(px, 'pixels:', len(data), 'bytes')
open(sys.argv[2], 'w', newline='\n').write('\n'.join(out))
