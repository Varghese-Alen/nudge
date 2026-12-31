"""More about the riders: simple faces, clothes, bags, things on the bicycle, standing beside the road, a phone in the hand. Drawn figures, nobody real."""
import math
import os

import bpy
from mathutils import Matrix, Quaternion, Vector as V
from mathutils.bvhtree import BVHTree
import common as C

S = C.S
T3 = lambda v: Matrix.Translation(V(v)*S)
RY = lambda a: Matrix.Rotation(math.radians(a), 4, 'Y')
RZ = lambda a: Matrix.Rotation(math.radians(a), 4, 'Z')


def cloth(colour):
    """soft folds and a fine weave"""
    m = C.mat(colour, .92)
    t = m.node_tree
    if 'folds' in t.nodes:
        return m
    c, k = t.nodes.new('ShaderNodeTexCoord'), t.nodes.new('ShaderNodeMapping')
    n, b = t.nodes.new('ShaderNodeTexNoise'), t.nodes.new('ShaderNodeBump')
    n.name = 'folds'
    k.inputs['Scale'].default_value = (1.1, .55, 1.6)
    k.inputs['Rotation'].default_value = (.5, .4, 0)
    n.inputs['Scale'].default_value = 1.25
    n.inputs['Detail'].default_value = 2.2
    n.inputs['Distortion'].default_value = .9
    b.inputs['Strength'].default_value = .55
    b.inputs['Distance'].default_value = .16
    t.links.new(c.outputs['Object'], k.inputs[0])
    t.links.new(k.outputs[0], n.inputs['Vector'])
    t.links.new(n.outputs[0], b.inputs['Height'])
    t.links.new(b.outputs[0], t.nodes['Principled BSDF'].inputs['Normal'])
    return m


def shade(h, k):
    return '%02X%02X%02X' % tuple(min(255, int(int(h[i:i + 2], 16)*k)) for i in (0, 2, 4))


_hit = {}


def on(me, y, z, lift=0.):
    """the point of a mesh seen from the front at y, z"""
    if me.name not in _hit:
        _hit[me.name] = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    p, n, *_ = _hit[me.name].ray_cast(V((400, y, z))*S, V((-1, 0, 0)))
    return p/S + n*lift


