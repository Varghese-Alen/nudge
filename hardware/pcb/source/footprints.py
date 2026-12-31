"""Makes the footprints and simple 3D shapes KiCad does not have.   KiCad-python footprints.py <kicad folder>
Drawn with Y down like KiCad. The numbers are from the makers' drawings:
  TI SLUSFA4C drawing RYK0018A, GCT USB4720 rev A sheet 1, Panasonic AYF53 (ACCTB1E 201204-T) pages 3 and 5."""
import sys
import uuid
from pathlib import Path

OUT = Path(sys.argv[1])
LIB, SHAPES = OUT / "nudge.pretty", OUT / "nudge.3dshapes"
U = lambda s: str(uuid.uuid5(uuid.UUID("6e750001-6e75-4d67-a1b2-6e7564676531"), s))


def line(pts, layer, w, close=False):
    pts = list(pts) + ([pts[0]] if close else [])
    return "".join(f'(fp_line (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (stroke (width {w}) (type solid)) (layer "{layer}"))' for a, b in zip(pts, pts[1:]))


def rect(x0, y0, x1, y1, layer, w):
    return line([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, w, True)


def smd(n, x, y, w, h, paste=True):
    return f'(pad "{n}" smd rect (at {x:g} {y:g}) (size {w:g} {h:g}) (layers "F.Cu" "F.Mask"{chr(32) + chr(34) + "F.Paste" + chr(34) if paste else ""}))'


def save(name, descr, attr, body, model=None, ref=(0, 0)):
    head = (f'(footprint "{name}" (version 20241229) (generator "footprints_py") (layer "F.Cu") (descr "{descr}")'
            f'(property "Reference" "REF**" (at {ref[0]} {ref[1]} 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))'
            f'(property "Value" "{name}" (at {ref[0]} {ref[1] + 1.2} 0) (layer "F.Fab") (effects (font (size 0.6 0.6) (thickness 0.1)))) (attr {attr})')
    m = f'(model "${{KIPRJMOD}}/nudge.3dshapes/{model}.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))' if model else ""
    (LIB / f"{name}.kicad_mod").write_text(head + body + m + ")", "utf-8")


def usb():
    # origin: line of the two small round holes, socket opening down. Board edge at y = 5.58, slot from y = 0.55
    b = ""
    for names, x, w in ((("A1", "B12"), -3.28, .65), (("A4", "B9"), -2.43, .65), (("B8",), -1.75, .3), (("A5",), -1.25, .3), (("B7",), -.75, .3), (("A6",), -.25, .3), (("A7",), .25, .3),
                        (("B6",), .75, .3), (("A8",), 1.25, .3), (("B5",), 1.75, .3), (("B4", "A9"), 2.43, .65), (("B1", "A12"), 3.28, .65)):
        for i, n in enumerate(names):
            b += smd(n, x, .05, w, .8, paste=not i)
    for x in (-4.1, 4.1):
        b += f'(pad "SH" thru_hole circle (at {x} 0) (size 0.8 0.8) (drill 0.5) (layers "*.Cu" "*.Mask"))'
    for x in (-5.65, 5.65):
        for y in (.3, 4.3):
            b += f'(pad "SH" thru_hole oval (at {x} {y}) (size 1 2.15) (drill oval 0.5 1.65) (layers "*.Cu" "*.Mask"))'
    b += rect(-6.4, -1.1, 6.4, 7.5, "F.CrtYd", .05) + rect(-4.47, .4, 4.47, 6.45, "F.Fab", .1) + rect(-4.17, 6.45, 4.17, 7.25, "F.Fab", .1)
    b += line([(-4.6, -.75), (4.6, -.75)], "F.SilkS", .12)
    save("GCT_USB4720-03-A", "USB-C socket, IP67, mid-mount, for a 0.6 mm board. The slot is part of the board outline", "smd", b, "GCT_USB4720-03-A", (0, -1.8))
    box("GCT_USB4720-03-A", [(-4.47, -5.05, -1.13, 4.47, .1, 2.13), (-4.77, -6.45, -1.525, 4.77, -5.05, 2.225), (-4.17, -7.25, -.93, 4.17, -6.45, 1.63),
                             *[(x - .15, y - .65, -.6, x + .15, y + .65, .3) for x in (-5.65, 5.65) for y in (-.3, -4.3)], *[(min(a, c), y - .65, .15, max(a, c), y + .65, .45) for a, c in ((-5.65, -4.4), (5.65, 4.4)) for y in (-.3, -4.3)]])


def tail():
    # mouth down (y = +1.6), solder pads of the contacts up, body 3.2 deep. Pad n is panel pin n, counted from the RIGHT, see ELECTRONICS.md
    y0 = 1.6                                   # the mouth
    b = "".join(smd(n, 2.25 - .5 * (n - 1), y0 - 3.05, .3, .8) for n in range(1, 11))
    b += smd("", -3.25, y0 - .55, .4, .8) + smd("", 3.25, y0 - .55, .4, .8)
    b += rect(-3.75, y0 - 3.95, 3.75, y0 + .25, "F.CrtYd", .05) + rect(-3.5, y0 - 3.2, 3.5, y0, "F.Fab", .1)
    b += line([(-3.62, y0 - 1.3), (-3.62, y0 - 3.1), (-2.75, y0 - 3.1)], "F.SilkS", .12) + line([(3.62, y0 - 1.3), (3.62, y0 - 3.1), (2.75, y0 - 3.1)], "F.SilkS", .12)
    b += '(fp_circle (center 4. -1.4) (end 4.15 -1.4) (stroke (width 0.15) (type solid)) (fill solid) (layer "F.SilkS"))'
    save("Panasonic_AYF531035", "10 pin 0.5 mm flat cable connector, contacts on both sides, lever at the back. Pad numbers follow the screen, not the connector", "smd", b, "Panasonic_AYF531035", (0, -3.2))
    box("Panasonic_AYF531035", [(-3.5, -1.6, 0, 3.5, 1.6, 1.), (-3.2, 1.6, .4, 3.2, 2.1, 1.)])


def others():
    b = "".join(f'(pad "{i + 1}" thru_hole {"rect" if not i else "circle"} (at {3.2 * (i - 1):g} 0) (size 1.9 1.9) (drill 0.9) (layers "*.Cu" "*.Mask"))' for i in range(3))
    save("Battery_3_wires", "Holes for the battery wires: + red, NTC yellow, - black", "through_hole", b + rect(-4.4, -1.2, 4.4, 1.2, "F.CrtYd", .05), None, (0, 2))
    h = '(pad "" np_thru_hole circle (at 0 0) (size 2 2) (drill 2) (layers "*.Cu" "*.Mask"))'
    h += '(fp_circle (center 0 0) (end 2.2 0) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))(fp_circle (center 0 0) (end 2.2 0) (stroke (width 0.05) (type solid)) (fill no) (layer "B.CrtYd"))'
    save("Screw_hole_2.0mm", "M1.6 screw, clamped by the case", "exclude_from_pos_files exclude_from_bom", h, None, (0, 2.8))


def charger():
    """TI SLUSFA4C, drawing RYK0018A, "example board layout". No pad in the middle; the four corner pads are L shapes"""
    pad = lambda n, x, y, w, h: f'(pad "{n}" smd roundrect (at {x:g} {-y:g}) (size {w:g} {h:g}) (layers "F.Cu" "F.Mask" "F.Paste") (roundrect_rratio 0.25))'

    def corner(n, sx, sy, end, x):              # one arm to the side (0.2 high, middle at 0.85), one arm up or down to 1.45, middle at x
        pts = [(sx * end, .75), (sx * end, .95), (sx * (x + .1), .95), (sx * (x + .1), 1.45), (sx * (x - .1), 1.45), (sx * (x - .1), .75)]
        rel = " ".join(f"(xy {a - sx * x:.4g} {-sy * (c - .85):.4g})" for a, c in pts)
        return (f'(pad "{n}" smd custom (at {sx * x:g} {-sy * .85:g}) (size 0.2 0.2) (layers "F.Cu" "F.Mask" "F.Paste") (options (clearance outline) (anchor rect))'
                f' (primitives (gr_poly (pts {rel}) (width 0) (fill yes))))')
    b = corner(1, -1, 1, 1.7, 1.025) + corner(5, -1, -1, 1.7, 1.025) + corner(10, 1, -1, 1.7, .975) + corner(14, 1, 1, 1.7, .975)
    b += "".join(pad(n, -1.3875, y, .625, .2) for n, y in ((2, .393), (3, -.007), (4, -.407)))
    b += "".join(pad(n, 1.4, y, .6, .2) for n, y in ((13, .393), (12, -.007), (11, -.407)))
    b += pad(6, -.625, -1.15, .2, .6) + pad(7, -.225, -1.15, .2, .6) + pad(8, .175, -.95, .2, 1) + pad(9, .575, -.95, .2, 1)
    b += pad(15, .575, .95, .2, 1) + pad(16, .175, .95, .2, 1) + pad(17, -.225, .95, .2, 1) + pad(18, -.625, 1.1405, .2, .619)
    b += rect(-1.95, -1.7, 1.95, 1.7, "F.CrtYd", .05) + rect(-1.5, -1.25, 1.5, 1.25, "F.Fab", .1)
    b += '(fp_circle (center -1.65 -1.35) (end -1.55 -1.35) (stroke (width 0.1) (type solid)) (fill solid) (layer "F.SilkS"))'
    name = "TI_RYK_WQFN-18_2.5x3mm"
    save(name, "Texas Instruments RYK0018A, WQFN-HR 18 pins, 2.5 x 3 x 0.8 mm, from TI SLUSFA4C", "smd", b, name, (0, -2.6))
    box(name, [(-1.5, -1.25, 0., 1.5, 1.25, .8)])


def box(name, boxes):
    """a STEP file made of plain boxes (x0, y0, z0, x1, y1, z1); Y up, Z = 0 is the board surface"""
    out = []

    def e(kind, *args):                         # one line of the STEP file; returns its number
        def show(a):
            return "(" + ",".join(map(show, a)) + ")" if isinstance(a, (list, tuple)) else f"{a:.4f}" if isinstance(a, float) else str(a)
        out.append(kind + "(" + ",".join(map(show, args)) + ")" if args else kind)
        return f"#{len(out)}"

    N = "''"
    direction = lambda v: e("DIRECTION", N, [float(q) for q in v])
    point = lambda p: e("CARTESIAN_POINT", N, [float(q) for q in p])
    axis = lambda p, n, r: e("AXIS2_PLACEMENT_3D", N, p, direction(n), direction(r))
    solids = []
    for x0, y0, z0, x1, y1, z1 in boxes:
        c = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        pts = [point(p) for p in c]
        vs = [e("VERTEX_POINT", N, p) for p in pts]
        edges, faces = {}, []

        def edge(a, b):
            i, j = min(a, b), max(a, b)
            if (i, j) not in edges:
                d = [q - p for p, q in zip(c[i], c[j])]
                way = e("VECTOR", N, direction([q / sum(map(abs, d)) for q in d]), 1.)
                edges[i, j] = e("EDGE_CURVE", N, vs[i], vs[j], e("LINE", N, pts[i], way), ".T.")
            return e("ORIENTED_EDGE", N, "*", "*", edges[i, j], ".T." if a < b else ".F.")
        for loop, n, r in (((0, 3, 2, 1), (0, 0, -1), (1, 0, 0)), ((4, 5, 6, 7), (0, 0, 1), (1, 0, 0)), ((0, 1, 5, 4), (0, -1, 0), (1, 0, 0)),
                           ((1, 2, 6, 5), (1, 0, 0), (0, 1, 0)), ((2, 3, 7, 6), (0, 1, 0), (1, 0, 0)), ((3, 0, 4, 7), (-1, 0, 0), (0, 1, 0))):
            ring = e("EDGE_LOOP", N, [edge(loop[i], loop[(i + 1) % 4]) for i in range(4)])
            faces.append(e("ADVANCED_FACE", N, [e("FACE_OUTER_BOUND", N, ring, ".T.")], e("PLANE", N, axis(pts[loop[0]], n, r)), ".T."))
        solids.append(e("MANIFOLD_SOLID_BREP", f"'{name}'", e("CLOSED_SHELL", N, faces)))
    fill = e("FILL_AREA_STYLE", N, [e("FILL_AREA_STYLE_COLOUR", N, e("COLOUR_RGB", N, .55, .55, .58))])
    side = e("SURFACE_SIDE_STYLE", N, [e("SURFACE_STYLE_FILL_AREA", fill)])
    style = e("PRESENTATION_STYLE_ASSIGNMENT", [e("SURFACE_STYLE_USAGE", ".BOTH.", side)])
    styled = [e("STYLED_ITEM", N, [style], s) for s in solids]
    lu, au, su = e("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))"), e("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))"), e("(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())")
    un = e(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-04),{lu},'distance_accuracy_value','')")
    ctx = e(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT(({un}))GLOBAL_UNIT_ASSIGNED_CONTEXT(({lu},{au},{su}))REPRESENTATION_CONTEXT('',''))")
    shape = e("ADVANCED_BREP_SHAPE_REPRESENTATION", f"'{name}'", [axis(point((0, 0, 0)), (0, 0, 1), (1, 0, 0)), *solids], ctx)
    e("MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION", N, styled, ctx)
    app = e("APPLICATION_CONTEXT", "'automotive_design'")
    e("APPLICATION_PROTOCOL_DEFINITION", "'international standard'", "'automotive_design'", 2000, app)
    prod = e("PRODUCT", f"'{name}'", f"'{name}'", N, [e("PRODUCT_CONTEXT", N, app, "'mechanical'")])
    e("PRODUCT_RELATED_PRODUCT_CATEGORY", "'part'", N, [prod])
    pd = e("PRODUCT_DEFINITION", "'design'", N, e("PRODUCT_DEFINITION_FORMATION", N, N, prod), e("PRODUCT_DEFINITION_CONTEXT", "'part definition'", app, "'design'"))
    e("SHAPE_DEFINITION_REPRESENTATION", e("PRODUCT_DEFINITION_SHAPE", N, N, pd), shape)
    text = ("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('simple box shape'),'2;1');\n"
            f"FILE_NAME('{name}.step','2026-12-30T00:00:00',(''),(''),'','','');\nFILE_SCHEMA(('AUTOMOTIVE_DESIGN {{ 1 0 10303 214 1 1 1 1 }}'));\nENDSEC;\nDATA;\n")
    (SHAPES / f"{name}.step").write_text(text + "\n".join(f"#{i + 1}={s};" for i, s in enumerate(out)) + "\nENDSEC;\nEND-ISO-10303-21;\n", "utf-8")


LIB.mkdir(parents=True, exist_ok=True)
SHAPES.mkdir(parents=True, exist_ok=True)
usb(); tail(); others(); charger()
