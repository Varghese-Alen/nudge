"""The street of the film: houses, trees, lamps and small things. Plain shapes, no signs or names anywhere. Lengths in mm."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector as V
import common as C

TONE = dict(light=dict(glass='CBBFA8', frame='F7F1E6', door='94786F', door2='7D7763', awn='A98C86', awn2='EFE5D4', leaf='A79D74', leaf2='938A62', leaf3='B9AF88', metal='6E675B', pot='B08F78', slab='DDD0B9', dog='8D6F55', scooter='A3ABA0', bird='7C7566', bench='A68A6B', lamp='FBF6EC'),
            dark=dict(glass='30312B', frame='3A3A33', door='43302F', door2='3A3A2E', awn='523A3C', awn2='3C3A32', leaf='4A4B35', leaf2='3D3F2E', leaf3='58563E', metal='55524A', pot='4E4038', slab='2B2C28', dog='6A5442', scooter='4C534C', bird='6A675C', bench='54463A', lamp='F3DDB2'))
WIND = []                                          # things that move a little: (object, size, start)


def wind(f, fps=24):
    for o, k, p in WIND:
        t = f/fps
        o.rotation_euler.x = k*(math.sin(t*1.7 + p) + .4*math.sin(t*3.9 + 2*p))
        o.rotation_euler.y = k*.8*math.sin(t*1.3 + p*1.7)
        o.keyframe_insert('rotation_euler', frame=f)


class Street:
    def __init__(self, theme, paper):
        self.t = {**C.THEME[theme], **TONE[theme]}
        self.dark = theme == 'dark'
        self.paper = paper
        self.m = {}
        WIND.clear()

    def mat(self, k):
        if k not in self.m:
            self.m[k] = self.paper(self.t[k])
        return self.m[k]

    def lit(self):
        """a window with a lamp behind it, dark film only"""
        if 'lit' not in self.m:
            self.m['lit'] = self.paper('8A7452' if self.dark else self.t['glass'])
        return self.m['lit']

    def put(self, name, make, key, at, turn=0., k=1.):
        o = C.put(C.cached('st_' + name, make), self.mat(key) if isinstance(key, str) else key, name)
        o.location = V(at)*C.S
        o.rotation_euler.z = math.radians(turn)
        o.scale = (k, k, k)
        return o

    # -------------------------------------------------------- trees and plants
    def tree(self, x, y, k, seed):
        rng = np.random.default_rng(seed)
        h = 3300 + 900*rng.random()
        balls = []
        for i in range(8):
            a = 2.4*i + rng.random()
            r = 0 if i == 0 else 700
            balls.append((V((r*math.cos(a), r*math.sin(a), h + (rng.random() - .35)*1000)), 640 + 260*rng.random()))
        keys = ('leaf', 'leaf2', 'leaf3')

        def core():
            g = C.Geo()
            for c, r in balls:
                g.ball(c - V((0, 0, h)), r*.9)
            return g.mesh('crown', voxel=130, smooth=8)

        def leaves(part):
            q = np.random.default_rng(seed*7 + part)
            g = C.Geo()
            n = 0
            while n < 620:
                c, r = balls[int(q.integers(0, len(balls)))]
                d = V(q.normal(size=3)).normalized()
                p = c + d*r*(.93 + .16*q.random())
                if any((p - b).length < s*.86 for b, s in balls):
                    continue
                n += 1
                u = d.cross(V(q.normal(size=3))).normalized()
                w = (d*.75 + V(q.normal(size=3))*.35).normalized().cross(u).normalized()
                L, B = 125 + 70*q.random(), 48 + 22*q.random()
                b = p - V((0, 0, h))
                g.add([b - u*L, b + w*B - u*L*.1, b + u*L, b - w*B - u*L*.1], [(0, 1, 2, 3)])
            return g.mesh('leaves', angle=0)
        top = C.empty('crown', None, (x, y, h*k))
        top.scale = (k, k, k)
        base = keys[seed % 2]
        C.put(C.cached('core%d' % seed, core), self.mat(base), 'crown', top)
        for i in range(3):
            C.put(C.cached('leaves%d_%d' % (seed, i), lambda: leaves(i)), self.mat(keys[(seed + i) % 3]), 'leaves', top)
        top.rotation_euler.z = seed*1.7 + x

        def trunk():
            g = C.Geo().tube([(0, 0, 0), (0, 0, 260), (20, 0, h*.55), (0, 0, h)], [(150, 150), (100, 100), (82, 82), (56, 56)], 14, 'flat')
            g.tube([(12, 0, h*.55), (380, 90, h*.86)], [48, 26], 10).tube([(10, 0, h*.62), (-330, -160, h*.9)], [44, 24], 10)
            return g.mesh('trunk')
        self.put('trunk%d' % seed, trunk, 'bench' if not self.dark else 'metal', (x, y, 0), 0, k)
        WIND.append((top, .012, x*.001 + seed))

    def bush(self, x, y, k=1., seed=0, pot=False):
        def green():
            q = np.random.default_rng(seed + 50)
            g = C.Geo()
            for i in range(150):
                a, e = q.random()*6.28, q.random()*1.35
                d = V((math.cos(a)*math.cos(e), math.sin(a)*math.cos(e), math.sin(e)))
                s = d.cross(V((0, 0, 1))).normalized()
                L = 190 + 150*q.random()
                b = d*60
                g.add([b, b + d*L*.55 + s*34, b + d*L + V((0, 0, -40)), b + d*L*.55 - s*34], [(0, 1, 2, 3)])
            return g.mesh('bush', angle=0)
        z = 330*k if pot else 40
        o = self.put('bush%d' % seed, green, ('leaf2', 'leaf')[seed % 2], (x, y, z), 40*seed, k)
        WIND.append((o, .03, x*.002 + seed))
        if pot:
            self.put('pot', lambda: C.Geo().turned([(0, 0), (150, 0), (205, 330), (225, 330), (225, 380), (195, 380), (190, 340), (0, 340)], 32).mesh('pot'), 'pot', (x, y, 0), 0, k)

    # -------------------------------------------------------- houses
    def house(self, x, y, w, d, floors, face, seed):
        """the front stands at y; face says where it looks (-1 or 1 in y)"""
        rng = np.random.default_rng(seed)
        G = {}
        g = lambda k: G.setdefault(k, C.Geo())
        h = 3300 + 2900*(floors - 1)
        out = lambda a: y + face*a

        def bar(k, x0, x1, z0, z1, a, b):
            ya, yb = sorted((out(a), out(b)))
            g(k).box((x0, ya, z0), (x1, yb, z1))
        wall = ('wall', 'wall2')[seed % 2]
        ya, yb = sorted((y, y - face*d))
        C.Geo().box((x, ya, 0), (x + w, yb, h)).obj(self.mat(wall), 'house')
        bar('frame', x - 90, x + w + 90, h - 60, h + 120, -40, 190)           # eaves
        bar('slab', x, x + w, 0, 340, 0, 45)                                  # foot of the wall
        n = max(3, int(w//2300))
        shop = int(rng.integers(0, 3))
        door = int(rng.integers(0, n))
        for fl in range(floors):
            z0 = 2900*fl + (300 if fl else 0)
            for i in range(n):
                cx = x + w*(i + .5)/n
                if fl == 0 and i == door:
                    bar('frame', cx - 610, cx + 610, 0, 2480, 0, 60)
                    k = ('door', 'door2')[seed % 2]
                    bar(k, cx - 500, cx + 500, 0, 2350, 55, 80)
                    for q in (0, 1):
                        bar('frame', cx - 330, cx + 330, 260 + 980*q, 285 + 980*q, 78, 90)
                    bar('metal', cx + 350, cx + 400, 1000, 1180, 78, 125)
                    bar('slab', cx - 760, cx + 760, 0, 130, 0, 420)
                    continue
                big = fl == 0 and shop == 0
                ww, zz, hh = (820, 620, 1650) if big else (520, z0 + 950, 1450)
                lit = self.dark and rng.random() < .28
                bar('frame', cx - ww - 90, cx + ww + 90, zz - 90, zz + hh + 90, 0, 50)
                bar('lit' if lit else 'glass', cx - ww, cx + ww, zz, zz + hh, 45, 62)
                bar('frame', cx - 22, cx + 22, zz, zz + hh, 60, 78)
                bar('frame', cx - ww, cx + ww, zz + hh*.62 - 20, zz + hh*.62 + 20, 60, 78)
                bar('frame', cx - ww - 150, cx + ww + 150, zz - 150, zz - 80, 0, 170)
                if big:                                                        # striped awning
                    m = 8
                    for q in range(m):
                        a, b = cx - 1050 + 2100*q/m, cx - 1050 + 2100*(q + 1)/m
                        p = [(a, out(40), 2700), (b, out(40), 2700), (b, out(1150), 2300), (a, out(1150), 2300), (a, out(1150), 2130), (b, out(1150), 2130)]
                        g('awn' if q % 2 else 'awn2').add(p + [(u, v, t - 25) for u, v, t in p], [(0, 1, 2, 3), (3, 2, 5, 4), (7, 6, 9, 8), (8, 9, 10, 11)])
                elif fl and (i + seed + fl) % 3 == 0:                          # balcony
                    bar('slab', cx - 900, cx + 900, zz - 420, zz - 300, 0, 900)
                    for q in range(13):
                        u = cx - 870 + 145*q
                        bar('metal', u - 11, u + 11, zz - 300, zz + 480, 860, 882)
                    for zq in (zz - 260, zz + 480):
                        bar('metal', cx - 895, cx + 895, zq, zq + 34, 852, 890)
                    for u in (cx - 885, cx + 885):
                        bar('metal', u - 11, u + 11, zz + 480, zz + 514, 0, 880)
                    self.bush(cx + 420, out(700), .62, seed % 3 + 3)
                    self_z = [o for o, *_ in WIND][-1]
                    self_z.location.z = (zz - 200)*C.S
                elif not big and (i + seed) % 3 == 1:                          # shutters
                    for s in (-1, 1):
                        a, b = sorted((cx + s*(ww + 100), cx + s*(ww + 540)))
                        bar(('door', 'door2')[(seed + 1) % 2], a, b, zz - 40, zz + hh + 40, 0, 65)
                        for q in range(7):
                            bar(wall, a + 60, b - 60, zz + 90 + 190*q, zz + 110 + 190*q, 60, 72)
        for k, q in G.items():
            q.obj(self.lit() if k == 'lit' else self.mat(k), 'front_' + k, angle=20)

    # -------------------------------------------------------- small things
    def lamp(self, x, y, side):
        """street lamp, the arm reaches towards the road"""
        def pole():
            g = C.Geo().tube([(0, 0, 0), (0, 0, 420)], [70, 62], 16, 'flat')
            return g.tube(C.curve([(0, 0, 380), (0, 0, 4300), (0, 160, 4720), (0, 620, 4860), (0, 1100, 4860)], 8), C.lerp_r([46, 40, 36, 32, 28], 33), 12).tube([(0, 880, 4850), (0, 1420, 4850)], [(110, 46), (90, 34)], 16, side=(1, 0, 0)).mesh('pole')
        r = 0 if side < 0 else 180
        self.put('pole', pole, 'metal', (x, y, 0), r)
        if 'bulb' not in self.m:
            m = bpy.data.materials.new('bulb')
            m.use_nodes = True
            b = m.node_tree.nodes['Principled BSDF']
            b.inputs['Base Color'].default_value = b.inputs['Emission Color'].default_value = C.lin(self.t['lamp'])
            b.inputs['Emission Strength'].default_value = 1. if self.dark else .25
            self.m['bulb'] = m
        self.put('bulb', lambda: C.Geo().ball((0, 1160, 4818), (75, 190, 26)).mesh('bulb'), self.m['bulb'], (x, y, 0), r)

    def scooter(self, x, y, turn):
        """a parked scooter, no maker"""
        def body():
            g = C.Geo().tube([(-120, 0, 560), (120, 0, 600), (420, 0, 560)], [(120, 90), (150, 130), (110, 120)], 24, side=(0, 1, 0))
            g.tube([(380, 0, 420), (560, 0, 270), (900, 0, 270), (1010, 0, 420), (960, 0, 900)], [(130, 90), (150, 36), (150, 36), (170, 34), (140, 34)], 24, side=(0, 1, 0))
            g.tube([(975, 0, 880), (940, 0, 1010)], [(110, 70), (100, 60)], 20, side=(0, 1, 0))
            return g.ball((1110, 0, 470), (230, 75, 130)).mesh('scooter', voxel=14, smooth=5)

        def dark():
            g = C.Geo()
            for u in (0, 1190):
                for i in range(24):
                    a, b = 2*math.pi*i/24, 2*math.pi*(i + 1)/24
                    g.tube([(u + 185*math.cos(a), 0, 235 + 185*math.sin(a)), (u + 185*math.cos(b), 0, 235 + 185*math.sin(b))], 48, 12, 'flat')
            g.tube([(-130, 0, 705), (150, 0, 740), (440, 0, 715)], [(120, 40), (150, 46), (110, 36)], 20, side=(0, 1, 0))
            g.tube([(935, -330, 1050), (950, -120, 1030), (950, 120, 1030), (935, 330, 1050)], [20, 16, 16, 20], 12)
            return g.tube([(1190, 0, 235), (1050, 0, 560)], 32, 12).tube([(360, 160, 0), (420, 90, 280)], 13, 10).mesh('dark')

        def steel():
            g = C.Geo().tube([(0, 0, 175), (0, 0, 295)], 60, 16).tube([(1190, -58, 235), (1190, 58, 235)], 70, 16).tube([(0, -58, 235), (0, 58, 235)], 70, 16)
            for s in (-1, 1):
                g.tube(C.curve([(945, s*230, 1040), (930, s*270, 1200), (925, s*300, 1270)], 5), 7, 8).ball((925, s*310, 1300), (12, 62, 44))
            return g.ball((1048, 0, 960), (26, 62, 62)).mesh('steel')
        for n, f, k in (('sc_body', body, 'scooter'), ('sc_dark', dark, 'metal'), ('sc_steel', steel, 'frame')):
            self.put(n, f, k, (x, y, 0), turn)

    def dog(self, x, y, turn):
        """sits and watches the riders"""
        def body():
            g = C.Geo().tube([(-150, 0, 130), (-60, 0, 250), (60, 0, 420), (90, 0, 520)], [(120, 130), (115, 125), (92, 92), (66, 66)], 20)
            g.ball((125, 0, 600), (98, 84, 88)).tube([(170, 0, 580), (262, 0, 560)], [(56, 48), (36, 32)], 16)
            for s in (1, -1):
                g.tube([(75, s*62, 400), (110, s*66, 200), (112, s*66, 30), (150, s*66, 22)], [44, 34, 27, 28], 14)
                g.ball((-60, s*95, 130), (135, 60, 110)).tube([(-20, s*105, 34), (95, s*108, 26)], [34, 28], 12)
                g.tube([(92, s*62, 660), (70, s*104, 640), (78, s*116, 550)], [(26, 30), (34, 18), (20, 12)], 12)
            return g.tube(C.curve([(-230, 0, 70), (-340, 30, 60), (-400, 90, 110), (-400, 120, 190)], 5), C.lerp_r([34, 28, 20, 10], 16), 12).mesh('dog', voxel=9, smooth=5)
        self.put('dog', body, 'dog', (x, y, 0), turn)
        self.put('dogface', lambda: C.Geo().ball((268, 0, 572), (18, 20, 15)).ball((205, 34, 622), (9, 9, 11)).ball((205, -34, 622), (9, 9, 11)).mesh('df'), C.mat('1B1614', .5), (x, y, 0), turn)

    def bench(self, x, y, turn):
        def wood():
            g = C.Geo()
            for i in range(4):
                g.box((-800, -210 + 115*i, 430), (800, -115 + 115*i, 465))
            for i in range(3):
                g.box((-800, 262 + 14*i, 560 + 120*i), (800, 290 + 14*i, 650 + 120*i))
            return g.mesh('wood', bevel=8)
        self.put('bench', wood, 'bench', (x, y, 0), turn)
        self.put('legs', lambda: C.Geo().tube([(-640, -180, 0), (-640, -180, 430), (-640, 250, 430), (-640, 320, 900)], 20, 10).tube([(-640, 250, 430), (-640, 270, 0)], 20, 10).tube([(640, -180, 0), (640, -180, 430), (640, 250, 430), (640, 320, 900)], 20, 10).tube([(640, 250, 430), (640, 270, 0)], 20, 10).mesh('legs'), 'metal', (x, y, 0), turn)

    def birds(self, at, n, frames, step=(120, 10, 8), seed=1):
        """a few birds far up; wings beat"""
        rng = np.random.default_rng(seed)
        for i in range(n):
            e = C.empty('bird', None)
            C.put(C.cached('bird', lambda: C.Geo().tube([(-190, 0, 0), (-60, 0, 0), (110, 0, 14), (170, 0, 8)], [(30, 5), (38, 36), (28, 28), (7, 7)], 12).mesh('bird')), self.mat('bird'), 'bird', e)
            wings = []
            for s in (1, -1):
                w = C.put(C.cached('wing%d' % s, lambda: C.Geo().add([(70, 0, 0), (40, s*230, 0), (-40, s*440, 0), (-90, s*220, 0), (-80, 0, 0)], [(0, 1, 2, 3, 4)] if s > 0 else [(4, 3, 2, 1, 0)]).mesh('wing')), self.mat('bird'), 'wing', e)
                wings.append((s, w))
            p = V(at) + V((rng.normal()*1300, rng.normal()*1200, rng.normal()*420))
            ph = rng.random()*6
            for f in range(-1, frames + 2):
                e.location = (p + V(step)*f)*C.S
                e.rotation_euler = (0, -.05, math.atan2(step[1], step[0]))
                e.keyframe_insert('location', frame=f)
                e.keyframe_insert('rotation_euler', frame=f)
                a = .62*math.sin(f*.95 + ph) + .12
                for s, w in wings:
                    w.rotation_euler.x = s*a
                    w.keyframe_insert('rotation_euler', frame=f)

    def pavement(self, x0, x1, side, edge, depth=2300):
        """kerb stones and the joints of the paving"""
        g, k = C.Geo(), C.Geo()
        a, b = sorted((side*(edge - 20), side*(edge + 150)))
        x = x0
        while x < x1:
            k.box((x + 8, a, 0), (x + 992, b, 26))
            u, v = sorted((side*(edge + 150), side*(edge + depth)))
            g.add([(x - 9, u, 5), (x + 9, u, 5), (x + 9, v, 5), (x - 9, v, 5)], [(0, 1, 2, 3)])
            x += 1000
        for i in range(1, 3):
            q = side*(edge + 150 + (depth - 150)*i/2)
            g.add([(x0, q - 9, 5), (x1, q - 9, 5), (x1, q + 9, 5), (x0, q + 9, 5)], [(0, 1, 2, 3)])
        k.obj(self.mat('kerb'), 'kerb', angle=20)
        g.obj(self.mat('slab'), 'joints', angle=20)
