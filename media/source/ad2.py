"""The second film, one shot at a time.
blender -b -P ad2.py -- <stl folder> <screens folder> <frame folder> <light|dark> <shot> <percent> <samples> [first last step]"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector as V
import common as C
import people as H
from street import Street, wind

if os.name == 'nt':                                 # other programs come first
    import ctypes
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x4000)
STL, SCR, OUT, THEME, SHOT, PCT, SPP = sys.argv[sys.argv.index('--') + 1:][:7]
SPAN = [int(x) for x in sys.argv[sys.argv.index('--') + 8:]]
FPS = 24
SPEED = 3600.                                      # mm in one second, 13 km/h
LANE = 1500.                                       # the middle of the left lane
LEN = dict(open=96, click=96, ride=108, near=60, now=48, turn=96, reach=36, rdial=108, meet=84, scan=132, gmap=60, together=96, far=84, wait=168, group=96, end=134)
TICK = []                                          # called before every frame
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


ST = Street(THEME, paper)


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


def scenery(x0, x1, sides=(1, -1), near=6200, seed=4, free=None, extras=True):
    """free: a stretch (x0, x1) on the left side without trees and lamps"""
    rng = np.random.default_rng(seed)
    for s in sides:
        ST.pavement(x0, x1, s, HALF)
        ok = lambda x: not (free and s > 0 and free[0] < x < free[1])
        x, i = x0, 0
        while x < x1:
            X = x + 1300*rng.random()
            if ok(X):
                ST.tree(X, s*(near + 500*rng.random()), .85 + .3*rng.random(), int(rng.integers(0, 4)))
            if ok(X + 3300):
                (ST.lamp if i % 2 == 0 else lambda a, b, c: ST.bush(a, b, 1.05, i % 3, True))(X + 3300, s*(near - 1500 if i % 2 == 0 else near + 1500), s)
            if extras and i % 3 == 1 and ok(X + 1700):
                ST.bench(X + 1700, s*(near + 900), 0 if s > 0 else 180)
            for k in range(2):
                ST.bush(X + 2100*k - 700, s*(12400 + 300*k), 1.15, (i + k) % 3)
            x += 6800
            i += 1
        x, i = x0, 0
        while x < x1:
            w = 7400 + 2300*int(rng.integers(0, 3))
            ST.house(x, s*13400, w, 6000, 1 + int(rng.integers(0, 3)), -s, 10*i + (3 if s > 0 else 7))
            x += w + (300 if i % 3 else 3200)
            i += 1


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
TEAM = [dict(top='48252F', legs='26282A', helmet='F2EADC', skin=0, shoes='E7D4BB'),                                  # you
        dict(top='D9C3A3', legs='3A3632', helmet='48252F', skin=1, hair='tail', shoes='F2EADC', hairc='2A1A12'),      # Anna, A1
        dict(top='857861', legs='232527', helmet='26282A', skin=2, shoes='E7D4BB', bag='CDB896'),                      # Arun, AR
        dict(top='4B555B', legs='6B5F4C', helmet='E7D4BB', skin=3, shoes='F2EADC', bag='48252F', hairc='3A2A1C')]      # Adam, 07
PAINT = ('48252F', '7E8576', 'CDB896', '2B3033')
KIT = ('bell', 'basket', 'rack', 'bottle')


def team(i, screen='01-turn'):
    B = C.bicycle(PAINT[i])
    N = C.nudge_on_bar(B, STL, SCR, screen)
    C.point(N, 0 if screen.startswith('group') else -60)          # the red mark: Arrow is the left light
    P = H.rider(B, **TEAM[i])
    H.kit(B, KIT[i])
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
    scenery(-14000, 62000, (1,))
    ST.birds((9000, 15000, 7200), 6, n)
    ST.scooter(7600, 7300, 168)
    ST.dog(11800, 4600, -110)
    P = team(0)
    c = C.camera(50)
    for f in range(-1, n + 2):
        d = SPEED*f/FPS
        ride_frame(P, f, d, line(LANE), phase=.6, look=(math.radians(-3), math.radians(4)))
        u = ease(f/n*.9 + .05)
        camkey(c, f, (d + 3700 - 1700*u, LANE - 4650 + 150*u, 1250), (d + 600 - 30*u, LANE, 900))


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
        if o.name.split('.')[0] in ('body', 'seat', 'face', 'helmet', 'vents', 'chin', 'hair', 'thigh', 'shin', 'shoe', 'sole', 'saddle', 'post', 'bag', 'pocket', 'straps', 'collar', 'eyes', 'spark', 'brows', 'mouth', 'laces', 'hem'):
            o.hide_render = True
    if right:
        P['ua'][-1].hide_render = P['fa'][-1].hide_render = True
        for o in P['fa'][-1].children:
            o.hide_render = True
        [setattr(o, 'hide_render', True) for o in P['bike']['steer'].children if o.name.startswith('hand') and o.matrix_local.translation.y < 0]


def dof(c, P, stop=5.6):
    sharp(c, P['nudge'], stop*.22)                 # the whole front is sharp, the road stays a little soft


def eye(r, up=27., side=6.):
    """a point behind Nudge, r mm away, low enough to see the road ahead"""
    a, b = math.radians(up), math.radians(side)
    return V((-math.cos(a)*math.cos(b), math.cos(a)*math.sin(b), math.sin(a)))*r


def near(n):
    straight_road()
    scenery(18000, 80000, (1, -1), 5000)
    P = team(0)
    hide_body(P)
    c = C.camera(35)
    for f in range(-1, n + 2):
        d = 20000 + SPEED*f/FPS
        M = ride_frame(P, f, d, line(LANE), phase=.6)
        u = f/n
        bike_view(c, P, f, M, NAV + eye(520 - 40*u, 27, 7), NAV + V((40, 30, 40)))
    dof(c, P, 8)


def choose(N, screens, picks, off):
    """the small lights round the dial: one for each screen, the chosen one bright.   picks: {frame: choice}; dark again at frame off"""
    ang = {1: [0], 2: [-30, 30], 3: [-60, 0, 60], 4: [-60, -30, 30, 60], 5: [-60, -30, 0, 30, 60]}[len(screens)]
    lamps = []
    for a in ang:
        x, y = 10.4*math.sin(math.radians(a)), 14.6 + 10.4*math.cos(math.radians(a))
        m = bpy.data.materials.new('lamp')
        m.use_nodes = True
        t = m.node_tree
        t.nodes.clear()
        q = lambda k: t.nodes.new('ShaderNode' + k)
        e, tr, mx, o, g, sep, ma = q('Emission'), q('BsdfTransparent'), q('MixShader'), q('OutputMaterial'), q('TexCoord'), q('VectorMath'), q('ValToRGB')
        e.inputs[0].default_value = C.lin('FFE9C4')
        sep.operation = 'LENGTH'
        t.links.new(g.outputs['Object'], sep.inputs[0])
        k = q('Math')
        k.operation = 'MULTIPLY'
        k.inputs[1].default_value = 1/(3.6*C.S)
        t.links.new(sep.outputs['Value'], k.inputs[0])
        t.links.new(k.outputs[0], ma.inputs[0])
        ma.color_ramp.elements[0].position, ma.color_ramp.elements[0].color = .145, (1, 1, 1, 1)
        ma.color_ramp.elements[1].position, ma.color_ramp.elements[1].color = 1, (0, 0, 0, 1)
        for pos, v in ((.165, .03), (.262, .03), (.29, .22), (.5, .08)):      # the black ring round the light stays black, the glow starts outside it
            ma.color_ramp.elements.new(pos).color = (v, v, v, 1)
        w = q('Math')
        w.operation = 'MULTIPLY'
        t.links.new(ma.outputs[0], w.inputs[0])
        w.inputs[1].default_value = 0
        t.links.new(w.outputs[0], mx.inputs[0])
        t.links.new(tr.outputs[0], mx.inputs[1])
        t.links.new(e.outputs[0], mx.inputs[2])
        t.links.new(mx.outputs[0], o.inputs[0])
        m.surface_render_method = 'BLENDED'
        d = C.Geo().add([(3.6*math.cos(j*math.pi/20), 3.6*math.sin(j*math.pi/20), 0) for j in range(40)], [tuple(range(40))]).obj(m, 'glow', N['root'])
        d.location = V((x, y, 12.56))*C.S
        d.visible_shadow = False
        lamps.append((w.inputs[1], e.inputs[1], d))

    def tick(f):
        now = [v for k, v in sorted(picks.items()) if k <= f]
        out = 1 - ease((f - off)/4)
        for i, (w, e, d) in enumerate(lamps):
            v = (0 if not now else 1 if i == now[-1] else .32)*out
            w.default_value, e.default_value, d.hide_render = min(1, v*1.0), 1.6 if v > .5 else 1., v < .01
        N['screen'].material_slots[0].material = C.shot(N, screens[now[-1] if now else 0])
    TICK.append(tick)


def reach(n):
    """the finger comes to the dial; the next shot goes on from the same side"""
    straight_road()
    scenery(28000, 80000, (1, -1), 5000)
    P = team(0, '20-next')
    hide_body(P, True)
    N = P['nudge']
    e = pointing_hand(N['root'], H.cloth(TEAM[0]['top']), C.mat(C.SKIN[0], .55))
    c = C.camera(40)
    for f in range(-1, n + 2):
        d = 34000 + SPEED*f/FPS
        M = ride_frame(P, f, d, line(LANE), phase=.6)
        away = 1 - ease((f - 2)/24)
        e.location = V((230, -120, 70))*away*C.S
        e.rotation_euler = (0, 0, -.22*away)
        e.keyframe_insert('location', frame=f)
        e.keyframe_insert('rotation_euler', frame=f)
        bike_view(c, P, f, M, NAV + eye(300 - 34*f/n, 36), NAV + V((0, -6, 6)))
    dof(c, P, 5.6)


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
    rng = np.random.default_rng(9)
    for sx in (1, -1):
        for sy in (1, -1):
            for i in range(6):
                if sx > 0 > sy:                    # room for the camera
                    continue
                u = 9000 + 6500*i
                ST.tree(sx*(u + 900*rng.random()), sy*(6200 + 700*rng.random()), .85 + .3*rng.random(), int(rng.integers(0, 4)))
                if i:
                    ST.tree(sx*(6200 + 700*rng.random()), sy*(u + 900*rng.random()), .85 + .3*rng.random(), int(rng.integers(0, 4)))
                ST.bush(sx*(u + 3000), sy*12300, 1.1, i % 3)
                if i % 2 == 0:
                    ST.lamp(sx*(u + 3200), sy*4700, sy)
            for i in range(4):
                w = 9200.
                x = 13000 + i*10600
                ST.house(x if sx > 0 else -x - w, sy*13500, w, 6000, 1 + int(rng.integers(0, 3)), -sy, 17*i + 5*sx + 3*sy + 30)
    ST.bush(-7200, 7200, 1.2, 1, True)
    ST.scooter(-9500, 8300, 200)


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
    scenery(-14000, 62000, (1,), seed=8)
    ST.birds((9000, 16000, 7600), 5, n, seed=3)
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


# ---------------------------------------------------------------- the group story
def loose(P, f, M, **k):
    """rider who does not ride by himself: M is where the bicycle stands"""
    P['bike']['root'].rotation_mode = 'QUATERNION'
    P['bike']['root'].matrix_local = M
    H.stand(P, **k)
    C.key(H.moving(P), f)


spot = lambda x, y, turn, z=0: Matrix.Translation(V((x, y, z))*C.S) @ Matrix.Rotation(math.radians(turn), 4, 'Z')


def give_phone(P, skin, page, M, s=-1):
    """a phone in the right hand, at M in the bicycle's space"""
    e = C.empty('hold', P['bike']['root'])
    e.rotation_mode = 'QUATERNION'
    e.matrix_local = M
    F = H.phone(SCR, page, e)
    H.holding(skin, True, e)
    P['hand'][s].hide_render = True
    P.setdefault('extra', []).append(e)
    return e, F


