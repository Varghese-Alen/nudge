"""Heat model of Nudge, made from the real print files of the case.
python heat_model.py <STEP-placed STL folder> <case|all> [--coarse | --fine]
Each case is solved here (finite volumes, conduction inside, air and radiation outside). fluent_check.py solves the same case in Ansys Fluent."""
import json
import os
import sys
import time

import numpy as np

SIG = 5.67e-8
# conductivity along the plate (x, y) and through it (z), W/mK
MAT = dict(air=(.035, .035), plastic=(.2, .2), window=(.2, .2), glass=(1., 1.), battery=(20., .8), board=(20., .35), chip=(5., 5.), pad=(3., 3.))
ID = {n: i + 1 for i, n in enumerate(MAT)}
CASES = {
    # air C, wind h on the front / back W/m2K, sun W/m2 on the front, share of the sun taken up, heat sources
    'A1 charge 300 mA, no pad, 25 C': dict(air=25, h=(5, 4), sun=0, soak=0, power='charge300'),
    'A2 charge 200 mA, no pad, 25 C': dict(air=25, h=(5, 4), sun=0, soak=0, power='charge200'),
    'A3 charge 200 mA, heat pad, 25 C': dict(air=25, h=(5, 4), sun=0, soak=0, power='charge200pad'),
    'A4 charge 200 mA, heat pad, 40 C': dict(air=40, h=(5, 4), sun=0, soak=0, power='charge200pad'),
    'A5 charge 200 mA, no pad, 40 C': dict(air=40, h=(5, 4), sun=0, soak=0, power='charge200'),
    'B1 riding in sun, black front, 42 C': dict(air=42, h=(28, 18), sun=950, soak=.9, power='ride'),
    'B2 stopped in sun, black front, 42 C': dict(air=42, h=(6, 5), sun=950, soak=.9, power='ride'),
    'B3 stopped in sun, heat blocking glass, 42 C': dict(air=42, h=(6, 5), sun=950, soak=.55, power='ride'),
}
SOURCES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sources.json')))
EPS = .9


def stl(path):
    b = open(path, 'rb').read()
    n = np.frombuffer(b, '<u4', 1, 80)[0]
    return np.frombuffer(b, np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]), n, 84)['v'].astype(float)


def fill(tri, X, Y, Z):
    """which cell centres are inside a closed mesh: count crossings along Z"""
    out = np.zeros((len(X), len(Y), len(Z)), bool)
    cross = [[[] for _ in Y] for _ in X]
    for a, b, c in tri:
        d = (b[1]-c[1])*(a[0]-c[0]) + (c[0]-b[0])*(a[1]-c[1])
        if abs(d) < 1e-9:
            continue
        i = np.nonzero((X >= min(a[0], b[0], c[0])) & (X <= max(a[0], b[0], c[0])))[0]
        j = np.nonzero((Y >= min(a[1], b[1], c[1])) & (Y <= max(a[1], b[1], c[1])))[0]
        if not len(i) or not len(j):
            continue
        x, y = np.meshgrid(X[i], Y[j], indexing='ij')
        u = ((b[1]-c[1])*(x-c[0]) + (c[0]-b[0])*(y-c[1]))/d
        v = ((c[1]-a[1])*(x-c[0]) + (a[0]-c[0])*(y-c[1]))/d
        w = 1 - u - v
        for p, q in zip(*np.nonzero((u >= 0) & (v >= 0) & (w >= 0))):
            cross[i[p]][j[q]].append(u[p, q]*a[2] + v[p, q]*b[2] + w[p, q]*c[2])
    for i in range(len(X)):
        for j in range(len(Y)):
            z = np.sort(cross[i][j])
            for k in range(0, len(z) - 1, 2):
                out[i, j] |= (Z > z[k]) & (Z < z[k + 1])
    return out


