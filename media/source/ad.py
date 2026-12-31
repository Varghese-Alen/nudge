"""The film, one shot at a time.
blender -b -P ad.py -- <stl folder> <screens folder> <frame folder> <light|dark> <shot> <percent> <samples> [first last step]"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector as V
import common as C

STL, SCR, OUT, THEME, SHOT, PCT, SPP = sys.argv[sys.argv.index('--') + 1:][:7]
SPAN = [int(x) for x in sys.argv[sys.argv.index('--') + 8:]]
FPS = 24
SPEED = 3600.                                      # mm in one second, 13 km/h
LANE = 1500.                                       # the middle of the left lane
LEN = dict(ride=120, near=66, dial=108, now=54, turn=100, group=120, end=108)
T = C.THEME[THEME]
DARK = THEME == 'dark'
ease = lambda x: (lambda q: q*q*(3 - 2*q))(min(max(x, 0.), 1.))


# ---------------------------------------------------------------- the paper world
def fade(t, near, far):
    d = t.nodes.new('ShaderNodeCameraData')
    m = t.nodes.new('ShaderNodeMapRange')
    m.inputs['From Min'].default_value, m.inputs['From Max'].default_value = near*C.S, far*C.S
    t.links.new(d.outputs['View Distance'], m.inputs['Value'])
    return m.outputs['Result']


SUN, SKY = 3.2, .55
SUNDIR = V((-.42, .52, -.86)).normalized()          # where the light goes


def ground(colour):
    """flat page colour that only takes shadows"""
    m = bpy.data.materials.new('ground')
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    N = lambda k: t.nodes.new('ShaderNode' + k)
    d, s, b, r, x, e, o, f = N('BsdfDiffuse'), N('ShaderToRGB'), N('RGBToBW'), N('MapRange'), N('Mix'), N('Emission'), N('OutputMaterial'), N('Mix')
    d.inputs[0].default_value = (1, 1, 1, 1)
    lit = SUN*abs(SUNDIR.z)/math.pi + SKY
    r.inputs['From Min'].default_value, r.inputs['From Max'].default_value = SKY*.7, lit*.97
    x.data_type = f.data_type = 'RGBA'
    base = C.lin(colour)
    k = 1 - T['shade']
    x.inputs[6].default_value = (base[0]*k, base[1]*k*.99, base[2]*k*.98, 1)
    x.inputs[7].default_value = base
    f.inputs[7].default_value = C.lin(T['bg'])
    t.links.new(d.outputs[0], s.inputs[0])
    t.links.new(s.outputs[0], b.inputs[0])
    t.links.new(b.outputs[0], r.inputs['Value'])
    t.links.new(r.outputs[0], x.inputs[0])
    t.links.new(x.outputs[2], f.inputs[6])
    t.links.new(fade(t, 14000, 60000), f.inputs[0])
    t.links.new(f.outputs[2], e.inputs[0])
    t.links.new(e.outputs[0], o.inputs[0])
    return m


def paper(colour):
    """trees and houses, softer the farther they are"""
    m = C.mat(colour, .95).copy()
    t = m.node_tree
    p, o = t.nodes['Principled BSDF'], t.nodes['Material Output']
    e, x = t.nodes.new('ShaderNodeEmission'), t.nodes.new('ShaderNodeMixShader')
    e.inputs[0].default_value = C.lin(T['bg'])
    t.links.new(fade(t, 9000, 52000), x.inputs[0])
    t.links.new(p.outputs[0], x.inputs[1])
    t.links.new(e.outputs[0], x.inputs[2])
    t.links.new(x.outputs[0], o.inputs[0])
    return m


def slab(a, b, z, m):
    return C.Geo().add([(a[0], a[1], z), (b[0], a[1], z), (b[0], b[1], z), (a[0], b[1], z)], [(0, 1, 2, 3)]).obj(m, 'flat')


HALF = 3100.


def dashes(m, x0, x1, along='x', gap=None):
    g = C.Geo()
    x = x0
    while x < x1:
        if not (gap and gap[0] < x + 750 < gap[1]):
            q = [(x, -55, 6), (x + 1500, -55, 6), (x + 1500, 55, 6), (x, 55, 6)]
            g.add(q if along == 'x' else [(b, a, z) for a, b, z in q][::-1], [(0, 1, 2, 3)])
        x += 4000
    g.obj(m, 'dashes')


def tree(m, trunk, seed):
    rng = np.random.default_rng(seed)
    h = 3300 + 900*rng.random()
    g = C.Geo()
    for i in range(7):
        a = 2.4*i + rng.random()
        r = 0 if i == 0 else 620
        g.ball((r*math.cos(a), r*math.sin(a), h + (rng.random() - .4)*900), 820 + 260*rng.random())
    return C.cached('crown%d' % seed, lambda: g.mesh('crown', voxel=130, smooth=10)), C.cached('trunk%d' % seed, lambda: C.Geo().tube([(0, 0, 0), (0, 0, h)], [95, 62], 14, 'flat').mesh('trunk'))


def plant(x, y, k, seed, mats):
    for me, m in zip(tree(None, None, seed), (mats[seed % 2], mats[2])):
        o = C.put(me, m, 'tree')
        o.location = V((x, y, 0))*C.S
        o.rotation_euler.z = seed*1.7 + x
        o.scale = (k, k, k)


def house(x, y, w, d, h, face, mats):
    """plain block with a row of openings; face is the side with the openings (-1 or 1 in y)"""
    C.Geo().box((x, y, 0), (x + w, y + d, h)).obj(mats[0], 'house')
    g = C.Geo()
    n = max(2, int(w//1900))
    Y = y if face < 0 else y + d
    for fl in range(int(h//2900)):
        for i in range(n):
            cx = x + w*(i + .5)/n
            z = 900 + 2900*fl
            g.box((cx - 420, Y - 25, z), (cx + 420, Y + 25, z + 1350))
    g.obj(mats[1], 'windows')


def light():
    L = bpy.data.lights.new('sun', 'SUN')
    L.energy, L.angle = SUN*(1 if not DARK else .95), math.radians(7)
    o = bpy.data.objects.new('sun', L)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = SUNDIR.to_track_quat('-Z', 'Y').to_euler()
    C.world('FFFFFF', SKY, T['bg'])
    if DARK:                                        # a soft light from behind keeps edges clear on the dark page
        L = bpy.data.lights.new('rim', 'SUN')
        L.energy, L.angle, L.use_shadow = 1.6, math.radians(20), False
        o = bpy.data.objects.new('rim', L)
        bpy.context.scene.collection.objects.link(o)
        o.rotation_euler = V((.5, -.75, -.35)).to_track_quat('-Z', 'Y').to_euler()


def straight_road(x0=-60000, x1=160000):
    slab((-200000, -200000), (300000, 200000), 0, ground(T['bg']))
    slab((x0, -HALF), (x1, HALF), 2, ground(T['road']))
    ln = ground(T['line'])
    dashes(ln, x0, x1)
    k = ground(T['kerb'])
    for s in (1, -1):
        slab((x0, s*HALF - 60), (x1, s*HALF + 60), 4, k)


def scenery(x0, x1, sides=(1, -1), near=6200):
    M = [paper(T['tree']), paper(T['tree2']), paper(C.THEME['light']['tree2'] if not DARK else '4A463B')]
    W = [paper(T['wall']), paper(T['wall2'])]
    rng = np.random.default_rng(4)
    for s in sides:
        x = x0
        while x < x1:
            plant(x + 1500*rng.random(), s*(near + 900*rng.random()), .85 + .4*rng.random(), int(rng.integers(0, 5)), M)
            x += 6500
        x = x0
        while x < x1:
            w = 7000 + 5000*rng.random()
            house(x, 13500 if s > 0 else -13500 - 6000, w, 6000, 3300 + 2900*int(rng.integers(0, 3)), -s, W)
            x += w + 1500 + 5000*rng.random()


# ---------------------------------------------------------------- moving along the road
def turn_path(radius=5200., ramp=2600.):
    """right turn: heading +X in the left lane, then heading -Y in the left lane of the crossing road at x = 0.
    The bend starts and ends softly. Returns functions of the distance s; the bend begins at s = 0"""
    k = 1/radius
    arc = (math.pi/2)/k - ramp
    L = arc + 2*ramp
    s = np.arange(0, L + 1, 5.)
    cur = k*np.clip(np.minimum(s/ramp, (L - s)/ramp), 0, 1)
    cur *= (math.pi/2)/np.trapezoid(cur, s)
    psi = -np.concatenate([[0], np.cumsum((cur[1:] + cur[:-1])/2*np.diff(s))])
    x = np.concatenate([[0], np.cumsum((np.cos(psi[1:]) + np.cos(psi[:-1]))/2*np.diff(s))])
    y = np.concatenate([[0], np.cumsum((np.sin(psi[1:]) + np.sin(psi[:-1]))/2*np.diff(s))])
    ox, oy = LANE - x[-1], LANE                      # end in the left lane: heading -Y, left is +X

    def at(d):
        if d <= 0:
            return V((ox + d, oy, 0)), 0., 0.
        if d >= s[-1]:
            return V((ox + x[-1], oy + y[-1] - (d - s[-1]), 0)), -math.pi/2, 0.
        q = lambda a: float(np.interp(d, s, a))
        return V((ox + q(x), oy + q(y), 0)), q(psi), q(cur)
    return at, s[-1], ox


line = lambda y: (lambda d: (V((d, y, 0)), 0., 0.))


def ride_frame(P, f, d, path, gear=2.9, phase=0., look=(0, 0), sway=True):
    p, psi, k = path(d)
    lean = math.atan(SPEED**2*k/9810)
    c = phase + d/(gear*1000)*2*math.pi
    wob = math.radians(.55)*math.sin(c) if sway else 0   # the bicycle rocks a little with every push
    steer = -math.atan(1060*k)/math.cos(math.radians(19)) - wob*.8
    P['bike']['root'].rotation_mode = 'QUATERNION'
    P['bike']['root'].location = p*C.S
    P['bike']['root'].rotation_quaternion = Quaternion((0, 0, 1), psi) @ Quaternion((1, 0, 0), lean + wob)
    P['head'].rotation_mode = 'XYZ'
    C.set_pose(P, d, gear, phase, steer, (-lean*.7 - wob, look[1], look[0]))
    C.key(C.moving(P), f)
    return P['bike']['root'].matrix_basis.copy()


def cut(o, m, f):
    """change of screen between two frames"""
    o.material_slots[0].material = m


# ---------------------------------------------------------------- the pointing hand, in Nudge's own space (mm), tip on the dial
TIP = V((4.4, 14.6, 0))


def pointing_hand(parent, sleeve, skin):
    e = C.empty('finger', parent)
    n = lambda *a: V(a).normalized()
    t = V((5.2, 14.3, 20.8))
    dip = t + 22*n(.70, -.44, .56)
    pip = dip + 26*n(.76, -.50, .42)
    mcp = pip + 45*n(.83, -.55, .10)
    d = n(-.83, .55, 0)
    L = n(.55, .83, .06)
    wrist = mcp - d*86 + L*20 + V((0, 0, 2))
    g = C.Geo()
    g.tube([t, t + (dip - t)*.5, dip, dip + (pip - dip)*.5, pip, pip + (mcp - pip)*.5, mcp], [(6.6, 6.2), (7.6, 7.0), (7.9, 7.6), (8.0, 7.7), (9.3, 9.2), (9.0, 8.9), (11.2, 11)], 24, side=L)
    for i, (o, back, ln, r) in enumerate(((20.5, 3, 44, 9.4), (39.5, -4, 41, 9), (56.5, -14, 33, 7.8))):
        k = mcp + L*o + d*back + V((0, 0, -1.5*i))
        a = k + ln*n(*(d*.62 + V((0, 0, -.78))))
        b = a + ln*.62*n(*(d*-.45 + V((0, 0, -.90))))
        c = b + ln*.42*n(*(d*-.95 + V((0, 0, -.1))))
        g.tube(C.curve([k, a, b, c], 6), C.lerp_r([r + 1.4, r + .4, r - .4, r - 1.4], 19), 20)
        g.tube([wrist + L*(o - 28)*.55, k], [14, r + 2.5], 20)
    g.tube([wrist, mcp], [17, 11.5], 22)
    g.tube([wrist + d*20 + L*2 + V((0, 0, -8)), mcp - d*22 + L*26 + V((0, 0, -9))], [18, 17], 22)
    # thumb, relaxed beside the finger
    a = wrist + d*22 - L*13 + V((0, 0, -10))
    g.tube(C.curve([wrist + d*6 - L*2 + V((0, 0, -6)), a, a + d*34 - L*15 + V((0, 0, -5)), a + d*62 - L*12 + V((0, 0, -8)), a + d*82 - L*6 + V((0, 0, -10))], 6), C.lerp_r([15, 15, 11.5, 10, 8], 25), 22)
    g.tube([wrist - d*46, wrist - d*10, wrist + d*12], [(26, 20), (25, 18), (27, 17)], 28, side=L)
    C.put(g.mesh('hand', voxel=.9, smooth=9), skin, 'hand', e)
    # finger nail
    ax = (t - dip).normalized()
    up = (V((0, 0, 1)) - ax*ax.z).normalized()
    side = ax.cross(up)
    M = Matrix((ax, side, up)).transposed()
    C.put(C.Geo().ball(t + up*5.6 + ax*.8, (6.0, 4.7, 1.55), 28, M).mesh('nail', angle=180), C.mat('A87455', .4), 'nail', e)
    C.put(C.Geo().tube([wrist - d*330, wrist - d*120, wrist - d*34, wrist - d*30, wrist - d*31], [(46, 44), (36, 31), (32, 26), (31, 25), (27, 21)], 40, 'flat', side=L).mesh('sleeve', angle=70), sleeve, 'sleeve', e)
    return e


# ---------------------------------------------------------------- shots
TEAM = [dict(top='48252F', legs='26282A', helmet='F2EADC', skin=0, shoes='E7D4BB'),
        dict(top='D9C3A3', legs='3A3632', helmet='48252F', skin=1, hair='tail', shoes='F2EADC'),
        dict(top='857861', legs='232527', helmet='26282A', skin=2, shoes='E7D4BB'),
        dict(top='3A3F42', legs='6B5F4C', helmet='E7D4BB', skin=3, hair='bun', shoes='F2EADC')]
PAINT = ('48252F', '2B3033', 'CDB896', '6B5F4C')


def team(i, screen='01-turn'):
    B = C.bicycle(PAINT[i])
    N = C.nudge_on_bar(B, STL, SCR, screen)
    P = C.rider(B, **TEAM[i])
    P['nudge'] = N
    return P


def camkey(c, f, *a, **k):
    old = c.rotation_quaternion.copy()
    C.aim(c, *a, **k)
    if old.dot(c.rotation_quaternion) < 0:
        c.rotation_quaternion.negate()
    c.keyframe_insert('location', frame=f)
    c.keyframe_insert('rotation_quaternion', frame=f)


def ride(n):
    straight_road()
    scenery(-20000, 90000, (1,))
    P = team(0)
    c = C.camera(50)
    for f in range(-1, n + 2):
        d = SPEED*f/FPS
        ride_frame(P, f, d, line(LANE), phase=.6, look=(math.radians(-3), math.radians(4)))
        u = ease(f/n*.9 + .05)
        camkey(c, f, (d + 3900 - 1700*u, LANE - 4950 + 150*u, 1250), (d + 600 - 30*u, LANE, 890))


def bike_view(c, P, f, M, eye, to, roll=0.):
    """camera that rides along, fixed to the bicycle"""
    a, b = M @ (V(eye)*C.S), M @ (V(to)*C.S)
    camkey(c, f, a/C.S, b/C.S, up=(M.to_3x3() @ V((.35, 0, 1))))


NAV = C.BAR + V((0, C.SIDE, 0))
NRM = V((-math.cos(math.radians(C.TILT)), 0, math.sin(math.radians(C.TILT))))
NUP = V((math.sin(math.radians(C.TILT)), 0, math.cos(math.radians(C.TILT))))


def hide_body(P, right=False):
    """parts that would stand in front of a camera at the rider's eyes"""
    for o in P['bike']['root'].children_recursive:
        if o.name.split('.')[0] in ('body', 'seat', 'face', 'helmet', 'vents', 'chin', 'hair', 'thigh', 'shin', 'shoe', 'sole', 'saddle', 'post'):
            o.hide_render = True
    if right:
        P['ua'][-1].hide_render = P['fa'][-1].hide_render = True
        [setattr(o, 'hide_render', True) for o in P['bike']['steer'].children if o.name.startswith('hand') and o.matrix_local.translation.y < 0]


