"""Nudge in the sun: how much the colours change the heat. Same case, parts and grid as heat_model.py, with what that one leaves out:
a colour for every area, sun on the sides, sun taken up in the screen, a hot road, a cooler sky, the holder, and heating up over time.
python sun_model.py <STEP-placed STL folder> <names, or all> <output folder> [--coarse]"""
import json
import os
import sys
import time

import numpy as np

import heat_model as hm

SIG = hm.SIG
# conductivity along (x, y) and through (z) in W/mK, and heat store in J/m3K
MAT = dict(air=(.035, .035, 1.2e3), plastic=(.2, .2, 1.6e6), window=(1., 1., 2.1e6), glass=(1., 1., 2.1e6), battery=(20., .8, 1.87e6), board=(20., .35, 1.9e6),
           chip=(5., 5., 1.9e6), pad=(3., 3., 2e6), foil=(150., 150., 2.4e6), graphite=(700., 8., 1.5e6), lowair=(.028, .028, 1.2e3), wax=(.2, .2, 1.6e6), sheet=(280., .07, 1.6e6))   # sheet: 0.1 mm graphite of 700 W/mK glued to the back plus 0.1 mm of air, in one 0.25 mm block
ID = {n: i + 1 for i, n in enumerate(MAT)}
assert all(ID[n] == i for n, i in hm.ID.items())
PICTURE = (-20.2, 28.4, 15.08, 87.2)  # the part of the screen that shows something
FRAME = (-20.9, 27.7, 20.9, 87.9)     # black area with the same border left and right
HOLDER = (-18, 24, 18, 71)            # 36 % of the back, holder of the first design
ROUND = (0, 48, 18)                   # the real round holder covers 21 %

# the weather: air C, wind on the front, the sides and the back in W/m2K, sun in W/m2 on the front, the sides and the back, sky and road in C
WEATHER = {
    'old': dict(air=42, h=(6, 5, 5), sun=(950, 0, 0), sky=42, road=42, holder=False, inside=0),
    'parked': dict(air=42, h=(9, 7, 4), sun=(1000, 150, 50), sky=32, road=55, holder=True, inside=.6),
    'parked45': dict(air=45, h=(9, 7, 4), sun=(1000, 150, 50), sky=35, road=65, holder=True, inside=.6),
    'riding': dict(air=42, h=(35, 25, 22), sun=(1000, 150, 50), sky=32, road=60, holder=True, inside=.6),
    'traffic': dict(air=45, h=(21, 16, 14), sun=(1000, 150, 50), sky=35, road=65, holder=True, inside=.6),
    'room': dict(air=25, h=(5, 4, 4), sun=(0, 0, 0), sky=25, road=25, holder=False, inside=0),
    'hot room': dict(air=40, h=(5, 4, 4), sun=(0, 0, 0), sky=40, road=40, holder=False, inside=0),
    'shade': dict(air=42, h=(9, 7, 4), sun=(100, 40, 20), sky=42, road=48, holder=True, inside=.6),
}
# share of the sun taken up by the border, the screen and the case, and how well the case gives off heat
LOOK = {
    'old': dict(border=.55, screen=.55, case=0, eps=.9),
    'black': dict(border=.95, screen=.85, case=.40, eps=.9),
    'light': dict(border=.40, screen=.85, case=.40, eps=.9, even=.95),
    'white': dict(border=.30, screen=.85, case=.45, eps=.85, even=.95),
}


