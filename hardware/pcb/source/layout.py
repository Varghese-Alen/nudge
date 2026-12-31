"""Places the Nudge board.   KiCad-python layout.py <kicad folder> <kicad share folder>
Needs net.xml (kicad-cli sch export netlist --format kicadxml) in the folder given as third argument."""
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pcbnew as k

from parts import NAME, NOT_A_PART, NOT_FITTED, PARTS

mm = k.FromMM
P = lambda x, y: k.VECTOR2I(mm(100 + x), mm(150 - y))       # LAYOUT.md 0, 0 is at 100, 150 on the KiCad sheet
XY = lambda v: (k.ToMM(v.x) - 100, 150 - k.ToMM(v.y))
SCREWS = [(-19., 5.6), (19., 5.6), (-20.3, 28.4), (20.6, 28.4)]
ANTENNA = -16.6                                              # no copper on any layer left of this


def arc(cx, cy, r, a0, a1, n=16):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def outline():
    """pieces of the board edge, counter-clockwise: ("L", end) or ("A", centre, radius, from, to)"""
    a = lambda y: math.degrees(math.asin((y - 8) / 5.1))
    ux = lambda v: 15.82 + v                                  # along the USB socket, 0 = line of its two small round holes
    q = [("A", (-17, 8), 5.1, 180 + math.degrees(math.acos(3.4 / 5.1)), 270 - math.degrees(math.acos(4.8 / 5.1))),
         ("A", (17, 8), 5.1, 270 + math.degrees(math.acos(4.8 / 5.1)), 360 - math.degrees(math.acos(4.4 / 5.1))),
         # slot for the USB socket, from the maker's drawing
         ("A", (21.22, 12.873), .18, 0, 90), ("A", (ux(4.95), 13.303), .25, 270, 180), ("A", (ux(4.528), 13.303), .172, 0, 90),
         ("L", (ux(1.05), 13.475)), ("A", (ux(.8), 13.475), .25, 360, 180), ("A", (ux(.8), 22.525), .25, 180, 0),
         ("A", (ux(4.528), 22.697), .172, 270, 360), ("A", (ux(4.95), 22.697), .25, 180, 90), ("A", (21.22, 23.127), .18, 270, 360),
         ("L", (21.4, 27.4)), ("L", (20.6, 27.4)), ("A", (20.6, 28.4), 1., 270, 90), ("L", (21.4, 29.4)),
         ("A", (20.4, 64.), 1., 0, 90), ("A", (14.2, 64.), 1., 90, 180), ("L", (13.2, 30.2)),
         ("L", (-19.3, 30.2)), ("L", (-19.3, 28.4)), ("A", (-20.3, 28.4), 1., 0, -math.degrees(math.acos(-.1)))]
    return q


def edge_points():
    pts = []
    for e in outline():
        pts += [e[1]] if e[0] == "L" else arc(*e[1], *e[2:])
    return pts


def draw_edge(b):
    def add(kind, a, c, m=None):
        s = k.PCB_SHAPE(b, kind)
        if m:
            s.SetArcGeometry(P(*a), P(*m), P(*c))
        else:
            s.SetStart(P(*a)); s.SetEnd(P(*c))
        s.SetLayer(k.Edge_Cuts); s.SetWidth(mm(.05)); b.Add(s)
    first = last = None
    for e in outline():
        if e[0] == "L":
            start = end = e[1]
        else:
            start, middle, end = (arc(*e[1], *e[2:], n=2)[i] for i in (0, 1, 2))
        if last and math.dist(last, start) > .001:
            add(k.SHAPE_T_SEGMENT, last, start)
        if e[0] == "A":
            add(k.SHAPE_T_ARC, start, end, middle)
        first, last = first or start, end
    if math.dist(first, last) > .001:
        add(k.SHAPE_T_SEGMENT, last, first)


def text(b, s, x, y, size=1., layer=k.F_SilkS, bold=False, turn=0):
    t = k.PCB_TEXT(b)
    t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
    t.SetTextSize(k.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(size * (.2 if bold else .14))); t.SetTextAngleDegrees(turn)
    if layer == k.B_SilkS:
        t.SetMirrored(True)
    b.Add(t)


def area(b, points, layers, name, pads=False):
    z = k.ZONE(b)
    s = k.LSET()
    for i in layers:
        s.AddLayer(i)
    z.SetLayerSet(s); z.SetIsRuleArea(True); z.SetZoneName(name)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowPads(not pads); z.SetDoNotAllowFootprints(False)
    z.Outline().NewOutline()
    for p in points:
        z.Outline().Append(P(*p))
    b.Add(z)