def dof(c, P, stop=5.6):
    c.data.dof.use_dof = True
    c.data.dof.focus_object = P['nudge']['p04_dial']
    c.data.dof.aperture_fstop = stop*C.S*10


def eye(r, up=27., side=6.):
    """a point behind Nudge, r mm away, low enough to see the road ahead"""
    a, b = math.radians(up), math.radians(side)
    return V((-math.cos(a)*math.cos(b), math.cos(a)*math.sin(b), math.sin(a)))*r


def near(n):
    straight_road()
    scenery(0, 120000, (1, -1), 4800)
    P = team(0)
    hide_body(P)
    c = C.camera(35)
    for f in range(-1, n + 2):
        d = 20000 + SPEED*f/FPS
        M = ride_frame(P, f, d, line(LANE), phase=.6)
        u = f/n
        bike_view(c, P, f, M, NAV + eye(520 - 40*u, 27, 7), NAV + V((40, 30, 40)))
    dof(c, P, 8)


def dial(n):
    straight_road()
    scenery(0, 130000, (1, -1), 4800)
    P = team(0)
    hide_body(P, True)
    N = P['nudge']
    e = pointing_hand(N['root'], C.mat(TEAM[0]['top'], .9), C.mat(C.SKIN[0], .55))
    c = C.camera(40)
    k = N['p04_dial']
    # in: 10..30, turn: 38..50, out: 62..84
    for f in range(-1, n + 2):
        d = 34000 + SPEED*f/FPS
        M = ride_frame(P, f, d, line(LANE), phase=.6)
        a = -math.radians(30)*ease((f - 38)/11)
        away = 1 - ease((f - 8)/22) + ease((f - 60)/24)
        k.rotation_euler = (0, 0, a)
        k.keyframe_insert('rotation_euler', frame=f)
        mid = V((0, 14.6, 0))
        q = mid + Matrix.Rotation(a, 3, 'Z') @ (TIP - mid)
        R = Matrix.Translation(q) @ Matrix.Rotation(a*.35, 4, 'Z') @ Matrix.Translation(-TIP)
        e.location = (R.translation + V((230, -120, 70))*away)*C.S
        e.rotation_euler = (0, 0, a*.35 - .22*away)
        e.keyframe_insert('location', frame=f)
        e.keyframe_insert('rotation_euler', frame=f)
        u = f/n
        bike_view(c, P, f, M, NAV + eye(262 - 12*u, 36), NAV + V((0, -6, 6)))
    dof(c, P, 5.6)
    return {0: '01-turn', 45: '15-map'}, N