def meet(n):
    straight_road()
    scenery(-26000, 34000, (1,), 9300, seed=5, extras=False)
    ST.bench(-2900, 9000, 0)
    ST.dog(1650, 4050, 118)
    ST.scooter(6200, 7600, 190)
    ST.birds((-3000, 16000, 6500), 6, n, seed=2)
    mid = V((0, 6100, 0))
    R = [team(i) for i in range(4)]
    hold = []
    for i, P in enumerate(R):
        look = H.facing((770, -60, 1215), (-.80, .03, .60), (.6, 0, .8))
        hold.append(give_phone(P, TEAM[i]['skin'], 'phone-invite0' if i == 0 else 'phone-scan', look)[0])
    c = C.camera(42)
    for f in range(-1, n + 2):
        for i, P in enumerate(R):
            a = (246, 338, 62, 158)[i]
            r = 1960 + (0, 90, -40, 60)[i]
            q = V((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))*r
            t = f/n
            up = ease((t - .05*i - .12)/.3)                              # they take out the phones
            low = H.facing((640, -190, 1010), (-.75, .1, .66), (.6, 0, .8))
            top = H.facing((770, -60, 1215), (-.80, .03, .60), (.6, 0, .8))
            E = H.mixm(low, top, up)
            hold[i].matrix_local = E
            nod = 6*math.sin(t*5 + i*1.7)
            yaw = [(22, -8), (-20, 6), (16, 0), (-14, 8)][i]
            loose(P, f, spot(mid.x + q.x, mid.y + q.y, a + 180), hands={-1: (E, H.WRIST, 1)}, head=(0, 6 + nod*.4 + 10*up, yaw[0]*(1 - up) + yaw[1]*up), lean=22, steer=math.radians((9, -12, 7, -8)[i]), feet=(1, -1), crank=.3 + i)
        u = ease(f/n)
        camkey(c, f, (-900 + 900*u, -1500 + 500*u, 1950 - 150*u), (60, 6000, 900))


