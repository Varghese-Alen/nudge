"""Puts the see-through renders on the exact page colour.   python finish.py <raw folder> <picture folder> [names]"""
import glob
import os
import subprocess
import sys

import numpy as np
from PIL import Image

BG = dict(light=(0xF2, 0xEA, 0xDC), dark=(0x10, 0x12, 0x11))
raw, out, names = sys.argv[1], sys.argv[2], sys.argv[3:]
to_lin = lambda c: np.where(c <= .04045, c/12.92, ((c + .055)/1.055)**2.4)
to_srgb = lambda c: np.where(c <= .0031308, c*12.92, 1.055*np.clip(c, 1e-9, None)**(1/2.4) - .055)


def small(im, bg, path, limit):
    """lossless, so the page colour stays exact. The object's own colours may move by a step or two (of 255) to make the file small"""
    a = np.asarray(im).astype(int)
    page = np.abs(a - bg).max(2) == 0
    tint = np.array(bg) - bg[1]
    for q in ((1, 1), (1, 2), (1, 4), (2, 4), (2, 5), (2, 6), (3, 6), (4, 8)):      # brightness, colour difference
        g = (a[..., 1:2] + q[0]//2)//q[0]*q[0]
        b = np.clip(g + np.round((a - a[..., 1:2] - tint)/q[1]).astype(int)*q[1] + tint, 0, 255)
        b[page] = bg
        Image.fromarray(b.astype('uint8')).save(path, lossless=True, quality=80, method=5)
        if os.path.getsize(path) < limit*1000:
            break
    return q, os.path.getsize(path)//1000


for f in sorted(glob.glob(glob.escape(raw) + '/*-*.png')):
    n = os.path.basename(f)[:-4]
    if names and n not in names and n.split('-')[0] not in names:
        continue
    w, h = Image.open(f).size
    d = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-pix_fmt', 'rgba64le', '-f', 'rawvideo', '-'], capture_output=True).stdout
    a = np.frombuffer(d, '<u2').reshape(h, w, 4)/65535.
    bg = to_lin(np.array(BG[n.split('-')[-1]])/255.)
    al = a[..., 3:]
    al = np.clip((al - .012)/(1 - .012), 0, 1)              # the shadow ends cleanly, the page colour stays exact
    if n.startswith('warning'):                             # nothing below the bicycle to throw a shadow on
        al = np.clip((al - .35)/.65, 0, 1)
    if n.split('-')[0] not in ('handlebar', 'holder'):         # shadows are gone before the picture ends
        e = np.minimum(np.minimum(np.arange(w), np.arange(w)[::-1])[None, :]/(w*.2), np.minimum(np.arange(h), np.arange(h)[::-1])[:, None]/(h*.14))
        e = np.clip(e, 0, 1)[..., None]
        al = np.where(al < .7, al*e*e*(3 - 2*e), al)
    y = to_srgb(to_lin(a[..., :3])*al + bg*(1 - al))*255
    y = np.clip(np.round(y), 0, 255).astype('uint8')
    im = Image.fromarray(y)
    im.save(os.path.join(out, n + '.png'), optimize=True)
    p = os.path.join(out, n + '.webp')
    paper = BG[n.split('-')[-1]]
    step = small(im, paper, p, 145 if n.startswith('hero') else 195)
    if n.startswith('hero'):
        c = im.resize((1200, 900), Image.LANCZOS)
        c.save(os.path.join(out, n.replace('hero', 'card') + '.png'), optimize=True)
        print('card', small(c, paper, os.path.join(out, n.replace('hero', 'card') + '.webp'), 78))
    m = np.abs(y.astype(int) - BG[n.split('-')[-1]]).max(2) > 14
    ys, xs = np.where(m)
    print(n, step, im.size, 'webp', os.path.getsize(p)//1000, 'KB', 'corner', y[4, 4], 'empty space % left right top bottom', [round(100*v, 1) for v in (xs.min()/w, 1 - xs.max()/w, ys.min()/h, 1 - ys.max()/h)])