def rider(B, top, legs, helmet, skin=0, hair=None, shoes='F2EADC', bag=None, hairc='1B1614'):
    P = C.rider(B, top=top, legs=legs, helmet=helmet, skin=skin, hair=hair, shoes=shoes)
    root = B['root']
    kids = {o.name.split('.')[0]: o for o in root.children}
    P['body'], P['seat'] = kids['body'], kids['seat']
    for o in root.children_recursive:
        n = o.name.split('.')[0]
        if n in ('body', 'ua', 'fa'):
            o.data = o.data.copy()
            o.data.materials.clear()
            o.data.materials.append(cloth(top))
        elif n in ('seat', 'thigh', 'shin'):
            o.data = o.data.copy()
            o.data.materials.clear()
            o.data.materials.append(cloth(legs))
    P['hand'] = {}
    for o in B['steer'].children:
        if o.name.split('.')[0] == 'hand':
            P['hand'][1 if o.matrix_basis.translation.y > 0 else -1] = o
    P['rest'] = {s: o.matrix_basis.copy() for s, o in P['hand'].items()}
    for o in (P['body'], P['seat'], *P['hand'].values()):
        o.rotation_mode = 'QUATERNION'
    # face
    hd = P['head']
    face = [o for o in hd.children if o.name.startswith('face')][0].data
    dark = C.mat(hairc, .55)

    def eyes():
        g = C.Geo()
        for s in (1, -1):
            g.ball(on(face, s*27, 98, -1.5), (4.5, 8.6, 12.5), 20)
        return g.mesh('eyes', angle=180)

    def spark():
        g = C.Geo()
        for s in (1, -1):
            g.ball(on(face, s*27 + 3, 103, 2.4), (1.6, 2.6, 3), 12)
        return g.mesh('spark', angle=180)

    def brows():
        g = C.Geo()
        for s in (1, -1):
            g.tube(C.curve([on(face, s*14, 117, 1), on(face, s*28, 122, 1), on(face, s*43, 116, 1)], 5), C.lerp_r([(2.6, 3.4), (3, 4.2), (2, 2.6)], 11), 10)
        return g.mesh('brows', angle=180)

    def mouth():
        g = C.Geo()
        g.tube(C.curve([on(face, y, 50 + .0125*y*y, .3) for y in (-25, -14, 0, 14, 25)], 5), C.lerp_r([1.6, 2.7, 3.1, 2.7, 1.6], 21), 10)
        return g.mesh('mouth', angle=180)
    C.put(C.cached('eyes', eyes), C.mat('17120F', .35), 'eyes', hd)
    C.put(C.cached('spark', spark), C.mat('FFFFFF', .4), 'spark', hd)
    C.put(C.cached('brows', brows), dark, 'brows', hd)
    C.put(C.cached('mouth', mouth), C.mat(shade(C.SKIN[skin], .5), .6), 'mouth', hd)
    # collar, seams, cuffs
    body = P['body']
    trim = C.mat(shade(top, .74), .9)
    n, t = V((-.83, 0, .56)), V((.56, 0, .83))

    def collar():
        g = C.Geo()
        c = C.SHO + V((44, 0, 66))
        pts = [c + V((62*math.cos(a), 60*math.sin(a), -26*math.cos(a))) for a in [2*math.pi*i/40 for i in range(41)]]
        return g.tube(pts, (9, 9), 12, 'flat').mesh('collar', angle=180)
    C.put(C.cached('collar', collar), trim, 'collar', body)

    def cuff():
        L = C.ARM2 - 8
        return C.Geo().tube([(0, 0, L - 26), (0, 0, L - 2)], [(36, 37), (35.5, 36)], 28, 'flat').mesh('cuff', angle=60)
    for s in (1, -1):
        C.put(C.cached('cuff', cuff), trim, 'cuff', P['fa'][s])
        C.put(C.cached('hem', lambda: C.Geo().tube([(0, 0, C.SHIN - 34), (0, 0, C.SHIN - 4)], [(42, 45), (41.5, 44.5)], 28, 'flat').mesh('hem', angle=60)), C.mat(shade(legs, .78), .9), 'hem', P['shin'][s])

        def laces():
            g = C.Geo()
            for i in range(4):
                x = -78 + 21*i
                z = 78 - 8.6*i
                g.tube([(x, -17, z - 5), (x + 4, 0, z + 2), (x, 17, z - 5)], 2.6, 8)
            return g.mesh('laces', angle=180)
        C.put(C.cached('laces', laces), C.mat(shade(shoes, .68), .8), 'laces', P['shoe'][s])
    if bag:
        c = V((418, 0, 1352)) + n*128

        def pack():
            return C.Geo().tube([c - t*158, c - t*60 + n*10, c + t*60 + n*8, c + t*142 - n*14], [(104, 44), (122, 66), (118, 62), (92, 38)], 30, side=(0, 1, 0)).mesh('bag', voxel=7, smooth=5)

        def pocket():
            return C.Geo().tube([c - t*118 + n*58, c - t*10 + n*66], [(84, 26), (84, 24)], 24, side=(0, 1, 0)).mesh('pocket', voxel=5, smooth=4)

        def straps():
            g = C.Geo()
            for s in (1, -1):
                y = s*92
                g.tube(C.curve([c + t*128 - n*30 + V((0, y*.75, 0)), C.SHO + V((-30, y, 74)), C.SHO + V((44, y, 40)), C.SHO + V((62, y, -46)), V((432, y*1.16, 1262)), V((350, y*1.34, 1190)), c - t*138 - n*36 + V((0, y, 0))], 7), (15, 4.5), 12, side=(0, 1, 0))
            g.tube([c - t*96 + n*88 + V((0, -58, 0)), c - t*96 + n*88 + V((0, 58, 0))], 3, 8)
            return g.tube(C.curve([c + t*146 + V((0, -22, 0)), c + t*182 - n*6, c + t*146 + V((0, 22, 0))], 6), 6, 10).mesh('straps', angle=60)
        C.put(C.cached('pack', pack), cloth(bag), 'bag', body)
        C.put(C.cached('pocket', pocket), cloth(shade(bag, .86)), 'pocket', body)
        C.put(C.cached('straps', straps), C.mat(shade(bag, .6), .9), 'straps', body)
    return P