def junction():
    slab((-200000, -200000), (300000, 200000), 0, ground(T['bg']))
    road, ln, k = ground(T['road']), ground(T['line']), ground(T['kerb'])
    # both roads as one shape with round corners, so nothing overlaps
    r, h, F = 3200., HALF, 90000.

    def outline(o):
        w = h + o
        q = r - o
        pts = []
        for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            cx, cy = sx*(w + q), sy*(w + q)
            corner = [(cx - sx*q*math.cos(t), cy - sy*q*math.sin(t)) for t in np.linspace(0, math.pi/2, 14)]   # from the side road to the main road
            corner = [(sx*F, sy*w)] + corner[::-1] + [(sx*w, sy*F)]
            pts.append(corner if sx*sy > 0 else corner[::-1])
        return [p for c in pts for p in c]
    for o, z, m in ((60, 2, k), (-60, 4, road)):
        pts = outline(o)
        me = bpy.data.meshes.new('road')
        me.from_pydata([(x*C.S, y*C.S, z*C.S) for x, y in pts], [], [tuple(range(len(pts)))])
        me.update()
        if me.polygons[0].normal.z < 0:
            me.flip_normals()
        C.put(me, m, 'road')
    dashes(ln, -88000, 88000, 'x', (-6800, 6800))
    dashes(ln, -88000, 88000, 'y', (-6800, 6800))
    M = [paper(T['tree']), paper(T['tree2']), paper(C.THEME['light']['tree2'] if not DARK else '4A463B')]
    W = [paper(T['wall']), paper(T['wall2'])]
    rng = np.random.default_rng(9)
    for sx in (1, -1):
        for sy in (1, -1):
            for i in range(7):
                if sx > 0 > sy:                    # room for the camera
                    continue
                u = 9000 + 6500*i
                plant(sx*(u + 900*rng.random()), sy*(6200 + 700*rng.random()), .85 + .4*rng.random(), int(rng.integers(0, 5)), M)
                if i:
                    plant(sx*(6200 + 700*rng.random()), sy*(u + 900*rng.random()), .85 + .4*rng.random(), int(rng.integers(0, 5)), M)
            for i in range(4):
                w = 8500.
                x = 13000 + i*11500
                house(x if sx > 0 else -x - w, 13500 if sy > 0 else -19500, w, 6000, 3300 + 2900*int(rng.integers(0, 3)), -sy, W)