def outside(e, m, w, look):
    """what every outside face sees: (axis, side, faces, wind, sun taken up W/m2, emissivity, temperature it radiates to), and the sun taken up in the screen"""
    X, Y, Z = [(q[1:] + q[:-1])/2 for q in e]
    x, y = X[:, None], Y[None, :]
    box = lambda b: (x > b[0]) & (x < b[2]) & (y > b[1]) & (y < b[3])
    front = np.full((len(X), len(Y)), look['border'])
    if 'even' in look:
        front[box(FRAME)] = look['even']
    pic = box(PICTURE)
    front[pic] = look['screen']
    if look is not LOOK['old']:
        front[np.hypot(x, y - 14.6) < 7.5] = look['case']
    deep = np.where(pic, front*w['inside'], 0)*w['sun'][0]
    top = front*w['sun'][0] - deep
    held = np.hypot(x - ROUND[0], y - ROUND[1]) < ROUND[2] if w['holder'] == 'round' else box(HOLDER) if w['holder'] else np.zeros(front.shape, bool)
    back_h = np.where(held, 1.5, w['h'][2])
    back_sun = np.where(held, 0, look['case']*w['sun'][2])
    back_eps = np.where(held, .3, look['eps'])
    side = (w['sky'] + w['road'])/2
    out = []
    for a in range(3):
        for s in (0, 1):
            f = np.zeros(m.shape, bool)
            f[tuple(slice(-1, None) if s and i == a else slice(0, 1) if i == a else slice(None) for i in range(3))] = True
            lo, hi = [tuple(q if i == a else slice(None) for i in range(3)) for q in (slice(None, -1), slice(1, None))]
            if s:
                f[lo] |= m[hi] == 0
            else:
                f[hi] |= m[lo] == 0
            f &= m > 0
            if a == 2:
                v = (w['h'][0], top[..., None], .88, w['sky']) if s else (back_h[..., None], back_sun[..., None], back_eps[..., None], w['road'])
            else:
                v = (w['h'][1], look['case']*w['sun'][1], look['eps'], side)
            out.append((a, s, f) + v)
    return out, deep


def solve(e, m, w, look, src, mats=None, start=None, minutes=0, dt=20, log=None):
    """steady, or over time when minutes is given (start = first temperature or a field)"""
    M = dict(MAT, **(mats or {}))
    k1, k2, cap = [np.array([0] + [M[n][i] for n in ID]) for i in range(3)]
    d = [np.diff(q)*1e-3 for q in e]
    X, Y, Z = [(q[1:] + q[:-1])/2 for q in e]
    m = m.copy()
    q = np.zeros(m.shape)
    for s in src:
        b = s['box']
        ix = np.ix_((X > b[0]) & (X < b[3]), (Y > b[1]) & (Y < b[4]), (Z > b[2]) & (Z < b[5]))
        if s.get('solid'):
            m[ix] = ID[s['solid']]
        q[ix] += s['watt']/m[ix].size
    faces, deep = outside(e, m, w, look)
    area = [d[1][None, :, None]*d[2][None, None, :], d[0][:, None, None]*d[2][None, None, :], d[0][:, None, None]*d[1][None, :, None]]
    # sun that passes the window lands on the first screen cell under it
    g = m == ID['glass']
    last = g.shape[2] - 1 - np.argmax(g[:, :, ::-1], 2)
    i, j = np.nonzero((deep > 0) & g.any(2))
    q[i, j, last[i, j]] += (deep*area[2][..., 0])[i, j]
    live = m > 0
    cut = lambda a, s: tuple(s if n == a else slice(None) for n in range(3))
    LO, HI = [cut(a, slice(None, -1)) for a in range(3)], [cut(a, slice(1, None)) for a in range(3)]
    G, half = [], []
    for a in range(3):
        k = (k2 if a == 2 else k1)[m]
        sh = [1, 1, 1]
        sh[a] = -1
        r = np.where(k > 0, d[a].reshape(sh)/2/np.maximum(k, 1e-12), np.inf)
        half.append(r)
        G.append(np.where(live[LO[a]] & live[HI[a]], np.broadcast_to(area[a], m.shape)[LO[a]]/(r[LO[a]] + r[HI[a]]), 0))
    C = cap[m]*(d[0][:, None, None]*d[1][None, :, None]*d[2][None, None, :])
    inner = np.zeros(m.shape)
    for a in range(3):
        inner[LO[a]] += G[a]
        inner[HI[a]] += G[a]

    def step(T, old=None):
        D, R = inner.copy(), q.copy()
        for a, s, f, h, sun, eps, Tr in faces:
            hr = eps*SIG*((T + 273.15)**2 + (Tr + 273.15)**2)*(T + Tr + 546.3)
            u = np.where(f, area[a]/(half[a] + 1/(h + hr)), 0)
            D += u
            R += u*(h*w['air'] + hr*Tr + sun)/(h + hr)
        if old is not None:
            D += C/dt
            R += C/dt*old
        D[~live] = 1
        R[~live] = 0

        def A(t):
            y = D*t
            for a in range(3):
                y[LO[a]] -= G[a]*t[HI[a]]
                y[HI[a]] -= G[a]*t[LO[a]]
            return y
        t = np.where(live, T, 0)
        res = R - A(t)
        z = res/D
        p, rz, first = z.copy(), (res*z).sum(), np.abs(R).sum()
        for _ in range(4000):
            if np.abs(res).sum() < 1e-7*first:
                break
            v = A(p)
            al = rz/(p*v).sum()
            t += al*p
            res -= al*v
            z = res/D
            rn = (res*z).sum()
            p = z + rn/rz*p
            rz = rn
        else:
            raise RuntimeError('did not settle')
        return t

    def balance(T):
        """watts in and out, must be equal at the end of a steady case"""
        got, lost = q.sum(), 0
        for a, s, f, h, sun, eps, Tr in faces:
            hr = eps*SIG*((T + 273.15)**2 + (Tr + 273.15)**2)*(T + Tr + 546.3)
            u = area[a]/(half[a] + 1/(h + hr))
            got += (np.where(f, area[a], 0)*sun).sum()
            lost += np.where(f, u*(T - (h*w['air'] + hr*Tr + sun)/(h + hr)) + area[a]*sun, 0).sum()
        return float(got), float(lost)

    if minutes:
        T = np.where(live, start, 0.) if np.ndim(start) else np.where(live, float(start), 0.)
        rows = [(0,) + look_at(m, T)]
        for n in range(int(minutes*60/dt)):
            T = step(T, T)
            rows.append(((n + 1)*dt/60,) + look_at(m, T))
        return T, m, rows
    T = np.where(live, w['air'] + 15., 0)
    for n in range(12):
        t = step(T)
        big = np.abs(t - T).max()
        T = t
        if big < .02:
            break
    return T, m, dict(loops=n + 1, last_step=float(big), watts=balance(T))