def model(folder, n):
    e = [np.linspace(a, b, m + 1) for a, b, m in zip((-25, 0, 0), (25, 95, 12.5), n)]
    # small odd shift keeps the rays off the mesh edges
    X, Y, Z = [(q[1:] + q[:-1])/2 for q in e]
    get = lambda name: fill(stl(os.path.join(folder, name + '.stl')), X + 1.3e-4, Y + 2.7e-4, Z + 1.1e-4)
    m = np.full((len(X), len(Y), len(Z)), ID['air'], np.uint8)
    x, y = np.abs(X)[:, None], np.abs(Y - 47.5)[None, :]
    corner = np.hypot(np.maximum(x - 17, 0), np.maximum(y - 39.5, 0)) > 8
    for part, mat in (('p01_tub', 'plastic'), ('p02_frame', 'plastic'), ('p04_dial', 'plastic'), ('p05_click_spring', 'plastic'), ('p06_usb_plug', 'plastic'), ('p03_window', 'window')):
        m[get(part)] = ID[mat]
    bx = lambda b: np.ix_((X > b[0]) & (X < b[3]), (Y > b[1]) & (Y < b[4]), (Z > b[2]) & (Z < b[5]))
    m[bx((-22.2, 26.4, 9.5, 20.62, 89.2, 11.15))] = ID['glass']
    m[bx((-22.2, 31.2, 2., 12.3, 84.2, 7.8))] = ID['battery']
    for b in ((-20.4, 3.2, 4.3, 21.4, 30.2, 4.9), (13.2, 30.2, 4.3, 21.4, 65, 4.9)):
        m[bx(b)] = ID['board']
    # tape between the window and the case counts as plastic
    tape = np.abs(Z - 11.375) < .2
    ledge = (x > 22.5) | (y > 45)
    q = m[:, :, tape]
    q[np.broadcast_to(ledge[..., None], q.shape) & (q == ID['air'])] = ID['plastic']
    m[:, :, tape] = q
    m[np.broadcast_to(corner[..., None], m.shape)] = 0
    return e, m


def solve(e, m, case, src):
    c = CASES[case]
    d = [np.diff(q)*1e-3 for q in e]
    kxy = np.array([0] + [v[0] for v in MAT.values()])
    kz = np.array([0] + [v[1] for v in MAT.values()])
    X, Y, Z = [(q[1:] + q[:-1])/2 for q in e]
    q = np.zeros(m.shape)
    m = m.copy()
    for s in src:
        b = s['box']
        ix = np.ix_((X > b[0]) & (X < b[3]), (Y > b[1]) & (Y < b[4]), (Z > b[2]) & (Z < b[5]))
        if s.get('solid'):
            m[ix] = ID[s['solid']]
        v = np.ones(m[ix].shape)
        if not v.size:
            raise RuntimeError('no cells in ' + s['name'])
        q[ix] += s['watt']*v/v.sum()
    # links between neighbour cells
    G, faces = [], []
    area = [d[1][None, :, None]*d[2][None, None, :], d[0][:, None, None]*d[2][None, None, :], d[0][:, None, None]*d[1][None, :, None]]
    for a in range(3):
        k = (kz if a == 2 else kxy)[m]
        sh = [1, 1, 1]
        sh[a] = -1
        r = np.where(k > 0, d[a].reshape(sh)/2/np.maximum(k, 1e-12), np.inf)
        lo = [slice(None)]*3
        hi = [slice(None)]*3
        lo[a], hi[a] = slice(None, -1), slice(1, None)
        g = area[a]*np.ones(m.shape)
        G.append(np.where((m[tuple(lo)] > 0) & (m[tuple(hi)] > 0), g[tuple(lo)]/(r[tuple(lo)] + r[tuple(hi)]), 0))
        # outside faces: (cells, area, half cell resistance)
        for side in (0, 1):
            nb = np.zeros(m.shape, bool)
            if side:
                nb[tuple(lo)] = m[tuple(hi)] > 0
            else:
                nb[tuple(hi)] = m[tuple(lo)] > 0
            out = (m > 0) & ~nb
            faces.append((a, side, out, g, r))
    # open space in front of the dial also counts as outside through its small air cells; the gap is thin, so this changes little
    T = np.full(m.shape, float(c['air']) + 10)
    live = m > 0
    ta = c['air'] + 273.15
    for it in range(8):
        D = np.zeros(m.shape)
        R = q.copy()
        for a, side, out, g, r in faces:
            h = c['h'][0] if (a == 2 and side) else c['h'][1]
            ts = T + 273.15
            hr = EPS*SIG*(ts**2 + ta**2)*(ts + ta)
            sun = c['sun']*c['soak'] if (a == 2 and side) else 0
            u = np.where(out, g/(r + 1/(h + hr)), 0)
            D += u
            R += u*c['air'] + np.where(out, sun*g*(1/(h + hr))/(r + 1/(h + hr)), 0)
        for a in range(3):
            lo = [slice(None)]*3
            hi = [slice(None)]*3
            lo[a], hi[a] = slice(None, -1), slice(1, None)
            D[tuple(lo)] += G[a]
            D[tuple(hi)] += G[a]
        D[~live] = 1

        def A(t):
            y = D*t
            for a in range(3):
                lo = [slice(None)]*3
                hi = [slice(None)]*3
                lo[a], hi[a] = slice(None, -1), slice(1, None)
                y[tuple(lo)] -= G[a]*t[tuple(hi)]
                y[tuple(hi)] -= G[a]*t[tuple(lo)]
            return np.where(live, y, 0)
        R = np.where(live, R, 0)
        t = np.where(live, T, 0)
        res = R - A(t)
        z = res/D
        p = z.copy()
        rz = (res*z).sum()
        start = np.abs(R).sum()
        for n in range(4000):
            w = A(p)
            al = rz/(p*w).sum()
            t += al*p
            res -= al*w
            if np.abs(res).sum() < 1e-7*start:
                break
            z = res/D
            rn = (res*z).sum()
            p = z + rn/rz*p
            rz = rn
        step = np.abs(t - T)[live].max()
        T = np.where(live, t, T)
        if step < .02:
            break
    lost = 0
    return T, m, dict(loops=it + 1, last_step=float(step))


