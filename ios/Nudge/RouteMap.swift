import Foundation

/// Turns the rest of the trip into a small picture for Nudge. Must give the same bytes as RouteMap.java, which explains the steps.
enum RouteMap {
    private static let maxPoints = 26
    private static let left = 26.0, right = 214.0, top = 78.0, bottom = 246.0

    /// ordinary point, on the named road, you, destination
    private enum Mark { case none, road, you, destination }
    private struct P { var x, y, s: Double; var mark: Mark }

    /// The road you will spend the most distance on, or nil. `from`: metres from here to where each road starts.
    static func mainRoad(from: [Double], names: [String], toEnd: Double) -> Int? {
        var best: Int?, most = 0.0
        for i in from.indices {
            let len = (i + 1 < from.count ? from[i + 1] : toEnd) - from[i]
            if len > most && !names[i].isEmpty { most = len; best = i }
        }
        return best
    }

    static func build(seq: UInt8, lat: [Double], lng: [Double], toEnd: Double, roadFrom: Double, roadTo: Double) -> Data? {
        let n = min(lat.count, lng.count)
        guard n >= 2 else { return nil }
        let m = 111320.0, k = cos(lat[n - 1] * .pi / 180)
        var x = [Double](), y = [Double](), s = [0.0]
        for i in 0..<n {
            x.append((lng[i] - lng[n - 1]) * m * k)
            y.append((lat[i] - lat[n - 1]) * m)
            if i > 0 { s.append(s[i - 1] + hypot(x[i] - x[i - 1], y[i] - y[i - 1])) }
        }
        let total = s[n - 1]
        guard total > 1 else { return nil }
        let me = max(0, min(total - 1, total - max(0, toEnd)))

        func at(_ d: Double, _ mark: Mark) -> P { place(x, y, s, d, mark) }

        var line = [at(me, .you)]
        for i in 0..<n where s[i] > me + 0.5 && s[i] < total - 0.5 { line.append(P(x: x[i], y: y[i], s: s[i], mark: .none)) }
        line.append(at(total, .destination))
        func insert(_ p: P) {
            let i = line.firstIndex { $0.s > p.s } ?? line.count
            line.insert(p, at: min(i, line.count - 1))
        }
        if roadFrom >= 0 {
            for q in 1..<4 {
                let d = me + roadFrom + (roadTo - roadFrom) * Double(q) / 4
                if d > me + 1 && d < total - 1 { insert(at(d, .road)) }
            }
        }

        let here = line[0], next = at(min(total, me + 25), .none)
        let h = (atan2(next.x - here.x, next.y - here.y) / (.pi / 8) + 0.5).rounded(.down) * (.pi / 8)
        let flat = line.map { p -> P in
            let dx = p.x - here.x, dy = p.y - here.y
            return P(x: dx * cos(h) - dy * sin(h), y: -(dx * sin(h) + dy * cos(h)), s: p.s, mark: p.mark)
        }
        let xs = flat.map(\.x), ys = flat.map(\.y)
        let x0 = xs.min()!, x1 = xs.max()!, y0 = ys.min()!, y1 = ys.max()!
        let scale = min(1, (right - left) / max(1, x1 - x0), (bottom - top) / max(1, y1 - y0))

        var slack = 1 / scale
        var out = thin(flat, slack)
        while out.count > maxPoints { slack *= 1.4; out = thin(out, slack) }

        var you = 0, marks: UInt32 = 0
        for (i, p) in out.enumerated() {
            switch p.mark {
            case .you: you = i
            case .road: marks |= 1 << UInt32(i)
            case .destination: marks |= 1 << 31
            default: break
            }
        }
        var d = Data([1, 3, seq, byte(-h / (2 * .pi) * 256), UInt8(you), UInt8(out.count)])
        for shift in [0, 8, 16, 24] { d.append(UInt8(truncatingIfNeeded: marks >> UInt32(shift))) }
        let cx = (left + right) / 2 - (x0 + x1) / 2 * scale, cy = (top + bottom) / 2 - (y0 + y1) / 2 * scale
        for p in out { d.append(byte(cx + p.x * scale)); d.append(byte(cy + p.y * scale)) }
        return d
    }

    private static let maxSigns = 5

