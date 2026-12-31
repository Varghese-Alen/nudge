"""Draws the Nudge schematic for KiCad 10.   KiCad-python schematic.py <output folder> <kicad share folder>"""
import json
import math
import re
import sys
import uuid
from pathlib import Path

from parts import NAME, NOT_A_PART, NOT_FITTED, PARTS

OUT, SHARE = Path(sys.argv[1]), Path(sys.argv[2])
NS = uuid.UUID("6e750001-6e75-4d67-a1b2-6e7564676531")
U = lambda s: str(uuid.uuid5(NS, s))
ROOT = U("root")


def parse(text):
    stack, top = [], None
    for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+', text):
        t = m[0]
        if t == "(":
            stack.append([])
        elif t == ")":
            done = stack.pop()
            if stack:
                stack[-1].append(done)
            else:
                top = done
        else:
            stack[-1].append(t)
    return top


def dump(n):
    return "(" + " ".join(dump(x) if isinstance(x, list) else x for x in n) + ")"


LIBS = {}


def symbol(lib, name):
    if lib not in LIBS:
        LIBS[lib] = {s[1].strip('"'): s for s in parse((SHARE / "symbols" / f"{lib}.kicad_sym").read_text("utf-8")) if s[0] == "symbol"}
    s = LIBS[lib][name]
    ext = next((x[1].strip('"') for x in s if isinstance(x, list) and x[0] == "extends"), None)
    if ext:                       # a variant: take the body of its parent and keep its own properties
        base = parse(dump(LIBS[lib][ext]))
        props = {x[1]: x for x in s if isinstance(x, list) and x[0] == "property"}
        s = [props.get(x[1], x) if isinstance(x, list) and x[0] == "property" else x for x in base]
        for x in s:
            if isinstance(x, list) and x[0] == "symbol":
                x[1] = x[1].replace(ext, name)
        have = {x[1] for x in s if isinstance(x, list) and x[0] == "property"}
        last = max(i for i, x in enumerate(s) if isinstance(x, list) and x[0] == "property")
        s[last + 1:last + 1] = [p for k, p in props.items() if k not in have]
    s = parse(dump(s))
    s[1] = f'"{lib}:{name}"'
    return s


def charger(prefix="nudge:"):     # KiCad has no symbol for this chip. Pins from TI SLUSFA4C, table 6-1
    left = [("18", "VBUS", "power_in", 15.24), ("17", "PMID", "passive", 10.16), ("2", "REGN", "power_out", 5.08), ("4", "ILIM", "passive", 0), ("5", "TS_BIAS", "passive", -5.08), ("6", "TS", "input", -10.16),
            ("7", "~{QON}", "input", -15.24), ("14", "~{CE}", "input", -20.32)]
    right = [("16", "SW", "passive", 15.24), ("1", "BTST", "passive", 10.16), ("9", "SYS", "power_out", 5.08), ("8", "BAT", "passive", 0), ("12", "SDA", "bidirectional", -5.08), ("13", "SCL", "input", -10.16),
             ("11", "~{INT}", "open_collector", -15.24), ("10", "STAT", "open_collector", -20.32), ("3", "~{PG}", "open_collector", -22.86)]
    pins = [(i, n, k, -15.24, y, 0) for i, n, k, y in left] + [(i, n, k, 15.24, y, 180) for i, n, k, y in right] + [("15", "GND", "power_in", 0, -27.94, 90)]
    body = "".join(f'(pin {k} line (at {x} {y} {a}) (length 2.54) (name "{n}" (effects (font (size 1.27 1.27)))) (number "{i}" (effects (font (size 1.27 1.27)))))' for i, n, k, x, y, a in pins)
    prop = "".join(f'(property "{k}" "{v}" (at 0 {y} 0) (effects (font (size 1.27 1.27)){h}))' for k, v, y, h in
                   (("Reference", "U", 22.86, ""), ("Value", "BQ25628E", 20.32, ""), ("Footprint", "", 0, " (hide yes)"), ("Datasheet", "https://www.ti.com/lit/ds/symlink/bq25628e.pdf", 0, " (hide yes)"), ("Description", "2 A switching Li-Ion charger with power path, I2C address 0x6A", 0, " (hide yes)")))
    return parse(f'(symbol "{prefix}BQ25628E" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes) {prop}'
                 f'(symbol "BQ25628E_0_1" (rectangle (start -12.7 17.78) (end 12.7 -25.4) (stroke (width 0.254) (type default)) (fill (type background)))) (symbol "BQ25628E_1_1" {body}))')


