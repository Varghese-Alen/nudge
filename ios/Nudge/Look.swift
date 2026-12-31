import Foundation

/// The dial's order and the one-colour lock screen picture. Must match Look.java.
enum Look {
    static let next = 0, map = 1, trip = 2, speed = 3, compass = 4
    static let width = 240, height = 400
    private static let shades = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5]

    /// Degrees from the top for each screen, spread evenly by how many there are.
    static func angles(_ count: Int) -> [Int] {
        [[], [0], [-30, 30], [-60, 0, 60], [-60, -30, 30, 60], [-60, -30, 0, 30, 60]][count]
    }

    /// The saved order, or the usual one if it makes no sense: the next turn first, nothing twice.
    static func dial(_ saved: String?) -> [Int] {
        let parts = (saved ?? "").split(separator: ",", omittingEmptySubsequences: false).map { Int($0) ?? -1 }
        let good = parts.first == next && parts.allSatisfy { (0...compass).contains($0) } && Set(parts).count == parts.count
        return good ? parts : [next, map, trip]
    }

    /// From colours (red, green, blue, alpha, 240 x 400) to one-colour dots, 12,000 bytes. In the emoji part the shades become fine dots.
    static func dots(_ rgba: [UInt8], emojiBottom: Int) -> Data {
        var out = [UInt8](repeating: 0, count: width * height / 8)
        for y in 0..<height {
            for x in 0..<width {
                let i = y * width + x
                guard rgba[i * 4 + 3] >= 128 else { continue }
                let red = Double(rgba[i * 4]) * 0.3, green = Double(rgba[i * 4 + 1]) * 0.59, blue = Double(rgba[i * 4 + 2]) * 0.11
                let light = (red + green + blue) / 255
                let limit = (Double(shades[(y & 3) * 4 + (x & 3)]) + 0.5) / 16
                let on = y < emojiBottom ? (light - 0.2) * 1.35 > limit : light > 0.43
                if on { out[i >> 3] |= 0x80 >> UInt8(x & 7) }
            }
        }
        return Data(out)
    }

    static func crc(_ d: Data) -> UInt32 {
        var c: UInt32 = 0xFFFF_FFFF
        for b in d {
            c ^= UInt32(b)
            for _ in 0..<8 { c = (c >> 1) ^ (c & 1 == 1 ? 0xEDB8_8320 : 0) }
        }
        return ~c
    }

    /// Straight-line metres and the bearing in degrees, clockwise from north.
    static func toward(_ lat: Double, _ lng: Double, _ toLat: Double, _ toLng: Double) -> (metres: Double, bearing: Double) {
        let a = lat * .pi / 180, b = toLat * .pi / 180, dl = (toLng - lng) * .pi / 180
        let h = pow(sin((b - a) / 2), 2) + cos(a) * cos(b) * pow(sin(dl / 2), 2)
        let angle = atan2(sin(dl) * cos(b), cos(a) * sin(b) - sin(a) * cos(b) * cos(dl)) * 180 / .pi
        return (2 * 6_371_000 * asin(min(1, sqrt(h))), (angle + 360).truncatingRemainder(dividingBy: 360))
    }
}