def kit(B, kind):
    """what makes the four bicycles different"""
    root, st = B['root'], B['steer']
    at = C.BAR - C.A0
    if kind == 'basket':
        def wicker():
            g = C.Geo()
            c = at + V((196, 0, -78))
            for i in range(9):
                z, k = -96 + 24*i, .84 + .02*i
                p = [(118*k, 168*k), (-118*k, 168*k), (-118*k, -168*k), (118*k, -168*k)]
                p.append(p[0])
                g.tube([c + V((x, y, z)) for x, y in p], 6.5 if i < 8 else 10, 8)
            for i in range(28):
                a = 2*math.pi*i/28
                x, y = max(-1, min(1, 1.5*math.cos(a))), max(-1, min(1, 1.5*math.sin(a)))
                g.tube([c + V((118*x*.84, 168*y*.84, -96)), c + V((118*x, 168*y, 96))], 4.4, 6)
            return g.box(c + V((-98, -140, -100)), c + V((98, 140, -90))).mesh('basket', angle=60)
        C.put(C.cached('basket', wicker), C.mat('A98660', .85), 'basket', st)
    if kind == 'rack':
        def tubes():
            g = C.Geo()
            for s in (1, -1):
                g.tube([(230, s*56, 742), (-210, s*56, 742)], 6, 10).tube([(0, s*66, 349), (-60, s*58, 742)], 5.5, 10)
                g.tube([(0, s*66, 349), (60, s*58, 742)], 5.5, 10)
            for x in (-205, -90, 40, 170):
                g.tube([(x, -56, 742), (x, 56, 742)], 5.5, 10)
            return g.mesh('rack', angle=60)

        def bags():
            g = C.Geo()
            for s in (1, -1):
                g.tube([(-70, s*122, 470), (-70, s*122, 690)], [(118, 42), (126, 48)], 26, side=(1, 0, 0))
            return g.mesh('panniers', voxel=7, smooth=4)
        C.put(C.cached('rack', tubes), C.STEEL(), 'rack', root)
        C.put(C.cached('panniers', bags), cloth('6B5F4C'), 'panniers', root)
    if kind in ('bottle', 'rack'):
        a, b = C.BB + V((4, 0, 6)), C.A0 + C.UPA*474
        d = (b - a).normalized()
        up = V((-d.z, 0, d.x))
        c = a + d*250 + up*62
        C.put(C.cached('bottle', lambda: C.Geo().tube([c - d*70, c + d*62, c + d*76, c + d*98], [34, 34, 22, 15], 26).mesh('bottle')), C.mat('CDB99E', .5), 'bottle', root)
    if kind != 'plain':
        C.put(C.cached('bell', lambda: C.Geo().ball(at + V((2, 118, 24)), (15, 15, 13)).mesh('bell')), C.STEEL(), 'bell', st)


# ---------------------------------------------------------------- standing, hands, phones
GROUND = V((470, 0, 962))                            # the hips of somebody who stands over the bicycle


def upper(P, hip, lean, twist, head):
    """lean: degrees the back comes up; twist: turn of the shoulders, left is plus; head: roll, pitch, yaw in degrees"""
    M = T3(hip) @ RZ(twist) @ RY(-lean) @ T3(-C.HIP)
    P['body'].matrix_local = M
    P['seat'].matrix_local = T3(hip) @ RZ(twist*.3) @ T3(-C.HIP)
    P['head'].location = M @ (C.HEAD*S)
    P['head'].rotation_mode = 'XYZ'
    P['head'].rotation_euler = [math.radians(a) for a in head]
    return M


