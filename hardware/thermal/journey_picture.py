"""The heat journey as bars, light and dark page. journey_picture.py <font folder> <output> (needs matplotlib and Pillow)"""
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
# battery in degrees, parked in full sun, 42 degree air: best and careful value, see ../docs/HEAT.md
STEPS = (('Plain black', 73, 73), ('Cream case, black front', 71, 71), ('Light border too', 67, 67), ('Heat glass, whiter paint', 59, 62))
AIR, LIMIT = 42, 60
for theme, paper, ink, bar in (('light', '#F2EADC', '#101211', '#8A3B4C'), ('dark', '#101211', '#E7D4BB', '#C0697B')):
    f = plt.figure(figsize=(16, 12), dpi=100, facecolor=paper)
    a = f.add_axes([.375, .2, .52, .58], facecolor=paper)
    for n, (name, lo, hi) in enumerate(STEPS):
        a.barh(-n, hi - AIR, .42, AIR, color=bar, alpha=.45, linewidth=0)
        a.barh(-n, lo - AIR, .42, AIR, color=bar, linewidth=0)
        a.text(AIR - .8, -n, name, ha='right', va='center', fontsize=25, color=ink)
        a.text(max(hi, LIMIT) + .7, -n, ('%d °C' % hi) if lo == hi else '%d to %d °C' % (lo, hi), ha='left', va='center', fontsize=25, color=ink, weight='semibold')
    a.plot([LIMIT, LIMIT], [-3.45, .45], color=ink, lw=2)
    a.text(LIMIT, .62, 'Battery limit 60', ha='center', fontsize=21, color=ink)
    a.set_xlim(AIR, 80)
    a.set_ylim(-3.6, .6)
    a.axis('off')
    f.text(.06, .885, 'Battery, parked in full sun', fontsize=32, color=ink, weight='semibold')
    f.text(.06, .085, 'Simulated, not measured. Bars start at the air, 42 °C. Pale part: careful value.', fontsize=20, color=ink)
    p = os.path.join(out, 'journey-%s.png' % theme)
    f.savefig(p, facecolor=paper)
    plt.close(f)
    Image.open(p).convert('RGB').save(p[:-3] + 'webp', quality=90, method=6)
    os.remove(p)
