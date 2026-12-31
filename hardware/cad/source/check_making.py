"""Can it be made?  Wall thickness, draft and undercuts of every plastic part, with FreeCAD.
FreeCAD-python check_making.py <STEP folder>
Moulds open along Z. Draft is the lean of a side wall. An undercut is a face that a straight pull cannot free; it needs a slide in the mould."""
import math
import os
import sys

import FreeCAD
import Part

V = FreeCAD.Vector
SD = sys.argv[1]
THIN = dict(p05_click_spring=.45, p03_window=.9)
for f in sorted(os.listdir(SD)):
    if not f.startswith('nudge_p') or not f.endswith('.stp'):
        continue
    k = f[6:-4]
    h = Part.read(os.path.join(SD, f)).Solids[0]
    b = h.BoundBox
    walls, straight, under, area = [], 0., [], 0.
    for face in h.Faces:
        u0, u1, v0, v1 = face.ParameterRange
        area += face.Area
        got = None
        for a in (.5, .27, .73, .12, .88):
            for c in (.5, .27, .73, .12, .88):
                p, q = u0 + a*(u1 - u0), v0 + c*(v1 - v0)
                x = face.valueAt(p, q)
                if face.isInside(x, 1e-4, True):
                    got = (x, face.normalAt(p, q))
                    break
            if got:
                break
        if not got:
            continue
        x, n = got
        ray = Part.makeLine(x - n*.002, x - n*120)
        cut = h.common(ray)
        t = min((e.Length for e in cut.Edges if min(vv.Point.distanceToPoint(x) for vv in e.Vertexes) < .01), default=0)
        if face.Area > .3 and t > 0:
            walls.append((t, face.Area, x))
        tall = face.BoundBox.ZLength
        if abs(n.z) < math.sin(math.radians(.25)) and tall > 3:
            straight += face.Area
        # free along +Z or along -Z?
        if abs(n.z) > .05:
            d = V(0, 0, 1 if n.z > 0 else -1)
            y = x + n*.01
            block = h.common(Part.makeLine(y, y + d*60))
            if block.Edges and sum(e.Length for e in block.Edges) > .05 and face.Area > .2:
                under.append((face.Area, x))
        elif tall <= 60:
            y = x + n*.02
            hit = [bool([e for e in h.common(Part.makeLine(y, y + V(0, 0, s*60))).Edges if e.Length > .05]) for s in (1, -1)]
            if all(hit):
                under.append((face.Area, x))
    walls.sort(key=lambda w: w[0])
    low = [w for w in walls if w[0] < THIN.get(k, .75)]
    thick = max(walls, key=lambda w: w[0] if w[0] < 12 else 0)
    print('%-16s thinnest %.2f mm at (%.1f, %.1f, %.1f) | walls under %.2f: %d | straight tall walls %.0f mm2 of %.0f | undercut faces %d, %.0f mm2' % (
        k, walls[0][0], *walls[0][2], THIN.get(k, .75), len(low), straight, area, len(under), sum(u[0] for u in under)))
    for t, a, x in low[:6]:
        print('     thin %.2f mm, face %.1f mm2 at (%.1f, %.1f, %.1f)' % (t, a, *x))
    for a, x in sorted(under, key=lambda u: -u[0])[:5]:
        print('     undercut %.1f mm2 at (%.1f, %.1f, %.1f)' % (a, *x))