def now(n):
    junction()
    at, L, ox = turn_path()
    P = team(0, '03-now')
    hide_body(P)
    c = C.camera(40)
    for f in range(-1, n + 2):
        d = -5000 + SPEED*f/FPS
        M = ride_frame(P, f, d, at, phase=.6)
        bike_view(c, P, f, M, NAV + eye(296, 21), NAV + V((0, 14, 22)))
    dof(c, P, 5.6)


def turn(n):
    junction()
    at, L, ox = turn_path()
    P = team(0, '03-now')
    c = C.camera(48)
    for f in range(-1, n + 2):
        d = -2500 + SPEED*f/FPS
        M = ride_frame(P, f, d, at, phase=.6, look=(math.radians(-26)*ease((d + 2500)/3000)*(1 - ease((d - L + 3500)/3500)), 0))
        p = M @ (V((500, 0, 850))*C.S)/C.S
        u = f/n
        camkey(c, f, (7900 - 300*u, -10200, 2900 - 900*u), V((p.x*.86 + 100, p.y*.86, 860)))


def group(n):
    straight_road()
    scenery(-20000, 90000, (1,))
    where = ((0, 1500), (-2450, 2250), (-2750, 800), (-5150, 1500))
    R = [team(i) for i in range(4)]
    c = C.camera(44)
    for f in range(-1, n + 2):
        s = SPEED*f/FPS
        for i, P in enumerate(R):
            x, y = where[i]
            drift = 90*math.sin(f/n*2.6 + i*1.9)
            t = f/n
            look = [(-3 + 0*t, 3), (-16*ease((t - .15)*4)*(1 - ease((t - .7)*4)), 2), (20*ease((t - .1)*4)*(1 - ease((t - .62)*4)), 2), (-4, 3)][i]
            ride_frame(P, f, s + x + drift, line(y), gear=(2.9, 3.05, 2.8, 2.95)[i], phase=(.6, 2.4, 4.4, 5.6)[i], look=tuple(math.radians(a) for a in look))
        u = ease(f/n*.9 + .05)
        camkey(c, f, (s + 4700 - 1000*u, -5000 - 300*u, 1500), (s - 1450 - 250*u, 1500, 830))