def scan(n):
    """over the shoulders: one phone shows the pattern, two read it. World space around the phone that shows it"""
    straight_road()
    scenery(-6000, 40000, (1, -1), 5200, seed=12, extras=False)
    P = team(0)
    A = V((0, 1500, 1262))
    # the first rider looks at us and holds the phone out
    at = H.facing((905, -215, 1405), (.97, 0, .22))
    e, F = give_phone(P, 0, 'phone-invite0', at)
    root = spot(905, 1500 - 215, 180, -143)
    c = C.camera(40)
    near_ = []
    for i, (y, z, back, yaw, page, done, skin) in enumerate(((132, -26, -186, -9, 'phone-scan', 'phone-A1', 1), (-128, -52, -168, 9, 'phone-scan', 'phone-AR', 2))):
        o = C.empty('scanner', None)
        o.rotation_mode = 'QUATERNION'
        G = H.phone(SCR, page, o)
        H.holding(skin, True, o)
        w = H.WRIST
        s = V((90, -330, -10)) if i == 0 else V((110, -330, 60))
        arm = C.Geo().tube([w + V((2, -20, -4)), w + V((8, -64, -4))], [(24, 19), (28, 25)], 24, 'flat', side=(1, 0, 0)).obj(C.mat(C.SKIN[skin], .6), 'wrist', o)
        g = C.Geo().tube([w + V((7, -56, -4)), w + V((8, -60, -4)), w + s*.6 + V((0, 0, 0)), w + s*1.5], [(33, 30), (37, 34), (42, 40), (52, 50)], 36, 'flat', side=(1, 0, 0))
        g.obj(H.cloth(TEAM[skin]['top']), 'sleeve', o)
        near_.append((o, G, V((back, y, z)), yaw))
    for f in range(-1, n + 2):
        t = f/FPS
        away = ease((f - 104)/24)
        low = H.facing((700, -240, 1080), (.75, 0, .66))
        E = H.mixm(at, low, away)
        e.matrix_local = E
        loose(P, f, root, hands={-1: (E, H.WRIST, 1)}, head=(0, 9 - 5*away, 4 + 3*math.sin(t*1.3)), lean=20, feet=(1, -1))
        for i, (o, G, p, yaw) in enumerate(near_):
            come = 1 - ease((f - 3 - 9*i)/20) + ease((f - 100 - 4*i)/22)
            q = A + p + V((-10, (1 if i == 0 else -1)*70, -300))*come + V((0, 1.6*math.sin(t*2.1 + i), 1.8*math.sin(t*1.7 + 2*i)))
            o.matrix_local = H.facing(q, (-1, math.tan(math.radians(yaw)), .20))
            C.key([o], f)
        camkey(c, f, A + V((-905 + 40*f/n, 0, 70)), A + V((0, -8, 84)))
    c.data.dof.use_dof = True
    c.data.dof.focus_object = F['screen']
    c.data.dof.aperture_fstop = 11*C.S*10
    P['nudge']['root'].hide_render = False

    def tick(f):
        k = sum(f >= q for q in EVENTS['joined'])
        F['screen'].material_slots[0].material = C.shot(F, 'phone-invite%d' % k)
        for i, (o, G, p, yaw) in enumerate(near_):
            G['screen'].material_slots[0].material = C.shot(G, ('phone-A1', 'phone-AR')[i] if f >= EVENTS['joined'][i] else 'phone-scan')
    TICK.append(tick)


