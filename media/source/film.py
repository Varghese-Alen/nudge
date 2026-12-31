"""Joins the shots, adds the closing words and writes the film.   python film.py <frame folder> <light|dark> <folder with the Inter ttf files> <out.mp4>"""
import glob
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

src, theme, fonts, out = sys.argv[1:5]
BG = dict(light=(0xF2, 0xEA, 0xDC), dark=(0x10, 0x12, 0x11))[theme]
INK = dict(light=((0x10, 0x12, 0x11), (0x5F, 0x56, 0x49)), dark=((0xE7, 0xD4, 0xBB), (0x9A, 0x8C, 0x74)))[theme]
ORDER, MIX = ('ride', 'near', 'dial', 'now', 'turn', 'group', 'end'), 14
W, H = 1920, 1080
to_lin = lambda c: np.where(c <= .04045, c/12.92, ((c + .055)/1.055)**2.4)
to_srgb = lambda c: np.where(c <= .0031308, c*12.92, 1.055*np.clip(c, 1e-9, None)**(1/2.4) - .055)
ease = lambda x: (lambda q: q*q*(3 - 2*q))(min(max(x, 0.), 1.))


def words(text, font, size, xy):
    m = Image.new('L', (W, H), 0)
    ImageDraw.Draw(m).text(xy, text, 255, ImageFont.truetype(os.path.join(fonts, font), size), anchor='ls')
    return np.asarray(m, float)[..., None]/255


A = words('Nudge', 'InterDisplay-Bold.ttf', 168, (946, 560))
B = words('Look less. Ride more.', 'Inter-Medium.ttf', 50, (956, 652))
D = words('Map data © OpenStreetMap contributors', 'Inter-Medium.ttf', 26, (956, 1000))


def frame(shot, i):
    if shot == 'end':
        i0, i = i, min(i, 84)                      # Nudge stands still from here on
    im = Image.open('%s/%s_%04d.png' % (src, shot, i))
    if shot != 'end':
        return np.asarray(im.convert('RGB'), float)
    a = np.asarray(im.convert('RGBA'), float)/255
    al = np.clip((a[..., 3:] - .012)/.988, 0, 1)
    y = to_srgb(to_lin(a[..., :3])*al + to_lin(np.array(BG)/255)*(1 - al))*255
    for m, c, t in ((A, INK[0], ease((i0 - 44)/16)), (B, INK[1], ease((i0 - 58)/16)), (D, INK[1], ease((i0 - 58)/16))):
        y = y*(1 - m*t) + np.array(c)*m*t
    return y


count = {s: len(glob.glob('%s/%s_*.png' % (src, s))) for s in ORDER}
print(count)
count['end'] = 108
p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', '24', '-i', '-', '-an',
                      '-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p', '-c:v', 'libx264', '-profile:v', 'high', '-crf', '19', '-preset', 'slow',
                      '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-movflags', '+faststart', '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:v', '+bitexact', out], stdin=subprocess.PIPE)
total = 0
for s in ORDER:
    for i in range(MIX if s == 'end' else 0, count[s]):
        y = frame(s, i)
        k = i - (count[s] - MIX)
        if s == 'group' and k >= 0:
            t = ease((k + 1)/(MIX + 1))
            y = y*(1 - t) + frame('end', k)*t
        p.stdin.write(np.clip(np.round(y), 0, 255).astype('uint8').tobytes())
        total += 1
p.stdin.close()
p.wait()
print(out, total, 'frames', round(total/24, 2), 's', os.path.getsize(out)//1000, 'KB')
