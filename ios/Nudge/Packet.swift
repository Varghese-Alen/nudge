import Foundation

/// Builds the messages described in docs/PROTOCOL.md. Must give the same bytes as Packet.java.
enum Packet {
    enum State: UInt8 { case stopped = 0, guiding, rerouting, noGPS, arrived }
    enum Arrow: UInt8 {
        case none = 0, straight, left, right, slightLeft, slightRight, sharpLeft, sharpRight
        case uTurnRight, uTurnLeft, roundabout, destination
    }
    enum Alert: UInt8 { case serviceRoad = 1, flyover, slow, newRoute, call, phoneBattery, callOut
        case animals, noEntry, night, rocks, rough, bends, climb, food, fuel, view, leopard }
    static let noTime: UInt16 = 0xFFFF

    static func nav(seq: UInt8, state: State, arrow: Arrow, exit: Int, toTurn: Int, toEnd: Int,
                    arrivalMinute: UInt16, nextArrow: Arrow, nextGap: Int, road: String?) -> Data {
        let name = ascii(road, max: 40)
        var d = Data([1, 1, seq, state.rawValue, arrow.rawValue, UInt8(clamp(exit, 255))])
        d.appendLE(UInt32(clamp(toTurn, Int(Int32.max))))
        d.appendLE(UInt32(clamp(toEnd, Int(Int32.max))))
        d.appendLE(arrivalMinute)
        d.append(nextArrow.rawValue)
        d.appendLE(UInt16(clamp(nextGap, 65535)))
        d.append(UInt8(name.count))
        d.append(contentsOf: name)
        return d
    }

    static func alert(seq: UInt8, kind: Alert, seconds: Int, line1: String, line2: String) -> Data {
        let a = ascii(line1, max: 20), b = ascii(line2, max: 20)
        var d = Data([1, 2, seq, kind.rawValue, UInt8(max(1, clamp(seconds, 20))), UInt8(a.count)])
        d.append(contentsOf: a)
        d.append(UInt8(b.count))
        d.append(contentsOf: b)
        return d
    }

    /// speed in km/h, or a negative number if it is not known
    static func ride(seq: UInt8, bicycle: Bool, speed: Double) -> Data {
        Data([1, 4, seq, bicycle ? 1 : 0, speed >= 0 && speed <= 250 ? UInt8((speed + 0.5).rounded(.down)) : 255])
    }

    /// traffic: 0 unknown, 1 heavy, 2 medium, 3 light, the same numbers Google uses
    static func trip(seq: UInt8, traffic: Int, secondsLeft: Int, nowMinute: Int, road: String) -> Data {
        let r = ascii(road, max: 20)
        var d = Data([1, 5, seq, (1...3).contains(traffic) ? UInt8(traffic) : 0])
        d.appendLE(UInt16(clamp((Swift.max(0, secondsLeft) + 30) / 60, 65535)))
        d.appendLE(UInt16(clamp(nowMinute, 1439)))
        d.append(UInt8(r.count))
        d.append(contentsOf: r)
        return d
    }

    static let pieces = 215  // of the lock screen picture
    enum Action: UInt8 { case show = 1, light, off, reset, keep }

    /// The dial's screens in order: 0 next turn, 1 map, 2 trip, 3 speed, 4 compass.
    static func settings(seq: UInt8, screens: [Int], pressIsNext: Bool, lockScreen: Bool, dark: Bool) -> Data {
        var d = Data([1, 9, seq, UInt8(screens.count)])
        for i in 0..<5 { d.append(i < screens.count ? UInt8(screens[i]) : 0) }
        d.append(pressIsNext ? 1 : 0)
        d.append((lockScreen ? 1 : 0) | (dark ? 2 : 0))
        return d
    }

    /// One piece of the lock screen picture, 0 to 214.
    static func piece(seq: UInt8, picture: Data, _ i: Int) -> Data {
        Data([1, 10, seq, UInt8(i)]) + picture.dropFirst(i * 56).prefix(56)
    }

    static func action(seq: UInt8, _ what: Action, _ value: Int) -> Data { Data([1, 11, seq, what.rawValue, UInt8(clamp(value, 255))]) }

    /// The name of this Nudge, 1 to 12 letters. Nil if nothing is left of it.
    static func name(seq: UInt8, _ name: String) -> Data? {
        let n = ascii(name, max: 12)
        return n.isEmpty ? nil : Data([1, 13, seq, UInt8(n.count)] + n)
    }

    /// Where the destination is, straight across. Degrees, clockwise from north.
    static func pointer(seq: UInt8, bearing: Double, heading: Double, metres: Double) -> Data {
        let turn = Int(((bearing - heading) * 256 / 360 + 0.5).rounded(.down))
        var d = Data([1, 12, seq, UInt8(((turn % 256) + 256) % 256)])
        d.appendLE(UInt32(clamp(Int(min(metres, 1e9) + 0.5), Int(Int32.max))))
        return d
    }

    /// A road name short enough for the map: "Station Road" becomes "Station Rd". Long names lose their last words.
    static func shortRoad(_ s: String?) -> String {
        let short = ["Road": "Rd", "Street": "St", "Avenue": "Ave", "Highway": "Hwy", "Expressway": "Expy", "Junction": "Jn"]
        var out = ""
        for w in String(decoding: ascii(s, max: 200), as: UTF8.self).split(separator: " ") {
            let t = short[String(w)] ?? String(w)
            let longer = out.isEmpty ? t : out + " " + t
            if longer.count > 20 { return out.isEmpty ? String(t.prefix(20)) : out }
            out = longer
        }
        return out
    }

    private static func clamp(_ v: Int, _ limit: Int) -> Int { Swift.max(0, Swift.min(limit, v)) }

    /// The device font has English letters only: accents are dropped, other scripts are left out.
    static func ascii(_ s: String?, max limit: Int) -> [UInt8] {
        guard let s else { return [] }
        let kept = s.decomposedStringWithCompatibilityMapping.unicodeScalars.filter { (0x20...0x7E).contains($0.value) }
        let words = String(String.UnicodeScalarView(kept)).split(separator: " ").joined(separator: " ")
        return Array(String(words.prefix(limit)).trimmingCharacters(in: .whitespaces).utf8)
    }
}

private extension Data {
    mutating func appendLE<T: FixedWidthInteger>(_ v: T) {
        Swift.withUnsafeBytes(of: v.littleEndian) { append(contentsOf: $0) }
    }
}