EVENTS = dict(joined=(44, 62, 80))


def gmap(n):
    straight_road()
    scenery(18000, 80000, (1, -1), 5000, seed=6)
    P = team(0, 'group')
    hide_body(P)
    c = C.camera(40)
    for f in range(-1, n + 2):
        d = 21000 + SPEED*f/FPS
        M = ride_frame(P, f, d, line(LANE), phase=.6)
        bike_view(c, P, f, M, NAV + eye(300 - 26*f/n, 34), NAV + V((0, 4, 14)))
    dof(c, P, 5.6)


def far(n):
    straight_road()
    scenery(28000, 90000, (1, -1), 5000, seed=7)
    P = team(0, 'group-far')
    hide_body(P)
    c = C.camera(40)
    for f in range(-1, n + 2):
        d = 34000 + SPEED*f/FPS
        M = ride_frame(P, f, d, line(LANE), phase=2.)
        bike_view(c, P, f, M, NAV + eye(286 - 34*ease(f/n), 34), NAV + V((0, 4 - 4*ease(f/n), 14 - 6*ease(f/n))))
    dof(c, P, 5.6)


def together(n):
    """Adam falls back"""
    straight_road()
    scenery(-34000, 36000, (1, -1), 6200, seed=14)
    R = [team(i) for i in range(4)]
    c = C.camera(46)
    where = ((0, 1500), (-2100, 2300), (-2500, 750), (-5000, 1500))
    for f in range(-1, n + 2):
        t = f/n
        s = SPEED*f/FPS
        for i, P in enumerate(R):
            x, y = where[i]
            d = s + x - (6600*(t**1.2) if i == 3 and t > 0 else 0)
            ride_frame(P, f, d, line(y), gear=(2.9, 3.05, 2.8, 2.95)[i], phase=(.6, 2.4, 4.4, 5.6)[i], look=(0, math.radians(3)))
        u = ease(t*.9 + .05)
        camkey(c, f, (s + 5600 - 500*u, -1750 - 350*u, 1950), (s - 2900 - 700*u, 1480, 760))