def mixm(A, B, w):
    return Matrix.LocRotScale(A.translation.lerp(B.translation, w), A.to_quaternion().slerp(B.to_quaternion(), w), None)


def stand(P, w=1., feet=(1, -1), twist=0., head=(0, 0, 0), hands=None, crank=.35, lean=24., yaw=0., hip=None, steer=0., spin=0.):
    """w: 0 sits and holds the bar, 1 stands over the bicycle. feet: which sides are on the ground.
    hands: {side: (matrix of the hand in the bicycle's space, wrist in the hand's space, weight)}"""
    B = P['bike']
    C.set_pose(P, 0, 2.9, crank, steer, (0, 0, 0))
    B['rear'].rotation_euler = B['front'].rotation_euler = (0, spin, 0)
    M = upper(P, C.HIP.lerp(hip or GROUND, w), lean*w, twist, head)
    h0 = C.HIP.lerp(hip or GROUND, w)
    for s in (1, -1):
        shoe = P['shoe'][s].matrix_basis.copy()
        if s in feet:
            g = Matrix.Translation(V((h0.x + 118 + 24*s, s*205, -9))*S) @ RZ(s*9)
            shoe = mixm(shoe, g, w)
        P['shoe'][s].matrix_local = shoe
        an = (shoe @ (C.ANKLE*S))/S
        hp = h0 + V((0, s*C.HIPY, 0))
        kn = C.bend(hp, an, C.THIGH, C.SHIN, V((1, s*.12, .2)))
        P['thigh'][s].matrix_local = C.along(hp, kn, V((1, 0, 0)))
        P['shin'][s].matrix_local = C.along(kn, an, V((1, 0, 0)))
        q = Quaternion(C.UPA, steer)
        wr = C.A0 + q @ (P['wrist'][s] - C.A0)
        rest = P['rest'][s]
        if hands and s in hands:
            H, wp, k = hands[s]
            tip = (H @ (V(wp)*S))/S
            wr = wr.lerp(tip, k)
        sh = (M @ ((C.SHO + V((0, s*C.SHOY, 0)))*S))/S
        far = (wr - sh).length
        if far > C.ARM1 + C.ARM2 - 2:
            print('REACH', s, round(far))
        el = C.bend(sh, wr, C.ARM1, C.ARM2, V((-.35, s*.6, -1)))
        P['ua'][s].matrix_local = C.along(sh, el, V((1, 0, 0)))
        P['fa'][s].matrix_local = C.along(el, wr, V((1, 0, 0)))
        o = P['hand'][s]
        if hands and s in hands and not o.hide_render:
            o.matrix_local = mixm(rest, T3(-C.A0) @ hands[s][0], hands[s][2])
        else:
            o.matrix_local = rest


def moving(P):
    return C.moving(P) + [P['body'], P['seat'], *P['hand'].values(), *P.get('extra', [])]


PHONE = (72., 151., 8.6)
WRIST = V((12, -120, -30))                           # of the hand that holds a phone, in the phone's space