def place(folder, share, work):
    file = str(folder / f"{NAME}.kicad_pcb")
    keep = (folder / f"{NAME}.kicad_pro").read_text("utf-8")
    b = k.NewBoard(file)
    b.GetDesignSettings().SetBoardThickness(mm(.6))
    b.GetTitleBlock().SetTitle("Nudge board"); b.GetTitleBlock().SetRevision("A"); b.GetTitleBlock().SetDate("2026-12-30")
    net = ET.parse(work / "net.xml").getroot()
    pads = {}
    for n in net.find("nets"):
        item = k.NETINFO_ITEM(b, n.get("name"))
        b.Add(item)
        for node in n:
            pads[node.get("ref"), node.get("pin")] = item
    for c in net.find("components"):
        ref, foot = c.get("ref"), c.findtext("footprint")
        lib, name = foot.split(":")
        f = k.FootprintLoad(str(folder / "nudge.pretty" if lib == "nudge" else share / "footprints" / f"{lib}.pretty"), name)
        assert f, foot
        f.SetFPIDAsString(foot); f.SetReference(ref); f.SetValue(c.findtext("value"))
        f.SetPath(k.KIID_PATH("/" + c.findtext("tstamps")))
        for p in c.findall("property"):
            if p.get("name") in ("MPN", "Manufacturer"):
                f.SetField(p.get("name"), p.get("value")); f.GetField(p.get("name")).SetVisible(False)
        if ref in NOT_A_PART:
            f.SetAttributes(f.GetAttributes() | k.FP_EXCLUDE_FROM_BOM | k.FP_EXCLUDE_FROM_POS_FILES)
        if ref in NOT_FITTED:
            f.SetDNP(True)
        x, y, a, side = PARTS[ref][8]
        b.Add(f)
        f.SetPosition(P(x, y))
        if side == "B":
            f.Flip(P(x, y), k.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(a)
        for p in f.Pads():
            if (ref, p.GetNumber()) in pads:
                p.SetNet(pads[ref, p.GetNumber()])
        f.Reference().SetTextSize(k.VECTOR2I(mm(.6), mm(.6))); f.Reference().SetTextThickness(mm(.1))
        f.Reference().SetVisible(False)
        f.Value().SetVisible(False)
        if ref == "U1":                                       # its outline marks stick out over the board edge
            for g in [g for g in f.GraphicalItems() if g.GetLayer() == k.B_SilkS and k.ToMM(g.GetBoundingBox().GetLeft()) - 100 < -20.2]:
                f.Remove(g)
    # the outline and the rules of LAYOUT.md
    draw_edge(b)
    area(b, [(-20.5, 3.1), (ANTENNA, 3.1), (ANTENNA, 30.3), (-20.5, 30.3)], [k.F_Cu, k.B_Cu], "antenna, no copper", True)
    for i, (x, y) in enumerate(SCREWS):
        area(b, arc(x, y, 2.2 / math.cos(math.pi / 32), 0, 360, 32)[:-1], [k.F_Cu, k.B_Cu], f"screw {i + 1}", True)
    text(b, "NUDGE REV A", 7.1, 24.2, 1.3, k.B_SilkS, True)
    text(b, "OPEN HARDWARE", 7.1, 22., 1.1, k.B_SilkS)
    for i, n in enumerate(("CLK", "DIO", "RST", "3V3", "GND")):
        text(b, n, -13. + 2.54 * i, 4.5, .8, k.B_SilkS)
    for i, n in enumerate(("+", "T", "-")):
        text(b, n, .8 + 3.2 * i + (1.6 if i < 2 else 0) * 1 - (0 if i < 2 else -1.6), 28.2, 1., k.F_SilkS, True)
    b.GetDesignSettings().SetAuxOrigin(P(0, 0)); b.GetDesignSettings().SetGridOrigin(P(0, 0))
    k.SaveBoard(file, b)
    (folder / f"{NAME}.kicad_pro").write_text(keep, "utf-8")
    at = lambda r, n: [round(v, 3) for v in XY(next(p for p in b.FindFootprintByReference(r).Pads() if p.GetNumber() == n).GetPosition())]
    for r, n, want in (("U1", "15", (-5.5, 21.8)), ("U1", "34", (-6.5, 12.35)), ("J2", "1", (14.05, 60.05)), ("J2", "10", (14.05, 55.55)), ("J1", "A1", (15.87, 14.72)), ("J1", "B5", (15.87, 19.75))):
        assert math.dist(at(r, n), want) < .002, (r, n, at(r, n), want)
    print("placed", len(b.GetFootprints()))


if __name__ == "__main__":
    place(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
