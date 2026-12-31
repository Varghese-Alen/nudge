"""Pictures of the case, with Blender.   blender -b -P render_nudge.py -- <folder with placed STL> <output folder> [view ...]"""
import math
import os
import sys

import bpy
from mathutils import Vector

A = sys.argv[sys.argv.index('--') + 1:]
SD, OUT, VIEWS = A[0], A[1], A[2:] or ['front', 'back', 'apart']
PLASTIC, DARK = (.62, .60, .56), (.012, .012, .013)
LOOK = dict(p01_tub=(PLASTIC, .5), p02_frame=((.05, .05, .052), .6), p03_window=(DARK, .08), p04_dial=(PLASTIC, .4), p05_click_spring=((.5, .5, .5), .5),
            p06_usb_plug=((.05, .05, .05), .8), p07_holder=((.05, .05, .052), .6), b01_screen=((.35, .37, .36), .2), b02_battery=((.25, .32, .42), .5),
            b03_magnet=((.6, .6, .6), .25), b04_board=((.02, .16, .09), .5))
APART = dict(p04_dial=62, p03_window=46, b01_screen=33, b03_magnet=33, p05_click_spring=25, p02_frame=16, b04_board=0, b02_battery=2, p01_tub=-22, p06_usb_plug=-22, p07_holder=-44)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = 48
sc.cycles.use_denoising = True
sc.render.film_transparent = True
sc.view_settings.view_transform = 'AgX'
obs = {}
for k, (c, r) in LOOK.items():
    p = os.path.join(SD, k + '.stl')
    if not os.path.exists(p):
        continue
    bpy.ops.wm.stl_import(filepath=p)
    o = bpy.context.selected_objects[0]
    for f in o.data.polygons:
        f.use_smooth = False
    m = bpy.data.materials.new(k)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*c, 1)
    b.inputs['Roughness'].default_value = r
    o.data.materials.clear()
    o.data.materials.append(m)
    obs[k] = o
w = bpy.data.worlds.new('w')
sc.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (.9, .9, .92, 1)
w.node_tree.nodes['Background'].inputs[1].default_value = .55
for loc, e, s in (((-120, 160, 220), 900000, 120), ((180, 20, 160), 350000, 90), ((40, -60, -220), 500000, 140)):
    L = bpy.data.lights.new('l', 'AREA')
    L.energy, L.size = e, s
    o = bpy.data.objects.new('l', L)
    sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector((0, 47, 0)) - o.location).to_track_quat('-Z', 'Y').to_euler()
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.clip_end = 5000
cam.data.lens = 85
V = dict(front=((70, 5, 250), (0, 47, 4), 900, 1200, 0), back=((-120, 130, -230), (0, 47, 2), 900, 1200, 0), apart=((250, -90, 190), (0, 47, 10), 1100, 1300, 1), side=((330, 47, 6), (0, 47, 6), 700, 1200, 0))
for v in VIEWS:
    loc, at, x, y, ex = V[v]
    for k, o in obs.items():
        o.location = (0, 0, APART.get(k, 0) if ex else 0)
        o.hide_render = k == 'p07_holder' and v in ('front', 'back')
    loc = Vector(loc)
    at = Vector(at)
    cam.location = at + (loc - at)*(1.55 if ex else 1.)
    f = (at - cam.location).normalized()
    side = f.cross(Vector((0, 1, 0))).normalized()
    up = side.cross(f)
    from mathutils import Matrix
    cam.rotation_euler = Matrix((side, up, -f)).transposed().to_euler()
    sc.render.resolution_x, sc.render.resolution_y = x, y
    sc.render.filepath = os.path.join(OUT, 'nudge_%s.png' % v)
    bpy.ops.render.render(write_still=True)
