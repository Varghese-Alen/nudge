"""Phone against Nudge as bars, light and dark page. phone_picture.py <font folder> <output> (needs matplotlib and Pillow)"""
import glob
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from PIL import Image

fonts, out = sys.argv[1:3]
for f in glob.glob(os.path.join(fonts, '**', 'Inter-*.ttf'), recursive=True):
    font_manager.fontManager.addfont(f)
plt.rcParams['font.family'] = 'Inter'
# hottest spot of the battery, slow traffic, full sun, 45 degree air: see results/phone.json and results/sun.json
STEPS = (('Phone on a stand, map on', 68, 81), ('Same phone, switched off', 65, 65), ('Nudge, map on', 57, 59))
AIR, LIMIT = 45, 60
for theme, paper, ink, bar in (('light', '#F2EADC', '#101211', '#8A3B4C'), ('dark', '#101211', '#E7D4BB', '#C0697B')):
    f = plt.figure(figsize=(16, 12), dpi=100, facecolor=paper)
    a = f.add_axes([.375, .2, .52, .58], facecolor=paper)
    for n, (name, lo, hi) in enumerate(STEPS):
        a.barh(-n, hi - AIR, .42, AIR, color=bar, alpha=.45, linewidth=0)
        a.barh(-n, lo - AIR, .42, AIR, color=bar, linewidth=0)
        a.text(AIR - .8, -n, name, ha='right', va='center', fontsize=25, color=ink)
        a.text(max(hi, LIMIT) + .7, -n, ('%d °C' % hi) if lo == hi else '%d to %d °C' % (lo, hi), ha='left', va='center', fontsize=25, color=ink, weight='semibold')
    a.plot([LIMIT, LIMIT], [-2.45, .45], color=ink, lw=2)
    a.text(LIMIT, .62, 'Battery limit 60', ha='center', fontsize=21, color=ink)
    a.set_xlim(AIR, 88)
    a.set_ylim(-2.6, .6)
    a.axis('off')
    f.text(.06, .885, 'Battery in slow traffic, full sun', fontsize=32, color=ink, weight='semibold')
    f.text(.06, .085, 'Simulated, not measured. Bars start at the air, 45 °C. Pale part: from low to high guess.', fontsize=20, color=ink)
    p = os.path.join(out, 'phone-heat-%s.png' % theme)
    f.savefig(p, facecolor=paper)
    plt.close(f)
    Image.open(p).convert('RGB').save(p[:-3] + 'webp', quality=90, method=6)
    os.remove(p)