def wait(n):
    """three stand at the side and look back; Adam comes, stops behind them and waves"""
    straight_road()
    scenery(-34000, 30000, (1,), 8200, seed=9, free=(-3600, 2600), extras=False)
    ST.bench(3300, 7300, 0)
    ST.lamp(4600, 4900, 1)
    ST.birds((-2000, 16000, 6300), 5, n, seed=6)
    R = [team(i) for i in range(4)]
    stops = ((1500, 4100, 3), (330, 5080, -4), (-1250, 3900, 5))
    wave = H.open_hand(TEAM[0]['skin'], -1, R[0]['bike']['root'])
    wave.rotation_mode = 'QUATERNION'
    R[0]['extra'] = [wave]
    wave2 = H.open_hand(TEAM[3]['skin'], -1, R[3]['bike']['root'])
    wave2.rotation_mode = 'QUATERNION'
    R[3]['extra'] = [wave2]
    c = C.camera(45)
    END = V((-3350, 4000, 0))
    T0, T1 = 0, 106                                  # Adam rides, brakes, stands
    s0 = 9200.
    for f in range(-1, n + 2):
        # Adam's way: even speed, then braking to zero at T1
        brake = 46
        v = s0/(T1 - brake/2)
        g = min(max(f, -1), T1)
        d = v*g if g < T1 - brake else v*(T1 - brake) + v*(g - T1 + brake) - v*(g - T1 + brake)**2/(2*brake)
        rem = s0 - d
        q = ease(1 - rem/6500)
        y = LANE + (END.y - LANE)*q
        dy = (LANE + (END.y - LANE)*ease(1 - (rem - 20)/6500) - y)/20
        X = END.x - rem
        w = ease((f - T1 + 9)/15)
        k = ease((f - 122)/9)*(1 - ease((f - 156)/9))
        sw = math.sin(f*.55)
        A3 = Matrix.Translation(V((760 + 34*sw, -450 + 34*sw, 1600 - 8*abs(sw)))*C.S) @ Matrix.Rotation(math.radians(-45), 4, 'Z') @ Matrix.Rotation(math.radians(8 - 24*sw), 4, 'X')
        low3 = Matrix.Translation(R[3]['wrist'][-1]*C.S) @ Matrix.Rotation(math.radians(75), 4, 'Y')
        loose(R[3], f, spot(X, y, math.degrees(math.atan(dy))), w=w, feet=(1,), crank=d/2900*2*math.pi + (.35 - s0/2900*2*math.pi), spin=d/C.R, head=(0, 2, 4*w), hands={-1: (A3, (0, 0, 0), k)}, lean=22)
        wave2.matrix_local = H.mixm(low3, A3, k)        # the open hand goes up and down with the arm
        C.key([wave2], f)
        P3 = R[3]
        P3['show'] = P3.get('show', []) + [(f, k > .2)]
        for i in range(3):
            P = R[i]
            x, y0, a = stops[i]
            done = ease((f - 100)/18)
            back = [(-52, -62), (-48, -66), (-50, -60)][i]
            tw = back[0]*(1 - .25*done)
            hd = (0, 3, back[1] + tw + 4*math.sin(f/n*4 + i))       # the neck turns 70 degrees at most
            hands = {}
            # the right hand leaves the bar, so the shoulders can turn
            rest = Matrix.Translation(V((640, -176, 948))*C.S) @ Matrix.Rotation(math.radians(-8), 4, 'Z') @ Matrix.Rotation(math.radians(28), 4, 'Y')
            hands[-1] = (rest, (-82, 0, 22), 1)
            if i == 0:
                k0 = ease((f - 14)/12)*(1 - ease((f - 74)/12))
                A0 = Matrix.Translation(V((430 + 40*math.sin(f*.5), -630, 1520))*C.S) @ Matrix.Rotation(math.radians(-90), 4, 'Z') @ Matrix.Rotation(math.radians(-24*math.sin(f*.5)), 4, 'X')
                if k0 > .01:
                    low = Matrix.Translation(rest @ (V((-82, 0, 22))*C.S)) @ Matrix.Rotation(math.radians(75), 4, 'Y')
                    hands[-1] = (H.mixm(low, A0, k0), (0, 0, 0), 1)
                    wave.matrix_local = hands[-1][0]
                P['show'] = P.get('show', []) + [(f, k0 > .25)]
            loose(P, f, spot(x, y0, a), twist=tw, head=hd, hands=hands, lean=22, feet=(1, -1) if i != 1 else (1,), crank=(.3, .1, 2.)[i], steer=math.radians((10, -8, 6)[i]))
        u = ease(f/n)
        camkey(c, f, (-5000 + 1700*u, -3900 + 250*u, 1750), (-1120 + 100*u, 3500, 960))

    def tick(f):
        k = dict(R[0]['show']).get(f, False)
        wave.hide_render, R[0]['hand'][-1].hide_render = not k, k
        k = dict(R[3]['show']).get(f, False)
        wave2.hide_render, R[3]['hand'][-1].hide_render = not k, k
    TICK.append(tick)


