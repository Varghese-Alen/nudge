import Foundation

/// Finds a place in what Google Maps shares, or in a typed "latitude, longitude". Must match Place.java.
struct Place: Equatable {
    var name: String
    var lat: Double
    var lng: Double

    private static let n = #"(-?\d{1,3}(?:\.\d+)?)"#
    // the pin itself first; "@" is only the middle of the map
    private static let spots = [
        "!3d\(n)!4d\(n)", #"[?&](?:q|query|destination|daddr|ll)=(?:loc:)?"# + n + #",\s*"# + n,
        #"/(?:search|place|dir)/(?:[^@]*/)?"# + n + #",[+\s]*"# + n, "@\(n),\(n)"]
    private static let typed = #"^\s*"# + n + #"\s*,\s*"# + n + #"\s*$"#
    private static let google = #"https://(?:maps\.app\.goo\.gl|goo\.gl/maps|(?:www\.|maps\.)?google\.(?:com|co\.in))[/?]\S*"#

    /// The whole match and its groups, or nil.
    private static func match(_ pattern: String, _ s: String) -> [String]? {
        guard let r = try? NSRegularExpression(pattern: pattern), let m = r.firstMatch(in: s, range: NSRange(s.startIndex..., in: s)) else { return nil }
        return (0..<m.numberOfRanges).map { Range(m.range(at: $0), in: s).map { String(s[$0]) } ?? "" }
    }

    /// The Google Maps link in a shared text, or nil. Only Google's own addresses are ever opened.
    static func link(_ text: String?) -> String? { match(google, text ?? "")?[0] }

    /// The place in a link or typed text, or nil if there is none. title: the words shared with the link, or ""
    static func find(_ text: String?, title: String) -> Place? {
        guard let text else { return nil }
        if let m = match(typed, text) { return at(title, "", m) }
        let t = decode(text)
        for p in spots { if let m = match(p, t), let place = at(title, t, m) { return place } }
        return nil
    }

    /// The name and address in a link that has no coordinates, to look up. Nil if there is none.
    static func words(_ link: String) -> String? {
        guard let m = match(#"(?:[?&](?:q|query|destination|daddr)=|/place/)([^&/@?]+)"#, link) else { return nil }
        let w = decode(m[1]).trimmingCharacters(in: .whitespaces)
        return w.isEmpty || w.hasPrefix("place_id:") ? nil : w
    }

    /// The words before the link: Google Maps shares the name of the place on the first line.
    static func title(_ text: String) -> String {
        var first = String(text.trimmingCharacters(in: .whitespacesAndNewlines).split(separator: "\n").first ?? "").trimmingCharacters(in: .whitespaces)
        if link(text) != nil, let r = first.range(of: "https://") { first = String(first[..<r.lowerBound]).trimmingCharacters(in: .whitespaces) }
        return match(typed, first) != nil || first.count > 80 ? "" : first
    }

    private static func at(_ title: String, _ link: String, _ m: [String]) -> Place? {
        guard let a = Double(m[1]), let b = Double(m[2]), abs(a) <= 90, abs(b) <= 180 else { return nil }
        var name = title.trimmingCharacters(in: .whitespaces)
        if name.isEmpty, let p = match("/place/([^/@]+)", link), match(typed, p[1]) == nil {
            name = String(p[1].split(separator: ",").first ?? "").trimmingCharacters(in: .whitespaces)
        }
        return Place(name: name.isEmpty ? "Pinned place" : name, lat: a, lng: b)
    }

    private static func decode(_ s: String) -> String { s.replacingOccurrences(of: "+", with: " ").removingPercentEncoding ?? s }
}
