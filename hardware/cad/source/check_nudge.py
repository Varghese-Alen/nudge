"""Second opinion on the Creo parts, with FreeCAD: solids, size, weight, overlaps, water tightness of the tub and frame, print files.
FreeCAD-python check_nudge.py <STEP folder> [--stl <folder>] [--board <board.step>]"""
import itertools
import os
import sys

import FreeCAD
import MeshPart
import Part

V = FreeCAD.Vector
SD = sys.argv[1]
arg = lambda n: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else None
RHO = dict(p03_window=1.2e-3, p06_usb_plug=1.21e-3, p08_strap=1.21e-3)
FLAT = ('p08_strap',)
INK = ('p03_print_light', 'p03_print_black')      # printed on the glass, no print file
S = {f[6:-4]: Part.read(os.path.join(SD, f)) for f in sorted(os.listdir(SD)) if f.startswith('nudge_p') and f.endswith('.stp')}
bx = lambda x0, y0, z0, x1, y1, z1: Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))
# bought parts, largest sizes from the makers' drawings
S['b01_screen'] = bx(-22.2, 26.4, 9.5, 20.62, 89.2, 11.15)
S['b02_battery'] = bx(-22.2, 31.2, 2., 12.3, 84.2, 7.8)
S['b05_heat_sheet'] = Part.read(os.path.join(SD, 'nudge_b05_heat_sheet.stp'))
S['b03_magnet'] = Part.makeCylinder(3, 2.5, V(0, 14.6, 9.0))
if arg('--board'):
    S['b04_board'] = Part.read(arg('--board'))
    S['b04_board'].translate(V(0, 0, 4.35))      # KiCad counts from the middle of the board
bad = 0
total = 0
for k, h in S.items():
    ok = h.isValid() and (len(h.Solids) == 1 or k[0] == 'b')
    bad += not ok
    b = h.BoundBox
    g = h.Volume*RHO.get(k, 1.07e-3) if k[0] == 'p' else dict(b01_screen=9.9, b02_battery=18, b03_magnet=.53, b04_board=6, b05_heat_sheet=.5).get(k, 0)
    if k not in ('p07_holder', 'p08_strap'):
        total += g
    print('%-16s solids %d %7.0f mm3 %5.1f g  X %.2f..%.2f Y %.2f..%.2f Z %.2f..%.2f %s' % (k, len(h.Solids), h.Volume, g, b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax, '' if ok else '<<<'))
    if arg('--stl') and k[0] == 'p' and k not in INK:
        q = h.copy()
        if k == 'p02_frame':
            q.rotate(V(0, 46, 9), V(1, 0, 0), 180)
        if k == 'p06_usb_plug':
            q.rotate(V(24, 18, 5), V(0, 1, 0), 90)
        z = q.BoundBox
        q.translate(V(-z.Center.x, -z.Center.y, -z.ZMin))
        for ld, ad in ((.015, .12), (.02, .2), (.01, .3), (.03, .25), (.05, .35)):
            m = MeshPart.meshFromShape(Shape=q, LinearDeflection=ld, AngularDeflection=ad)
            good = m.isSolid() and not m.hasSelfIntersections()
            if good:
                break
        bad += not good
        m.write(os.path.join(arg('--stl'), 'nudge_%s.stl' % k))
        print('   print file', m.CountFacets, 'triangles', 'closed' if good else 'NOT CLOSED <<<')
print('device about %.0f g without wires, tape and screws' % total)
for a, b in itertools.combinations(S, 2):
    if a in FLAT or b in FLAT or not S[a].BoundBox.intersect(S[b].BoundBox):
        continue
    v = S[a].common(S[b])
    if {a, b} == {'p01_tub', 'p06_usb_plug'} and v.Volume < 1.5:
        print('USB plug squeezes in: %.2f mm3' % v.Volume)
    elif b == 'b04_board' and v.Volume > .02 and v.BoundBox.XMin > 21.5 and abs(v.BoundBox.Center.y - 18) < .1 and v.BoundBox.YLength < 9.7 and v.BoundBox.ZMin > 3.3 and v.BoundBox.ZMax < 7.2:
        print('%s meets only the USB socket, which is a plain box in the board file' % a)
    elif v.Volume > .02:
        q = v.BoundBox
        bad += 1
        print('OVERLAP %s / %s: %.2f mm3  X %.1f..%.1f Y %.1f..%.1f Z %.2f..%.2f' % (a, b, v.Volume, q.XMin, q.XMax, q.YMin, q.YMax, q.ZMin, q.ZMax))


