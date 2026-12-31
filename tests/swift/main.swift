import Foundation

// The iPhone app must build the same bytes as the Android app. Expected bytes come from the Java tests.
func check(_ what: String, _ ok: Bool) { if !ok { print("FAILED: \(what)"); exit(1) } }

let nav = Packet.nav(seq: 7, state: .guiding, arrow: .right, exit: 0, toTurn: 420, toEnd: 3800,
                     arrivalMinute: 18 * 60 + 42, nextArrow: .left, nextGap: 80, road: "Station Road")
check("guidance", [UInt8](nav) == [1, 1, 7, 1, 3, 0, 0xa4, 1, 0, 0, 0xd8, 0x0e, 0, 0, 0x62, 4, 2, 0x50, 0, 12] + Array("Station Road".utf8))

var x = [0.0], y = [0.0]
for i in 1...200 {
    let t = Double(i)
    let a = i <= 60 ? 0.15 * sin(t / 6) : i <= 110 ? 1.45 + 0.2 * sin(t / 7) : i <= 160 ? 0.25 * sin(t / 8) : -1.2 + 0.1 * sin(t / 5)
    x.append(x[i - 1] + 10 * sin(a)); y.append(y[i - 1] + 10 * cos(a))
}
let m = 1 / 111320.0, k = cos((10 + y[200] * m) * Double.pi / 180)
let map = RouteMap.build(seq: 1, lat: y.map { 10 + $0 * m }, lng: x.map { 76 + $0 * m / k }, toEnd: 1800, roadFrom: 400, roadTo: 900)
check("map", map.map { [UInt8]($0) } == [0x01,0x03,0x01,0x00,0x00,0x0d,0x38,0x00,0x00,0x80,0x52,0xf6,0x4f,0xdc,0x52,0xb9,0x64,0xb6,0x77,0xb1,0x8a,0xb0,0x9d,0xb1,0xa1,0x9a,0x9b,0x77,0x9d,0x65,0x8e,0x5e,0x75,0x56,0x64,0x4e])
let road = RouteMap.ahead(seq: 2, lat: y.map { 10 + $0 * m }, lng: x.map { 76 + $0 * m / k }, myLat: 10 + y[30] * m, myLng: 76 + x[30] * m / k,
                          toEnd: 1700, toTurn: 300)
check("road ahead", road.map { [UInt8]($0) } == [0x01,0x06,0x02,0x00,0x07,0x80,0xd0,0x81,0xb1,0x8c,0x81,0x8e,0x68,0xaa,0x69,0xe1,0x5f,0xff,0x5f])
check("no route", RouteMap.build(seq: 1, lat: [10], lng: [76], toEnd: 5, roadFrom: -1, roadTo: 0) == nil)
check("longest road", RouteMap.mainRoad(from: [0, 400, 1900, 2000], names: ["A", "B", "C", "D"], toEnd: 2300) == 1)
check("no names", RouteMap.mainRoad(from: [0, 400], names: ["", ""], toEnd: 2300) == nil)
check("trip", [UInt8](Packet.trip(seq: 3, traffic: 3, secondsLeft: 24 * 60, nowMinute: 609, road: "Ring Rd")) == [1, 5, 3, 3, 24, 0, 0x61, 2, 7] + Array("Ring Rd".utf8))
check("short road", Packet.shortRoad("Station  Road") == "Station Rd" && Packet.shortRoad("Sahodaran Ayyappan Road") == "Sahodaran Ayyappan")
check("ride", [UInt8](Packet.ride(seq: 9, bicycle: true, speed: 13.6)) == [1, 4, 9, 1, 14])

