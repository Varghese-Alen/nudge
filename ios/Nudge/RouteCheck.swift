import Foundation

/// Finds the signs on a trip: animals, no entry, no night ride and so on, from routes/checked-routes.txt, plus where it gets dark.
/// No internet is used. Must give the same bytes as RouteCheck.java. A road without signs is not known to be fine.
enum RouteCheck {
    static let near = 60.0   // metres: the trip is on a checked road when it runs this close to it
    static let step = 50.0   // metres between the places compared
    static let warn = 1000.0 // metres before a sign when Nudge shows it big

    /// The most important first.
    private static let icons: [(name: String, kind: Packet.Alert)] = [("no-entry", .noEntry), ("animals", .animals), ("leopard", .leopard), ("night", .night), ("rocks", .rocks),
        ("rough", .rough), ("bends", .bends), ("climb", .climb), ("busy", .slow), ("food", .food), ("fuel", .fuel), ("view", .view)]
    private static let nightIcon = 2, firstStop = 8

    struct Day: Comparable {
        var year = 0, month = 0, day = 0
        init(_ y: Int, _ m: Int, _ d: Int) { year = y; month = m; day = d }
        init?(_ s: String) {
            let p = s.split(separator: "-").compactMap { Int($0) }
            guard p.count == 3, (1...12).contains(p[1]), (1...31).contains(p[2]) else { return nil }
            self.init(p[0], p[1], p[2])
        }
        /// Days since 1 January 1970.
        var number: Int {
            let y = month <= 2 ? year - 1 : year, era = y / 400, yoe = y - era * 400
            let doy = (153 * (month + (month > 2 ? -3 : 9)) + 2) / 5 + day - 1
            return era * 146097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719468
        }
        var ofYear: Int { number - Day(year, 1, 1).number + 1 }
        static func < (a: Day, b: Day) -> Bool { a.number < b.number }
    }

    struct Sign {
        var icon = 0, words = "", label = "", link = ""
        var from = 0.0, to = 0.0    // km along the road, or metres along the trip
        var finish = -1             // minutes after midnight
        var first: Day?, last: Day?
        var id = -1                 // its place in the trip, -1 for the place where it gets dark
        var kind: Packet.Alert { RouteCheck.icons[icon].kind }
        var warns: Bool { icon < RouteCheck.firstStop }
    }

    struct Road {
        var name = ""
        var checked: Day?
        var km = 0.0, finish = -1
        var lat: [Double] = [], lng: [Double] = []
        var signs: [Sign] = []
    }

    struct Wrong: Error { let line: Int }

    private struct Shared { let on: [Bool], pos: [Double] }

    static func read(_ text: String) throws -> [Road] {
        var all: [Road] = []
        for (i, raw) in text.components(separatedBy: "\n").enumerated() {
            let s = raw.trimmingCharacters(in: .whitespacesAndNewlines), wrong = Wrong(line: i + 1)
            if s.isEmpty || s.hasPrefix("#") { continue }
            guard let gap = s.firstIndex(of: " ") else { throw wrong }
            let key = String(s[..<gap]), rest = s[gap...].trimmingCharacters(in: .whitespaces)
            if key == "route" { all.append(Road(name: rest)); continue }
            guard var r = all.popLast() else { throw wrong }
            switch key {
            case "checked":
                guard let d = Day(rest) else { throw wrong }
                r.checked = d
            case "km":
                guard let d = Double(rest) else { throw wrong }
                r.km = d
            case "finish":
                let t = rest.split(separator: ":").compactMap { Int($0) }
                guard t.count == 2 else { throw wrong }
                r.finish = t[0] * 60 + t[1]
            case "line":
                for q in rest.split(separator: " ") {
                    let c = q.split(separator: ",").compactMap { Double($0) }
                    guard c.count == 2 else { throw wrong }
                    r.lat.append(c[0]); r.lng.append(c[1])
                }
            case "sign":
                let p = rest.components(separatedBy: "|").map { $0.trimmingCharacters(in: .whitespaces) }
                guard p.count >= 5, let icon = icons.firstIndex(where: { $0.name == p[1] }), !p[2].isEmpty, p[2].count <= 20, !p[3].isEmpty else { throw wrong }
                let at = p[0].split(separator: "-").compactMap { Double($0) }
                guard let from = at.first, let to = at.last, to >= from else { throw wrong }
                var f = Sign(icon: icon, words: p[2], label: p[3], link: p[4] == "-" ? "" : p[4], from: from, to: to)
                if p.count > 5 {
                    let d = p[5].components(separatedBy: " to ").compactMap { Day($0) }
                    guard d.count == 2 else { throw wrong }
                    f.first = d[0]; f.last = d[1]
                }
                r.signs.append(f)
            default: throw wrong
            }
            all.append(r)
        }
        guard all.allSatisfy({ $0.checked != nil && $0.km > 0 && $0.lat.count > 1 }) else { throw Wrong(line: 0) }
        return all
    }

