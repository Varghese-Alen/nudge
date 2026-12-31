"""Second opinion from Ansys Fluent on the heat model: same mesh, same walls, simple materials that both programs treat alike.
python fluent_check.py write <placed STL folder> <work folder> <A2|B2>     writes mesh, journal and our own answer
python fluent_check.py compare <work folder> <A2|B2>"""
import json
import os
import re
import sys

import numpy as np

import heat_model as hm

hm.EPS = 0.                                   # fixed wind numbers that already include radiation
hm.MAT.update(battery=(5., 5.), board=(10., 10.))
HC = dict(A2=dict(air=25, h=(10.5, 9.5), sun=0, soak=0, power='charge200'), B2=dict(air=42, h=(13., 11.5), sun=950, soak=.9, power='ride'))


def write(stl, out, c):
    src = hm.SOURCES[HC[c]['power']]
    hm.CASES[c] = HC[c]
    e, m0 = hm.model(stl, (50, 95, 50))
    T, m, info = hm.solve(e, m0, c, src)
    mine = hm.report(e, m, T, src)
    for s in src:
        mine[s['name']] = None
    json.dump({k: v for k, v in mine.items() if v is not None}, open(os.path.join(out, c + '_ours.json'), 'w'), indent=1)
    X, Y, Z = [(q[1:] + q[:-1])/2 for q in e]
    zone = m.astype(int)                      # one Fluent zone per material, plus one per heat source
    names = {i: n for n, i in hm.ID.items()}
    watts = {}
    for k, s in enumerate(src):
        b = s['box']
        ix = np.ix_((X > b[0]) & (X < b[3]), (Y > b[1]) & (Y < b[4]), (Z > b[2]) & (Z < b[5]))
        mats = np.unique(m[ix])
        zone[ix] = 20 + k
        names[20 + k] = 'heat%d' % k
        assert len(mats) == 1
        watts[20 + k] = (s['watt'], list(hm.ID)[mats[0] - 1])
    used = [int(z) for z in np.unique(zone) if z]
    ix = np.full(zone.shape, -1)
    first, n = {}, 0
    for z in used:
        q = np.nonzero(zone == z)
        ix[q] = np.arange(n, n + len(q[0]))
        first[z] = (n, n + len(q[0]))
        n += len(q[0])
    ns = [len(q) for q in e]
    node = lambda i, j, k: i*ns[1]*ns[2] + j*ns[2] + k
    G = np.array(np.meshgrid(*e, indexing='ij')).reshape(3, -1).T
    faces = {}
    for a in range(3):
        pad = [(0, 0)]*3
        pad[a] = (1, 1)
        zi, ci = np.pad(zone, pad), np.pad(ix, pad, constant_values=-1)
        lo = [slice(None)]*3
        hi = [slice(None)]*3
        lo[a], hi[a] = slice(None, -1), slice(1, None)
        z0, z1, c0, c1 = zi[tuple(lo)], zi[tuple(hi)], ci[tuple(lo)], ci[tuple(hi)]
        i, j, k = np.nonzero((z0 > 0) | (z1 > 0))
        A = [(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)] if a == 0 else [(0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 0, 0)] if a == 1 else [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
        nd = np.stack([node(i + p, j + q, k + r) for p, q, r in A], 1)        # normal along +axis, from the low cell to the high cell
        za, zb, ca, cb = z0[i, j, k], z1[i, j, k], c0[i, j, k], c1[i, j, k]
        for u in np.unique(np.stack([za, zb], 1), axis=0):
            w = (za == u[0]) & (zb == u[1])
            f, p, q = nd[w], ca[w], cb[w]
            u = [int(v) for v in u]
            if u[0] and u[1]:
                key = ('in', u[0]) if u[0] == u[1] else ('pair',) + tuple(sorted(u))
            else:
                key = ('front',) if a == 2 and not u[1] else ('rest',)
            faces.setdefault(key, []).append((f, p, q))
    keep = np.zeros(len(G), bool)
    for v in faces.values():
        for f, p, q in v:
            keep[f.ravel()] = True
    new = np.cumsum(keep)                     # 1-based node numbers
    P = G[keep]
    nf = sum(len(f) for v in faces.values() for f, p, q in v)
    with open(os.path.join(out, c + '.msh'), 'w') as h:
        h.write('(2 3)\n(10 (0 1 %x 0 3))\n(12 (0 1 %x 0))\n(13 (0 1 %x 0))\n(10 (1 1 %x 1 3)(\n' % (len(P), n, nf, len(P)))
        np.savetxt(h, P, '%.7g')
        h.write('))\n')
        lab = ''
        for z in used:
            h.write('(12 (%x %x %x 11 4))\n' % (z + 1, first[z][0] + 1, first[z][1]))      # 11 hex = solid
            lab += '(45 (%d solid %s)())\n' % (z + 1, names[z])
        at, fid = 1, 100
        for key, v in faces.items():
            f = np.concatenate([q[0] for q in v])
            c0 = np.concatenate([q[1] for q in v]) + 1
            c1 = np.concatenate([q[2] for q in v]) + 1
            flip = c0 == 0
            f[flip] = f[flip][:, ::-1]
            c0[flip], c1[flip] = c1[flip], 0
            kind = 2 if key[0] == 'in' else 3
            h.write('(13 (%x %x %x %x 4)(\n' % (fid, at, at + len(f) - 1, kind))
            np.savetxt(h, np.c_[new[f][:, ::-1], c0, c1], '%x')               # Fluent wants the normal to point into the first cell
            h.write('))\n')
            nm = '_'.join([key[0]] + [names[t] for t in key[1:]])
            lab += '(45 (%d %s %s)())\n' % (fid, 'interior' if kind == 2 else 'wall', nm)
            at += len(f)
            fid += 1
        h.write(lab)
    H = HC[c]
    front = H['air'] + H['sun']*H['soak']/H['h'][0]
    vol = {z: (np.diff(e[0])[:, None, None]*np.diff(e[1])[None, :, None]*np.diff(e[2])[None, None, :]*(zone == z)).sum()*1e-9 for z in watts}
    mat = {names[z]: (watts[z][1] if z in watts else names[z]) for z in used}
    J = dict(case=c, mats={k: hm.MAT[k][0] for k in set(mat.values())}, zones=mat, heat={names[z]: float(watts[z][0]/vol[z]) for z in watts},
             front=(H['h'][0], front + 273.15), rest=(H['h'][1], H['air'] + 273.15), start=H['air'] + 283.15)
    open(os.path.join(out, c + '.py'), 'w').write('J = ' + repr(J) + '\n' + JOURNAL)
    print(c, 'cells', n, 'faces', nf, mine, info)


JOURNAL = '''
import json
try:
    S = solver.settings
except NameError:
    S = settings
S.file.read_case(file_name=J['case'] + '.msh')
S.mesh.scale(x_scale=.001, y_scale=.001, z_scale=.001)
S.setup.models.energy.enabled = True
S.setup.models.viscous.model = 'laminar'
M = S.setup.materials.solid
for n, k in J['mats'].items():
    M.create(n + '_m')
    M[n + '_m'].thermal_conductivity.value = k
Z = S.setup.cell_zone_conditions.solid
for z, m in J['zones'].items():
    Z[z].general.material = m + '_m'
for z, w in J['heat'].items():
    Z[z].sources.enable = True
    Z[z].sources.terms['energy'] = [{'option': 'value', 'value': w}]
W = S.setup.boundary_conditions.wall
for w in list(W):                             # Fluent splits a wall by the part behind it: front, front:008 ...
    n = w.split(':')[0]
    if n in ('front', 'rest'):
        h, t = J[n]
        W[w].thermal.thermal_condition = 'Convection'
        W[w].thermal.heat_transfer_coeff.value = h
        W[w].thermal.free_stream_temp.value = t
OUT = [w for w in W if w.split(':')[0] in ('front', 'rest')]
S.solution.initialization.defaults['temperature'] = J['start']
S.solution.initialization.standard_initialize()
S.solution.monitor.residual.equations['energy'].absolute_criteria = 1e-13
S.solution.run_calculation.iterate(iter_count=400)
R = S.results.report.volume_integrals
z = list(J['zones'])
for n in z:
    R.maximum(cell_zones=[n], cell_function='temperature', write_to_file=True, file_name=J['case'] + '_max_' + n + '.txt')
S.results.report.fluxes.heat_transfer(zones=OUT, write_to_file=True, file_name=J['case'] + '_flux.txt')
S.file.write_case_data(file_name=J['case'] + '.cas.h5')
print('NUDGE DONE')
solver.exit()
'''


if __name__ == '__main__':
    if sys.argv[1] == 'write':
        write(*sys.argv[2:5])
