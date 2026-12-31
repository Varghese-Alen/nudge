"""Heat pictures from the saved results. python pictures.py <folder with A2.npz ...> (needs matplotlib)"""
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager

plt.rcParams.update({'font.family': 'Segoe UI', 'font.size': 11, 'text.color': '#101211', 'axes.labelcolor': '#101211', 'svg.fonttype': 'path'})
here = os.path.dirname(os.path.abspath(__file__))
CASES = [('A2', 'Charging, 25 °C room', 'board', 4.6, 22.4), ('B1', 'Riding in full sun, 42 °C', 'screen', 10.4, 50), ('B2', 'Parked in full sun, 42 °C, plain black front', 'screen', 10.4, 50), ('B3', 'Parked in full sun, 42 °C, heat blocking glass', 'screen', 10.4, 50)]
for c, title, what, z, y in CASES:
    d = np.load(os.path.join(sys.argv[1], c + '.npz'))
    X, Y, Z = d['x'], d['y'], d['z']
    T = np.ma.masked_where(d['m'] == 0, d['T'])
    k, j = np.searchsorted(Z, z) - 1, np.searchsorted(Y, y) - 1
    f, (a, b) = plt.subplots(1, 2, figsize=(9, 6.6), width_ratios=[1, 1.15], facecolor='#F2EADC')
    lo, hi = float(T.min()), float(T.max())
    im = a.pcolormesh(X, Y, T[:, :, k].T, cmap='inferno', vmin=lo, vmax=hi, rasterized=True)
    a.set_title('Seen from the front, through the ' + what, fontsize=11, loc='left')
    b.pcolormesh(X, Z, T[:, j, :].T, cmap='inferno', vmin=lo, vmax=hi, rasterized=True)
    b.set_title('Cut across at %g mm from the bottom, front on top' % y, fontsize=11, loc='left')
    for q in (a, b):
        q.set_aspect('equal')
        q.set_facecolor('#F2EADC')
        q.set_xlabel('mm')
        for s in q.spines.values():
            s.set_visible(False)
        q.tick_params(length=3)
    cb = f.colorbar(im, ax=b, orientation='horizontal', pad=.32, shrink=.9)
    cb.set_label('°C')
    cb.outline.set_visible(False)
    f.suptitle(title, x=.055, ha='left', fontsize=18, fontweight='semibold')
    f.tight_layout()
    f.savefig(os.path.join(here, 'results', c + '.png'), dpi=150, metadata={'Software': None})
    plt.close(f)
