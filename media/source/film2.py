"""Joins the shots of the second film, adds the few words and writes ad-events.json and ad-voice.json.   python film2.py <frame folder> <light|dark> <Inter ttf folder> <out.mp4>
With "still <shot> <frame> <out.png> [width]" in place of <out.mp4>: one picture."""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

src, theme, fonts, out = sys.argv[1:5]
FPS, MIX, W, H = 24, 14, 1920, 1080
BG = dict(light=(0xF2, 0xEA, 0xDC), dark=(0x10, 0x12, 0x11))[theme]
INK = dict(light=((0x10, 0x12, 0x11), (0x5F, 0x56, 0x49)), dark=((0xE7, 0xD4, 0xBB), (0x9A, 0x8C, 0x74)))[theme]
LEN = dict(open=96, click=96, ride=108, near=60, now=48, turn=96, reach=36, rdial=108, meet=84, scan=132, gmap=60, together=96, far=84, wait=168, group=96, end=134)
ORDER = tuple(LEN)
LATER = ('scan', 'gmap', 'together', 'far', 'wait', 'group')      # not built yet
to_lin = lambda c: np.where(c <= .04045, c/12.92, ((c + .055)/1.055)**2.4)
to_srgb = lambda c: np.where(c <= .0031308, c*12.92, 1.055*np.clip(c, 1e-9, None)**(1/2.4) - .055)
ease = lambda x: (lambda q: q*q*(3 - 2*q))(min(max(x, 0.), 1.))
START, t = {}, 0
for k in ORDER:
    START[k] = t - (MIX if k == 'end' else 0)
    t = START[k] + LEN[k]
TOTAL = t


def words(text, font, size, xy, anchor='ls'):
    m = Image.new('L', (W, H), 0)
    ImageDraw.Draw(m).text(xy, text, 255, ImageFont.truetype(os.path.join(fonts, font), size), anchor=anchor)
    return np.asarray(m, float)[..., None]/255


def tag():
    f = ImageFont.truetype(os.path.join(fonts, 'Inter-Medium.ttf'), 46)
    m = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(m)
    w = d.textlength('Coming later', f)
    d.rounded_rectangle((64, 60, 64 + w + 60, 60 + 84), 42, 255)
    a = Image.new('L', (W, H), 0)
    ImageDraw.Draw(a).text((94, 118), 'Coming later', 255, f, anchor='ls')
    return np.asarray(m, float)[..., None]/255, np.asarray(a, float)[..., None]/255


A = words('Nudge', 'InterDisplay-Bold.ttf', 168, (946, 560))
B = words('Look less. Ride more.', 'Inter-Medium.ttf', 50, (956, 652))
D = words('Map data © OpenStreetMap contributors', 'Inter-Medium.ttf', 26, (956, 1000))
PILL, TEXT = tag()


def frame(shot, i):
    i0 = i
    if shot == 'end':
        i = min(i, 84)                             # Nudge stands still from here on
    im = Image.open('%s/%s_%04d.png' % (src, shot, i))
    if im.size != (W, H):
        im = im.resize((W, H), Image.LANCZOS)
    if im.mode == 'RGBA':
        a = np.asarray(im, float)/255
        al = np.clip((a[..., 3:] - .012)/.988, 0, 1)
        y = to_srgb(to_lin(a[..., :3])*al + to_lin(np.array(BG)/255)*(1 - al))*255
    else:
        y = np.asarray(im.convert('RGB'), float)
    if shot == 'end':
        for m, c, t in ((A, INK[0], ease((i0 - 36)/16)), (B, INK[1], ease((i0 - 50)/16)), (D, INK[1], ease((i0 - 50)/16))):
            y = y*(1 - m*t) + np.array(c)*m*t
    if shot in LATER:
        y = y*(1 - PILL*.86) + np.array(BG)*PILL*.86
        y = y*(1 - TEXT) + np.array(INK[1] if theme == 'light' else INK[0])*TEXT
    return y


if out == 'still':
    shot, i, to = sys.argv[5], int(sys.argv[6]), sys.argv[7]
    im = Image.fromarray(np.clip(np.round(frame(shot, i)), 0, 255).astype('uint8'))
    w = int(sys.argv[8]) if len(sys.argv) > 8 else W
    im.resize((w, w*H//W), Image.LANCZOS).save(to)
    sys.exit()

at = lambda shot, f: round((START[shot] + f)/FPS, 2)
SAY = (('open', 8, 'This is Nudge. Your next turn, and nothing else.'), ('click', 6, 'Click it on, and put your phone away.'), ('ride', 84, 'It shows you where to go.'),
       ('reach', 4, 'Turn the dial for the map, or your trip.'), ('meet', 4, 'Soon, you can ride together. Scan once, and you are a group.'), ('far', 4, 'Someone far behind? You will see it.'),
       ('wait', 10, 'So you wait. And nobody gets lost.'), ('end', 36, 'Nudge. Look less. Ride more.'))
here = os.path.dirname(os.path.abspath(__file__))
json.dump(dict(end=at('end', MIX), click=[at('click', 58), at('rdial', 32), at('rdial', 64)], press=[], tap=[at('scan', f) for f in (44, 62, 80)], alert=[at('far', 0)], call=[], close=[], arrived=[],
               stop=[[at('meet', 0), at('scan', LEN['scan'])], [at('wait', 0), at('wait', LEN['wait'])]]), open(os.path.join(here, 'ad-events.json'), 'w', encoding='utf-8'))
json.dump([dict(start=at(s, f), text=x) for s, f, x in SAY], open(os.path.join(here, 'ad-voice.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
if out == 'times':
    print(TOTAL, round(TOTAL/FPS, 2), [(k, at(k, 0), round(LEN[k]/FPS, 2)) for k in ORDER], [(at(s, f), x) for s, f, x in SAY])
    sys.exit()
p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', '24', '-i', '-', '-an',
                      '-vf', 'scale=%s:-2:out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p' % (sys.argv[5] if len(sys.argv) > 5 else W), '-c:v', 'libx264', '-profile:v', 'high', '-crf', '16', '-preset', 'slow', '-tune', 'animation',
                      '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-movflags', '+faststart', '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:v', '+bitexact', out], stdin=subprocess.PIPE)
for s in ORDER:
    for i in range(MIX if s == 'end' else 0, LEN[s]):
        y = frame(s, i)
        k = i - (LEN[s] - MIX)
        if s == 'group' and k >= 0:
            t = ease((k + 1)/(MIX + 1))
            y = y*(1 - t) + frame('end', k)*t
        p.stdin.write(np.clip(np.round(y), 0, 255).astype('uint8').tobytes())
p.stdin.close()
p.wait()
print(out, TOTAL, 'frames', round(TOTAL/FPS, 2), 's', os.path.getsize(out)//1000, 'KB')
