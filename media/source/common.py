"""Shared parts for the Nudge pictures and film: Nudge itself, a city bicycle and simple riders.
Lengths are written in mm. One Blender unit is 100 mm. Bicycle: X forward, Y left, Z up, origin on the road under the rear axle."""
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

S = .01
THEME = dict(light=dict(bg='F2EADC', road='E4D8C4', line='F7F1E6', kerb='D8CAB2', tree='B9AA88', tree2='A3936F', wall='E9DECB', wall2='DCCDB4', shade=.42),
             dark=dict(bg='101211', road='1E201D', line='4A463B', kerb='2A2B26', tree='3B3A30', tree2='4A4536', wall='1A1B17', wall2='24251F', shade=.75))
V = Vector


def lin(h):
    c = [int(h[i:i + 2], 16)/255 for i in (0, 2, 4)]
    return tuple(x/12.92 if x <= .04045 else ((x + .055)/1.055)**2.4 for x in c) + (1.,)


_m = {}


def mat(color, rough=.6, metal=0., coat=0.):
    k = (color, rough, metal, coat)
    if k not in _m:
        m = bpy.data.materials.new('m_%s_%g_%g' % (color, rough, metal))
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = lin(color)
        b.inputs['Roughness'].default_value = rough
        b.inputs['Metallic'].default_value = metal
        b.inputs['Coat Weight'].default_value = coat
        _m[k] = m
    return _m[k]


def ALMOND(): return mat('E7D4BB', .55)
def CHARCOAL(): return mat('26282A', .55)
def BLACK(): return mat('151615', .75)
def PLUM(): return mat('48252F', .42)
def GOLD(): return mat('857861', .5)
def STEEL(): return mat('B9B4AA', .32, .9)


# ---------------------------------------------------------------- shapes
class Geo:
    def __init__(self):
        self.v, self.f = [], []

    def add(self, v, f):
        n = len(self.v)
        self.v += [tuple(p) for p in v]
        self.f += [tuple(i + n for i in q) for q in f]
        return self

    def tube(self, pts, r, n=20, caps='round', side=None):
        """r: number, or one per point, or (a, b) per point with a along `side`"""
        P = [V(p) for p in pts]
        R = [r]*len(P) if not isinstance(r, (list, tuple)) else list(r)
        R = [(q, q) if not isinstance(q, (tuple, list)) else tuple(q) for q in R]
        T = [((P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()) for i in range(len(P))]
        if caps == 'round':
            for end in (0, -1):
                p, t, q = P[end], T[end]*(-1 if end == 0 else 1), R[end]
                h = min(q)
                add = [(p + t*h*math.sin(a), tuple(x*math.cos(a) for x in q)) for a in (.35, .7, 1.05, 1.35)]
                if end == 0:
                    P = [a[0] for a in add[::-1]] + P
                    R = [a[1] for a in add[::-1]] + R
                    T = [T[0]]*4 + T
                else:
                    P += [a[0] for a in add]
                    R += [a[1] for a in add]
                    T += [T[-1]]*4
        u = V(side) if side else (V((0, 1, 0)) if abs(T[0].y) < .9 else V((1, 0, 0)))
        v = []
        for p, t, q in zip(P, T, R):
            u = (u - t*u.dot(t)).normalized()
            w = t.cross(u)
            v += [p + u*(q[0]*math.cos(2*math.pi*k/n)) + w*(q[1]*math.sin(2*math.pi*k/n)) for k in range(n)]
        m = len(P)
        f = [(i*n + k, i*n + (k + 1) % n, (i + 1)*n + (k + 1) % n, (i + 1)*n + k) for i in range(m - 1) for k in range(n)]
        f += [tuple(range(n))[::-1], tuple((m - 1)*n + k for k in range(n))]
        return self.add(v, f)

    def turned(self, prof, n=96, c=(0, 0, 0), closed=False, a0=0., a1=None):
        """profile (radius, y) turned around the Y axis through c"""
        full = a1 is None
        N = n if full else n + 1
        an = [a0 + (2*math.pi if full else a1 - a0)*i/n for i in range(N)]
        m = len(prof)
        v = [(c[0] + r*math.cos(a), c[1] + y, c[2] + r*math.sin(a)) for a in an for r, y in prof]
        f = []
        for i in range(n):
            j = (i + 1) % N
            for k in range(m if closed else m - 1):
                l = (k + 1) % m
                f.append((i*m + k, i*m + l, j*m + l, j*m + k))
        if not full and closed:
            f += [tuple(range(m)), tuple(n*m + k for k in range(m))[::-1]]
        return self.add(v, f)

    def ball(self, c, r, n=28, rot=None):
        r = r if isinstance(r, (tuple, list)) else (r, r, r)
        v, f = [], []
        m = n//2
        for i in range(m + 1):
            t = math.pi*i/m
            for k in range(n):
                p = 2*math.pi*k/n
                q = V((r[0]*math.sin(t)*math.cos(p), r[1]*math.sin(t)*math.sin(p), r[2]*math.cos(t)))
                v.append(V(c) + (rot @ q if rot else q))
        for i in range(m):
            for k in range(n):
                f.append((i*n + k, (i + 1)*n + k, (i + 1)*n + (k + 1) % n, i*n + (k + 1) % n))
        return self.add(v, f)

    def box(self, a, b):
        x, y, z = zip(a, b)
        v = [(x[i], y[j], z[k]) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
        return self.add(v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])

    def mirror(self):
        n = len(self.v)
        self.v = [(a, -b, c) for a, b, c in self.v]
        self.f = [q[::-1] for q in self.f]
        return self

    def mesh(self, name='g', voxel=0, smooth=0, angle=35, bevel=0):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(a*S, b*S, c*S) for a, b, c in self.v], [], self.f)
        me.validate()
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        if voxel or bevel:
            o = bpy.data.objects.new('t', me)
            bpy.context.scene.collection.objects.link(o)
            if voxel:
                q = o.modifiers.new('r', 'REMESH')
                q.mode, q.voxel_size = 'VOXEL', voxel*S
                q = o.modifiers.new('s', 'SMOOTH')
                q.factor, q.iterations = .5, smooth
            else:
                q = o.modifiers.new('b', 'BEVEL')
                q.width, q.segments, q.limit_method, q.angle_limit = bevel*S, 3, 'ANGLE', math.radians(40)
            dg = bpy.context.evaluated_depsgraph_get()
            me2 = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
            bpy.data.objects.remove(o)
            me = me2
            angle = 180 if voxel else angle
        smooth_mesh(me, angle)
        return me

    def obj(self, m, name='g', parent=None, **k):
        return put(self.mesh(name, **k), m, name, parent)


def smooth_mesh(me, angle):
    me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
    if angle < 180:
        me.set_sharp_from_angle(angle=math.radians(angle))
    me.update()