    /// One trip and its signs. Metres are counted from the start of the route line, minutes from midnight on the phone's clock.
    struct Trip {
        fileprivate(set) var signs: [Sign] = []
        fileprivate(set) var length = 0.0
        fileprivate var sun: (rise: Double, set: Double)?
        private var shown: Set<Int> = [], darkShown = false

        /// The words of a no-entry sign on this trip, or nil. If there is one, ask before starting.
        var refused: String? { signs.first { $0.kind == .noEntry }?.words }

        /// The warnings in a few words, for the phone.
        func words(seconds: Double, now: Int) -> String {
            var out: [String] = []
            for s in ahead(length, seconds, now) where s.warns && !out.contains(s.words) { out.append(s.words) }
            return out.joined(separator: " · ")
        }

        /// Message type 7: the signs still ahead, for the map.
        func map(seq: UInt8, lat: [Double], lng: [Double], toEnd: Double, seconds: Double, now: Int) -> Data? {
            let all = ahead(toEnd, seconds, now), gone = length - toEnd
            return RouteMap.signs(seq: seq, lat: lat, lng: lng, toEnd: toEnd, kinds: all.map { $0.kind.rawValue },
                                  from: all.map { $0.from - gone }, to: all.map { $0.to - gone })
        }

        /// The next sign to show big, once, or nil. A turn within 150 m comes first.
        mutating func alert(seq: UInt8, toEnd: Double, seconds: Double, now: Int, toTurn: Double) -> Data? {
            if toTurn < 150 { return nil }
            let gone = length - toEnd
            for s in ahead(toEnd, seconds, now) where s.warns && !shown.contains(s.id) {
                let away = s.from - gone, left = s.to - max(s.from, gone), small: String
                if s.kind == .night {
                    if s.finish < 0 {
                        if darkShown { continue }
                        small = "On the way"
                    } else {
                        let end = Double(now) + seconds / 60 * (s.to - gone) / max(1, toEnd)
                        guard Double(now) < (sun?.rise ?? 0) || now > s.finish || (seconds >= 0 && end > Double(s.finish)) else { continue }
                        small = "Off by " + clock(Double(s.finish))
                    }
                    darkShown = true
                } else if away > warn { continue } else {
                    small = away > 50 ? far(away) + " ahead" : left >= 500 ? "Next " + far(left) : "Here"
                }
                if s.id >= 0 { shown.insert(s.id) }
                return Packet.alert(seq: seq, kind: s.kind, seconds: 8, line1: s.words, line2: small)
            }
            return nil
        }

        /// What is still in front of you, the most important first, with the place where it gets dark.
        private func ahead(_ toEnd: Double, _ seconds: Double, _ now: Int) -> [Sign] {
            let gone = length - toEnd, t = Double(now)
            var out = signs.filter { $0.to >= gone }
            if let sun, t >= sun.rise, t < sun.set, seconds > 0, t + seconds / 60 > sun.set {
                out.append(Sign(icon: nightIcon, words: "Dark " + clock(sun.set), from: gone + toEnd * (sun.set - t) / (seconds / 60), to: length))
            }
            return out.enumerated().sorted { ($0.element.icon, $0.element.from, $0.offset) < ($1.element.icon, $1.element.from, $1.offset) }.map(\.element)
        }
    }

    /// zone: the phone's minutes ahead of UTC
    static func trip(_ roads: [Road], lat: [Double], lng: [Double], today: Day, zone: Int) -> Trip {
        var t = Trip()
        let n = min(lat.count, lng.count)
        for i in stride(from: 1, to: n, by: 1) { t.length += metres(lat[i - 1], lng[i - 1], lat[i], lng[i]) }
        if n > 0 { t.sun = sun(lat[0], lng[0], today, zone) }
        for r in roads {
            guard let h = share(r, lat, lng, n) else { continue }
            for s in r.signs {
                if let a = s.first, let b = s.last, today < a || today > b { continue }
                let c = h.on.count - 1
                let a = max(0, Int(((s.from - 0.1) / r.km * Double(c)).rounded(.down))), b = min(c, Int(((s.to + 0.1) / r.km * Double(c)).rounded(.up)))
                guard a <= b else { continue }
                let used = (a...b).filter { h.on[$0] }.map { h.pos[$0] }
                guard let from = used.min(), let to = used.max(), t.sun != nil || s.kind != .night else { continue }
                var o = s
                o.from = from; o.to = to; o.finish = r.finish; o.id = t.signs.count
                t.signs.append(o)
            }
        }
        return t
    }

    /// The phone's date, minutes after midnight, and minutes ahead of UTC.
    static func moment(_ d: Date = Date()) -> (day: Day, minute: Int, zone: Int) {
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = .current
        let c = cal.dateComponents([.year, .month, .day, .hour, .minute], from: d)
        return (Day(c.year ?? 1970, c.month ?? 1, c.day ?? 1), (c.hour ?? 0) * 60 + (c.minute ?? 0), TimeZone.current.secondsFromGMT(for: d) / 60)
    }