def end(n):
    sc.render.engine = 'CYCLES'
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.device = 40, True, 'GPU'
    q = bpy.context.preferences.addons['cycles'].preferences
    for t in ('OPTIX', 'CUDA'):
        q.compute_device_type = t
        q.get_devices()
        if any(x.type == t for x in q.devices):
            break
    sc.render.use_persistent_data = True
    sc.cycles.denoiser = 'OPTIX'
    for x in q.devices:
        x.use = x.type != 'CPU'
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = 'RGBA'
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    C.Geo().add([(-60000, -60000, 0), (60000, -60000, 0), (60000, 60000, 0), (-60000, 60000, 0)], [(0, 1, 2, 3)]).obj(C.mat('E7D4BB', .9), 'floor').is_shadow_catcher = True
    C.world('FFFFFF', .5 if not DARK else .3)       # the same light as the still pictures
    for a, p, k, s in (((-320, -260, 420), 215, .9, 300), ((420, 60, 200), 35, 2., 220), ((40, 460, 260), 60, 1.7, 260)):
        C.area(V(a) + V((0, 0, 45)), (0, 0, 45), p*(k if DARK else 1), s)
    N = C.nudge(STL, SCR, '01-turn', holder=False)
    c = C.camera(85)
    r = N['root']
    for f in range(-1, n + 2):
        a = -58 + 36*(1 - (1 - min(max(f/84, 0), 1))**3)
        r.matrix_world = Matrix.Rotation(math.radians(a), 4, 'Z') @ Matrix.Rotation(math.pi/2, 4, 'X')
        r.rotation_mode = 'QUATERNION'
        C.key([r], f)
        camkey(c, f, (0, -600, 140), (0, 0, 46.5))
    c.data.shift_x = .17


