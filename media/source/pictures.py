"""Still pictures, drawn on a see-through background with the shadow. finish.py puts them on the page colour.
blender -b -P pictures.py -- <stl folder> <screens folder> <board stl folder> <output folder> <samples> <percent> view [view ...]"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector as V
import common as C

STL, SCR, BRD, OUT, SPP, PCT = sys.argv[sys.argv.index('--') + 1:][:6]
VIEWS = sys.argv[sys.argv.index('--') + 7:]


def catcher(size=60000, z=0):
    o = C.Geo().add([(-size, -size, z), (size, -size, z), (size, size, z), (-size, size, z)], [(0, 1, 2, 3)]).obj(C.mat('E7D4BB', .9), 'floor')
    o.is_shadow_catcher = True
    return o


def upright(N, turn, at=(0, 0, 0)):
    """stand Nudge on its lower edge, front towards -Y, then turn it"""
    N['root'].matrix_world = Matrix.Translation(V(at)*C.S) @ Matrix.Rotation(math.radians(turn), 4, 'Z') @ Matrix.Rotation(math.pi/2, 4, 'X')


def studio(theme, k=1., at=(0, 0, 45)):
    """one large soft light from the upper left, a weak fill, and a rim light that keeps edges clear on the dark page"""
    d = theme == 'dark'
    a = V(at)
    C.world('FFFFFF', .5 if not d else .3)
    C.area(a + V((-320, -260, 420))*k, a, 215*k*k*(1 if not d else .9), 300*k)
    C.area(a + V((420, 60, 200))*k, a, 35*k*k*(1 if not d else 2.), 220*k)
    C.area(a + V((40, 460, 260))*k, a, 60*k*k*(1 if not d else 1.7), 260*k)


def board(parent):
    for i, b, n in json.load(open(os.path.join(BRD, 'list.json'))):
        bpy.ops.wm.stl_import(filepath=os.path.join(BRD, 's%03d.stl' % i))
        o = bpy.context.selected_objects[0]
        o.data.transform(Matrix.Scale(C.S, 4) @ Matrix.Translation((0, 0, 4.35)))
        C.smooth_mesh(o.data, 30)
        size = (b[3] - b[0])*(b[4] - b[1])
        look = (C.mat('3A1E27', .45) if size > 1000 else                                    # the board
                C.STEEL() if b[3] > 20.8 or size > 100 and b[2] < -2 or b[0] > 15.7 and size > 40 else   # socket and radio cover
                C.mat('26282A', .6) if size > 100 else
                C.mat('B5924E', .35, .8) if b[5] - b[2] < .5 else C.mat('1B1C1D', .5))
        o.data.materials.append(look)
        o.parent = parent


def extra(name, m, parent):
    bpy.ops.wm.stl_import(filepath=os.path.join(BRD, name + '.stl'))
    o = bpy.context.selected_objects[0]
    o.data.transform(Matrix.Scale(C.S, 4))
    C.smooth_mesh(o.data, 30)
    o.data.materials.append(m)
    o.parent = parent
    return o


def hero(theme):
    N = C.nudge(STL, SCR, '01-turn', holder=False)
    upright(N, -27)
    catcher()
    studio(theme)
    c = C.camera(85)
    C.aim(c, (-3, -442, 120), (-3, 0, 46))


def lock(theme):
    N = C.nudge(STL, SCR, '01-turn', holder=True)
    upright(N, 180 + 24, (-22, 0, 0))
    # the holder lies in front, its lock side up
    h = N['p07_holder']
    h.parent = None
    h.matrix_world = Matrix.Translation(V((40, -30, 0))*C.S) @ Matrix.Rotation(math.radians(38), 4, 'Z') @ Matrix.Translation(V((0, 0, 9.25))*C.S) @ Matrix.Translation(V((0, -48, 0))*C.S)
    catcher()
    studio(theme)
    c = C.camera(85)
    C.aim(c, (5, -560, 215), (5, 0, 50))


def parts(theme):
    N = C.nudge(STL, SCR, '01-turn', holder=True, inside=True)
    r = N['root']
    pos = dict(p03_window=104, p04_dial=80, magnet=66, p05_click_spring=58, screen_glass=40, p02_frame=16, board=-8, battery=-32, p01_tub=-62, p06_usb_plug=-62, p07_holder=-92)
    for k, z in pos.items():
        if k in N and k.startswith('p0'):
            N[k].location.z += z*C.S
    N['lights'].hide_render = True
    N['screen'].hide_render = True
    g = extra('nudge_b01_screen', C.mat('26282A', .3), r)
    g.location.z = pos['screen_glass']*C.S
    N['screen'].hide_render = False
    N['screen'].location.z = (pos['screen_glass'] + 11.17 - 12.515)*C.S
    extra('nudge_b03_magnet', C.STEEL(), r).location.z = pos['magnet']*C.S
    extra('nudge_b02_battery', C.mat('B9AA88', .6), r).location.z = pos['battery']*C.S
    e = C.empty('board', r, (0, 0, pos['board']))
    board(e)
    N['p06_usb_plug'].location.x = 16*C.S
    # the window is clear glass with a black print: shown see-through so the order can be read
    upright(N, -56)
    catcher()
    studio(theme, 1.7)
    c = C.camera(85)
    C.aim(c, (-26, -900, 335), (-28, 0, 44))


def handlebar(theme):
    B = C.bicycle('48252F')
    C.nudge_on_bar(B, STL, SCR)
    C.set_pose_bike(B, 0)
    catcher()
    a = C.BAR + V((0, C.SIDE, 0))
    studio(theme, 3, a)
    c = C.camera(70)
    C.aim(c, a + V((-400, -190, 400)), a + V((4, 14, 2)))


def warning(theme):
    """the heat warning on the handlebar, closer"""
    B = C.bicycle('48252F')
    C.nudge_on_bar(B, STL, SCR, '23-hot')
    C.set_pose_bike(B, 0)
    catcher()
    a = C.BAR + V((0, C.SIDE, 0))
    studio(theme, 3, a)
    c = C.camera(70)
    C.aim(c, a + V((-300, -100, 330)), a + V((2, 4, 0)))


def holder(theme):
    """from the front: the holder and its strap on the handlebar"""
    B = C.bicycle('48252F')
    C.nudge_on_bar(B, STL, SCR)
    C.set_pose_bike(B, 0)
    catcher()
    a = C.BAR + V((0, C.SIDE, 0))
    studio(theme, 3, a)
    C.area(a + V((900, -500, 200)), a, 250, 500)
    c = C.camera(70)
    C.aim(c, a + V((330, -260, 60)), a + V((0, 10, 0)))


def bicycle(theme):
    B = C.bicycle('48252F')
    C.nudge_on_bar(B, STL, SCR)
    C.set_pose_bike(B, 160, math.radians(-7))
    # side stand on the left
    C.Geo().tube([(398, 42, 262), (330, 148, 8), (318, 160, 5)], 7, 16).obj(C.STEEL(), 'stand')
    catcher()
    studio(theme, 10, (530, 0, 500))
    c = C.camera(85)
    C.aim(c, (-2050, -4750, 1900), (520, 0, 500))


C.set_pose_bike = lambda B, deg, steer=0.: (setattr(B['crank'], 'rotation_euler', (0, math.radians(deg), 0)), [setattr(B['pedal'][s], 'rotation_euler', (0, -math.radians(deg), 0)) for s in (1, -1)],
                                            setattr(B['steer'], 'rotation_quaternion', __import__('mathutils').Quaternion(C.UPA, steer)))
for name in VIEWS:
    for theme in ('light', 'dark'):
        if '-' in name and not name.endswith(theme):
            continue
        sc = C.reset('CYCLES')
        p = bpy.context.preferences.addons['cycles'].preferences
        for t in ('OPTIX', 'CUDA'):
            p.compute_device_type = t
            p.get_devices()
            if any(d.type == t for d in p.devices):
                break
        for d in p.devices:
            d.use = d.type != 'CPU'
        sc.cycles.device = 'GPU'
        sc.cycles.samples = int(SPP)
        sc.cycles.use_denoising = True
        sc.cycles.max_bounces = 6
        sc.render.film_transparent = True
        sc.render.image_settings.file_format = 'PNG'
        sc.render.image_settings.color_mode = 'RGBA'
        sc.render.image_settings.color_depth = '16'
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1600, 1200, int(PCT)
        globals()[name.split('-')[0]](theme)
        if name.split('-')[0] != 'parts':
            for m in [x for x in bpy.data.materials if x.name.startswith('screen')]:
                C.only_lit(m)
        sc.render.filepath = os.path.join(OUT, '%s-%s.png' % (name.split('-')[0], theme))
        bpy.ops.render.render(write_still=True)
