"""Routes the placed Nudge board: a grid router with rip-up and retry, then ground areas and ground vias.
KiCad-python route.py <kicad folder>
Tracks run on a 0.1 mm grid. Every net is routed as a tree; nets that share a place are ripped up and routed again,
and shared places get more expensive each time, until nothing is shared."""
import heapq
import math
import sys
import time
from pathlib import Path

import numpy as np
import pcbnew as k

from layout import ANTENNA, P, SCREWS, XY, edge_points
from parts import CHIP, COPPER, HEAT, NAME

mm = k.FromMM
G = .1                                               # grid
X0, Y0, X1, Y1 = -20.6, 3., 21.6, 65.2
NX, NY = round((X1 - X0) / G) + 1, round((Y1 - Y0) / G) + 1
GAP, EDGE = .13, .31
SIGNAL, POWER, VIA, DRILL = .07, .15, .3, .15        # half widths
VIEW = (SIGNAL, POWER, VIA)
WIDE = {"VBUS", "VBAT", "VDD", "VSCREEN", "5V", "SW", "SYS", "BSW", "PMID", "REGN", "BTST"}
LAYERS = (k.F_Cu, k.B_Cu)
CELL = lambda x, y: (round((x - X0) / G), round((y - Y0) / G))
xs, ys = X0 + G * np.arange(NX), Y0 + G * np.arange(NY)
GX, GY = np.meshgrid(xs, ys, indexing="ij")
N, INF, VIA_COST = NX * NY, math.inf, 90
STEPS = ((NY, 1.), (-NY, 1.), (1, 1.), (-1, 1.), (NY + 1, 1.4142), (NY - 1, 1.4142), (1 - NY, 1.4142), (-NY - 1, 1.4142))
pop, push = heapq.heappop, heapq.heappush


def near_segment(ax, ay, bx, by, X, Y):
    dx, dy = bx - ax, by - ay
    t = np.clip(((X - ax) * dx + (Y - ay) * dy) / max(dx * dx + dy * dy, 1e-12), 0, 1)
    return np.hypot(X - ax - t * dx, Y - ay - t * dy)


def inside(pts, X, Y):
    r = np.zeros(X.shape, bool)
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        with np.errstate(divide="ignore", invalid="ignore"):
            r ^= ((ay > Y) != (by > Y)) & (X < (bx - ax) * (Y - ay) / (by - ay) + ax)
    return r


def polygon(pad, layer, grow=0.):
    s = k.SHAPE_POLY_SET()
    pad.TransformShapeToPolygon(s, layer, mm(grow), mm(.005), k.ERROR_OUTSIDE)
    o = s.Outline(0)
    return [XY(o.CPoint(i)) for i in range(o.PointCount())]


def window(pts, m=0.):
    a, b = min(p[0] for p in pts) - m, max(p[0] for p in pts) + m
    c, d = min(p[1] for p in pts) - m, max(p[1] for p in pts) + m
    i0, j0 = max(0, int((a - X0) / G)), max(0, int((c - Y0) / G))
    return slice(i0, min(NX, int((b - X0) / G) + 2)), slice(j0, min(NY, int((d - Y0) / G) + 2))