def put(me, m, name='g', parent=None):
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if m:
        if not me.materials:
            me.materials.append(m)
        o.material_slots[0].link = 'OBJECT'
        o.material_slots[0].material = m
    o.parent = parent
    return o


def empty(name, parent=None, at=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    if at is not None:
        o.location = V(at)*S
    return o


def curve(pts, n=8):
    """smooth line through the points"""
    P = [V(p) for p in pts]
    out = []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for k in range(n):
            t = k/n
            out.append(.5*(2*b + (c - a)*t + (2*a - 5*b + 4*c - d)*t*t + (3*b - a - 3*c + d)*t**3))
    return out + [P[-1]]


def lerp_r(rs, m):
    k = np.linspace(0, len(rs) - 1, m)
    a = np.array([r if isinstance(r, (tuple, list)) else (r, r) for r in rs], float)
    x = np.arange(len(rs))
    return [(float(np.interp(q, x, a[:, 0])), float(np.interp(q, x, a[:, 1]))) for q in k]


# ---------------------------------------------------------------- Nudge
LOOK = dict(p01_tub=lambda: mat('E7D4BB', .5), p02_frame=lambda: mat('26282A', .6), p03_window=lambda: glass(), p04_dial=lambda: mat('E7D4BB', .42),
            p05_click_spring=lambda: mat('857861', .4, .6), p06_usb_plug=lambda: mat('CDB99E', .8), p07_holder=lambda: mat('48252F', .5))
_shots = {}
RED, MARK = 'D0202C', (.4, 5.45, 6.9, 13.05, 13.62)     # paint in the groove of the dial: half its width, from and to above the dial's middle, bottom and top, in mm


def glass():
    m = mat('0A0B0B', .16)
    m.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = .28
    return m


BORDER = 'EFE4D0'                                        # the light print on the back of the glass, see hardware/docs/MATERIALS.md; None = all black


def border(parent):
    """the light print: the window without the black frame around the screen, the dial hole and a black ring round every light"""
    def box(x0, y0, x1, y1, r):
        return [(x + r*math.cos(a), y + r*math.sin(a)) for x, y, k in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, 1), (x0 + r, y0 + r, 2), (x1 - r, y0 + r, 3)) for a in np.linspace(k*math.pi/2, (k + 1)*math.pi/2, 13)]
    ring = lambda x, y, r, n: [(x + r*math.cos(2*math.pi*i/n), y + r*math.sin(2*math.pi*i/n)) for i in range(n)]
    loops = [box(-23.9, 1.1, 23.9, 93.9, 6.9), box(-20.9, 27.7, 20.9, 87.9, .8), ring(0, 14.6, 7.85, 96)]
    loops += [ring(10.4*math.cos(math.pi*i/6), 14.6 + 10.4*math.sin(math.pi*i/6), .95, 32) for i in range(12)]
    cu = bpy.data.curves.new('border', 'CURVE')
    cu.dimensions, cu.fill_mode = '2D', 'BOTH'
    for l in loops:
        s = cu.splines.new('POLY')
        s.points.add(len(l) - 1)
        for p, (x, y) in zip(s.points, l):
            p.co = (x*S, y*S, 0, 1)
        s.use_cyclic_u = True
    o = bpy.data.objects.new('border', cu)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    o.location.z = 12.508*S
    m = mat(BORDER, .16)
    m.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = .28
    cu.materials.append(m)
    return o


