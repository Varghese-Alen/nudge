"""Checks the finished board against ../../docs/LAYOUT.md.   KiCad-python check.py <kicad folder>"""
import math
import sys
from pathlib import Path

import pcbnew as k

from layout import ANTENNA, SCREWS, XY, edge_points
from parts import DIAL, NAME, NOT_A_PART, NOT_FITTED, RING, WALK

b = k.LoadBoard(str(Path(sys.argv[1]) / f"{NAME}.kicad_pcb"))
bad = 0


def say(ok, words):
    global bad
    bad += not ok
    print("ok  " if ok else "BAD ", words)


F = {f.GetReference(): f for f in b.GetFootprints()}
at = lambda r: XY(F[r].GetPosition())
pad = lambda r, n: XY(next(p for p in F[r].Pads() if p.GetNumber() == n).GetPosition())


def outline(poly):
    return [[XY(poly.Outline(i).CPoint(j)) for j in range(poly.Outline(i).PointCount())] for i in range(poly.OutlineCount())]


def distance(p, pts):
    r = 1e9
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        dx, dy = bx - ax, by - ay
        t = max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy or 1)))
        r = min(r, math.dist(p, (ax + t * dx, ay + t * dy)))
    return r


# outline
e, q = edge_points(), k.SHAPE_POLY_SET()
say(b.GetBoardPolygonOutlines(q, True) and q.OutlineCount() == 1, f"one closed outline, area {q.Area() / 1e12:.0f} mm2")
real = outline(q)[0]
say(max(distance(p, e) for p in real) < .02, "the drawn outline is the planned one")
say(abs(b.GetDesignSettings().GetBoardThickness() - 600000) < 1, "0.6 mm thick")
box = lambda pts: tuple(round(f(p[i] for p in pts), 2) for f in (min, max) for i in (0, 1))
say(box(real) == (-20.4, 3.2, 21.4, 65.), f"X -20.4..21.4, Y 3.2..65: {box(real)}")
arm = [p for p in real if p[1] > 30.25]
say(min(p[0] for p in arm) > 13.19, "arm X 13.2..21.4")
far = max(math.dist(p, (math.copysign(17, p[0]), 8)) for p in real if p[1] < 8 - 1e-6 and abs(p[0]) > 17)
say(far < 5.11, f"corners at most {far:.3f} from the corner middles, 5.1 allowed: 0.4 mm inside the round corners of the tub")
# copper
copper = []
for t in b.GetTracks():
    for p in (XY(t.GetStart()), XY(t.GetEnd())):
        copper.append((p, k.ToMM(t.GetWidth(k.F_Cu) if t.Type() == k.PCB_VIA_T else t.GetWidth()) / 2, t.GetNetname()))
fills, charger = {}, {k.F_Cu: [], k.B_Cu: []}
for z in b.Zones():
    if not z.GetIsRuleArea():
        area = z.GetFilledPolysList(z.GetLayer())
        copper += [(p, 0, "copper area") for o in outline(area) for p in o]
        if z.GetNetname() == "GND":
            fills[z.GetLayer()] = area
        else:
            say(area.OutlineCount() == 1, f"copper area {z.GetZoneName()} in one piece, {area.Area() / 1e12:.1f} mm2")
            charger[z.GetLayer()].append(area)
for f in F.values():
    for p in f.Pads():
        if p.IsOnCopperLayer() and p.GetAttribute() != k.PAD_ATTRIB_NPTH:
            s = k.SHAPE_POLY_SET(); p.TransformShapeToPolygon(s, k.F_Cu if p.IsOnLayer(k.F_Cu) else k.B_Cu, 0, k.FromMM(.005), k.ERROR_INSIDE)
            copper += [(c, 0, f.GetReference()) for o in outline(s) for c in o]
left = min(p[0] - r for p, r, _ in copper)
say(left >= ANTENNA - .001, f"no copper left of X {left:.2f} (free strip {left + 20.4:.2f} mm wide, all layers, Y 3.2..30.2)")
for s in SCREWS:
    say(min(math.dist(p, s) - r for p, r, _ in copper) >= 2.195, f"no copper within 2.2 of the screw at {s}")