class Router:
    def __init__(self, b):
        self.b, self.own = b, np.zeros((3, 2, NX, NY), np.int32)      # 0 free, -1 never, n = only net n
        self.use, self.hist = np.zeros((3, 2, NX, NY), np.int16), np.zeros((2, NX, NY), np.float32)
        self.pads, self.names = {}, {}
        self.solid = np.zeros((2, NX, NY), bool)
        edge = edge_points()
        d = np.full((NX, NY), 9.)
        for (ax, ay), (bx, by) in zip(edge, edge[1:] + edge[:1]):
            d = np.minimum(d, near_segment(ax, ay, bx, by, GX, GY))
        d[~inside(edge, GX, GY)] = -1
        self.edge = d
        for v, r in enumerate(VIEW):
            bad = d < EDGE + r - 1e-6
            bad |= GX < ANTENNA + r - 1e-6
            for sx, sy in SCREWS:
                bad |= np.hypot(GX - sx, GY - sy) < 2.2 + r - 1e-6
            self.own[v][:, bad] = -1
            self.own[v][1][(GX > -16.6 - r) & (GX < -15.4 + r) & (GY > 17.7 - r) & (GY < 19.3 + r)] = -1    # Raytac: nothing on the module's side here
        for v, q in enumerate(VIEW):                                       # the free middle of the charger, both sides: ground vias and ground copper only
            self.own[v][:, (abs(GX - CHIP[0]) < .9 + q) & (abs(GY - CHIP[1]) < .3 + q)] = -1
        for p in b.GetPads():
            if p.GetAttribute() == k.PAD_ATTRIB_NPTH or not p.IsOnCopperLayer():
                continue
            n = p.GetNetCode() if not p.GetNetname().startswith("unconnected") else -1
            through = p.GetAttribute() == k.PAD_ATTRIB_PTH
            for L, layer in enumerate(LAYERS):
                if not p.IsOnLayer(layer):
                    continue
                for v, r in enumerate(VIEW):
                    pts = polygon(p, layer, GAP + r)
                    w = window(pts)
                    self.claim(v, L, w, inside(pts, GX[w], GY[w]), n if n > 0 else -1)
                pts = polygon(p, layer, 0)
                w = window(pts)
                body = inside(pts, GX[w], GY[w])
                self.solid[L][w] |= body
                cells = [(L, w[0].start + i, w[1].start + j) for i, j in zip(*np.nonzero(body))]
                if n > 0:
                    ref = p.GetParentFootprint().GetReference()
                    key = (ref, p.GetNumber(), round(XY(p.GetPosition())[0], 2), round(XY(p.GetPosition())[1], 2))
                    self.pads.setdefault(p.GetNetname(), {}).setdefault(key, [set(), through])[0].update(cells)
                    self.names[p.GetNetname()] = n
            # no via may touch any pad, also not one of the same net
            for layer in LAYERS:
                if p.IsOnLayer(layer):
                    pts = polygon(p, layer, VIA + (.05 if not through else .12))
                    w = window(pts)
                    self.own[2][:, w[0], w[1]][:, inside(pts, GX[w], GY[w])] = -1
        for i, (net, pts) in enumerate(COPPER):                            # the drawn copper on the back belongs to its net
            d, body, n = np.full((NX, NY), 9.), inside(pts, GX, GY), b.FindNet(net).GetNetCode()
            for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
                d = np.minimum(d, near_segment(ax, ay, bx, by, GX, GY))
            for v, r in enumerate(VIEW):
                self.claim(v, 1, (slice(None), slice(None)), body | (d < GAP + r - 1e-6), n)
            body = {(1, int(p), int(q)) for p, q in zip(*np.nonzero(body))}
            if net != "GND":
                self.pads[net][("copper", i)] = [body, False]
                continue
            for cells, _ in self.pads[net].values():                       # one hole is enough for all ground pads on it
                if cells & body:
                    cells |= body
        self.disc = {(a, v): self.stamp(a, r) for v, r in enumerate(VIEW) for a in VIEW}
        self.trees, self.tie = {}, {}

    def claim(self, v, L, w, mask, n):
        a = self.own[v, L][w]
        a[mask & (a != 0) & (a != n)] = -1
        a[mask & (a == 0)] = n

    @staticmethod
    def stamp(a, r):
        reach = a + GAP + r
        m = int(reach / G) + 1
        return [(i, j) for i in range(-m, m + 1) for j in range(-m, m + 1) if math.hypot(i, j) * G < reach - 1e-6]

    def mark(self, net, sign):
        """adds or removes everything this net occupies, seen by each kind of track"""
        half, cells, vias = self.trees[net]
        for v in range(3):
            seen = [np.zeros((NX, NY), bool) for _ in LAYERS]
            for L in (0, 1):
                pts = np.array([(i, j) for l, i, j in cells if l == L], int).reshape(-1, 2)
                for o in self.disc[half, v]:
                    q = pts + o
                    q = q[(q[:, 0] >= 0) & (q[:, 0] < NX) & (q[:, 1] >= 0) & (q[:, 1] < NY)]
                    seen[L][q[:, 0], q[:, 1]] = True
                pts = np.array(list(vias), int).reshape(-1, 2)
                for o in self.disc[VIA, v]:
                    q = pts + o
                    q = q[(q[:, 0] >= 0) & (q[:, 0] < NX) & (q[:, 1] >= 0) & (q[:, 1] < NY)]
                    seen[L][q[:, 0], q[:, 1]] = True
                self.use[v, L][seen[L]] += sign

    def route(self, net, press):
        """grows a tree over all pads of the net. Ground pads only need the nearest via"""
        n, half = self.names[net], POWER if net in WIDE else SIGNAL
        ground = net == "GND"
        half = POWER if ground else half
        v = VIEW.index(half)
        if net in self.trees:
            self.mark(net, -1)
        blocked = [(self.own[v, L] != 0) & (self.own[v, L] != n) for L in (0, 1)]
        cost = [1. + self.hist[L] + press * self.use[v, L] for L in (0, 1)]
        cost[1] = cost[1] + .6 * ((GX > -16.6) & (GX < -5.) & (GY > 12) & (GY < 22))          # keep the ground under the module whole
        warm = (GX > HEAT[0] - 1) & (GX < HEAT[2] + 1) & (GY > HEAT[1] - 1) & (GY < 26.5)      # few cuts in the charger's copper
        cost = [c + 1. * warm for c in cost]
        novia = ((self.own[2, 0] != 0) & (self.own[2, 0] != n)) | ((self.own[2, 1] != 0) & (self.own[2, 1] != n))
        vcost = VIA_COST / 10 * (1 + press * (self.use[2, 0] + self.use[2, 1]) * .5 + self.hist[0] + self.hist[1])
        todo = [c for c, _ in sorted(self.pads[net].values(), key=lambda q: min(q[0]))] if not ground else [c for q, (c, t) in self.pads[net].items() if (not t or q[0] == "J3") and q not in self.tie] + [(c, self.tie[q]) for q, (c, t) in self.pads[net].items() if q in self.tie]
        cells, vias, paths = set(), set(), []
        price = np.concatenate([np.where(blocked[L], INF, cost[L]).ravel() for L in (0, 1)]).tolist()
        hole = np.where(novia, INF, vcost).ravel().tolist() * 2
        if not ground:
            tree = set(todo.pop(0))
        while todo:
            if ground:
                src, goals = todo.pop(0), None
                tied = None
                if isinstance(src, tuple):              # this pad was cut off before: lead it to the main piece of ground
                    src, tied = src
                if not tied and src & {(L, i, j) for i, j in vias for L in (0, 1)}:
                    continue
            else:
                src = tree
                goals = {c: q for q, t in enumerate(todo) for c in t}
                gx = np.array([(i, j) for _, i, j in goals])
                bx0, bx1, by0, by1 = gx[:, 0].min(), gx[:, 0].max(), gx[:, 1].min(), gx[:, 1].max()
            # flat lists are much faster than numpy here: place = layer * N + i * NY + j. Blocked places cost infinity
            if ground:
                far = [0.] * (2 * N)
            else:
                ax = np.maximum(np.maximum(bx0 - np.arange(NX), np.arange(NX) - bx1), 0)[:, None]
                ay = np.maximum(np.maximum(by0 - np.arange(NY), np.arange(NY) - by1), 0)[None, :]
                far = (np.maximum(ax, ay) + .4142 * np.minimum(ax, ay)).ravel().tolist() * 2
            dist, back, heap = [INF] * (2 * N), {}, []
            aim = tied if ground else {L * N + a * NY + c for L, a, c in goals}
            for L, a, c in src:
                s = L * N + a * NY + c
                dist[s] = 0.
                heap.append((far[s], 0., s))
            heapq.heapify(heap)
            end = None
            while heap:
                f, g, s = pop(heap)
                if g > dist[s]:
                    continue
                if ground and not tied:
                    if hole[s] < INF and g > 0 or (s % N // NY, s % NY) in vias:
                        end = s
                        break
                elif s in aim:
                    end = s
                    break
                for step, w in STEPS:
                    t = s + step
                    q = g + w * price[t]
                    if q < dist[t]:
                        dist[t] = q; back[t] = s
                        push(heap, (q + far[t], q, t))
                if not ground or tied:
                    t = s + N if s < N else s - N
                    q = g + hole[s] + (0. if price[t] < INF else INF)
                    if q < dist[t]:
                        dist[t] = q; back[t] = s
                        push(heap, (q + far[t], q, t))
            if end is None:
                self.trees[net] = (half, cells, vias); self.mark(net, 1)
                raise RuntimeError(f"no way for {net}, left {len(todo)}, from {next(iter(src))}")
            path = [end]
            while path[-1] in back:
                path.append(back[path[-1]])
            path = [(p // N, p % N // NY, p % NY) for p in path]
            end = path[0]
            paths.append(path)
            if len(path) > 1 or ground:                 # one place only: the pads touch already, no track needed
                cells.update(path)
            vias.update((a[1], a[2]) for a, c in zip(path, path[1:]) if a[0] != c[0])
            if ground:
                if not tied:
                    vias.add((end[1], end[2]))
                for i, j in vias:                       # the next hole not too close to this one
                    for a in range(-5, 6):
                        for c in range(-5, 6):
                            if a * a + c * c < 32 and 0 <= i + a < NX and 0 <= j + c < NY:
                                hole[(i + a) * NY + j + c] = hole[N + (i + a) * NY + j + c] = INF
            else:
                hit = todo.pop(goals[end])
                tree |= set(path) | hit
        self.trees[net] = (half, cells, vias)
        self.mark(net, 1)
        self.paths = getattr(self, "paths", {})
        self.paths[net] = paths

    def clashes(self):
        """places where the tracks of a net stand too close to another net"""
        bad, total, self.where = set(), 0, set()
        for net, (half, cells, vias) in self.trees.items():
            v = VIEW.index(half)
            for L, i, j in cells:
                if self.use[v, L][i, j] > 1:
                    self.hist[L][i, j] += .6
                    bad.add(net); total += 1; self.where.add((round(float(xs[i]), 1), round(float(ys[j]), 1)))
            for i, j in vias:
                if self.use[2, 0][i, j] > 1 or self.use[2, 1][i, j] > 1:
                    self.hist[:, i, j] += .6
                    bad.add(net); total += 1; self.where.add((round(float(xs[i]), 1), round(float(ys[j]), 1)))
        return bad, total

    def draw(self):
        b = self.b
        for net, paths in self.paths.items():
            half = self.trees[net][0]
            item = b.FindNet(net)
            for path in paths:
                q = [path[0]]
                for a, c, d in zip(path, path[1:], path[2:] + [None]):
                    if d is None or a[0] != c[0] or (c[0] != d[0]) or (c[1] - a[1], c[2] - a[2]) != (d[1] - c[1], d[2] - c[2]):
                        q.append(c)
                for a, c in zip(q, q[1:]):
                    if a[0] != c[0] or a[1:] == c[1:]:
                        continue
                    t = k.PCB_TRACK(b)
                    t.SetStart(self.at(a)); t.SetEnd(self.at(c)); t.SetLayer(LAYERS[a[0]]); t.SetWidth(mm(2 * half)); t.SetNet(item)
                    b.Add(t)
            for i, j in self.trees[net][2]:
                self.via(i, j, item)

    @staticmethod
    def at(c):
        return P(round(X0 + G * int(c[1]), 4), round(Y0 + G * int(c[2]), 4))

    def via(self, i, j, item):
        t = k.PCB_VIA(self.b)
        t.SetPosition(self.at((0, i, j))); t.SetWidth(mm(2 * VIA - .01)); t.SetDrill(mm(2 * DRILL)); t.SetNet(item); t.SetLayerPair(k.F_Cu, k.B_Cu)
        self.b.Add(t)

    def flood(self, done=None):
        """finds the pieces of the ground areas. Returns the piece number of every place, the numbers by size, and the pads that are cut off"""
        n = self.names["GND"]
        half, cells, vias = self.trees["GND"]
        self.mark("GND", -1)
        can = lambda v, L: ((self.own[v, L] == 0) | (self.own[v, L] == n)) & (self.use[v, L] == 0)
        self.free = can(2, 0) & can(2, 1)
        flat = np.concatenate([(can(0, L) | self.near_cells(cells, L)).ravel() for L in (0, 1)]).tolist()
        self.mark("GND", 1)
        mark, size = [0] * (2 * N), {}
        links = {i * NY + j for i, j in (vias if done is None else done)} | {i * NY + j for c, t in self.pads["GND"].values() if t for _, i, j in c}
        for s0 in range(2 * N):
            if flat[s0] and not mark[s0]:
                k0, stack, count = len(size) + 1, [s0], 0
                mark[s0] = k0
                while stack:
                    s = stack.pop()
                    count += 1
                    for t in (s + 1, s - 1, s + NY, s - NY) + (((s + N) % (2 * N),) if s % N in links else ()):
                        if 0 <= t < 2 * N and flat[t] and not mark[t]:
                            mark[t] = k0; stack.append(t)
                size[k0] = count
        rank = sorted(size, key=size.get, reverse=True)
        lost = [key for key, (c, _) in self.pads["GND"].items() if rank[0] not in {mark[L * N + (i + a) * NY + j + d] for L, i, j in c for a in (-1, 0, 1) for d in (-1, 0, 1)}]
        return mark, rank, lost

    def stitch(self):
        """ground vias wherever there is room, and first where they join a cut off piece of ground to the rest"""
        done, extra = {(int(i), int(j)) for i, j in self.trees["GND"][2]}, []
        mark, rank, lost = self.flood(done)
        order = [(int(i), int(j)) for i, j in sorted(zip(*np.nonzero(self.free)), key=lambda c: (abs(self.edge[c] - .65) > .1, abs(GX[c] - ANTENNA - .4) > .1, c[0] % 16 + c[1] % 16, c))]

        def add(i, j):
            done.add((i, j)); extra.append((i, j))

        for _ in range(6):                                                  # join the pieces
            seen = set()
            for i, j in order:
                a, c = sorted((mark[i * NY + j], mark[N + i * NY + j]))
                if a and a != c and (a, c) not in seen and all(math.hypot(i - x, j - y) * G > .62 for x, y in done):
                    seen.add((a, c))
                    add(i, j)
            if not seen:
                break
            mark, rank, lost = self.flood(done)
        for i, j in order:
            x, y = xs[i], ys[j]
            step = 1.1 if HEAT[0] - 1 < x < HEAT[2] + 1 and HEAT[1] - 1 < y < 27 else 1.6
            if all(math.hypot(i - a, j - c) * G > step for a, c in done):
                add(i, j)
        mark, rank, lost = self.flood(done)
        self.extra = [(i, j) for i, j in extra if rank[0] in (mark[i * NY + j], mark[N + i * NY + j])]
        self.main = {s for s in range(2 * N) if mark[s] == rank[0]}
        return lost

    def near_cells(self, cells, L):
        r = np.zeros((NX, NY), bool)
        for l, i, j in cells:
            if l == L:
                r[i, j] = True
        return r


def charger_copper(b):
    for net, pts in COPPER:
        if net == "GND":
            continue
        z = k.ZONE(b)
        z.SetLayer(k.B_Cu); z.SetNet(b.FindNet(net)); z.SetZoneName("charger " + net); z.SetAssignedPriority(10)
        z.Outline().NewOutline()
        for p in pts:
            z.Outline().Append(P(*p))
        z.SetLocalClearance(mm(.127)); z.SetMinThickness(mm(.14)); z.SetPadConnection(k.ZONE_CONNECTION_FULL); z.SetIslandRemovalMode(k.ISLAND_REMOVAL_MODE_ALWAYS)
        b.Add(z)


def ground(b):
    item = b.FindNet("GND")
    pts = [(ANTENNA + .02, 3.5), (21.1, 3.5), (21.1, 64.7), (13.5, 64.7), (13.5, 29.9), (ANTENNA + .02, 29.9)]
    for layer in LAYERS:
        z = k.ZONE(b)
        z.SetLayer(layer); z.SetNet(item)
        z.Outline().NewOutline()
        for p in pts:
            z.Outline().Append(P(*p))
        z.SetLocalClearance(mm(.13)); z.SetMinThickness(mm(.14)); z.SetThermalReliefGap(mm(.18)); z.SetThermalReliefSpokeWidth(mm(.25))
        z.SetIslandRemovalMode(k.ISLAND_REMOVAL_MODE_ALWAYS)
        b.Add(z)
    k.ZONE_FILLER(b).Fill(b.Zones())


def main():
    folder = Path(sys.argv[1])
    file = str(folder / f"{NAME}.kicad_pcb")
    keep = (folder / f"{NAME}.kicad_pro").read_text("utf-8")
    b = k.LoadBoard(file)
    r, t0 = Router(b), time.time()
    extent = lambda net: (lambda q: q[:, 1:].max(0) - q[:, 1:].min(0))(np.array([c for p, _ in r.pads[net].values() for c in p])).sum()
    nets = sorted((n for n, p in r.pads.items() if len(p) > 1), key=extent)
    nets.remove("GND"); nets.append("GND")
    todo, press = nets, .5
    for turn in range(120):
        for net in todo:
            r.route(net, press)
        bad, total = r.clashes()
        print(turn, "clashes", total, len(bad), sorted(bad)[:8], sorted(r.where)[:3], round(time.time() - t0), "s", flush=True)
        todo, press = [n for n in nets if n in bad], min(press * 1.35 + .3, 60)
        if not bad:
            lost = r.stitch()
            print("ground pads cut off:", lost, flush=True)
            if not lost:
                break
            r.tie.update({key: r.main for key in lost})
            todo = ["GND"]
    else:
        sys.exit("not finished, nothing saved")
    r.draw()
    for i, j in r.extra:
        r.via(i, j, b.FindNet("GND"))
    print("ground vias", len(r.extra) + len(r.trees["GND"][2]))
    # heat path under the charger: from its ground pin to three holes in the free middle
    x, y = CHIP
    for (ax, ay), (cx, cy) in (((x - .575, y + .6), (x - .575, y)), ((x - .575, y), (x + .575, y))):
        t = k.PCB_TRACK(b)
        t.SetStart(P(ax, ay)); t.SetEnd(P(cx, cy)); t.SetLayer(k.B_Cu); t.SetWidth(mm(.2)); t.SetNet(b.FindNet("GND"))
        b.Add(t)
    for dx in (-.575, 0., .575):
        t = k.PCB_VIA(b)
        t.SetPosition(P(x + dx, y)); t.SetWidth(mm(.5)); t.SetDrill(mm(.3)); t.SetNet(b.FindNet("GND")); t.SetLayerPair(k.F_Cu, k.B_Cu)
        b.Add(t)
    for f in b.GetFootprints():                          # full copper, no thin bridges: the charger (heat) and pads with no room for bridges
        for p in f.Pads():
            if p.GetNetname() == "GND" and (f.GetReference() in ("U3", "U4", "C16", "C17") or f.GetReference() == "J1" and p.GetDrillSizeX() == p.GetDrillSizeY() > 0):
                p.SetLocalZoneConnection(k.ZONE_CONNECTION_FULL)
    charger_copper(b)
    ground(b)
    for z in b.Zones():
        if not z.GetIsRuleArea():
            print("ground", b.GetLayerName(z.GetLayer()), round(z.GetFilledArea() / 1e12, 1), "mm2")
    k.SaveBoard(file, b)
    (folder / f"{NAME}.kicad_pro").write_text(keep, "utf-8")
    print("tracks", len(b.GetTracks()), "all routed")


main()