def screen_mat(path):
    fine = os.path.join(os.path.dirname(path), 'fine', os.path.basename(path))       # the same drawing, finer: fine_screens.py
    path = fine if os.path.exists(fine) else path
    m = bpy.data.materials.new('screen')
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes['Principled BSDF']
    i = t.nodes.new('ShaderNodeTexImage')
    i.image = bpy.data.images.load(path)
    i.interpolation = 'Cubic' if bpy.context.scene.render.engine == 'CYCLES' else 'Linear'
    i.extension = 'EXTEND'
    t.links.new(i.outputs[0], b.inputs['Base Color'])
    t.links.new(i.outputs[0], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = .38
    b.inputs['Roughness'].default_value = .16
    b.inputs['Specular IOR Level'].default_value = .28
    return m


def point(N, deg):
    """turn the dial so that its red mark points deg degrees to the right of straight up, at the light of the chosen screen"""
    N['p04_dial'].rotation_euler = (0, 0, -math.radians(deg))


def only_lit(m):
    """the dark dots of the screen are the glass itself, so no lighter area shows round the picture"""
    t = m.node_tree
    img = [x for x in t.nodes if x.type == 'TEX_IMAGE'][0]
    k, r, clear, both = (t.nodes.new('ShaderNode' + q) for q in ('RGBToBW', 'MapRange', 'BsdfTransparent', 'MixShader'))
    r.inputs['From Min'].default_value, r.inputs['From Max'].default_value = .12, .6
    t.links.new(img.outputs[0], k.inputs[0])
    t.links.new(k.outputs[0], r.inputs['Value'])
    t.links.new(r.outputs[0], both.inputs[0])
    t.links.new(clear.outputs[0], both.inputs[1])
    t.links.new(t.nodes['Principled BSDF'].outputs[0], both.inputs[2])
    t.links.new(both.outputs[0], t.nodes['Material Output'].inputs[0])


def nudge(stl, screens, first='01-turn', parent=None, holder=True, inside=False, parts=None):
    """the real parts. Returns the root, whose own space is the layout in mm times S"""
    root = empty('nudge', parent)
    N = dict(root=root)
    for k, look in LOOK.items():
        if k == 'p07_holder' and not holder or k in ('p02_frame', 'p05_click_spring') and not inside:
            continue
        if k not in _shots:
            bpy.ops.wm.stl_import(filepath=os.path.join(stl, k + '.stl'))
            o = bpy.context.selected_objects[0]
            me = o.data
            bpy.data.objects.remove(o)
            c = (0, 14.6, 0) if k == 'p04_dial' else (0, 0, 0)
            me.transform(Matrix.Scale(S, 4) @ Matrix.Translation(-V(c)))
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            bmesh.ops.dissolve_limit(bm, angle_limit=.002, verts=bm.verts, edges=bm.edges)
            bm.to_mesh(me)
            bm.free()
            me.materials.clear()
            smooth_mesh(me, 28)
            _shots[k] = me
        o = put(_shots[k], look(), k, root)
        if k == 'p04_dial':
            o.location = V((0, 14.6, 0))*S
            w, y0, y1, z0, z1 = MARK
            N['mark'] = Geo().box((-w, y0, z0), (w, y1, z1)).obj(mat(RED, .75), 'mark', o)    # it turns with the dial
        N[k] = o
    if BORDER:
        N['border'] = border(N['p03_window'])
    if not inside:                                   # nothing may shine through the dial gap
        Geo().turned([(8.25, 0), (8.25, .1), (0, .1)], 48).obj(BLACK(), 'pocket', root).matrix_local = Matrix.Translation(V((0, 14.6, 11.3))*S) @ Matrix.Rotation(math.pi/2, 4, 'X')
    # picture area, seen through the window
    g = Geo()
    x, y, w, h = -2.56, 57.8, 35.28/2, 58.8/2
    g.add([(x - w, y - h, 12.515), (x + w, y - h, 12.515), (x + w, y + h, 12.515), (x - w, y + h, 12.515)], [(0, 1, 2, 3)])
    me = bpy.data.meshes.new('screen')
    me.from_pydata([V(p)*S for p in g.v], [], g.f)
    uv = me.uv_layers.new()
    for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = q
    N['screens'] = {}
    N['screen_dir'] = screens
    N['screen'] = put(me, None, 'screen', root)
    me.materials.append(shot(N, first))
    N['screen'].material_slots[0].link = 'OBJECT'
    N['screen'].material_slots[0].material = shot(N, first)
    g = Geo()
    for i in range(12):
        a = math.radians(90 - 30*i)
        g.tube([(10.4*math.cos(a), 14.6 + 10.4*math.sin(a), 12.4), (10.4*math.cos(a), 14.6 + 10.4*math.sin(a), 12.515)], .5, 16, 'flat')
    N['lights'] = g.obj(mat('3A3835' if BORDER else '6A6458', .4), 'lights', root)
    return N


def shot(N, name):
    if name not in N['screens']:
        N['screens'][name] = screen_mat(os.path.join(N['screen_dir'], name + '.png'))
    return N['screens'][name]


def strap(parent):
    """the printed strap (120 x 18 x 2.4 with its holes) bent around a 31.8 bar and over both hooks"""
    cy, cz, r = 48., -22.45, 17.3
    hook = 19.5
    pts = [(cy - hook, 1.2 - 2.6), (cy - hook, -5.5), (cy - hook, -12)]
    a = math.atan2(0, -1)
    arc = [(cy + r*math.cos(t), cz + r*math.sin(t)) for t in np.linspace(math.radians(174), math.radians(366), 25)]
    pts += arc + [(cy + hook, -12), (cy + hook, -5.5), (cy + hook + .2, -2.6), (cy + hook + 2.5, -1.35), (cy + hook + 8, -1.3), (cy + hook + 21, -1.3)]
    P = curve([(0, *p) for p in pts], 6)
    L = [0.]
    for i in range(1, len(P)):
        L.append(L[-1] + (P[i] - P[i - 1]).length)
    at = {}
    for want, name in (((cy - hook, -5.5), 'a'), ((cy + hook, -5.5), 'b')):
        at[name] = L[min(range(len(P)), key=lambda i: (P[i].y - want[0])**2 + (P[i].z - want[1])**2)]
    holes = [at['a'], at['b'], at['b'] + 8, at['b'] + 16, at['b'] - 8]
    us = sorted(set(list(np.arange(0, L[-1], 1.2)) + [h + d for h in holes for d in (-1.9, 1.9)] + [L[-1]]))
    us = [u for u in us if 0 <= u <= L[-1]]
    X = [-9, -8.2, -6.4, 0, 6.4, 8.2, 9]
    pos = lambda u: V((0, float(np.interp(u, L, [p.y for p in P])), float(np.interp(u, L, [p.z for p in P]))))
    v, f = [], []
    for u in us:
        t = (pos(min(u + .3, L[-1])) - pos(max(u - .3, 0))).normalized()
        n = V((1, 0, 0)).cross(t)
        e = min(u, L[-1] - u)
        k = 1 if e > 4 else (9 - 4 + math.sqrt(max(16 - (4 - e)**2, 0)))/9
        for s in (-1.15, 1.15):
            v += [pos(u) + n*s + V((x*k, 0, 0)) for x in X]
    m = len(X)
    q = lambda i, s, j: i*2*m + s*m + j
    hole = lambda i, j: 2 <= j <= 3 and any(h - 1.95 <= us[i] and us[i + 1] <= h + 1.95 for h in holes)
    for i in range(len(us) - 1):
        for j in range(m - 1):
            if hole(i, j):
                continue
            f += [(q(i, 0, j), q(i, 0, j + 1), q(i + 1, 0, j + 1), q(i + 1, 0, j)), (q(i, 1, j), q(i + 1, 1, j), q(i + 1, 1, j + 1), q(i, 1, j + 1))]
            for a, b, c, d, edge in ((i, j, i + 1, j, j == 0 or hole(i, j - 1)), (i, j + 1, i + 1, j + 1, j == m - 2 or hole(i, j + 1)),
                                     (i, j, i, j + 1, i == 0 or hole(i - 1, j)), (i + 1, j, i + 1, j + 1, i == len(us) - 2 or hole(i + 1, j))):
                if edge:
                    f.append((q(a, 0, b), q(c, 0, d), q(c, 1, d), q(a, 1, b)))
    return Geo().add(v, f).obj(mat('26282A', .85), 'strap', parent, angle=40)


# ---------------------------------------------------------------- bicycle
R = 349.
BB = V((440, 0, 284))
AX = V((1060, 0, R))
HA = math.radians(71)
UPA = V((-math.cos(HA), 0, math.sin(HA)))         # up the steering axis
FWD = V((math.sin(HA), 0, math.cos(HA)))
A0 = AX - FWD*50
CRANK = 170.
BAR = A0 + UPA*655 + FWD*72                        # middle of the handlebar clamp
SEAT = V((-math.cos(math.radians(73)), 0, math.sin(math.radians(73))))
SADDLE = BB + SEAT*738
SIDE = -58.                                        # Nudge sits right beside the stem, on the right
TILT = 50.
_b = {}


def cached(k, make):
    if k not in _b:
        _b[k] = make()
    return _b[k]


def bar_line(s):
    """one half of the handlebar, from the middle outwards"""
    return [BAR + V(p) for p in ((0, 0, 0), (0, s*50, 0), (0, s*100, 0), (1, s*150, 8), (4, s*200, 34), (-6, s*243, 52), (-34, s*290, 58), (-62, s*336, 59), (-79, s*365, 59))]


GRIP_AT = {s: BAR + V((-54, s*322, 58.5)) for s in (1, -1)}
GRIP_AX = {s: V((-28, s*46, .5)).normalized() for s in (1, -1)}


def frame_mesh():
    g = Geo()
    top = BB + SEAT*520
    h0, h1 = A0 + UPA*436, A0 + UPA*596
    g.tube([BB + V((0, -36, 0)), BB + V((0, 36, 0))], 23, 28, 'flat')
    g.tube([BB, top], 16.5, 24, 'flat')
    g.tube([h0, h1], 21, 28, 'flat')
    g.tube([BB + V((4, 0, 6)), A0 + UPA*474], [(19, 22), (18, 23)], 28)
    g.tube([BB + SEAT*470, A0 + UPA*566], [(14.5, 15.5), (15.5, 17.5)], 24)
    for s in (1, -1):
        g.tube(curve([BB + V((-8, s*27, 0)), (362, s*33.5, 291), (250, s*46, 308), (110, s*62, 331), (0, s*66, 349)]), lerp_r([(8, 11), (8, 11), (8, 9), 8, 7], 33), 16)
        g.tube(curve([BB + SEAT*462 + V((-6, s*10, 0)), (245, s*35, 664), (130, s*50, 520), (0, s*66, 349)]), lerp_r([8, 8, 7.5, 7], 25), 16)
        g.tube([(-3, s*61, 349), (-3, s*71, 349)], 15, 20, 'flat')
    return g.mesh('frame', voxel=2.6, smooth=9)


def wheel_meshes(rear):
    tread, side, rim, hub, spoke = Geo(), Geo(), Geo(), Geo(), Geo()
    c, t = R - 19.5, 19.5
    ring = lambda a0, a1, n, r=t: [(c + r*math.cos(math.radians(a)), r*math.sin(math.radians(a))*.96) for a in np.linspace(a0, a1, n)]
    tread.turned(ring(-62, 62, 13, t), 128)
    side.turned(ring(62, 152, 9, t - .4), 128)
    side.turned(ring(-152, -62, 9, t - .4), 128)
    rim.turned([(c - 15, 11), (c - 10, 12.5), (c - 26, 11), (c - 34, 5), (c - 36, 0), (c - 34, -5), (c - 26, -11), (c - 10, -12.5), (c - 15, -11)][1:-1], 128, closed=True)
    big, w = (43, 32) if rear else (40, 20)
    y0 = 0 if rear else 10
    hub.turned([(0, -52), (9, -52), (9, -40), (31, -37), (31, -33), (17 if not rear else big, -28), (17 if not rear else big, y0 - 2), (big, y0), (big, y0 + w - 4), (big - 4, y0 + w), (9, y0 + w + 3), (9, 52), (0, 52)], 56)
    F = 28
    for i in range(F):
        s = 1 if i % 2 else -1
        a = 2*math.pi*i/F
        o = (1 if (i//2) % 2 else -1)*math.radians(58)
        r = 29 if not rear else 40
        p = V((r*math.cos(a + o), s*31, r*math.sin(a + o)))
        q = V(((c - 33)*math.cos(a), s*2, (c - 33)*math.sin(a)))
        spoke.tube([p, q], 1.25, 6, 'flat')
    return [(tread.mesh('tread', angle=60), 'tyre'), (side.mesh('side', angle=60), 'wall'), (rim.mesh('rim', angle=40), 'rim'), (hub.mesh('hub', angle=30), 'metal'), (spoke.mesh('spokes', angle=60), 'metal')]


def fender(c, a0, a1, ends):
    g, stays = Geo(), Geo()
    prof = [(R + 9 + 7*math.cos(t*1.35) , 25*math.sin(t*1.35)/math.sin(1.35)) for t in np.linspace(-1, 1, 11)]
    prof = prof + [(r - 1.6, y*.97) for r, y in prof[::-1]]
    g.turned(prof, 72, c, True, math.radians(a0), math.radians(a1))
    for a in ends:
        for s in (1, -1):
            r = math.radians(a)
            stays.tube([V(c) + V((8*math.cos(r), s*68 if c[0] < 10 else s*57, 8*math.sin(r))), V(c) + V(((R + 6)*math.cos(r), s*25, (R + 6)*math.sin(r)))], 2, 8)
    return g.mesh('fender', angle=50), stays.mesh('stays', angle=60)


def saddle_mesh():
    g = Geo()
    n, v, f = 28, [], []
    xs = np.linspace(0, 1, 26)
    for i, t in enumerate(xs):
        x = -112 + 262*t
        w = np.interp(t, [0, .06, .2, .4, .6, .85, .97, 1], [46, 66, 76, 58, 32, 20, 16, 6])
        z = np.interp(t, [0, .15, .45, .85, 1], [7, 6, -3, 0, -9])
        h = np.interp(t, [0, .06, .25, .6, 1], [18, 32, 40, 34, 14])
        for k in range(n):
            a = 2*math.pi*k/n
            c, s = math.cos(a), math.sin(a)
            yy = w*math.copysign(abs(c)**.75, c)
            zz = z - (h*.5) + (h*.5)*math.copysign(abs(s)**.7, s) - (abs(yy)/76)**2*9
            v.append(SADDLE + V((x, yy, zz)))
    f = [(i*n + k, i*n + (k + 1) % n, (i + 1)*n + (k + 1) % n, (i + 1)*n + k) for i in range(25) for k in range(n)] + [tuple(range(n))[::-1], tuple(25*n + k for k in range(n))]
    return g.add(v, f).mesh('saddle', voxel=3, smooth=8)


def bicycle(colour='48252F', parent=None):
    """returns the moving parts: root, steer, front, rear, crank, pedals"""
    paint = mat(colour, .38, 0, .15)
    B = dict(root=empty('bike', parent))
    root = B['root']
    look = dict(tyre=mat('1D1E1E', .85), wall=mat('B08F66', .85), rim=mat('2C2E2F', .4), metal=STEEL())
    put(cached('frame', frame_mesh), paint, 'frame', root)
    put(cached('cup', lambda: Geo().tube([A0 + UPA*580, A0 + UPA*597], 22, 48, 'flat').mesh('cup')), paint, 'cup', root)
    st = B['steer'] = empty('steer', root, A0)
    st.rotation_mode = 'QUATERNION'
    inv = Matrix.Translation(-A0*S)

    def front(me, m, name):
        o = put(me, m, name, st)
        o.location = -A0*S
        return o

    def fork():
        g = Geo()
        crown = A0 + UPA*424
        g.tube([crown, A0 + UPA*440], 20, 28, 'flat')
        for s in (1, -1):
            g.tube(curve([crown + V((0, s*6, -2)), crown + V((2, s*32, -8)), A0 + UPA*330 + V((0, s*39, 0)), A0 + UPA*170 + FWD*4 + V((0, s*47, 0)), A0 + UPA*60 + FWD*22 + V((0, s*53, 0)), AX + V((0, s*55, 0))], 6),
                   lerp_r([(12, 15), (11, 14), (10, 14), (9, 12), (8, 9), (7, 8)], 31), 18)
        return g.mesh('fork', voxel=2.4, smooth=6)
    front(cached('fork', fork), paint, 'fork')

    def stem():
        g = Geo()
        t = A0 + UPA*640
        g.tube([A0 + UPA*612, A0 + UPA*660], 19, 28, 'flat')
        g.tube([t, BAR - FWD*4], [(14, 16), (13, 14)], 24)
        g.tube([BAR + V((0, -20, 0)), BAR + V((0, 20, 0))], 20.5, 32, 'flat')
        return g.mesh('stem', voxel=1.3, smooth=8)
    front(cached('stem', stem), mat('26282A', .5), 'stem')
    front(cached('stemring', lambda: Geo().tube([A0 + UPA*610.5, A0 + UPA*661.5], 19.7, 48, 'flat').mesh('stemring')), mat('26282A', .5), 'stemring')
    front(cached('spacers', lambda: Geo().tube([A0 + UPA*588, A0 + UPA*613], 18.4, 32, 'flat').tube([A0 + UPA*430, A0 + UPA*437], 22, 32, 'flat').tube([A0 + UPA*661, A0 + UPA*664], 16, 32, 'flat').mesh('spacers')), STEEL(), 'spacers')

    def bar():
        g = Geo()
        for s in (1, -1):
            P = curve(bar_line(s), 16)
            for _ in range(60):                    # one calm bend, no waves
                P = [P[0]] + [(P[i - 1] + P[i]*2 + P[i + 1])/4 for i in range(1, len(P) - 1)] + [P[-1]]
            e = [min(max((abs(p.y) - 100)/60, 0), 1) for p in P]
            g.tube(P, [15.9 - 4.8*q*q*(3 - 2*q) for q in e], 32, 'flat')
        return g.mesh('bar', angle=60)
    front(cached('bar', bar), mat('303234', .42, .3), 'bar')

    def grips():
        g = Geo()
        for s in (1, -1):
            c, a = GRIP_AT[s], GRIP_AX[s]
            g.tube([c - a*64, c - a*62, c, c + a*58, c + a*63], [15.2, 16.2, 16.6, 16.8, 15], 28, 'flat')
        return g.mesh('grips', angle=50)
    front(cached('grips', grips), mat('6E4A32', .8), 'grips')

    def levers():
        g = Geo()
        for s in (1, -1):
            a = GRIP_AX[s]
            c = GRIP_AT[s] - a*82
            f = V((0, 0, 1)).cross(a)*(-s)
            g.tube([c - a*7, c + a*7], 15.5, 24, 'flat')
            p = c + f*24 + V((0, 0, -6))
            g.tube([c + f*8, p], 8, 14)
            g.tube(curve([p, p + f*18 + a*22 + V((0, 0, -3)), p + f*20 + a*66 + V((0, 0, -4)), p + f*17 + a*108 + V((0, 0, -4))], 6), lerp_r([(5, 7), (4, 6), (3.6, 6), (4.6, 6)], 19), 14, side=(0, 0, 1))
        return g.mesh('levers', angle=60)
    front(cached('levers', levers), STEEL(), 'levers')

    def hoses():
        g = Geo()
        for s in (1, -1):
            a = GRIP_AX[s]
            c = GRIP_AT[s] - a*82
            f = V((0, 0, 1)).cross(a)*(-s)
            p = c + f*24 + V((0, 0, -6))
            g.tube(curve([p, p - a*30 + f*8, V((BAR.x + 52, s*120, BAR.z + 2)), V((BAR.x + 44, s*45, BAR.z - 48)), A0 + UPA*560 + V((34, s*12, 0)), A0 + UPA*520 + V((16, s*6, 0))], 10), 2.3, 10)
        return g.mesh('hoses', angle=180)
    front(cached('hoses', hoses), BLACK(), 'hoses')
    ff = cached('ffender', lambda: fender(tuple(AX), 48, 196, (190,)))
    front(ff[0], paint, 'fender')
    front(ff[1], STEEL(), 'stays')
    rf = cached('rfender', lambda: fender((0, 0, R), 12, 184, (170, 140)))
    put(rf[0], paint, 'fender', root)
    put(rf[1], STEEL(), 'stays', root)
    lamp = A0 + UPA*452 + FWD*34
    front(cached('lamp', lambda: Geo().tube([lamp - V((14, 0, 0)), lamp + V((16, 0, 0))], [13, 18], 28, 'flat').tube([lamp - V((8, 0, 0)), A0 + UPA*452], 5, 10).mesh('lamp')), CHARCOAL(), 'lamp')
    front(cached('lens', lambda: Geo().tube([lamp + V((15, 0, 0)), lamp + V((17.5, 0, 0))], [16, 15], 28, 'flat').mesh('lens')), mat('EDE6D8', .2), 'lens')
    put(cached('tail', lambda: Geo().tube([(-318, 0, 548), (-330, 0, 556)], [15, 12], 24, 'flat').mesh('tail')), mat('7A2430', .35), 'tail', root)
    put(cached('saddle', saddle_mesh), mat('6E4A32', .7), 'saddle', root)
    put(cached('post', lambda: Geo().tube([BB + SEAT*505, SADDLE - SEAT*52], 13.6, 24, 'flat').tube([BB + SEAT*512, BB + SEAT*527], 20, 28, 'flat').tube([SADDLE + V((-70, 20, -36)), SADDLE + V((-40, 21, -50)), SADDLE + V((40, 21, -50)), SADDLE + V((110, 10, -26))], 3.5, 10)
                      .tube([SADDLE + V((-70, -20, -36)), SADDLE + V((-40, -21, -50)), SADDLE + V((40, -21, -50)), SADDLE + V((110, -10, -26))], 3.5, 10).box(SADDLE + V((-22, -27, -58)), SADDLE + V((18, 27, -44))).mesh('post')), STEEL(), 'post', root)
    # wheels
    for k, at, par in (('rear', V((0, 0, R)), root), ('front', AX - A0, st)):
        w = B[k] = empty(k, par, at)
        for me, m in cached('w' + k, lambda: wheel_meshes(k == 'rear')):
            put(me, look[m], me.name, w)
    for c, par, h in ((V((0, 0, R)), root, 74), (AX - A0, st, 63)):
        put(cached('nut%d' % h, lambda: Geo().tube([(0, -h, 0), (0, h, 0)], 9, 6, 'flat').mesh('nut')), STEEL(), 'nut', par).location = c*S
    # crank, belt, pedals
    c = B['crank'] = empty('crank', root, BB)

    def arms():
        g = Geo()
        g.tube([(0, -70, 0), (0, 70, 0)], 11, 20, 'flat')
        for s in (1, -1):                         # left pedal forward at angle 0
            g.tube([(0, s*66, 0), (s*CRANK, s*72, 0)], [(6.5, 14), (5.5, 10)], 18)
        for i in range(5):
            a = 2*math.pi*i/5
            g.tube([(0, -50, 0), (80*math.cos(a), -47, 80*math.sin(a))], [(3, 9), (2.4, 6)], 10)
        g.tube([(0, -58, 0), (0, -44, 0)], 21, 24, 'flat')
        return g.mesh('arms', angle=50)
    put(cached('arms', arms), mat('303234', .4, .4), 'arms', c)
    put(cached('ring', lambda: Geo().turned([(74, -49), (87, -49), (87, -45), (74, -45)], 96, closed=True).mesh('ring')), STEEL(), 'ring', c)

    def belt():
        a, b = V((0, 0, R)), BB
        ra, rb = 47., 88.
        d = b - a
        L = math.hypot(d.x, d.z)
        al = math.atan2(d.z, d.x)
        be = math.acos((ra - rb)/L)
        pts = [(b.x + rb*math.cos(t), b.z + rb*math.sin(t)) for t in np.linspace(al + math.pi + be - 2*math.pi, al + math.pi - be, 32)]
        pts += [(a.x + ra*math.cos(t), a.z + ra*math.sin(t)) for t in np.linspace(al + math.pi - be, al + math.pi + be, 24)]
        # tangent points use the same angle on both rounds
        n = len(pts)
        v = []
        for i, (x, z) in enumerate(pts):
            c0 = (b if i < 32 else a)
            q = V((x - c0.x, 0, z - c0.z)).normalized()*3.2
            v += [(x, -52, z), (x, -42, z), (x + q.x, -42, z + q.z), (x + q.x, -52, z + q.z)]
        f = [(i*4 + k, i*4 + (k + 1) % 4, ((i + 1) % n)*4 + (k + 1) % 4, ((i + 1) % n)*4 + k) for i in range(n) for k in range(4)]
        g = Geo().add(v, f)
        g.turned([(36, -50), (47, -50), (47, -44), (36, -44)], 48, (0, 0, R), closed=True)
        return g.mesh('belt', angle=40)
    put(cached('belt', belt), BLACK(), 'belt', root)

    def pedal():
        g = Geo()
        for x in (-34, 34):
            g.box((x - 5, -44, -9), (x + 5, 44, 9))
        for y in (-44, 0, 44):
            g.box((-36, y - 4, -8), (36, y + 4, 8))
        return g.mesh('pedal', bevel=1.5)
    B['pedal'] = {}
    for s in (1, -1):
        p = B['pedal'][s] = empty('pedal', c, (s*CRANK, s*122, 0))
        put(cached('pedal', pedal), CHARCOAL(), 'pedal', p)
        put(cached('spindle%d' % s, lambda: Geo().tube([(0, -s*50, 0), (0, s*42, 0)], 5, 12, 'flat').mesh('sp')), STEEL(), 'spindle', p)
    return B


def nudge_on_bar(B, stl, screens, first='01-turn', with_strap=True):
    N = nudge(stl, screens, first, B['steer'])
    a = math.radians(TILT)
    n, up = V((-math.cos(a), 0, math.sin(a))), V((math.sin(a), 0, math.cos(a)))
    M = Matrix(((0, up.x, n.x), (-1, 0, 0), (0, up.z, n.z))).to_4x4()
    at = (BAR - A0 + V((0, SIDE, 0)))*S
    N['root'].matrix_local = Matrix.Translation(at) @ M @ Matrix.Translation(-V((0, 48, -22.45))*S)
    if with_strap:
        strap(N['root'])
    return N


# ---------------------------------------------------------------- riders
HIP = SADDLE + V((26, 0, 66))
HIPY, THIGH, SHIN = 86., 436., 432.
SHO = V((512, 0, 1478))
SHOY = 172.
ARM1, ARM2 = 292., 262.
SKIN = ('8A5A3C', 'A9714B', '6F4630', 'B98358')


def limb(L, rs, n=28):
    m = 24
    return Geo().tube([(0, 0, L*i/(m - 1)) for i in range(m)], [(float(np.interp(i/(m - 1), [q[0] for q in rs], [q[1] for q in rs])), float(np.interp(i/(m - 1), [q[0] for q in rs], [q[2] for q in rs]))) for i in range(m)], n, side=(0, 1, 0))


def fist(s):
    """hand around a grip of 33 mm. x forward, y out along the grip, z up"""
    g = Geo()
    for i, y in enumerate((-31, -11, 9, 28)):
        r = (9.6, 10, 9.7, 8.6)[i]
        q = 26.5
        g.tube([(q*math.cos(math.radians(a)), y, q*math.sin(math.radians(a))) for a in range(128, -128, -14)], r, 14)
    g.tube([(-62, 0, 20), (-40, -1, 24), (-16, -2, 27), (4, -2, 26)], [(24, 17), (35, 16), (40, 14), (38, 10)], 24, side=(0, 1, 0))
    g.tube(curve([(-42, -26, 14), (-24, -42, 4), (-8, -46, -16), (12, -40, -26)]), lerp_r([14, 12.5, 11, 9], 25), 14)
    g.tube([(-92, 0, 22), (-58, 0, 21)], [(24, 20), (25, 19)], 20, side=(0, 1, 0))
    if s < 0:
        g.mirror()
    return g.mesh('fist', voxel=2.2, smooth=5)


def shoe():
    """pedal spindle at 0,0,0; sole on the pedal"""
    g = Geo()
    P = [(-176, 0, 44), (-150, 0, 48), (-118, 0, 50), (-70, 0, 44), (-10, 0, 37), (40, 0, 31), (74, 0, 26)]
    g.tube(curve(P, 5), lerp_r([(26, 26), (32, 32), (34, 34), (36, 30), (44, 24), (42, 19), (28, 13)], 31), 28, side=(0, 1, 0))
    g.tube([(-122, 0, 60), (-120, 0, 112)], [(35, 42), (33, 38)], 24, side=(0, 1, 0))
    up = g.mesh('shoe', voxel=3, smooth=7)
    g = Geo()
    n, v = 40, []
    out = lambda t: (float(np.interp(t, [0, .04, .15, .4, .7, .9, 1], [0, 24, 34, 35, 46, 34, 0])))
    line = [(-206 + 304*t, out(t)) for t in (0, .01, .03, .07, .15, .3, .45, .6, .72, .82, .9, .96, .99, 1)]
    ring = line + [(x, -y) for x, y in line[-2:0:-1]]
    for z, k in ((9, .97), (12, 1), (27, 1), (31, .97)):
        v += [(x*k + (-54)*(1 - k), y*k, z + (max(0, x - 40)/60)**2*7) for x, y in ring]
    m = len(ring)
    f = [(i*m + k, i*m + (k + 1) % m, (i + 1)*m + (k + 1) % m, (i + 1)*m + k) for i in range(3) for k in range(m)] + [tuple(range(m))[::-1], tuple(3*m + k for k in range(m))]
    return up, g.add(v, f).mesh('sole', angle=50)


ANKLE = V((-120, 0, 112))
HEAD = V((575, 0, 1562))                            # where the head turns


def rider(B, top='48252F', legs='26282A', helmet='E7D4BB', skin=0, hair=None, shoes='F2EADC'):
    root = B['root']
    P = dict(bike=B)
    T, Lg, Sk = mat(top, .9), mat(legs, .92), mat(SKIN[skin], .6)

    def body():
        g = Geo()
        w = HIP + V((6, 0, 78))
        g.tube(curve([w, w + V((20, 0, 95)), w + V((84, 0, 218)), w + V((160, 0, 305)), SHO + V((8, 0, 14))], 8), lerp_r([(138, 92), (130, 88), (148, 106), (158, 100), (116, 68)], 33), 40, side=(0, 1, 0))
        for s in (1, -1):
            g.tube([SHO + V((-14, s*70, -4)), SHO + V((-2, s*(SHOY - 6), 0))], [66, 49], 24)
        g.tube([SHO + V((10, 0, 10)), SHO + V((40, 0, 62))], [66, 56], 28)
        return g.mesh('body', voxel=7, smooth=34)
    put(cached('body', body), T, 'body', root)

    def seat():
        g = Geo()
        g.ball(HIP + V((-14, 0, 22)), (112, 148, 88))
        for s in (1, -1):
            g.ball(HIP + V((0, s*HIPY, 0)), 86)
            g.ball(HIP + V((-52, s*58, -4)), (74, 72, 66))
        g.tube([HIP + V((0, 0, 40)), HIP + V((20, 0, 96))], [(140, 104), (137, 100)], 40, side=(0, 1, 0))
        return g.mesh('seat', voxel=7, smooth=12)
    put(cached('seat', seat), Lg, 'seat', root)
    thigh = cached('thigh', lambda: limb(THIGH, [(0, 84, 88), (.25, 80, 87), (.6, 66, 70), (.9, 55, 58), (1, 54, 56)]).mesh('thigh', angle=180))
    shin = cached('shin', lambda: limb(SHIN, [(0, 54, 56), (.12, 52, 55), (.32, 53, 58), (.6, 45, 48), (.92, 39, 42), (1, 38, 41)]).mesh('shin', angle=180))
    ua = cached('ua', lambda: limb(ARM1, [(0, 56, 58), (.3, 50, 53), (.8, 43, 45), (1, 42, 43)]).mesh('ua', angle=180))
    fa = cached('fa', lambda: limb(ARM2 - 8, [(0, 42, 43), (.25, 42, 44), (.8, 33, 34), (1, 31, 31)]).mesh('fa', angle=180))
    sh, so = cached('shoe', shoe)
    for k, me, m in (('thigh', thigh, Lg), ('shin', shin, Lg), ('ua', ua, T), ('fa', fa, T), ('shoe', sh, mat(shoes, .8))):
        P[k] = {s: put(me, m, k, root) for s in (1, -1)}
        for o in P[k].values():
            o.rotation_mode = 'QUATERNION'
    for s in (1, -1):
        put(so, mat('857861', .8), 'sole', P['shoe'][s])
        h = put(cached('fist%d' % s, lambda: fist(s)), Sk, 'hand', B['steer'])
        a = GRIP_AX[s]*s                               # points left on both sides
        y = V((a.x, a.y, 0)).normalized()
        x = y.cross(V((0, 0, 1)))
        M = Matrix((x, y, V((0, 0, 1)))).transposed().to_4x4()
        M = Matrix.Translation((GRIP_AT[s] - A0)*S) @ M @ Matrix.Rotation(math.radians(24), 4, 'Y')
        h.matrix_local = M
        P.setdefault('wrist', {})[s] = (M @ (V((-82, 0, 22))*S))/S + A0
    # head
    hd = P['head'] = empty('head', root, HEAD)

    def face():
        g = Geo()
        c = V((22, 0, 122))
        g.ball(c, (94, 75, 108))
        g.ball(c + V((26, 0, -52)), (62, 54, 58))
        g.tube([c + V((80, 0, 16)), c + V((92, 0, -18))], [8, 13], 16)
        for s in (1, -1):
            g.ball(c + V((-8, s*76, -14)), (17, 8, 27))
        g.tube([(-46, 0, -58), (-14, 0, 30), (2, 0, 74)], [57, 52, 52], 28)
        return g.mesh('face', voxel=3.2, smooth=16)
    put(cached('face', face), Sk, 'face', hd)

    def shell():
        g = Geo()
        c = V((14, 0, 143))
        n, m, v = 72, 22, []
        for layer in (1., .88):
            for i in range(m + 1):
                for k in range(n):
                    p = 2*math.pi*k/n
                    rim = math.radians(102 - 9*math.cos(p) + 9*math.cos(2*p) - (4 if math.cos(p) < 0 else 0)*math.cos(p))
                    t = max(rim*i/m, .001)
                    d = V((math.sin(t)*math.cos(p), math.sin(t)*math.sin(p), math.cos(t)))
                    v.append(c + V((d.x*(127 if d.x < 0 else 121), d.y*101, d.z*98))*1 - c*0 if layer == 1. else c + V((d.x*112, d.y*87, d.z*84)))
        N = (m + 1)*n
        f = [(q + i*n + k, q + i*n + (k + 1) % n, q + (i + 1)*n + (k + 1) % n, q + (i + 1)*n + k) for q in (0, N) for i in range(m) for k in range(n)]
        f += [(m*n + k, m*n + (k + 1) % n, N + m*n + (k + 1) % n, N + m*n + k) for k in range(n)]
        return g.add(v, f).mesh('helmet', angle=45)
    put(cached('helmet', shell), mat(helmet, .5), 'helmet', hd)

    def vents():
        g = Geo()
        c = V((14, 0, 143))
        for y, x0, x1 in ((0, 25, 62), (0, 100, 138), (34, 32, 70), (-34, 32, 70), (34, 104, 138), (-34, 104, 138)):
            pts = []
            for t in np.linspace(x0, x1, 9):
                a = math.radians(t)
                ys = y/101
                k = math.sqrt(max(0, 1 - ys*ys))
                d = V((math.cos(a)*k, ys, math.sin(a)*k))
                pts.append(c + V((d.x*(127 if d.x < 0 else 121), d.y*101, d.z*98))*1.0 - V((0, 0, 0)))
            g.tube(pts, lerp_r([(4, 2), (7.5, 2.6), (7.5, 2.6), (4, 2)], 9), 14, side=(0, 1, 0))
        return g.mesh('vents', angle=180)
    put(cached('vents', vents), mat('1D1E1E', .8), 'vents', hd)

    def chin():
        g = Geo()
        for s in (1, -1):
            for x in (58, -38):
                g.tube(curve([(x, s*84, 142), (24, s*80, 62), (50, s*50, 14), (62, 0, 0)], 8), (2.0), 8)
        return g.mesh('chin', angle=180)
    put(cached('chin', chin), mat('1D1E1E', .8), 'chin', hd)
    if hair:
        if hair == 'bun':
            me = cached('bun', lambda: Geo().ball((-66, 0, 92), (44, 66, 50)).ball((-108, 0, 62), (36, 38, 36)).mesh('bun', voxel=3, smooth=6))
        else:
            me = cached('tail2', lambda: Geo().ball((-62, 0, 92), (46, 66, 52)).tube(curve([(-96, 0, 66), (-122, 0, 10), (-128, 0, -70), (-122, 0, -150)], 8), lerp_r([26, 30, 24, 8], 25), 20).mesh('pony', voxel=3, smooth=6))
        put(me, mat('1B1614', .7), 'hair', hd)
    else:
        put(cached('short', lambda: Geo().ball((-48, 0, 104), (52, 70, 50)).mesh('short', voxel=3, smooth=5)), mat('1B1614', .7), 'hair', hd)
    return P


def bend(a, b, l1, l2, pole):
    """middle joint of a two part limb"""
    d = b - a
    L = min(d.length, (l1 + l2)*.9995)
    e = d.normalized()
    x = (l1*l1 - l2*l2 + L*L)/(2*L)
    h = math.sqrt(max(l1*l1 - x*x, 0))
    p = (pole - e*pole.dot(e)).normalized()
    return a + e*x + p*h


def along(a, b, fwd):
    z = (b - a).normalized()
    x = (fwd - z*fwd.dot(z)).normalized()
    return Matrix.Translation(a*S) @ Matrix((x, z.cross(x), z)).transposed().to_4x4()


def set_pose(P, dist=0., gear=2.9, phase=0., steer=0., head=(0, 0, 0)):
    """dist in mm on the road; gear in metres for one turn of the crank. steer > 0 is left"""
    B = P['bike']
    w = dist/R
    c = phase + dist/(gear*1000)*2*math.pi
    B['rear'].rotation_euler = (0, w, 0)
    B['front'].rotation_euler = (0, w, 0)
    B['crank'].rotation_euler = (0, c, 0)
    q = Quaternion(UPA, steer)
    B['steer'].rotation_quaternion = q
    P['head'].rotation_euler = head
    leg = []
    for s in (1, -1):
        a = c if s > 0 else c + math.pi               # 0 = forward, grows downwards
        pd = BB + V((CRANK*math.cos(a), s*122, -CRANK*math.sin(a)))
        tip = math.radians(9 + 12*math.sin(a - .9) if False else 10 - 11*math.sin(a - .35))   # heel a little up at the top, almost flat at the bottom
        F = Matrix.Rotation(tip, 4, 'Y')
        B['pedal'][s].rotation_euler = (0, tip - c, 0)
        P['shoe'][s].matrix_local = Matrix.Translation(pd*S) @ F
        an = pd + F.to_3x3() @ ANKLE
        hip = HIP + V((0, s*HIPY, 0))
        kn = bend(hip, an, THIGH, SHIN, V((1, s*.06, .35)))
        P['thigh'][s].matrix_local = along(hip, kn, V((1, 0, 0)))
        P['shin'][s].matrix_local = along(kn, an, V((1, 0, 0)))
        wr = A0 + q @ (P['wrist'][s] - A0)
        sh = SHO + V((0, s*SHOY, 0))
        el = bend(sh, wr, ARM1, ARM2, V((-.35, s*.55, -1)))
        P['ua'][s].matrix_local = along(sh, el, V((1, 0, 0)))
        P['fa'][s].matrix_local = along(el, wr, V((1, 0, 0)))
        leg.append(((hip - an).length, (sh - wr).length))
    return leg


def moving(P):
    B = P['bike']
    return [B['root'], B['rear'], B['front'], B['crank'], B['steer'], P['head'], *B['pedal'].values()] + [o for k in ('thigh', 'shin', 'ua', 'fa', 'shoe') for o in P[k].values()]


_last = {}


def key(objs, f):
    for o in objs:
        if o.rotation_mode == 'QUATERNION':
            q = o.rotation_quaternion.copy()
            if o.name in _last and q.dot(_last[o.name]) < 0:
                q.negate()
                o.rotation_quaternion = q
            _last[o.name] = q
            o.keyframe_insert('rotation_quaternion', frame=f)
        else:
            o.keyframe_insert('rotation_euler', frame=f)
        o.keyframe_insert('location', frame=f)


# ---------------------------------------------------------------- scene
def reset(engine):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _m.clear(); _b.clear(); _shots.clear(); _last.clear()
    sc = bpy.context.scene
    sc.render.engine = engine
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.render.use_stamp = False
    for k in ('use_stamp_date', 'use_stamp_time', 'use_stamp_filename', 'use_stamp_hostname', 'use_stamp_camera', 'use_stamp_scene', 'use_stamp_render_time', 'use_stamp_frame', 'use_stamp_memory'):
        if hasattr(sc.render, k):
            setattr(sc.render, k, False)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
    return sc


def camera(lens=60):
    c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    bpy.context.scene.collection.objects.link(c)
    bpy.context.scene.camera = c
    c.data.lens = lens
    c.data.clip_start, c.data.clip_end = .05, 5000
    c.rotation_mode = 'QUATERNION'
    return c


def aim(c, loc, to, roll=0., up=(0, 0, 1)):
    loc, to = V(loc)*S, V(to)*S
    f = (to - loc).normalized()
    r = f.cross(V(up)).normalized()
    u = r.cross(f)
    c.location = loc
    c.rotation_quaternion = (Matrix((r, u, -f)).transposed().to_4x4() @ Matrix.Rotation(roll, 4, 'Z')).to_quaternion()


def area(loc, to, power, size, colour='FFFFFF'):
    L = bpy.data.lights.new('l', 'AREA')
    L.energy, L.size, L.color = power, size*S, lin(colour)[:3]
    o = bpy.data.objects.new('l', L)
    bpy.context.scene.collection.objects.link(o)
    o.location = V(loc)*S
    o.rotation_euler = (V(to) - V(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o


def world(colour, strength, seen=None):
    w = bpy.data.worlds.new('w')
    bpy.context.scene.world = w
    w.use_nodes = True
    t = w.node_tree
    b = t.nodes['Background']
    b.inputs[0].default_value = lin(colour)
    b.inputs[1].default_value = strength
    if seen:
        c = t.nodes.new('ShaderNodeBackground')
        c.inputs[0].default_value = lin(seen)
        x, p = t.nodes.new('ShaderNodeMixShader'), t.nodes.new('ShaderNodeLightPath')
        t.links.new(p.outputs['Is Camera Ray'], x.inputs[0])
        t.links.new(b.outputs[0], x.inputs[1])
        t.links.new(c.outputs[0], x.inputs[2])
        t.links.new(x.outputs[0], t.nodes['World Output'].inputs[0])