def load_switch(prefix="nudge:"):  # KiCad's own drawing, but the discharge pin may be tied to the output (TI SLVSDW8B, table 6-1)
    s = symbol("Power_Management", "TPS22917DBV")
    s[1] = f'"{prefix}TPS22917"'
    for x in s:
        if isinstance(x, list) and x[0] == "symbol":
            x[1] = x[1].replace("TPS22917DBV", "TPS22917")
            for p in x:
                if isinstance(p, list) and p[0] == "pin" and '"QOD"' in dump(p):
                    p[1] = "passive"
        if isinstance(x, list) and x[0] == "property" and x[1] == '"Value"':
            x[2] = '"TPS22917"'
    return s


OWN = {"BQ25628E": charger, "TPS22917": load_switch}
FLAGS = [("VBUS", 20.32), ("VDD", 45.72), ("GND", 58.42), ("SW", 71.12)]
NOTES = [("USB-C, charging and data", 20.32, 38.1), ("Charger 4.2 V, 440 mA, off until CHG_ON is high", 81.28, 38.1), ("Bluetooth module, runs from SYS (VDDH), gives 3.3 V on VDD", 149.86, 160.02),
         ("Dial sensor", 325.12, 30.48), ("Twelve lights around the dial on four wires", 281.94, 71.12), ("5 V for the screen, fully off when SCREEN_ON is low", 20.32, 208.28),
         ("Screen connector: pad 1 = panel pin 1", 193.04, 208.28), ("Front light", 281.94, 200.66), ("Programming pads", 276.86, 177.8), ("USB protection", 40.64, 106.68)]
SIDE = {"U1": (12.7, -48.26), "J1": (-10.16, -20.32), "J2": (5.08, 0), "J3": (0, -7.62), "U3": (-12.7, -20.32), "U2": (3.81, -8.89), "U4": (-7.62, -8.89), "U5": (-7.62, -8.89), "U6": (2.54, -10.16), "Q1": (6.35, 0),
        "Y1": (-2.54, -5.08), "Q2": (6.35, 0), "L1": (2.54, 0), "L2": (2.54, 0)}


PROJECT = {
    "board": {"design_settings": {"rules": {"min_clearance": .127, "min_track_width": .127, "min_via_diameter": .5, "min_through_hole_diameter": .3, "min_via_annular_width": .1, "min_copper_edge_clearance": .3,
                                            "min_hole_clearance": .2, "min_hole_to_hole": .25, "min_text_height": .6, "min_text_thickness": .08, "min_silk_clearance": 0.}}},
    "meta": {"filename": f"{NAME}.kicad_pro", "version": 3},
    "net_settings": {"classes": [{"name": "Default", "clearance": .127, "track_width": .14, "via_diameter": .6, "via_drill": .3},
                                 {"name": "Power", "clearance": .127, "track_width": .3, "via_diameter": .6, "via_drill": .3, "priority": 0}],
                     "netclass_patterns": [{"netclass": "Power", "pattern": n} for n in ("VBUS", "VBAT", "SYS", "VDD", "VSCREEN", "5V", "SW", "BSW", "PMID", "REGN", "BTST")], "meta": {"version": 4}}}
# The maker of the USB socket asks for solder areas right at the slot (0.10 mm) and at the board edge (0.20 mm).
RULES = """(version 1)
(rule usb_socket_edge (condition "A.memberOfFootprint('J1')") (constraint edge_clearance (min 0.09mm)))
"""


def pins(sym):
    for s in sym:
        if isinstance(s, list) and s[0] == "symbol":
            for p in s:
                if isinstance(p, list) and p[0] == "pin":
                    get = lambda k: next(x for x in p if isinstance(x, list) and x[0] == k)
                    x, y, a = map(float, get("at")[1:4])
                    yield get("number")[1].strip('"'), get("name")[1].strip('"'), x, y, a


def text(s, x, y, size=1.27, extra=""):
    return f'(text "{s}" (exclude_from_sim no) (at {x} {y} 0) (effects (font (size {size} {size}){extra}) (justify left)) (uuid "{U(s)}"))'