check("settings", [UInt8](Packet.settings(seq: 5, screens: [0, 3, 4, 1], pressIsNext: true, lockScreen: true, dark: true)) == [1, 9, 5, 4, 0, 3, 4, 1, 0, 1, 3])
check("action", [UInt8](Packet.action(seq: 2, .light, 3)) == [1, 11, 2, 2, 3])
check("reset", [UInt8](Packet.action(seq: 2, .reset, 0)) == [1, 11, 2, 4, 0] && Packet.Action.keep.rawValue == 5)
check("name", Packet.name(seq: 4, " Red bike ").map { [UInt8]($0) } == [1, 13, 4, 8] + Array("Red bike".utf8) && Packet.name(seq: 0, " \u{0938} ") == nil)
check("long name", Packet.name(seq: 0, String(repeating: "x", count: 40))?.count == 16)
check("pointer", [UInt8](Packet.pointer(seq: 6, bearing: 95, heading: 50, metres: 300)) == [1, 12, 6, 32, 0x2c, 1, 0, 0])
check("pointer behind and left", [UInt8](Packet.pointer(seq: 6, bearing: 10, heading: 260, metres: 0.4)) == [1, 12, 6, 0x4e, 0, 0, 0, 0])
let pic = Data((0..<12000).map { UInt8(truncatingIfNeeded: $0 * 7) })
check("whole picture", (0..<Packet.pieces).reduce(Data()) { $0 + Packet.piece(seq: 0, picture: pic, $1).dropFirst(4) } == pic)
check("crc", Look.crc(Data("123456789".utf8)) == 0xCBF4_3926)
check("dial", Look.dial("0,3,1") == [0, 3, 1] && [nil, "", "1,0", "0,1,1", "0,9", "0,x"].allSatisfy { Look.dial($0) == [0, 1, 2] })
check("pin", Place.find("https://www.google.com/maps/place/Kakki+Dam/@9.1,77.2,15z/data=!3m1!4b1!8m2!3d9.3412!4d77.1503", title: "") == Place(name: "Kakki Dam", lat: 9.3412, lng: 77.1503))
check("typed", Place.find(" 9.33 , 76.70 ", title: "") == Place(name: "Pinned place", lat: 9.33, lng: 76.7) && Place.find("Gavi", title: "") == nil)
check("link", Place.link("Kakki Dam\nhttps://maps.app.goo.gl/AbC?g_st=ac") == "https://maps.app.goo.gl/AbC?g_st=ac" && Place.link("https://google.com.example.com/maps") == nil)
check("title", Place.title("Kakki Dam\nhttps://maps.app.goo.gl/AbC") == "Kakki Dam")
check("words", Place.words("https://www.google.com/maps?q=Tea+Shop,+Kozhencherry&ftid=0x1") == "Tea Shop, Kozhencherry")
check("emoji shades", { () -> Bool in
    let lit = Look.dots([UInt8](repeating: 128, count: 240 * 400 * 4), emojiBottom: 170).prefix(170 * 30).reduce(0) { $0 + $1.nonzeroBitCount }
    return lit > 12240 && lit < 20400
}())

// The signs must be the same as in the Android app. Run with the list and the file the Java test wrote.
if CommandLine.arguments.count > 2, let list = try? String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8),
   let want = try? String(contentsOfFile: CommandLine.arguments[2], encoding: .utf8) {
    var all = ""
    let hex = { (d: Data?) in d.map { $0.map { String(format: "%02x", $0) }.joined() } ?? "-" }, roads = try RouteCheck.read(list)
    for r in roads { for back in [false, true] { for start in stride(from: 300, to: 1200, by: 180) {
        let lat = back ? r.lat.reversed() : r.lat, lng = back ? r.lng.reversed() : r.lng
        var t = RouteCheck.trip(roads, lat: lat, lng: lng, today: RouteCheck.Day(2026, 12, 30), zone: 330)
        all += "\(t.words(seconds: t.length / 7, now: start))\n"
        for i in 0..<40 {
            let toEnd = t.length * (1 - Double(i) / 40), now = start + Int(Double(i) / 40 * t.length / 7 / 60)
            all += hex(t.map(seq: 0, lat: lat, lng: lng, toEnd: toEnd, seconds: toEnd / 7, now: now)) + " "
            all += hex(t.alert(seq: 0, toEnd: toEnd, seconds: toEnd / 7, now: now, toTurn: 500)) + "\n"
        }
    } } }
    check("signs", all == want)
}
print("iPhone messages match")