sc = C.reset('BLENDER_EEVEE')
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
light()
n = LEN[SHOT]
got = globals()[SHOT](n)
r = sc.render
r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, int(PCT)
r.fps = FPS
r.image_settings.file_format = 'PNG'
e = sc.eevee
e.taa_render_samples = int(SPP)
e.use_shadows = True
r.use_motion_blur = True
r.motion_blur_shutter = .42
for k, v in dict(use_raytracing=True, ray_tracing_method='SCREEN', shadow_ray_count=2, shadow_step_count=6, motion_blur_steps=2, fast_gi_method='GLOBAL_ILLUMINATION').items():
    try:
        setattr(e, k, v)
    except Exception as x:
        print('no', k, x)
a, b, step = (SPAN + [0, n - 1, 1][len(SPAN):])[:3]
os.makedirs(OUT, exist_ok=True)
import time
for f in range(a, b + 1, step):
    if got:
        name = [v for q, v in sorted(got[0].items()) if q <= f][-1]
        got[1]['screen'].material_slots[0].material = C.shot(got[1], name)
    p = os.path.join(OUT, '%s_%04d.png' % (SHOT, f))
    if os.path.exists(p) and os.path.getsize(p) > 1000 and not SPAN:
        continue
    t0 = time.time()
    sc.frame_set(f)
    r.filepath = p
    bpy.ops.render.render(write_still=True)
    print('FRAME', f, round(time.time() - t0, 2), flush=True)
