import CoreLocation
import SwiftUI

/// What the rider chose. Kept on this phone only, and sent to Nudge.
@MainActor
final class Setup: ObservableObject {
    enum Topic: Int, CaseIterable { case calls, road, traffic, battery
        var name: String { ["Calls", "Road notes", "Traffic", "Phone battery"][rawValue] } }

    private let saved = UserDefaults.standard
    @Published var dial: [Int] { didSet { saved.set(dial.map(String.init).joined(separator: ","), forKey: "dial") } }
    @Published var pressIsNext: Bool { didSet { saved.set(pressIsNext, forKey: "pressIsNext") } }
    @Published var roadAhead: Bool { didSet { saved.set(roadAhead, forKey: "roadAhead") } }
    @Published var bicycle: Bool { didSet { saved.set(bicycle, forKey: "bicycle") } }
    @Published var lockScreen: Bool { didSet { saved.set(lockScreen, forKey: "lockScreen") } }
    @Published var alertsOff: Int { didSet { saved.set(alertsOff, forKey: "alertsOff") } }
    @Published var name: String { didSet { saved.set(name, forKey: "name"); draw() } }
    @Published var phone: String { didSet { saved.set(phone, forKey: "phone"); draw() } }
    @Published var emoji: [String] { didSet { saved.set(emoji, forKey: "emoji"); draw() } }
    @Published var nudgeName: String { didSet { saved.set(nudgeName, forKey: "nudgeName") } }
    @Published private(set) var picture = Data(count: 12000)
    private(set) var dark = false

    init() {
        dial = Look.dial(saved.string(forKey: "dial"))
        pressIsNext = saved.bool(forKey: "pressIsNext")
        roadAhead = saved.bool(forKey: "roadAhead")
        bicycle = saved.bool(forKey: "bicycle")
        lockScreen = saved.object(forKey: "lockScreen") as? Bool ?? true
        alertsOff = saved.integer(forKey: "alertsOff")
        name = saved.string(forKey: "name") ?? ""
        phone = saved.string(forKey: "phone") ?? ""
        emoji = saved.stringArray(forKey: "emoji") ?? []
        nudgeName = saved.string(forKey: "nudgeName") ?? "Nudge"
        draw()
        look(nil)
    }

    func wants(_ t: Topic) -> Bool { alertsOff >> t.rawValue & 1 == 0 }
    func want(_ t: Topic, _ on: Bool) { alertsOff = on ? alertsOff & ~(1 << t.rawValue) : alertsOff | 1 << t.rawValue }

    /// Is it dark outside? True if that has changed. Without a place, dark is from 18:30 to 6:15.
    @discardableResult
    func look(_ at: CLLocation?) -> Bool {
        let m = RouteCheck.moment()
        var sun: (rise: Double, set: Double) = (375, 1110)
        if let at {
            guard let real = RouteCheck.sun(at.coordinate.latitude, at.coordinate.longitude, m.day, m.zone) else { return false }
            sun = real
        }
        let d = Double(m.minute) < sun.rise || Double(m.minute) >= sun.set
        defer { dark = d }
        return d != dark
    }

    func packet(_ seq: UInt8) -> Data { Packet.settings(seq: seq, screens: dial, pressIsNext: pressIsNext, lockScreen: lockScreen, dark: dark) }

    /// The lock screen: up to 3 emoji, the name in one or two lines, and the phone number.
    private func draw() {
        let w = Look.width, h = Look.height
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        format.opaque = false
        let wide = 212.0
        func size(_ t: String, _ f: UIFont) -> CGSize { (t as NSString).size(withAttributes: [.font: f]) }
        func put(_ t: String, _ x: Double, _ baseline: Double, _ f: UIFont) {
            (t as NSString).draw(at: CGPoint(x: x, y: baseline - f.ascender), withAttributes: [.font: f, .foregroundColor: UIColor.white])
        }
        let image = UIGraphicsImageRenderer(size: CGSize(width: w, height: h), format: format).image { _ in
            if !emoji.isEmpty {
                let slot = 224.0 / Double(emoji.count)
                for (i, g) in emoji.enumerated() {
                    var f = UIFont.systemFont(ofSize: [0, 120, 96, 66][min(3, emoji.count)])
                    let full = size(g, f).width
                    if full > slot { f = f.withSize(f.pointSize * slot / full) }
                    (g as NSString).draw(at: CGPoint(x: 8 + Double(i) * slot, y: 90 - size(g, f).height / 2), withAttributes: [.font: f])
                }
            }
            var points = 46.0, lines: [String] = []
            while points > 18 {
                let f = UIFont.systemFont(ofSize: points, weight: .bold)
                lines = []
                for word in name.split(whereSeparator: \.isWhitespace).map(String.init) {
                    if let l = lines.last, size(l + " " + word, f).width <= wide { lines[lines.count - 1] = l + " " + word } else { lines.append(word) }
                }
                if lines.count < 3 && lines.allSatisfy({ size($0, f).width <= wide }) { break }
                points -= 2
            }
            var y = emoji.isEmpty ? 120.0 : 212.0
            for l in lines.prefix(3) { put(l, 14, y, .systemFont(ofSize: points, weight: .bold)); y += points * 1.08 }
            let number = phone.trimmingCharacters(in: .whitespaces)
            if !number.isEmpty {
                y = max(y + 14, 300)
                put("If found, call", 14, y, .systemFont(ofSize: 20, weight: .medium))
                var f = UIFont.systemFont(ofSize: 34, weight: .bold)
                while size(number, f).width > wide && f.pointSize > 14 { f = f.withSize(f.pointSize - 1) }
                put(number, 14, y + 36, f)
            }
        }
        var px = [UInt8](repeating: 0, count: w * h * 4)
        px.withUnsafeMutableBytes { p in
            let c = CGContext(data: p.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
                              space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
            if let g = image.cgImage { c?.draw(g, in: CGRect(x: 0, y: 0, width: w, height: h)) }
        }
        picture = Look.dots(px, emojiBottom: emoji.isEmpty ? 0 : 170)
    }

    /// The picture as Nudge will show it.
    var preview: UIImage {
        let w = Look.width, h = Look.height
        var grey = [UInt8](repeating: 6, count: w * h)
        if lockScreen { for i in 0..<(w * h) where picture[i >> 3] >> UInt8(7 - (i & 7)) & 1 == 1 { grey[i] = 224 } }
        guard let p = CGDataProvider(data: Data(grey) as CFData),
              let g = CGImage(width: w, height: h, bitsPerComponent: 8, bitsPerPixel: 8, bytesPerRow: w, space: CGColorSpaceCreateDeviceGray(),
                              bitmapInfo: CGBitmapInfo(rawValue: 0), provider: p, decode: nil, shouldInterpolate: true, intent: .defaultIntent) else { return UIImage() }
        return UIImage(cgImage: g)
    }
}