    /// Where the signs go on the map, type 7. Must give the same bytes as RouteMap.signs in Java, which explains the steps.
    static func signs(seq: UInt8, lat: [Double], lng: [Double], toEnd: Double, kinds: [UInt8], from: [Double], to: [Double]) -> Data? {
        guard let made = build(seq: seq, lat: lat, lng: lng, toEnd: toEnd, roadFrom: -1, roadTo: 0) else { return nil }
        let map = [UInt8](made), n = min(lat.count, lng.count), m = 111320.0, k = cos(lat[n - 1] * .pi / 180)
        var x = [Double](), y = [Double](), s = [0.0]
        for i in 0..<n {
            x.append((lng[i] - lng[n - 1]) * m * k)
            y.append((lat[i] - lat[n - 1]) * m)
            if i > 0 { s.append(s[i - 1] + hypot(x[i] - x[i - 1], y[i] - y[i - 1])) }
        }
        let total = s[n - 1], me = max(0, min(total - 1, total - max(0, toEnd)))
        let here = place(x, y, s, me, .none), next = place(x, y, s, min(total, me + 25), .none)
        let h = (atan2(next.x - here.x, next.y - here.y) / (.pi / 8) + 0.5).rounded(.down) * (.pi / 8)
        func turned(_ px: Double, _ py: Double) -> (Double, Double) {
            let dx = px - here.x, dy = py - here.y
            return (dx * cos(h) - dy * sin(h), -(dx * sin(h) + dy * cos(h)))
        }
        var x0 = 0.0, x1 = 0.0, y0 = 0.0, y1 = 0.0
        for i in 0..<n where s[i] > me {
            let (a, b) = turned(x[i], y[i])
            x0 = min(x0, a); x1 = max(x1, a); y0 = min(y0, b); y1 = max(y1, b)
        }
        let scale = min(1, (right - left) / max(1, x1 - x0), (bottom - top) / max(1, y1 - y0))
        let cx = (left + right) / 2 - (x0 + x1) / 2 * scale, cy = (top + bottom) / 2 - (y0 + y1) / 2 * scale
        let last = 10 + 2 * (Int(map[5]) - 1), you = 10 + 2 * Int(map[4])
        var taken = [(Double(map[you]), Double(map[you + 1]), 34.0), (Double(map[last]), Double(map[last + 1]), 30.0)]
        var body = Data(), count: UInt8 = 0
        for i in kinds.indices where Int(count) < maxSigns {
            var t = max(0, from[i])
            let end = min(total - me, to[i])
            while t <= end {
                let p = place(x, y, s, me + t, .none), q = turned(p.x, p.y)
                let px = cx + q.0 * scale, py = cy + q.1 * scale
                if taken.allSatisfy({ hypot(px - $0.0, py - $0.1) >= $0.2 }) {
                    taken.append((px, py, 32))
                    body.append(kinds[i]); body.append(byte(px)); body.append(byte(py))
                    count += 1
                    break
                }
                t += max(50, 6 / scale)
            }
        }
        return Data([1, 7, seq, count]) + body
    }

    private static let maxAhead = 28
    private static let meX = 120.0, meY = 200.0, edge = 8.0, farX = 247.0, farY = 235.0
    private static let zoom = [1.4, 1, 0.7, 0.5, 0.35, 0.22]  // pixels for each metre