def look_at(m, T):
    b, s = T[m == ID['battery']], T[m == ID['glass']]
    return float(b.max()), float(b.mean()), float(s.max()), float(T[m == ID['chip']].mean()) if (m == ID['chip']).any() else 0.


def main():
    n = (50, 95, 25) if '--coarse' in sys.argv else (50, 95, 50)
    folder, names, to = sys.argv[1:4]
    os.makedirs(to, exist_ok=True)
    plan = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sun_cases.json')))
    LOOK.update(plan['looks'])
    e, m0 = hm.model(folder, n)
    X, Y, Z = [(q[1:] + q[:-1])/2 for q in e]
    out, t0 = {}, time.time()
    for name, c in plan['cases'].items():
        if names != 'all' and name not in names.split(','):
            continue
        m = m0.copy()
        for b, old, new in c.get('swap', []):  # change a material inside a box, for ideas inside the case
            ix = np.ix_((X > b[0]) & (X < b[3]), (Y > b[1]) & (Y < b[4]), (Z > b[2]) & (Z < b[5]))
            m[ix] = np.where(m[ix] == ID[old], ID[new], m[ix])
        args = (e, m, dict(WEATHER[c['weather']], **c.get('change', {})), LOOK[c['look']], hm.SOURCES[c.get('power', 'ride')])
        mats = {k: tuple(v) for k, v in c.get('mats', {}).items()}
        if c.get('minutes'):
            T, mm, rows = solve(*args, mats=mats, start=c.get('start', 30), minutes=c['minutes'])
            out[name] = dict(rows=[[round(v, 2) for v in r] for r in rows])
            r = rows[-1][1:]
        else:
            T, mm, info = solve(*args, mats=mats)
            r = look_at(mm, T)
            out[name] = dict(battery=round(r[0], 1), battery_middle=round(r[1], 1), screen=round(r[2], 1), module=round(r[3], 1), **info)
        print(f'{name}: battery {r[0]:.1f}, screen {r[2]:.1f}, {time.time() - t0:.0f} s', flush=True)
        np.savez_compressed(os.path.join(to, name + '.npz'), T=T.astype('f4'), m=mm, x=e[0], y=e[1], z=e[2])
        json.dump(out, open(os.path.join(to, 'results-%s.json' % names.replace(',', '_')[:60]), 'w'), indent=1)


if __name__ == '__main__':
    main()