# ---------------------------------------------------------------- the device as it would really look
def cycles():
    sc.render.engine = 'CYCLES'
    sc.cycles.use_denoising, sc.cycles.device = True, 'GPU'
    q = bpy.context.preferences.addons['cycles'].preferences
    for t in ('OPTIX', 'CUDA'):
        q.compute_device_type = t
        q.get_devices()
        if any(x.type == t for x in q.devices):
            break
    for x in q.devices:
        x.use = x.type != 'CPU'
    sc.cycles.samples = int(SPP)
    sc.cycles.use_adaptive_sampling = False          # the outer edge needs every sample
    sc.cycles.max_bounces = 6
    sc.cycles.denoiser = 'OPTIX'
    sc.render.use_persistent_data = False            # kept data leaves old light on a part that starts or stops moving
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = 'RGBA'
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    C.Geo().add([(-60000, -60000, 0), (60000, -60000, 0), (60000, 60000, 0), (-60000, 60000, 0)], [(0, 1, 2, 3)]).obj(C.mat('E7D4BB', .9), 'floor').is_shadow_catcher = True


def grain(colour, rough, size, deep):
    """the skin of a moulded part"""
    m = C.mat(colour, rough)
    t = m.node_tree
    if 'grain' in t.nodes:
        return
    c, n, b = t.nodes.new('ShaderNodeTexCoord'), t.nodes.new('ShaderNodeTexNoise'), t.nodes.new('ShaderNodeBump')
    n.name = 'grain'
    n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = size, 2
    b.inputs['Strength'].default_value, b.inputs['Distance'].default_value = deep, .0012
    t.links.new(c.outputs['Object'], n.inputs['Vector'])
    t.links.new(n.outputs[0], b.inputs['Height'])
    t.links.new(b.outputs[0], t.nodes['Principled BSDF'].inputs['Normal'])


def finish_parts(N):
    grain('E7D4BB', .5, 260, .55)
    grain('E7D4BB', .42, 260, .35)
    grain('48252F', .5, 230, .55)
    g = C.glass().node_tree.nodes['Principled BSDF']
    g.inputs['Roughness'].default_value = .055
    g.inputs['Specular IOR Level'].default_value = .5
    if C.BORDER:
        g = C.mat(C.BORDER, .16).node_tree.nodes['Principled BSDF']
        g.inputs['Roughness'].default_value = .055
        g.inputs['Specular IOR Level'].default_value = .5
        if not DARK:                                # just below white, where the window light falls on it
            g.inputs['Base Color'].default_value = [q*.93 for q in C.lin(C.BORDER)[:3]] + [1]
    for m in [x for x in bpy.data.materials if x.name.startswith('screen')]:
        t = m.node_tree
        b = t.nodes['Principled BSDF']
        b.inputs['Roughness'].default_value = .055
        b.inputs['Specular IOR Level'].default_value = .5
        # dark dots are exactly the black of the glass around them, only the lit ones differ
        img = [x for x in t.nodes if x.type == 'TEX_IMAGE'][0]
        k, r, x, p = (t.nodes.new('ShaderNode' + q) for q in ('RGBToBW', 'MapRange', 'Mix', 'Math'))
        r.inputs['From Min'].default_value, r.inputs['From Max'].default_value = .12, .6
        x.data_type = 'RGBA'
        x.inputs[6].default_value, x.inputs[7].default_value = C.lin('0A0B0B'), C.lin('DFE2D8')
        p.operation, p.name = 'MULTIPLY', 'power'
        p.inputs[1].default_value = .38
        t.links.new(img.outputs[0], k.inputs[0])
        t.links.new(k.outputs[0], r.inputs['Value'])
        t.links.new(r.outputs[0], x.inputs[0])
        t.links.new(r.outputs[0], p.inputs[0])
        t.links.new(x.outputs[2], b.inputs['Base Color'])
        t.links.new(p.outputs[0], b.inputs['Emission Strength'])
        clear, both = t.nodes.new('ShaderNodeBsdfTransparent'), t.nodes.new('ShaderNodeMixShader')
        t.links.new(r.outputs[0], both.inputs[0])    # dark dots: the glass itself shows
        t.links.new(clear.outputs[0], both.inputs[1])
        t.links.new(b.outputs[0], both.inputs[2])
        t.links.new(both.outputs[0], t.nodes['Material Output'].inputs[0])