def phone(folder, page, parent=None):
    """x right, y up, z out of the glass, the middle at 0"""
    e = C.empty('phone', parent)
    w, h, d = PHONE

    def outline(k, r):
        a, b = w/2 - k, h/2 - k
        return [(sx*(a - r) + r*math.cos(t), sy*(b - r) + r*math.sin(t)) for sx, sy, t0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)) for t in [math.radians(t0 + 90*i/8) for i in range(9)]]

    def body():
        g = C.Geo()
        L = [(1.6, -d/2), (.4, -d/2 + .6), (0, -d/2 + 1.8), (0, d/2 - 1.8), (.4, d/2 - .6), (1.4, d/2)]
        v = [(x, y, z) for k, z in L for x, y in outline(k, 11.5 - k)]
        n = 36
        f = [(i*n + j, i*n + (j + 1) % n, (i + 1)*n + (j + 1) % n, (i + 1)*n + j) for i in range(len(L) - 1) for j in range(n)]
        g.add(v, f + [tuple(range(n))[::-1], tuple(range((len(L) - 1)*n, len(L)*n))])
        return g.tube([(-20, 50, -d/2 - 1.6), (-20, 50, -d/2 + 1)], 9, 24, 'flat').tube([(-20, 27, -d/2 - 1.6), (-20, 27, -d/2 + 1)], 9, 24, 'flat').mesh('phone', angle=40)
    C.put(C.cached('phone', body), C.mat('2A2B2B', .35), 'phonebody', e)
    pts = outline(3.2, 8.6)
    me = bpy.data.meshes.new('page')
    me.from_pydata([V((x, y, d/2 + .12))*S for x, y in pts], [], [tuple(range(len(pts)))])
    uv = me.uv_layers.new()
    a, b = w/2 - 3.2, h/2 - 3.2
    for i, (x, y) in enumerate(pts):
        uv.data[i].uv = ((x + a)/(2*a), (y + b)/(2*b))
    N = dict(root=e, screens={}, screen_dir=folder)
    N['screen'] = C.put(me, None, 'page', e)
    m = C.shot(N, page)
    me.materials.append(m)
    N['screen'].material_slots[0].link = 'OBJECT'
    N['screen'].material_slots[0].material = m
    m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = .45
    return N


def holding(skin, right=True, parent=None):
    """the hand around a phone, in the phone's space"""
    def make():
        g = C.Geo()
        g.tube([WRIST + V((2, -14, -4)), WRIST, V((8, -78, -23)), V((3, -34, -20)), V((-2, -8, -18))], [(23, 19), (25, 18), (36, 15), (38, 13), (34, 10)], 26, side=(1, 0, 0))
        for i, (y, r) in enumerate(((-26, 8.), (-43, 8.4), (-59, 8.1), (-73, 7.))):
            g.tube(C.curve([(6, y - 5, -20), (-24, y - 1, -17), (-44, y + 3, -7), (-44, y + 4, 4), (-37 + 1.5*i, y + 5, 11.5)], 5), C.lerp_r([r + 1, r + .5, r, r - .5, r - 1.6], 21), 14)
        g.tube(C.curve([(22, -96, -20), (39, -78, -14), (44, -60, -1), (42, -43, 8), (35, -30, 11)], 5), C.lerp_r([13, 11.5, 9.4, 8.6, 6.8], 21), 14)
        if not right:
            g.mirror()
            g.v = [(-x, -y, z) for x, y, z in g.v]
        return g.mesh('hold', voxel=2, smooth=5)
    return C.put(C.cached('hold%d' % right, make), C.mat(C.SKIN[skin], .6), 'hold', parent)


def facing(at, normal, up=(0, 0, 1)):
    z = V(normal).normalized()
    y = (V(up) - z*V(up).dot(z)).normalized()
    return Matrix.Translation(V(at)*S) @ Matrix((y.cross(z), y, z)).transposed().to_4x4()


def open_hand(skin, s, parent):
    """flat hand: wrist at 0, fingers along +Z, palm towards +X; s is the side"""
    def make():
        g = C.Geo().tube([(0, 0, -20), (0, 0, 8), (0, 0, 46), (0, 0, 84)], [(23, 17), (25, 17), (39, 14), (38, 11)], 24, side=(0, 1, 0))
        for i, (y, L) in enumerate(((29, 62), (10, 72), (-10, 67), (-28, 52))):
            g.tube([(0, y, 78), (3, y*1.16, 78 + L*.55), (5, y*1.28, 78 + L)], [9.6, 9, 7.4], 14)
        g.tube(C.curve([(2, 26, 22), (8, 50, 44), (12, 64, 72), (14, 66, 92)], 5), C.lerp_r([13, 11.5, 10, 8], 16), 14)
        if s > 0:
            g.mirror()
        return g.mesh('open', voxel=2.2, smooth=5)
    return C.put(C.cached('open%d' % s, make), C.mat(C.SKIN[skin], .6), 'open', parent)