    /// Finds the part of a checked road that the trip follows. A road that only crosses it does not count.
    private static func share(_ r: Road, _ lat: [Double], _ lng: [Double], _ n: Int) -> Shared? {
        guard n > 1 else { return nil }
        let k = cos(r.lat[0] * .pi / 180), m = 111320.0
        let x = (0..<n).map { (lng[$0] - r.lng[0]) * m * k }, y = (0..<n).map { (lat[$0] - r.lat[0]) * m }
        var along = [0.0]
        for i in 1..<n { along.append(along[i - 1] + metres(lat[i - 1], lng[i - 1], lat[i], lng[i])) }
        let rx = r.lng.map { ($0 - r.lng[0]) * m * k }, ry = r.lat.map { ($0 - r.lat[0]) * m }
        var s = [0.0]
        for i in 1..<rx.count { s.append(s[i - 1] + hypot(rx[i] - rx[i - 1], ry[i] - ry[i - 1])) }
        let x0 = rx.min()! - near, x1 = rx.max()! + near, y0 = ry.min()! - near, y1 = ry.max()! + near
        let close = (1..<n).filter {  // pieces of the trip anywhere near this road
            max(x[$0], x[$0 - 1]) > x0 && min(x[$0], x[$0 - 1]) < x1 && max(y[$0], y[$0 - 1]) > y0 && min(y[$0], y[$0 - 1]) < y1
        }
        if close.isEmpty { return nil }
        let end = s[s.count - 1], c = max(2, Int(end / step) + 1)
        var touch = [Bool](repeating: false, count: c), pos = [Double](repeating: 0, count: c)
        var j = 1
        for i in 0..<c {
            let d = end * Double(i) / Double(c - 1)
            while j < s.count - 1 && s[j] < d { j += 1 }
            let f = s[j] > s[j - 1] ? (d - s[j - 1]) / (s[j] - s[j - 1]) : 0
            let px = rx[j - 1] + (rx[j] - rx[j - 1]) * f, py = ry[j - 1] + (ry[j] - ry[j - 1]) * f
            var best = near
            for q in close {
                let dx = x[q] - x[q - 1], dy = y[q] - y[q - 1], l = dx * dx + dy * dy
                let t = l > 0 ? max(0, min(1, ((px - x[q - 1]) * dx + (py - y[q - 1]) * dy) / l)) : 0
                let away = hypot(px - x[q - 1] - dx * t, py - y[q - 1] - dy * t)
                if away <= best { best = away; touch[i] = true; pos[i] = along[q - 1] + (along[q] - along[q - 1]) * t }
            }
        }
        var on = [Bool](repeating: false, count: c)
        for i in 0..<c where touch[i] {
            let w = max(0, i - 5)...min(c - 1, i + 5)
            on[i] = Double(w.filter { touch[$0] }.count) >= Double(w.count) * 0.6  // half a kilometre side by side, not just a crossing
        }
        return Double(on.filter { $0 }.count) * step < 400 ? nil : Shared(on: on, pos: pos)
    }

    /// Sunrise and sunset in minutes after midnight, or nil where the sun does not rise or set that day.
    static func sun(_ lat: Double, _ lng: Double, _ day: Day, _ zone: Int) -> (rise: Double, set: Double)? {
        let g = 2 * Double.pi / 365 * (Double(day.ofYear - 1) + 0.5)
        let l1 = 0.000075 + 0.001868 * cos(g) - 0.032077 * sin(g)
        let late = 229.18 * (l1 - 0.014615 * cos(2 * g) - 0.040849 * sin(2 * g))
        let t1 = 0.006918 - 0.399912 * cos(g) + 0.070257 * sin(g)
        let t2 = -0.006758 * cos(2 * g) + 0.000907 * sin(2 * g)
        let tilt = t1 + t2 - 0.002697 * cos(3 * g) + 0.00148 * sin(3 * g)
        let a = lat * .pi / 180, c = (cos(90.833 * .pi / 180) - sin(a) * sin(tilt)) / (cos(a) * cos(tilt))
        guard abs(c) <= 1 else { return nil }
        let half = acos(c) * 180 / .pi * 4, noon = 720 - 4 * lng - late + Double(zone)
        return (noon - half, noon + half)
    }

    static func clock(_ minutes: Double) -> String {
        let m = ((Int((minutes + 0.5).rounded(.down)) % 1440) + 1440) % 1440
        return "\((m / 60 + 11) % 12 + 1):" + (m % 60 < 10 ? "0" : "") + "\(m % 60)" + (m < 720 ? " am" : " pm")
    }

    private static func far(_ m: Double) -> String {
        if m < 950 { return "\(max(1, Int((m / 100).rounded())) * 100) m" }
        return m < 9950 ? String(format: "%.1f km", m / 1000).replacingOccurrences(of: ".0 ", with: " ") : "\(Int((m / 1000).rounded())) km"
    }

    private static func metres(_ a: Double, _ b: Double, _ c: Double, _ d: Double) -> Double {
        hypot((d - b) * cos((a + c) / 2 * .pi / 180), c - a) * 111320
    }
}