def build():
    libs, body = {}, []
    parts = {r: p[:3] + (p[3], p[4], p[5], p[6], p[7]) for r, p in PARTS.items()}
    for i, (net, x) in enumerate(FLAGS):
        parts[f"#FLG0{i + 1}"] = ("power", "PWR_FLAG", "PWR_FLAG", "", "", x, 180.34, {"1": net})
    for ref, (lib, name, value, foot, mpn, x, y, given) in parts.items():
        x, y = round(round(x / 1.27) * 1.27, 4), round(round(y / 1.27) * 1.27, 4)
        sym = libs.setdefault(f"{lib}:{name}", OWN[name]() if lib == "nudge" else symbol(lib, name))
        found, seen, nets = list(pins(sym)), set(), dict(given)
        if ref == "U1":
            nets = {n: given.get(n, "NC") for n, *_ in found}
        assert {n for n, *_ in found} == set(nets), (ref, [f[:2] for f in found])
        hide = " (hide yes)" if ref.startswith("#") else ""
        side = SIDE.get(ref) or dict(R=(2.54, 0), C=(3.81, 0), D=(-2.54, -3.81), T=(-1.27, -6.35), H=(-2.54, -5.08)).get(ref[0], (0, 0))
        gap = 1.27 if ref[0] in "RCLQJU" else 1.0
        in_bom = "no" if ref[0] in "#" or ref in NOT_A_PART else "yes"
        maker, _, part = mpn.partition(" ") if not mpn.startswith("Texas") else ("Texas Instruments", " ", mpn.split()[-1])
        prop = lambda k, v: f'(property "{k}" "{v}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (hide yes)))'
        body.append(f'(symbol (lib_id "{lib}:{name}") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom {in_bom}) (on_board yes) (dnp {"yes" if ref in NOT_FITTED else "no"}) (uuid "{U(ref)}")'
                    f'(property "Reference" "{ref}" (at {x + side[0]} {round(y + side[1] - gap, 4)} 0) (effects (font (size 1.27 1.27)) (justify left){hide}))'
                    f'(property "Value" "{value}" (at {x + side[0] + (5.08 if ref[0] == "D" else 0)} {round(y + side[1] + (gap if ref[0] != "D" else -gap), 4)} 0) (effects (font (size 1.27 1.27)) (justify left){hide}))'
                    + prop("Footprint", foot) + prop("Datasheet", "") + (prop("Manufacturer", maker) + prop("MPN", part) if mpn else "")
                    + "".join(f'(pin "{n}" (uuid "{U(ref + "p" + n)}"))' for n, *_ in found)
                    + f'(instances (project "{NAME}" (path "/{ROOT}" (reference "{ref}") (unit 1)))))')
        for n, _, px, py, a in found:
            ax, ay = round(x + px, 4), round(y - py, 4)
            if (ax, ay) in seen:
                continue
            seen.add((ax, ay))
            if nets[n] == "NC":
                body.append(f'(no_connect (at {ax} {ay}) (uuid "{U(ref + n + "nc")}"))')
                continue
            dx, dy = -round(math.cos(math.radians(a))), round(math.sin(math.radians(a)))
            bx, by = round(ax + 2.54 * dx, 4), round(ay + 2.54 * dy, 4)
            ang = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[(dx, dy)]
            just = "right" if ang in (180, 270) else "left"
            body.append(f'(wire (pts (xy {ax} {ay}) (xy {bx} {by})) (stroke (width 0) (type default)) (uuid "{U(ref + n + "w")}"))')
            body.append(f'(global_label "{nets[n]}" (shape passive) (at {bx} {by} {ang}) (effects (font (size 1.1 1.1)) (justify {just})) (uuid "{U(ref + n + "l")}"))')
    body += [text(t, x, y, 1.8, " (bold yes)") for t, x, y in NOTES]
    head = (f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0") (uuid "{ROOT}") (paper "A3") (title_block (title "Nudge board") (date "2026-12-30") (rev "A") '
            '(comment 1 "Open hardware. Bike navigation screen with a dial"))')
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{NAME}.kicad_sch").write_text(head + "(lib_symbols " + "\n".join(dump(s) for s in libs.values()) + ")\n" + "\n".join(body) + '(sheet_instances (path "/" (page "1"))) (embedded_fonts no))', "utf-8")
    (OUT / "nudge.kicad_sym").write_text('(kicad_symbol_lib (version 20251024) (generator "kicad_symbol_editor") (generator_version "10.0") ' + " ".join(dump(f("")) for f in OWN.values()) + ")", "utf-8")
    (OUT / "sym-lib-table").write_text('(sym_lib_table (version 7) (lib (name "nudge") (type "KiCad") (uri "${KIPRJMOD}/nudge.kicad_sym") (options "") (descr "Nudge parts")))', "utf-8")
    (OUT / "fp-lib-table").write_text('(fp_lib_table (version 7) (lib (name "nudge") (type "KiCad") (uri "${KIPRJMOD}/nudge.pretty") (options "") (descr "Nudge parts")))', "utf-8")
    (OUT / f"{NAME}.kicad_pro").write_text(json.dumps(PROJECT, indent=1), "utf-8")
    (OUT / f"{NAME}.kicad_dru").write_text(RULES, "utf-8")


build()