def soft(at, k=1., rim=1.):
    """the light of the still pictures, a little warmer"""
    C.world('FFFFFF', .5 if not DARK else .3)
    a = V(at)
    return [C.area(a + V((-320, -260, 420))*k, a, 215*k*k*(.9 if DARK else 1), 300*k, 'FFF3E2'), C.area(a + V((420, 60, 200))*k, a, 35*k*k*(2 if DARK else 1), 220*k), C.area(a + V((40, 460, 260))*k, a, 60*k*k*(1.7 if DARK else 1)*rim, 260*k, 'FFF6EA')]


def strip(w, h, power=6.):
    """a bright card, seen only in the glass"""
    m = bpy.data.materials.new('strip')
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    e, o = t.nodes.new('ShaderNodeEmission'), t.nodes.new('ShaderNodeOutputMaterial')
    e.inputs[0].default_value, e.inputs[1].default_value = C.lin('FFF1DC'), power
    t.links.new(e.outputs[0], o.inputs[0])
    p = C.Geo().add([(-w/2, -h/2, 0), (w/2, -h/2, 0), (w/2, h/2, 0), (-w/2, h/2, 0)], [(0, 1, 2, 3)]).obj(m, 'strip')
    p.visible_camera = p.visible_shadow = p.visible_diffuse = False
    p.rotation_mode = 'QUATERNION'
    return p


def sharp(c, N, stop):
    """sharp on the middle of the front; only what is well behind or before it goes soft"""
    e = C.empty('focus', N['root'])
    o = N['screen']
    e.location = sum((V(q) for q in o.bound_box), V((0, 0, 0)))/8 + V((0, -20, 0))*C.S
    c.data.dof.use_dof = True
    c.data.dof.focus_object = e
    c.data.dof.aperture_fstop = stop


def opening(n):
    cycles()
    L = soft((0, 0, 45))
    N = C.nudge(STL, SCR, '01-turn', holder=False)
    C.shot(N, '01-turn')
    finish_parts(N)
    p = strip(150, 620, 3.2)
    off = C.glass()
    c = C.camera(85)
    r = N['root']
    r.rotation_mode = 'QUATERNION'
    for f in range(-1, n + 2):
        u = ease(f/n)
        r.matrix_world = Matrix.Rotation(math.radians(-46 + 19*u), 4, 'Z') @ Matrix.Rotation(math.pi/2, 4, 'X')
        C.key([r], f)
        k = .16 + .84*ease((f - 6)/50)
        for i, q in enumerate(L):
            if f == -1:
                q['full'] = q.data.energy
            q.data.energy = q['full']*(k if i != 2 else .5 + .5*k)
            q.data.keyframe_insert('energy', frame=f)
        x = -560 + 1120*ease((f - 4)/66)
        p.matrix_world = Matrix.Translation(V((x, -520, 190))*C.S) @ (V((0, 0, 60)) - V((x, -520, 190))).to_track_quat('Z', 'Y').to_matrix().to_4x4()
        C.key([p], f)
        camkey(c, f, (-3, -455 - 75*u, 122 + 8*u), (-3, 0, 48.5 - 2*u))
    sharp(c, N, 2.2)

    def tick(f):
        N['screen'].material_slots[0].material = C.shot(N, '01-turn') if f >= 52 else off
    TICK.append(tick)


def click(n):
    """the twist lock: in at 60 degrees, turned to the stop"""
    cycles()
    B = C.bicycle(PAINT[0])
    N = C.nudge_on_bar(B, STL, SCR, '01-turn')
    C.point(N, -60)
    finish_parts(N)
    a = C.BAR + V((0, C.SIDE, 0))
    soft(a, 3)
    base = N['root'].matrix_basis.copy()
    fix = C.empty('fix', B['steer'])
    fix.matrix_local = base
    for o in list(N['root'].children):
        if o.name.startswith(('p07_holder', 'strap')):
            o.parent = fix
    p = strip(260, 900, 2.2)
    q = a + V((-700, 520, 800))
    p.matrix_world = Matrix.Translation(q*C.S) @ (a - q).to_track_quat('Z', 'Y').to_matrix().to_4x4()
    c = C.camera(75)
    r = N['root']
    r.rotation_mode = 'QUATERNION'
    for f in range(-1, n + 2):
        z = 74*(1 - ease((f + 6)/40))
        t = 60*(1 - ease((f - 38)/20))
        t += -1.1*math.exp(-max(0, f - 58)/3)*math.sin(max(0, f - 58)*1.1) if f > 58 else 0
        r.matrix_local = base @ Matrix.Translation(V((0, 48, z))*C.S) @ Matrix.Rotation(math.radians(t), 4, 'Z') @ Matrix.Translation(V((0, -48, 0))*C.S)
        C.key([r], f)
        u = ease(f/n)
        camkey(c, f, a + V((-215 - 150*u, -470 + 230*u, 205 + 115*u)), a + V((-22 + 20*u, 8 + 2*u, 34 - 26*u)))
    sharp(c, N, 2.6)


