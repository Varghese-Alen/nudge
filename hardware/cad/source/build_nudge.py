"""Builds every Nudge part in Creo Parametric.   python build_nudge.py [part ...]
Axes: X to the right and Y up, seen from the front. Z = 0 is the back face, Z = T the front glass. All sizes in mm.
The numbers come from ../../docs/LAYOUT.md; change that file first."""
import math
import os
import sys
import time

import window_print
from creo_lib import Part
from dxf_out import poly

FRONT = 5
OUT = os.environ.get('NUDGE_OUT') or os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
# ---- body ----
W, H, T, R = 50., 95., 12.5, 8.
WALL, FLOOR, RIM = 2.5, 1.8, .8
LEDGE = 11.25                                   # the window tape sits here
TAPE = .25
SCREWS = [(-18.7, 88.8), (18.7, 88.8), (-20.3, 28.4), (20.6, 28.4), (-19., 5.6), (19., 5.6)]
PCB0, PCB1 = 4.3, 4.9
SHELF0, SHELF1 = 8., 9.2
# ---- screen ----
GX0, GX1, GY0, GY1, GZ0, GZ1 = -22.2, 20.62, 26.4, 89.2, 9.5, 11.15
PX, PY, PW, PH = -2.56, 57.8, 35.28, 58.8
# ---- dial ----
DY = 14.6
CAP, HOLE, FLANGE, POCKET, RING = 7.5, 7.75, 8.2, 8.4, 10.4
CUP0, CUP1 = 6.6, 7.8
DIAL0, DIAL1, DTOP = 9., 11.35, 13.7
# ---- battery and USB ----
BX0, BX1, BY0, BY1, BZ0, BZ1 = -22.2, 12.3, 31.2, 84.2, 2., 7.8
UY, UZ = 18., 5.25                             # middle of the socket, from the maker's drawing
UIN, UFLOOR = 21.55, 22.07                     # inner face of the wall there, bottom of the groove for the socket's rubber ring
MY = 48.                                       # middle of the mount
HUB, LUG, HUBZ = 10., 13.2, 3.4