    /// A close-up of the next stretch of road, type 6. Must give the same bytes as RouteMap.ahead in Java, which explains the steps.
    static func ahead(seq: UInt8, lat: [Double], lng: [Double], myLat: Double, myLng: Double, toEnd: Double, toTurn: Double) -> Data? {
        let n = min(lat.count, lng.count)
        guard n >= 2 else { return nil }
        let m = 111320.0, k = cos(myLat * .pi / 180)
        var x = [Double](), y = [Double](), s = [0.0], off = [0.0], pos = [0.0]
        var near = 1e18
        for i in 0..<n {
            x.append((lng[i] - myLng) * m * k)
            y.append((lat[i] - myLat) * m)
            if i == 0 { continue }
            let dx = x[i] - x[i - 1], dy = y[i] - y[i - 1], len = hypot(dx, dy)
            let t: Double = len > 0 ? max(0, min(1, -(x[i - 1] * dx + y[i - 1] * dy) / (len * len))) : 0
            off.append(hypot(x[i - 1] + dx * t, y[i - 1] + dy * t))
            pos.append(s[i - 1] + len * t)
            s.append(s[i - 1] + len)
            near = min(near, off[i])
        }
        let total = s[n - 1]
        guard total > 1, near <= 60 else { return nil }
        var me = 0.0, miss = 1e18, i = 1
        while i < n {
            if off[i] <= near + 15 {
                var best = i
                while i + 1 < n && off[i + 1] <= near + 15 && pos[i + 1] - pos[i] <= 2 * (near + 15) {
                    i += 1
                    if off[i] < off[best] { best = i }
                }
                let d = abs(total - toEnd - pos[best])
                if d < miss { miss = d; me = pos[best] }
            }
            i += 1
        }
        me = min(me, total - 1)

        let here = place(x, y, s, me, .you), a = place(x, y, s, max(0, me - 10), .none), b = place(x, y, s, min(total, me + 10), .none)
        let h = (atan2(b.x - a.x, b.y - a.y) / (.pi / 32) + 0.5).rounded(.down) * (.pi / 32)
        let scale = zoom.first { toTurn * $0 <= 145 } ?? 0.22

        var last = P(x: meX, y: meY, s: me, mark: .you)
        var line = [last], end = false
        for j in 1..<n where s[j] > me + 0.5 || j == n - 1 {
            let dx = x[j] - here.x, dy = y[j] - here.y
            let p = P(x: meX + (dx * cos(h) - dy * sin(h)) * scale, y: meY - (dx * sin(h) + dy * cos(h)) * scale,
                      s: s[j], mark: j == n - 1 ? .destination : .none)
            let t = min(cut(last.x, p.x, farX), cut(last.y, p.y, farY))
            if t < 1 {  // leaves the screen
                line.append(P(x: last.x + (p.x - last.x) * t, y: last.y + (p.y - last.y) * t, s: p.s, mark: .road))
                break
            }
            line.append(p)
            last = p
            end = j == n - 1
        }
        var slack = 1.0
        var out = thin(line, slack)
        while out.count > maxAhead { slack *= 1.4; out = thin(out, slack) }
        var d = Data([1, 6, seq, end ? 1 : 0, UInt8(out.count)])
        for p in out { d.append(byte(p.x + edge)); d.append(byte(p.y + edge)) }
        return d
    }

    /// How much of the way from a to b stays between -edge and the limit: 1 = all of it.
    private static func cut(_ a: Double, _ b: Double, _ limit: Double) -> Double {
        b > limit ? (limit - a) / (b - a) : b < -edge ? (-edge - a) / (b - a) : 1
    }

    /// The place d metres along the route.
    private static func place(_ x: [Double], _ y: [Double], _ s: [Double], _ d: Double, _ mark: Mark) -> P {
        var i = 1
        while i < s.count - 1 && s[i] < d { i += 1 }
        let len = s[i] - s[i - 1], t = len > 0 ? max(0, min(1, (d - s[i - 1]) / len)) : 0
        return P(x: x[i - 1] + (x[i] - x[i - 1]) * t, y: y[i - 1] + (y[i] - y[i - 1]) * t, s: d, mark: mark)
    }

    private static func byte(_ v: Double) -> UInt8 { UInt8(truncatingIfNeeded: Int((v + 0.5).rounded(.down))) }

    /// Keeps every marked point and any bend bigger than the slack.
    private static func thin(_ line: [P], _ slack: Double) -> [P] {
        var out = [line[0]], a = 0
        for i in 1..<line.count where line[i].mark != .none { bend(line, a, i, slack, &out); out.append(line[i]); a = i }
        return out
    }

    private static func bend(_ line: [P], _ a: Int, _ b: Int, _ slack: Double, _ out: inout [P]) {
        guard b - a > 1 else { return }
        let p = line[a], q = line[b], len = hypot(q.x - p.x, q.y - p.y)
        var worst = slack, at = -1
        for i in (a + 1)..<b {
            let r = line[i]
            let t: Double = len < 1e-6 ? 0 : max(0, min(1, ((r.x - p.x) * (q.x - p.x) + (r.y - p.y) * (q.y - p.y)) / (len * len)))
            let d = hypot(r.x - p.x - (q.x - p.x) * t, r.y - p.y - (q.y - p.y) * t)
            if d > worst { worst = d; at = i }
        }
        guard at >= 0 else { return }
        bend(line, a, at, slack, &out)
        out.append(line[at])
        bend(line, at, b, slack, &out)
    }
}