def report(e, m, T, src):
    r = {'hottest anywhere': T[m > 0].max(), 'battery hottest': T[m == ID['battery']].max(), 'battery middle': T[m == ID['battery']].mean(),
         'screen hottest': T[m == ID['glass']].max(), 'window outside': T[:, :, -1][m[:, :, -1] > 0].max(), 'back outside': T[:, :, 0][m[:, :, 0] > 0].max()}
    X, Y, Z = [(q[1:] + q[:-1])/2 for q in e]
    for s in src:
        b = s['box']
        r[s['name']] = T[np.ix_((X > b[0]) & (X < b[3]), (Y > b[1]) & (Y < b[4]), (Z > b[2]) & (Z < b[5]))].mean() + s['watt']*s.get('junction', 0)
    return {k: round(float(v), 1) for k, v in r.items()}


if __name__ == '__main__':
    n = (50, 95, 25) if '--coarse' in sys.argv else (80, 152, 50) if '--fine' in sys.argv else (50, 95, 50)
    t0 = time.time()
    e, m = model(sys.argv[1], n)
    print('cells', int((m > 0).sum()), {k: int((m == i).sum()) for k, i in ID.items()}, '%.0f s' % (time.time() - t0), flush=True)
    todo = [c for c in CASES if sys.argv[2] == 'all' or c.split()[0] in sys.argv[2].split(',')]
    out = {}
    for c in todo:
        src = SOURCES[CASES[c]['power']]
        T, mm, info = solve(e, m, c, src)
        out[c] = report(e, mm, T, src)
        print(c, out[c], info, '%.0f s' % (time.time() - t0), flush=True)
        if '--save' in sys.argv:
            np.savez_compressed(os.path.join(sys.argv[sys.argv.index('--save') + 1], c.split()[0] + '.npz'), T=T.astype('f4'), m=mm, x=e[0], y=e[1], z=e[2])
