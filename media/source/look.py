"""Test views of the rider.  blender -b -P look.py -- <stl> <screens> <out.png> crank_degrees steer_degrees  x y z  tx ty tz lens"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector as V
import common as C
a = sys.argv[sys.argv.index('--') + 1:]
sc = C.reset('BLENDER_EEVEE')
B = C.bicycle(); C.nudge_on_bar(B, a[0], a[1]); P = C.rider(B, helmet='F2EADC')
n = [float(x) for x in a[3:]]
print('LEG ARM', C.set_pose(P, 0, 2.9, math.radians(n[0]), math.radians(n[1])))
C.world('F2EADC', .8)
C.area((-1500, -2500, 3500), (500, 0, 800), 90000, 1500); C.area((2500, 2500, 2500), (500, 0, 800), 50000, 1500)
c = C.camera(n[8]); C.aim(c, n[2:5], n[5:8])
sc.render.resolution_x, sc.render.resolution_y = 800, 800
sc.eevee.taa_render_samples = 24
sc.render.filepath = a[2]
bpy.ops.render.render(write_still=True)