def box(x0, y0, x1, y1):
    return poly((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def rbox(x0, y0, x1, y1, r):
    return [('L', x0 + r, y0, x1 - r, y0), ('A', x1 - r, y0 + r, r, 270, 360), ('L', x1, y0 + r, x1, y1 - r), ('A', x1 - r, y1 - r, r, 0, 90),
            ('L', x1 - r, y1, x0 + r, y1), ('A', x0 + r, y1 - r, r, 90, 180), ('L', x0, y1 - r, x0, y0 + r), ('A', x0 + r, y0 + r, r, 180, 270)]


def inset(d):
    """the body outline, d further in"""
    return rbox(-W/2 + d, d, W/2 - d, H - d, R - d)


def dots(points, r):
    return [('C', x, y, r) for x, y in points]


def polar(r, a, x=0., y=0.):
    return x + r*math.cos(math.radians(a)), y + r*math.sin(math.radians(a))


def sector(r0, r1, a0, a1, x=0., y=0.):
    p, q, s, t = polar(r1, a1, x, y), polar(r0, a1, x, y), polar(r0, a0, x, y), polar(r1, a0, x, y)
    return [('A', x, y, r1, a0, a1), ('L', *p, *q), ('A', x, y, r0, a0, a1), ('L', *s, *t)]


def at(z, *pts):
    return ('Math.abs(a[2]-(%g))<.01&&Math.abs(c[2]-(%g))<.01' % (z, z)) + ''.join('&&' + q for q in pts)


LIGHTS = [polar(RING, 90 - 30*i, 0, DY) for i in range(12)]


def tub():
    """back and sides in one piece, with the twist lock on the back"""
    p = Part('nudge_p01_tub')
    p.extrude('body', FRONT, inset(.109), T, taper=.5)          # half a degree, so it leaves the mould
    p.round('back_edge', at(0), 1.6)
    p.extrude('inside', p.plane(FLOOR), inset(WALL + .165), LEDGE - FLOOR + .01, cut=True, taper=1.)
    p.extrude('window_seat', p.plane(LEDGE), inset(RIM), 3, cut=True)
    p.extrude('glass_corner_room', p.plane(SHELF1), dots([(GX0 + .1, GY1 - .1)], .55), LEDGE - SHELF1, cut=True)
    p.extrude('screw_posts_low', p.plane(1.), dots(SCREWS[2:], 2.1), PCB0 - 1)
    p.extrude('screw_posts_high', p.plane(1.), dots(SCREWS[:2], 2.1), 6.4)
    p.extrude('screw_holes_low', p.plane(1.5), dots(SCREWS[2:], .7), 6, cut=True)
    p.extrude('screw_holes_high', p.plane(3.), dots(SCREWS[:2], .7), 8, cut=True)
    p.extrude('board_rests', p.plane(1.), dots([(14.5, 62.6), (17.3, 45.)], 1.1), PCB0 - 1)
    p.extrude('battery_stops', p.plane(1.), box(-15, BY0 - 1.3, -9, BY0 - .3) + box(3, BY0 - 1.3, 9, BY0 - .3) + box(-9, BY1 + .3, 3, BY1 + 1.3), 2.6)
    p.extrude('usb_wall', p.plane(1.), box(UIN, UY - 5.9, 23.5, UY + 5.9), 6.9)
    p.extrude('vent_hole', FRONT, [('C', 0, DY, .5)], 4, cut=True)
    p.extrude('vent_seat', FRONT, [('C', 0, DY, 3.95)], .45, cut=True)
    # USB opening, along X through the right wall. RIGHT plane: u = -Y, v = -Z
    y, z = -UY, -UZ
    p.extrude('usb_hole', p.plane(21., 1), rbox(y - 4.22, z - 1.33, y + 4.22, z + 1.33, 1.05), 6, cut=True)
    p.extrude('usb_seal_groove', p.plane(UFLOOR, 1), rbox(y - 4.82, z - 1.93, y + 4.82, z + 1.93, 1.65) + rbox(y - 4.57, z - 1.675, y + 4.57, z + 1.675, 1.39), 1.2, cut=True, flip=True)      # the rubber ring sits in here, the thin lip goes inside the ring
    p.extrude('usb_plug_seat', p.plane(24.3, 1), rbox(y - 6.6, z - 3.3, y + 6.6, z + 3.3, 2.9), 4, cut=True)
    # twist lock: a low hub with three lugs
    p.extrude('lock_hub', FRONT, [('C', 0, MY, HUB)], HUBZ, flip=True)
    for i, a in enumerate((90, 210, 330)):
        p.extrude('lock_lug_%d' % (i + 1), BACK(p), sector(HUB - 1, LUG, a - 24, a + 24, 0, MY), 1.5)
    p.extrude('lock_notches', BACK(p), dots([polar(LUG + .5, a, 0, MY) for a in (90, 210, 330)], .95), 1.5, cut=True)
    return p


def below(p, d):
    """plane d behind the back face"""
    return p.plane(-d)


def BACK(p):
    return below(p, HUBZ)


def frame():
    """middle frame: shelf for the screen, sealed cup for the dial, light tunnels"""
    p = Part('nudge_p02_frame')
    g = .25
    p.extrude('shelf', p.plane(SHELF0), inset(WALL + g), SHELF1 - SHELF0)
    p.extrude('front_part', p.plane(SHELF0), [('L', -22.25, 8, -22.25, 26.2), ('L', -22.25, 26.2, 22.25, 26.2), ('L', 22.25, 26.2, 22.25, 8), ('A', 17, 8, 5.25, 270, 360), ('L', 17, 2.75, -17, 2.75), ('A', -17, 8, 5.25, 180, 270)], LEDGE - SHELF0)
    p.extrude('cup', p.plane(CUP0), [('C', 0, DY, 11.6)], 3)
    p.extrude('hollow', p.plane(SHELF0 - 1), rbox(-21, 9.4, -13.4, 24.4, 1.) + rbox(13.4, 9.4, 21, 24.4, 1.), LEDGE - 1.5 - SHELF0 + 1, cut=True)      # even walls, no sink marks
    p.extrude('dial_pocket', p.plane(CUP1), [('C', 0, DY, POCKET)], 6, cut=True)
    p.many('light_tunnel', p.plane(6.), [[('C', x, y, .5)] for x, y in LIGHTS], 8, per=4, cut=True)
    p.extrude('spring_key', p.plane(CUP1 - .2), dots([polar(7.6, a, 0, DY) for a in (30, 150, 270)], .6), .6)
    p.extrude('tail_opening', p.plane(7.), rbox(12.9, 51, 23, 64.5, 1.), 4, cut=True)
    p.extrude('board_clamps', p.plane(PCB1), dots([SCREWS[2]] + SCREWS[4:], 2.) + dots([SCREWS[3]], 1.6), SHELF1 - PCB1)
    p.extrude('front_light_openings', p.plane(5.), [q for x in (-13., PX, 7.9) for q in box(x - 1.2, 25.35, x + 1.2, 26.6)], 8, cut=True)
    p.extrude('screw_pads', p.plane(7.4), dots(SCREWS[:2], 2.1), 1.)
    p.extrude('screw_holes', p.plane(4.), dots(SCREWS, .9), 9, cut=True)
    p.extrude('screw_heads_low', p.plane(8.4), dots(SCREWS[4:], 1.55), 5, cut=True)
    p.extrude('screw_heads_high', p.plane(8.3), dots(SCREWS[:4], 1.55), 5, cut=True)
    return p


def window():
    p = Part('nudge_p03_window')
    p.extrude('glass', p.plane(LEDGE + TAPE), inset(RIM + .2), T - LEDGE - TAPE)
    p.extrude('dial_hole', p.plane(LEDGE), [('C', 0, DY, HOLE)], 4, cut=True)
    return p


def ink(name, z, thick, shapes):
    """one printed colour on the back of the window: outline, screen, dial hole, then the holes for the lights"""
    p = Part(name)
    p.extrude('ink', p.plane(z), shapes[0], thick)
    p.extrude('screen_opening', p.plane(z), shapes[1], 1, cut=True)
    p.extrude('dial_hole', p.plane(z), shapes[2], 1, cut=True)
    p.many('light_hole', p.plane(z), shapes[3:], 1, per=4, cut=True)
    return p


def print_light():
    return ink('nudge_p03_print_light', LEDGE + TAPE - .03, .03, window_print.LIGHT)


def print_black():
    return ink('nudge_p03_print_black', LEDGE + TAPE - .06, .03, window_print.BLACK)


def dial():
    p = Part('nudge_p04_dial')
    p.extrude('flange', p.plane(DIAL0 + .3), [('C', 0, DY, FLANGE)], DIAL1 - DIAL0 - .3)
    p.extrude('magnet_hub', p.plane(DIAL0), [('C', 0, DY, 4.2)], 1)
    p.extrude('cap', p.plane(DIAL0 + .5), [('C', 0, DY, CAP)], DTOP - DIAL0 - .5)
    p.round('soft_edge', at(DTOP), .5)
    p.extrude('magnet_pocket', p.plane(DIAL0 - .5), [('C', 0, DY, 3.05)], 3.05, cut=True)
    # six finger grips on the rim, a finger dish at the pointer
    p.extrude('grips', p.plane(DIAL1 + 1.), dots([polar(CAP + 1.5, a, 0, DY) for a in (30, 90, 150, 210, 270, 330)], 2.1), 4, cut=True)
    p.extrude('finger_dish', p.plane(DTOP - .7), [('C', 0, DY + 1.9, 3.7)], 3, cut=True)
    # the pointer: a shallow groove from the dish to the grip above it, filled with red paint
    p.extrude('red_mark', p.plane(DTOP - .4), box(-.4, DY + 5.2, .4, DY + 7.2), 2, cut=True)
    # 24 small notches under the flange make the clicks
    p.many('click_notch', p.plane(DIAL0), [[('C', *polar(6.6, 15*i, 0, DY), .45)] for i in range(24)], .6, per=6, cut=True)
    return p


def spring():
    """thin click spring under the dial: three arms give the press and the clicks"""
    p = Part('nudge_p05_click_spring')
    z = CUP1
    p.extrude('ring', p.plane(z), [('C', 0, DY, 8.1), ('C', 0, DY, 5.1)], .5)
    p.extrude('key_notches', p.plane(z - .5), dots([polar(7.6, a, 0, DY) for a in (30, 150, 270)], .75), 2, cut=True)
    for i, a in enumerate((60, 180, 300)):
        p.extrude('slot_%d' % (i + 1), p.plane(z - .5), sector(5.8, 6.05, a - 18, a + 34, 0, DY), 2, cut=True)
        p.extrude('slot_out_%d' % (i + 1), p.plane(z - .5), sector(7.15, 7.4, a - 18, a + 34, 0, DY), 2, cut=True)
        p.extrude('slot_end_%d' % (i + 1), p.plane(z - .5), sector(5.8, 7.4, a + 34, a + 37, 0, DY), 2, cut=True)
    p.extrude('bumps', p.plane(z + .3), dots([polar(6.6, a + 30, 0, DY) for a in (60, 180, 300)], .38), DIAL0 + .45 - z - .3)
    return p


def plug():
    """soft cover for the USB socket, printed in TPU"""
    p = Part('nudge_p06_usb_plug')
    y, z = -UY, -UZ
    p.extrude('cap', p.plane(24.35, 1), rbox(y - 6.45, z - 3.15, y + 6.45, z + 3.15, 2.8), .95)
    p.extrude('nose', p.plane(22.2, 1), rbox(y - 4.24, z - 1.35, y + 4.24, z + 1.35, 1.07), 2.4)      # 0.02 bigger all round than its hole: it squeezes in
    p.extrude('tongue_room', p.plane(22., 1), rbox(y - 3.65, z - .7, y + 3.65, z + .7, .5), 1.4, cut=True)
    return p


# ---- the holder on the bike, placed behind the device in the locked position ----
B0, B1 = 9., .25                               # depth of the holder, gap to the device


def holder():
    p = Part('nudge_p07_holder')
    zt, zb = B1, B1 + B0
    P0 = below(p, zb)
    p.extrude('base', P0, [('C', 0, MY, 18.)], B0)
    P1 = below(p, HUBZ + .3)
    p.extrude('hub_hole', P1, [('C', 0, MY, HUB + .35)], 5, cut=True)
    for i, a in enumerate((90, 210, 330)):       # way in: turn 60 degrees from the locked position
        p.extrude('entry_%d' % (i + 1), P1, sector(HUB - 1, LUG + .35, a + 60 - 26, a + 60 + 26, 0, MY), 5, cut=True)
    for i, a in enumerate((90, 210, 330)):
        p.extrude('track_%d' % (i + 1), P1, sector(HUB - 1, LUG + .35, a - 26, a + 60, 0, MY), 1.95, cut=True)
    # a thin springy wall with a bump clicks into the notch of each lug
    for i, a in enumerate((90, 210, 330)):
        p.extrude('spring_slot_%d' % (i + 1), P1, sector(LUG + 1.35, LUG + 2.25, a - 32, a + 32, 0, MY), 5, cut=True)
    p.extrude('click_bumps', P1, dots([polar(LUG + .5, a, 0, MY) for a in (90, 210, 330)], .8), 1.95)
    # hooks for the strap, and a groove for the handlebar across X. RIGHT plane: u = -Y, v = -Z
    P2, P3 = below(p, 7.), below(p, 4.)
    p.extrude('hooks', P2, box(-6, MY + 15, 6, MY + 23.5) + box(-6, MY - 23.5, 6, MY - 15), 3)
    p.extrude('hook_lips', P3, box(-6, MY + 21.5, 6, MY + 23.5) + box(-6, MY - 23.5, 6, MY - 21.5), 2)
    p.extrude('bar_groove', 1, [('C', -MY, zb + 13.2, 16.)], 60, cut=True, sym=True)
    return p


def strap():
    """rubber strap for bars from 22 to 32 mm, printed flat in TPU"""
    p = Part('nudge_p08_strap')
    p.extrude('band', FRONT, rbox(-60, -9, 60, 9, 4), 2.4)
    p.many('hook_holes', FRONT, [rbox(x - 1.9, -6.4, x + 1.9, 6.4, 1.) for x in (-53, 21, 29, 37, 45, 53)], 5, per=3, cut=True)
    return p


# ---- simple stand-ins for the bought parts ----
def screen():
    p = Part('nudge_b01_screen')
    p.extrude('glass', p.plane(GZ0), box(GX0, GY0, GX1, GY1), GZ1 - GZ0)
    return p


def battery():
    p = Part('nudge_b02_battery')
    p.extrude('pack', p.plane(BZ0), rbox(BX0, BY0, BX1, BY1, .8), BZ1 - BZ0)
    return p


def heat_sheet():
    """graphite sheet, 0.1 thick, on the inside of the back. 8.5 away from the Bluetooth module"""
    p = Part('nudge_b05_heat_sheet')
    p.extrude('sheet', p.plane(FLOOR), rbox(-21.5, 32., 21.5, 84., 2.), .1)
    p.extrude('post_holes', p.plane(FLOOR - .5), dots([(14.5, 62.6), (17.3, 45.)], 1.6), 2, cut=True)
    return p


def magnet():
    p = Part('nudge_b03_magnet')
    p.extrude('disc', p.plane(DIAL0), [('C', 0, DY, 3.)], 2.5)
    return p


def board():
    """outline and tall parts only; the real board is pcb/fab/nudge_board.step"""
    p = Part('nudge_b04_board')
    p.extrude('board', p.plane(PCB0), poly((-20.4, 9), (-14.6, 3.2), (15.6, 3.2), (21.4, 9), (21.4, 26), (18.2, 26), (18.2, 31), (21.4, 31), (21.4, 65), (13.2, 65), (13.2, 30.2), (-17.6, 30.2), (-17.6, 26), (-20.4, 26)), PCB1 - PCB0)
    p.extrude('sensor', p.plane(PCB1 - .1), box(-1.38, 14.15, 1.62, 15.85), 1.5)
    p.extrude('screen_connector', p.plane(PCB1 - .1), box(13.6, 54.3, 17.1, 61.3), 1.1)
    p.extrude('bluetooth_module', p.plane(PCB0 - 2.05), box(-20.4, 13, -4.9, 23.5), 2.15)
    p.extrude('usb_socket', p.plane(UZ - 1.63), box(15.3, UY - 4.3, 20.9, UY + 4.3), 3.26)
    p.extrude('usb_tongue', p.plane(UZ - .35), box(20.8, UY - 3.35, 23.07, UY + 3.35), .7)
    return p


PARTS = dict(tub=tub, frame=frame, window=window, print_light=print_light, print_black=print_black, dial=dial, spring=spring, plug=plug, holder=holder, strap=strap, heat_sheet=heat_sheet, screen=screen, battery=battery, magnet=magnet, board=board)
if __name__ == '__main__':
    for d in ('creo', 'step', 'stl'):
        os.makedirs(os.path.join(OUT, d), exist_ok=True)
    for n in sys.argv[1:] or PARTS:
        t = time.time()
        p = PARTS[n]()
        i = p.info()
        p.save()
        p.export(OUT)
        print(n, 'volume %.0f' % i['vol'], 'failed', i['bad'], [[round(v, 2) for v in i[k]] for k in ('lo', 'hi')], '%.0f s' % (time.time() - t), flush=True)