# parts: height above the board, from the makers' data sheets (largest)
HIGH = {"U1": 2.05, "U2": 1.45, "U3": .8, "U4": 1.45, "U5": 1.1, "U6": 1.45, "Q1": 1.12, "Q2": 1.12, "L2": 1.2, "Y1": .9, "L1": 1.2, "J1": 2.23, "J2": 1.76, "J3": 1.5, "C12": 1.45}
FAMILY = {"R": .4, "D": .5, "0402": .55, "0603": 1.}
for ref, f in sorted(F.items()):
    if ref[0] in "H" or ref.startswith("TP"):
        continue
    c = f.GetCourtyard(k.B_CrtYd if f.IsFlipped() else k.F_CrtYd)
    pts = outline(c)[0]
    h = HIGH.get(ref) or (FAMILY["0603" if "0603" in f.GetFPIDAsString() else "0402"] if ref[0] == "C" else FAMILY[ref[0]])
    near = 0 if k.SHAPE_POLY_SET(c).Contains(f.GetPosition().__class__(k.FromMM(100 + DIAL[0]), k.FromMM(150 - DIAL[1]))) else distance(DIAL, pts)
    room = 2.3 if f.IsFlipped() else 1.6 if near < 8.6 else 2.9 if at(ref)[1] > 30.2 else 2.8
    if h > room or ref in HIGH:
        say(h <= room, f"{ref} {'back' if f.IsFlipped() else 'front'} {h} high, room {room}")
    for s in SCREWS:
        if distance(s, pts) < 2.2:
            say(False, f"{ref} is {distance(s, pts):.2f} from the screw at {s}")
    if f.IsFlipped():
        for s, r in (((14.5, 62.6), 1.1), ((17.3, 45.), 1.1)):
            if distance(s, pts) < r + .3:
                say(False, f"{ref} is on a support of the back at {s}")
say(True, "no part within 2.2 of a screw, none over the two supports of the back at (14.5, 62.6) and (17.3, 45)") if not bad else None
# places
el = (at("U2")[0] - .12, at("U2")[1] - .40)
say(math.dist(el, DIAL) < .01 and F["U2"].GetOrientationDegrees() == 0, f"sensing element at ({el[0]:.2f}, {el[1]:.2f}), chip middle at ({at('U2')[0]:.2f}, {at('U2')[1]:.2f})")
say(pad("U2", "1")[0] < at("U2")[0] and pad("U2", "1")[1] > pad("U2", "3")[1], "sensor pin 1 is top left")
pairs = set()
for i in range(12):
    a, ref = math.radians(90 - 30 * i), f"D{i + 1}"
    want = (DIAL[0] + RING * math.cos(a), DIAL[1] + RING * math.sin(a))
    net = {p.GetNumber(): p.GetNetname() for p in F[ref].Pads()}
    if math.dist(at(ref), want) > .01 or net != {"2": f"L{WALK[i]}", "1": f"L{WALK[(i + 1) % 12]}"}:
        say(False, ref)
    pairs.add((net["2"], net["1"]))
say(len(pairs) == 12, "twelve lights on the ring at radius 10.4, first one straight up, twelve different wire pairs")
say(math.dist(((pad("J1", "A5")[0]), (pad("J1", "A1")[1] + pad("J1", "B1")[1]) / 2), (15.87, 18)) < .01, "USB middle at Y 18, contacts at X 15.87, board edge X 21.4")
say(all(abs(pad("J2", str(n))[1] - (60.05 - .5 * (n - 1))) < .002 and abs(pad("J2", str(n))[0] - 14.05) < .002 for n in range(1, 11)), "screen connector: panel pin 1 at Y 60.05 down to pin 10 at Y 55.55, mouth at X 17.1")
say(F["U1"].IsFlipped() and at("U1")[0] < 0 and pad("U1", "1")[0] < -16 and pad("U1", "15")[0] > -6, "module on the back, antenna to -X at the board edge")
# how much of each side is copper
whole = q.Area() / 1e12
for L, name in ((k.F_Cu, "front"), (k.B_Cu, "back")):
    s = k.SHAPE_POLY_SET(fills[L])
    for area in charger[L]:
        s.Append(area)
    for t in b.GetTracks():
        if t.IsOnLayer(L):
            t.TransformShapeToPolygon(s, L, 0, k.FromMM(.01), k.ERROR_INSIDE)
    for f in F.values():
        for p in f.Pads():
            if p.IsOnLayer(L) and p.GetAttribute() != k.PAD_ATTRIB_NPTH:
                p.TransformShapeToPolygon(s, L, 0, k.FromMM(.01), k.ERROR_INSIDE)
    s.Simplify()
    print(f"     {name}: copper {s.Area() / 1e12:.0f} of {whole:.0f} mm2 = {100 * s.Area() / 1e12 / whole:.0f} %, ground area alone {fills[L].Area() / 1e12:.0f} mm2 in {fills[L].OutlineCount()} pieces")
print("PASSED" if not bad else f"{bad} PROBLEMS")