def rdial(n):
    """Arrow, Map, Trip. The lights show which one"""
    cycles()
    B = C.bicycle(PAINT[0])
    N = C.nudge_on_bar(B, STL, SCR, '20-next')
    for s in ('21-map', '22-trip'):
        C.shot(N, s)
    finish_parts(N)
    a = C.BAR + V((0, C.SIDE, 0))
    for q in soft(a, 3):
        q.visible_glossy = False                     # nothing bright may lie over the small lights
    p = strip(160, 700, .9)
    c = C.camera(85)
    k = N['p04_dial']
    turns = (26, 58)
    for f in range(-1, n + 2):
        g = 60 - 60*sum(ease((f - t)/9) for t in turns)      # the red mark goes from light to light
        k.rotation_euler = (0, 0, math.radians(g))
        k.keyframe_insert('rotation_euler', frame=f)
        q = a + V((-150 + 160*f/n, 760, 620))
        p.matrix_world = Matrix.Translation(q*C.S) @ (a - q).to_track_quat('Z', 'Y').to_matrix().to_4x4()
        C.key([p], f)
        u = ease(f/n)
        camkey(c, f, a + eye(474 - 26*u, 38, 9 - 5*u), a + NRM*32 + NUP*-1, up=V((.35, 0, 1)))
    sharp(c, N, 2.4)
    N['lights'].material_slots[0].material = C.mat('4F4A40', .4)
    choose(N, ('20-next', '21-map', '22-trip'), {turns[0] - 2: 0, turns[0] + 6: 1, turns[1] + 6: 2}, turns[1] + 9 + 36)


def end(n):
    cycles()
    soft((0, 0, 45))
    N = C.nudge(STL, SCR, '01-turn', holder=False)
    finish_parts(N)
    c = C.camera(85)
    r = N['root']
    r.rotation_mode = 'QUATERNION'
    for f in range(-1, n + 2):
        a = -58 + 36*(1 - (1 - min(max(f/84, 0), 1))**3)
        r.matrix_world = Matrix.Rotation(math.radians(a), 4, 'Z') @ Matrix.Rotation(math.pi/2, 4, 'X')
        C.key([r], f)
        camkey(c, f, (0, -600, 140), (0, 0, 46.5))
    c.data.shift_x = .17


sc = C.reset('BLENDER_EEVEE')
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
light()
n = LEN[SHOT]
make = C.camera


def near_camera(lens=60):
    c = make(lens)
    c.data.clip_start, c.data.clip_end = .9, 3000        # thin layers on the road stay apart
    return c


C.camera = near_camera
globals()[SHOT if SHOT != 'open' else 'opening'](n)
if sc.render.engine != 'CYCLES':
    if C.BORDER:                                    # a little more room between the thin layers of the front, or they mix from far away
        for o in bpy.data.objects:
            up = dict(border=.08, screen=.16, lights=.16, glow=.2).get(o.name.split('.')[0], 0)*(4 if SHOT in ('meet', 'wait') else 1)
            if up:
                o.location.z += up*C.S
        if DARK:                                    # the light from behind would turn the cream parts white
            for k, rough in ((C.BORDER, .16), ('E7D4BB', .5), ('E7D4BB', .42)):
                C.mat(k, rough).node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = [q*.68 for q in C.lin(k)[:3]] + [1]
    for f in range(-1, n + 2):
        wind(f)
r = sc.render
r.resolution_x, r.resolution_y, r.resolution_percentage = round(1920*float(PCT)/100), round(1080*float(PCT)/100), 100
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
    p = os.path.join(OUT, '%s_%04d.png' % (SHOT, f))
    if os.path.exists(p) and os.path.getsize(p) > 1000 and not SPAN:
        continue
    t0 = time.time()
    sc.frame_set(f)
    for t in TICK:
        t(f)
    r.filepath = p
    bpy.ops.render.render(write_still=True)
    print('FRAME', f, round(time.time() - t0, 2), flush=True)
