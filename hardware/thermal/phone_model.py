"""A normal phone on a handlebar stand, in the same sun, wind and air as Nudge, solved with the same code (sun_model.py).
The phone is a simple block, 72 x 150 x 8 mm: glass, screen, metal plate, battery with the board above it, back glass.
Heat and sunlight values: a low, a usual and a high guess, from published numbers and our own estimates. Nothing here is measured.
The wind numbers are the same as for the smaller Nudge, which is kind to the phone.
python phone_model.py <output json>"""
import json
import sys

import numpy as np

import sun_model as sm

W, L = 72, 150
e = [np.linspace(-W/2, W/2, 25), np.linspace(0, L, 51), np.array([0, .4, .8, 1.1, 2.3, 3.6, 4.9, 6.1, 6.4, 6.7, 7., 7.3, 7.6, 8.])]
X, Y, Z = [(q[1:] + q[:-1])/2 for q in e]
I = {n: sm.ID[n] for n in ('window', 'air', 'battery', 'board', 'chip', 'foil', 'glass')}
m = np.zeros((len(X), len(Y), len(Z)), int)
z = Z[None, None, :]
m[:] = np.select([z < .8, z < 1.1, z < 6.1, z < 6.4, z < 7.3], [I['window'], I['air'], I['battery'], I['foil'], I['glass']], I['window'])
m[:, (Y > 108)] = np.where((Z > 1.1) & (Z < 6.1), I['board'], m[:, (Y > 108)])      # upper part: board and cameras
m[(X < -30) | (X > 30)] = np.where((Z > 1.1) & (Z < 6.1), I['foil'], m[(X < -30) | (X > 30)])   # metal frame at the sides
m[np.ix_((X > -12) & (X < 12), (Y > 115) & (Y < 135), (Z > 3.6) & (Z < 6.1))] = I['chip']
sm.HOLDER = (-20, 45, 20, 105)   # the stand covers 22 % of the back
MATS = dict(foil=(120., 120., 2.2e6), glass=(3., 1., 2e6))


def run(weather, watt, takes, minutes=0, start=30, off=False, **change):
    look = dict(border=takes, screen=takes, case=.75, eps=.9)
    sm.LOOK['old'] = look        # leaves out the dial colour of Nudge
    w = dict(sm.WEATHER[weather], inside=0, **change)
    w['holder'] = True
    lit = 0 if off else .5       # half of the heat comes from the screen, half from the chips
    src = [dict(box=(-36, 0, 6.4, 36, 150, 7.3), watt=watt*lit), dict(box=(-12, 115, 3.6, 12, 135, 6.1), watt=watt*(1 - lit))]
    T, mm, info = sm.solve(e, m, w, look, src, mats=MATS, start=start, minutes=minutes)
    b, s, _, c = sm.look_at(mm, T)
    top = T[:, :, -1]
    r = dict(battery=round(b, 1), battery_middle=round(float(T[mm == I['battery']].mean()), 1), front=round(float(top.mean()), 1), chip=round(c, 1))
    if minutes:
        r['minutes_to'] = {str(t): next((round(q[0], 1) for q in info if q[1] >= t), None) for t in (45, 60)}
        r['rows'] = [[round(q[0], 1), round(q[1], 1)] for q in info[::3]]
    else:
        r['watts'] = [round(v, 2) for v in info['watts']]
    return r


if __name__ == '__main__':
    out = {}
    LEVEL = dict(low=(2.5, .70), usual=(4., .85), high=(6., .94))
    for weather in ('parked', 'traffic', 'riding'):
        for n, (watt, sun) in LEVEL.items():
            out[f'{weather}_{n}'] = run(weather, watt, sun)
        out[f'{weather}_dim'] = run(weather, 1.5, .85)
        out[f'{weather}_off'] = run(weather, .05, .85, off=True)
    out['traffic_usual_no_sun'] = run('traffic', 4., .85, sun=(0, 0, 0))
    out['parked_time'] = run('parked', 4., .85, minutes=30, start=35)
    out['traffic_time'] = run('traffic', 4., .85, minutes=30, start=35)
    # check: a phone on a car dashboard, sun through the windscreen, still air: 64 C at the front after 15 minutes was measured (Kang 2019), air not stated
    for air in (35, 40, 45, 50):
        out[f'car_{air}'] = run('parked', 4., .85, minutes=15, start=35, air=air, h=(5, 5, 4), sun=(650, 80, 0), sky=air + 5, road=air + 10)
    # check: the same phone in a cool car in the evening: 41 to 44 C was measured
    out['evening_car'] = run('parked', 4., .85, minutes=30, start=28, air=23, h=(5, 5, 4), sun=(0, 0, 0), sky=23, road=23)
    for k, v in out.items():
        print(k, {a: b for a, b in v.items() if a != 'rows'}, flush=True)
    C = float((np.array([0] + [dict(sm.MAT, **MATS)[n][2] for n in sm.ID])[m]*(np.diff(e[0])[:, None, None]*np.diff(e[1])[None, :, None]*np.diff(e[2])[None, None, :])).sum()*1e-9)
    print('heat store J/K', round(C))
    json.dump(out, open(sys.argv[1], 'w'), indent=1)
