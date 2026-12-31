"""Heat and board pictures for the website, light and dark. web_picture.py <heat results> <board pictures> <font folder> <output> (needs matplotlib and Pillow)"""
import glob
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from PIL import Image

res, brd, fonts, out = sys.argv[1:5]
for f in glob.glob(os.path.join(fonts, '**', 'Inter-*.ttf'), recursive=True):
    font_manager.fontManager.addfont(f)
plt.rcParams['font.family'] = 'Inter'
CASES = (('black_parked', 'Plain black'), ('dark2_parked', 'Dark'), ('light2_parked', 'Light'))
D = [np.load(os.path.join(res, c + '.npz')) for c, _ in CASES]
for theme, paper, ink in (('light', '#F2EADC', '#101211'), ('dark', '#101211', '#E7D4BB')):
    f = plt.figure(figsize=(16, 12), dpi=100, facecolor=paper)
    for n, (d, (_, name)) in enumerate(zip(D, CASES)):
        a = f.add_axes([.055 + .26*n, .2, .24, .62])
        k = np.searchsorted(d['z'], 10.4) - 1
        im = a.pcolormesh(d['x'], d['y'], np.ma.masked_where(d['m'] == 0, d['T'])[:, :, k].T, cmap='inferno', vmin=30, vmax=82, rasterized=True)
        a.set_aspect('equal')
        a.axis('off')
        a.text(0, 99, name, ha='center', fontsize=23, color=ink, weight='semibold')
        a.text(0, -8, 'Battery %.0f °C' % d['T'][d['m'] == 5].max(), ha='center', fontsize=21, color=ink)
    c = f.colorbar(im, cax=f.add_axes([.865, .25, .022, .52]))
    c.outline.set_visible(False)
    c.set_ticks([40, 50, 60, 70, 80])
    c.ax.set_yticklabels(['40', '50', '60', '70', '80 °C'])
    c.ax.tick_params(length=0, labelsize=22, colors=ink, pad=8)
    p = os.path.join(brd, 'heat-%s.png' % theme)
    f.savefig(p, facecolor=paper)
    plt.close(f)
    Image.open(p).convert('RGB').save(os.path.join(out, 'heat-%s.webp' % theme), quality=90, method=6)
    if not os.path.exists(os.path.join(brd, 'b_top.png')):               # only the heat pictures
        continue
    im = Image.new('RGB', (1600, 1200), paper)
    two = []
    for side in ('top', 'bottom'):
        b = Image.open(os.path.join(brd, 'b_%s.png' % side)).convert('RGBA')
        b.putalpha(b.getchannel('A').point(lambda v: 255*(v > 250)))         # no hard shadow
        b = b.crop(b.getbbox())
        two.append(b.resize((round(b.width*760/b.height), 760), Image.LANCZOS))
    x = (1600 - two[0].width - two[1].width - 110)//2
    for b in two:
        im.paste(b, (x, 220), b)
        x += b.width + 110
    im.save(os.path.join(out, 'board-%s.webp' % theme), quality=88, method=6)