def leaks(name, wet, inside, block):
    """fill the space around a part, close the known openings, and see if water reaches the dry side"""
    b = S[name].BoundBox
    air = bx(b.XMin - 5, b.YMin - 5, b.ZMin - 5, b.XMax + 5, b.YMax + 5, b.ZMax + 5).cut([S[name]] + block)
    for s in air.Solids:
        if s.isInside(V(*wet), .001, False):
            return s.isInside(V(*inside), .001, False)
    raise RuntimeError('wet point not found')


if 'p01_tub' in S and 'p03_window' in S:
    lid = bx(-24.2, .8, 11.25, 24.2, 94.2, 14)
    usb = bx(20.87, 18 - 4.77, 5.25 - 1.875, 22.27, 18 + 4.77, 5.25 + 1.875)      # the socket's own rubber ring, not squeezed
    usb = usb.makeFillet(1.6, [e for e in usb.Edges if abs(e.tangentAt(e.FirstParameter).x) > .9])
    lip = bx(20, 18 - 4.57, 5.25 - 1.675, 23, 18 + 4.57, 5.25 + 1.675)
    ring = usb.cut(lip.makeFillet(1.39, [e for e in lip.Edges if abs(e.tangentAt(e.FirstParameter).x) > .9]))
    v = 100*ring.common(S['p01_tub']).Volume/ring.common(bx(21.55, 0, 0, 23, 40, 12)).Volume
    bad += not 5 < v < 50
    print('USB rubber ring: %.0f %% of the part inside the wall is squeezed' % v, '' if 5 < v < 50 else '<<<')
    vent = Part.makeCylinder(4.2, .45, V(0, 14.6, 0))
    for n, block, want in (('all closed', [lid, usb, vent], False), ('USB open', [lid, vent], True), ('vent open', [lid, usb], True)):
        r = leaks('p01_tub', (0, 46, -8), (0, 28, 5), block)
        bad += r != want
        print('tub, %s: water %s inside' % (n, 'gets' if r else 'does not get'), '' if r == want else '<<<')
if 'p02_frame' in S:
    ring = Part.makeCylinder(30, 3, V(0, 14.6, 11.25)).cut(Part.makeCylinder(8.4, 5, V(0, 14.6, 10)))
    r = leaks('p02_frame', (0, 14.6, 10), (0, 14.6, 5), [ring, bx(-30, -5, 8.05, 30, 100, 11.25).cut(Part.makeCylinder(11.5, 5, V(0, 14.6, 7)))])
    bad += r
    print('dial pocket: water %s behind it' % ('gets <<<' if r else 'does not get'))
if 'p07_holder' in S:
    import math
    o, up = V(0, 48, 0), V(0, 0, 1)

    def clash(turn, pull):
        q = S['p07_holder'].copy()
        q.rotate(o, up, turn)
        q.translate(V(0, 0, -pull))
        return q.common(S['p01_tub']).Volume
    tests = [('locked', 0, 0, False), ('locked, pulled off', 0, 1.2, True), ('turned past the stop', 6, 0, True), ('turned to the opening', -60, 0, False),
             ('opening, pulled 1.5', -60, 1.5, False), ('opening, pulled 3', -60, 3, False), ('half way, lifted', -30, 1.2, True)]
    for n, t, z, want in tests:
        v = clash(t, z)
        bad += (v > .5) != want
        print('twist lock %-24s touches %.2f mm3 %s' % (n, v, '' if (v > .5) == want else '<<<'))
    print('   click bump while turning (-8 deg): %.2f mm3' % clash(-8, 0))
if arg('--placed'):
    for k, h in S.items():
        if k[0] == 'p':
            MeshPart.meshFromShape(Shape=h, LinearDeflection=.03, AngularDeflection=.2).write(os.path.join(arg('--placed'), k + '.stl'))
print('problems:', bad)
