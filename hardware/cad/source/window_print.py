"""Draws the print on the back of the window, light version, seen from the front: python window_print.py
Two inks. The light one is printed first, straight on the glass. The black one goes over it: it makes the frame around the screen and stops light behind the light ink.
Writes window-print.svg and one DXF for each ink into ../../docs. Sizes in mm, the same axes as docs/LAYOUT.md."""
import math
import os

from dxf_out import dxf

OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'docs'))
WINDOW = (-24., 1., 24., 94.)
PICTURE = (-20.2, 28.4, 15.08, 87.2)
FRAME = (-20.9, 27.7, 20.9, 87.9)      # black, as far from the left edge of the window as from the right edge
CLEAR = tuple(v + d for v, d in zip(PICTURE, (-.3, -.3, .3, .3)))
DIAL = (0., 14.6)
HOLES = [(DIAL[0] + 10.4*math.sin(math.radians(30*i)), DIAL[1] + 10.4*math.cos(math.radians(30*i))) for i in range(12)]
LAMP, RING = .6, .95               # clear hole for a light, and the black ring round it: a white light would not show on a light border
CREAM, WHITE = '#efe4d0', '#ebecec'


def rounded(b, r):
    x0, y0, x1, y1 = b
    return [('L', x0 + r, y0, x1 - r, y0), ('A', x1 - r, y0 + r, r, 270, 360), ('L', x1, y0 + r, x1, y1 - r), ('A', x1 - r, y1 - r, r, 0, 90),
            ('L', x1 - r, y1, x0 + r, y1), ('A', x0 + r, y1 - r, r, 90, 180), ('L', x0, y1 - r, x0, y0 + r), ('A', x0 + r, y0 + r, r, 180, 270)]


def circle(x, y, r):
    return [('C', x, y, r)]


def path(ents):
    """SVG path of a rounded box or a circle, Y turned round"""
    if ents[0][0] == 'C':
        _, x, y, r = ents[0]
        return 'M%.3f %.3fa%.3f %.3f 0 1 0 %.3f 0a%.3f %.3f 0 1 0 %.3f 0Z' % (x - r, -y, r, r, 2*r, r, r, -2*r)
    d = 'M%.3f %.3f' % (ents[0][1], -ents[0][2])
    for e in ents:
        if e[0] == 'L':
            d += 'L%.3f %.3f' % (e[3], -e[4])
        else:
            a = math.radians(e[5])
            d += 'A%.3f %.3f 0 0 0 %.3f %.3f' % (e[3], e[3], e[1] + e[3]*math.cos(a), -(e[2] + e[3]*math.sin(a)))
    return d + 'Z'


OUTLINE = rounded(WINDOW, 7.)
LIGHT = [OUTLINE, rounded(FRAME, .8), circle(*DIAL, 7.75)] + [circle(*h, RING) for h in HOLES]
BLACK = [OUTLINE, rounded(CLEAR, .3), circle(*DIAL, 7.75)] + [circle(*h, LAMP) for h in HOLES]


def layers(light=CREAM):
    p = lambda s, c, n: '<path id="%s" fill="%s" fill-rule="evenodd" d="%s"/>' % (n, c, ''.join(path(e) for e in s))
    return p(BLACK, '#0a0a0a', 'ink-2-black') + p(LIGHT, light, 'ink-1-light')


def check():
    assert abs((FRAME[0] - WINDOW[0]) - (WINDOW[2] - FRAME[2])) < 1e-9, 'border not even'
    assert all(a > b for a, b in zip(PICTURE[:2], CLEAR[:2])) and all(a < b for a, b in zip(PICTURE[2:], CLEAR[2:])), 'print covers the picture'
    assert all(a > b for a, b in zip(CLEAR[:2], FRAME[:2])) and all(a < b for a, b in zip(CLEAR[2:], FRAME[2:])), 'no black around the picture'
    assert FRAME[0] > -24 + 1.5 and FRAME[2] < 24 - 1.5
    assert max(y + RING for _, y in HOLES) < FRAME[1] - 1, 'lights too near the frame'


if __name__ == '__main__':
    check()
    open(os.path.join(OUT, 'window-print.svg'), 'w', newline='\n').write('<svg xmlns="http://www.w3.org/2000/svg" width="48mm" height="93mm" viewBox="-24 -94 48 93">' + layers() + '</svg>\n')
    for n, s in (('light', LIGHT), ('black', BLACK)):
        dxf(os.path.join(OUT, 'window-print-%s.dxf' % n), [e for q in s for e in q])
    print('border left and right %.1f, top %.1f; black beside the picture: left %.2f, right %.2f' % (FRAME[0] - WINDOW[0], WINDOW[3] - FRAME[3], PICTURE[0] - FRAME[0], FRAME[2] - PICTURE[2]))
