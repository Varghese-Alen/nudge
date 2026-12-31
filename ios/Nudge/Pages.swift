import SwiftUI

private let red = Color(red: 0.82, green: 0.13, blue: 0.17)
private let card = Color(uiColor: .secondarySystemGroupedBackground)

private let hero = Color(red: 0.12, green: 0.133, blue: 0.137)

extension Color {
    /// Switches: black by day, grey by night, because their knob is always white
    static let switchOn = Color(uiColor: UIColor { $0.userInterfaceStyle == .dark ? UIColor(white: 0.45, alpha: 1) : UIColor(white: 0.07, alpha: 1) })
}

/// The first page: where to go. Until a Nudge belongs to this phone, there is only the page to choose one.
struct Home: View {
    @ObservedObject var guide: Guide
    @ObservedObject var setup: Setup
    @State private var pretend = false

    var body: some View {
        NavigationStack {
            Group {
                if !guide.riding && (!guide.pairing.paired || guide.pairing.choose || !guide.pairing.picking.isEmpty) { ChoosePage(guide: guide) } else { page }
            }
            .tint(.primary)
            #if DEBUG
            // test builds only, started with the argument -deskTest
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    if ProcessInfo.processInfo.arguments.contains("-deskTest") { NavigationLink("Desk test") { TestPage(guide: guide, pretend: $pretend) } }
                }
            }
            #endif
        }
    }

    private var page: some View {
        ScrollView {
            VStack(spacing: 14) {
                HStack {
                    Text("Nudge").font(.largeTitle.bold()).accessibilityAddTraits(.isHeader)
                    Spacer()
                    Text(guide.link).font(.subheadline).foregroundStyle(.secondary)
                }
                if !AppDelegate.hasKey { Text("No Google key. See docs/BUILD.md.").foregroundStyle(red) }
                if guide.pairing.hot > 0 {
                    HStack(spacing: 14) {
                        Image(systemName: "thermometer.high").font(.system(size: 30)).foregroundStyle(red)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(guide.pairing.hot == 2 ? "Nudge is too hot" : "Nudge is hot").font(.headline)
                            Text("Move to shade").font(.subheadline).foregroundStyle(.secondary)
                        }
                        Spacer()
                    }
                    .padding(16).background(card, in: RoundedRectangle(cornerRadius: 20))
                    .accessibilityElement(children: .combine)
                }
                ride
                if !guide.problem.isEmpty { Text(guide.problem).foregroundStyle(red).frame(maxWidth: .infinity, alignment: .leading) }
                if !guide.signs.isEmpty { Text(guide.signs).font(.title3).frame(maxWidth: .infinity, alignment: .leading) }
                if !guide.note.isEmpty { Text(guide.note).font(.footnote).foregroundStyle(.secondary) }
                LazyVGrid(columns: [GridItem(.flexible(), spacing: 12), GridItem(.flexible())], spacing: 12) {
                    NavigationLink { DialPage(guide: guide, setup: setup) } label: {
                        Tile(name: "Dial", value: setup.dial.map { DialPage.name($0, setup) }.joined(separator: ", ")) {
                            Knob().fill(Color.primary).frame(width: 46, height: 46).overlay { Circle().fill(red).frame(width: 7, height: 7).offset(x: -7, y: -7) }
                        }
                    }
                    NavigationLink { LockPage(guide: guide, setup: setup) } label: {
                        Tile(name: "Lock screen", value: !setup.lockScreen ? "Off" : setup.name.isEmpty ? "No name" : setup.name) { LockPicture(setup: setup, width: 26) }
                    }
                    NavigationLink { AlertsPage(setup: setup) } label: { Tile(name: "Alerts", value: alerts) { Image(systemName: "bell").font(.system(size: 34)) } }
                    NavigationLink { DevicePage(guide: guide, setup: setup) } label: { Tile(name: "Manage device", value: setup.nudgeName) { NudgePicture(height: 52) } }
                }.buttonStyle(.plain)
                VStack(alignment: .leading, spacing: 8) {
                    Text("Light").font(.subheadline.weight(.semibold)).foregroundStyle(.secondary)
                    Picker("Light", selection: Binding(get: { guide.device?.light ?? -1 }, set: { guide.light($0) })) {
                        ForEach(0..<4, id: \.self) { Text(["Auto", "Off", "Low", "High"][$0]).tag($0) }
                    }.pickerStyle(.segmented)
                }.disabled(guide.device == nil)
                Button { guide.turnOff() } label: { Text("Turn off").frame(maxWidth: .infinity) }.buttonStyle(.bordered).controlSize(.large).disabled(guide.device == nil)
                HStack { Text("Directions: Google Maps").foregroundStyle(.secondary); NavigationLicences() }.font(.footnote)
            }.padding(18)
        }
        .background(Color(uiColor: .systemGroupedBackground))
        .alert(guide.refused, isPresented: $guide.asking) {
            Button("Do not ride", role: .cancel) { guide.answer(ride: false) }
            Button("Start anyway", role: .destructive) { guide.answer(ride: true) }
        }
    }

    private var alerts: String {
        let on = Setup.Topic.allCases.filter { setup.wants($0) }.count
        return on == 4 ? "All on" : on == 0 ? "Off" : "\(on) on"
    }

    /// The ride, always in white on dark.
    private var ride: some View {
        VStack(alignment: .leading, spacing: 12) {
            if guide.riding, let p = guide.place {
                Text(p.name.components(separatedBy: "\n")[0]).font(.title2.bold())
                if let t = guide.arrival { Text("Arrive \(t, style: .time)").foregroundStyle(.secondary) }
                big("Stop") { guide.stop() }
            } else if let p = guide.place {
                Text(p.name).font(.title2.bold())
                Picker("Riding", selection: $setup.bicycle) { Text("Scooter").tag(false); Text("Bicycle").tag(true) }.pickerStyle(.segmented)
                big("Start") { guide.start(pretend: pretend) }.disabled(!AppDelegate.hasKey)
                maps("Another place").frame(maxWidth: .infinity)
                paste
            } else {
                Text("Where to?").font(.title2.bold())
                maps("Choose in Google Maps").font(.headline).foregroundStyle(.black).frame(maxWidth: .infinity, minHeight: 54).background(.white, in: RoundedRectangle(cornerRadius: 18))
                Text("Share, Copy link, then Paste").font(.subheadline).foregroundStyle(.secondary).frame(maxWidth: .infinity)
                paste
            }
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(hero, in: RoundedRectangle(cornerRadius: 24))
        .foregroundStyle(.white)
        .environment(\.colorScheme, .dark)
    }

    private func big(_ t: String, _ tap: @escaping () -> Void) -> some View {
        Button(action: tap) { Text(t).font(.headline).foregroundStyle(.black).frame(maxWidth: .infinity, minHeight: 54).background(.white, in: RoundedRectangle(cornerRadius: 18)) }
            .buttonStyle(.plain)
    }
    private func maps(_ t: String) -> some View { Link(t, destination: URL(string: "https://www.google.com/maps")!).tint(.white) }
    private var paste: some View {
        PasteButton(payloadType: String.self) { t in
            guard let first = t.first else { return }
            Task { @MainActor in await guide.use(first) }
        }.tint(Color(white: 0.3)).frame(maxWidth: .infinity)
    }
}

private struct Tile<Art: View>: View {
    let name: String
    let value: String
    @ViewBuilder let art: Art
    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            art.frame(height: 56, alignment: .leading).accessibilityHidden(true)
            Spacer(minLength: 12)
            Text(name).font(.headline)
            Text(value).font(.subheadline).foregroundStyle(.secondary).lineLimit(1)
        }
        .padding(16)
        .frame(maxWidth: .infinity, minHeight: 136, alignment: .leading)
        .background(card, in: RoundedRectangle(cornerRadius: 20))
        .contentShape(Rectangle())
        .accessibilityElement(children: .combine)
    }
}

/// The outline of Nudge, with its circle of lights if [lights] is given: 1 is on, less is dim.
private struct NudgePicture: View {
    let height: Double
    var lights = 0.0
    var body: some View {
        let k = height / 90
        ZStack {
            RoundedRectangle(cornerRadius: 10 * k).stroke(Color.primary, lineWidth: 2 * k).frame(width: 45 * k, height: 88 * k)
            Circle().frame(width: 15 * k, height: 15 * k).offset(y: 28 * k)
            if lights > 0 {
                ForEach(0..<12, id: \.self) { i in
                    let a = Double(i) * .pi / 6
                    Circle().opacity(lights).frame(width: 2 * k, height: 2 * k).offset(x: 12 * k * sin(a), y: 28 * k - 12 * k * cos(a))
                }
            }
        }.frame(width: 47 * k, height: height).accessibilityHidden(true)
    }
}

/// Lists the Nudges in pairing mode, or tells how to start it.
struct ChoosePage: View {
    @ObservedObject var guide: Guide
    var body: some View {
        let p = guide.pairing
        VStack(spacing: 10) {
            NudgePicture(height: 164, lights: p.near.isEmpty && p.picking.isEmpty ? 0.35 : 1).padding(.bottom, 14)
            if !p.picking.isEmpty {
                Text("Type the code on \(p.picking)").font(.title.bold())
                Text("Your phone asks for it").foregroundStyle(.secondary)
            } else {
                Text(p.near.isEmpty ? "Hold the dial" : "Choose your Nudge").font(.title.bold())
                if p.near.isEmpty { Text("10 seconds, until the lights blink").foregroundStyle(.secondary) }
                VStack(spacing: 0) {
                    ForEach(p.near) { n in
                        Button { guide.pick(n) } label: {
                            HStack { Text(n.name).font(.headline); Spacer(); Text("Connect").foregroundStyle(.secondary) }.padding(.horizontal, 20).frame(minHeight: 60).contentShape(Rectangle())
                        }.buttonStyle(.plain)
                    }
                }.background(card, in: RoundedRectangle(cornerRadius: 20)).padding(.top, 10)
                if !p.problem.isEmpty { Text(p.problem).foregroundStyle(.secondary) }
                if !p.looking { Button { guide.find() } label: { Text("Find my Nudge").frame(maxWidth: .infinity) }.buttonStyle(.bordered).controlSize(.large).padding(.top, 10) }
            }
        }
        .multilineTextAlignment(.center)
        .padding(24)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color(uiColor: .systemGroupedBackground))
    }
}

/// Disconnect, the name, the software version and reset.
struct DevicePage: View {
    @ObservedObject var guide: Guide
    @ObservedObject var setup: Setup
    @State private var name = ""
    @State private var asking = false
    @State private var another = false
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        List {
            Section {
                HStack(spacing: 16) {
                    NudgePicture(height: 72)
                    VStack(alignment: .leading) {
                        Text(guide.link).font(.headline)
                        Text("Only this phone can connect").font(.subheadline).foregroundStyle(.secondary)
                    }
                }
                Button(guide.open ? "Disconnect" : "Reconnect") { if guide.open { guide.disconnect() } else { guide.connect() } }.disabled(guide.riding)
            }
            LabeledContent("Name") { TextField("Name", text: $name).multilineTextAlignment(.trailing).autocorrectionDisabled().onSubmit(rename) }.disabled(guide.device == nil)
            if !guide.pairing.software.isEmpty { LabeledContent("Software", value: guide.pairing.software) }
            Button("Reset Nudge") { asking = true }.disabled(guide.device == nil || guide.riding)
            if guide.device == nil && !guide.riding { Button("Pair another Nudge") { another = true } }
        }
        .tint(.primary)
        .navigationTitle("Manage device")
        .navigationBarTitleDisplayMode(.inline)
        .onAppear { name = setup.nudgeName }
        .onDisappear(perform: rename)
        .onChange(of: name) { if name.count > 12 { name = String(name.prefix(12)) } }
        .alert("Reset Nudge?", isPresented: $asking) {
            Button("Cancel", role: .cancel) {}
            Button("Reset", role: .destructive) { guide.reset() }
        }
        .alert("Forget this Nudge and pair another?", isPresented: $another) {
            Button("Cancel", role: .cancel) {}
            Button("Pair another", role: .destructive) { guide.replace() }
        }
        .onChange(of: guide.pairing.paired) { if !guide.pairing.paired { dismiss() } }
    }

    private func rename() {
        guard guide.device != nil, let d = Packet.name(seq: 0, name), name != setup.nudgeName else { return }
        setup.nudgeName = String(decoding: d.dropFirst(4), as: UTF8.self)
        name = setup.nudgeName
        guide.rename()
    }
}

/// The dial with its screens around it. Tap one to choose it, drag one onto another to swap them. The first one is fixed.
struct DialPage: View {
    @ObservedObject var guide: Guide
    @ObservedObject var setup: Setup
    @State private var chosen = 0
    @State private var dragged: Int?
    @State private var moved = CGSize.zero

    static func name(_ id: Int, _ setup: Setup) -> String {
        id == Look.next ? (setup.roadAhead ? "Road" : "Arrow") : ["", "Map", "Trip", "Speed", "Compass"][id]
    }
    private var left: [Int] { (Look.map...Look.compass).filter { !setup.dial.contains($0) } }

    var body: some View {
        List {
            Section { dial.frame(height: 196).listRowBackground(Color.clear).listRowInsets(EdgeInsets()) }
            Section {
                HStack(spacing: 10) {
                    Button { remove() } label: { Text("Remove").frame(maxWidth: .infinity) }.disabled(chosen == 0)
                    Button { if let id = left.first { add(id) } } label: { Text("Add").frame(maxWidth: .infinity) }.disabled(left.isEmpty)
                }.buttonStyle(.bordered).controlSize(.large)
                if !left.isEmpty {
                    HStack(spacing: 8) {
                        ForEach(left, id: \.self) { id in
                            Button { add(id) } label: { Text(Self.name(id, setup)).font(.subheadline.weight(.semibold)).frame(maxWidth: .infinity, minHeight: 32) }.buttonStyle(.bordered)
                        }
                    }
                }
            }.listRowBackground(Color.clear).listRowSeparator(.hidden)
            Section("First screen") {
                Picker("First screen", selection: $setup.roadAhead) { Text("Arrow").tag(false); Text("Road ahead").tag(true) }.pickerStyle(.segmented)
            }
            Section("Press") {
                Picker("Press", selection: $setup.pressIsNext) { Text("Light").tag(false); Text("Next screen").tag(true) }.pickerStyle(.segmented)
            }
        }
        .tint(.primary)
        .navigationTitle("Dial")
        .navigationBarTitleDisplayMode(.inline)
        .onChange(of: setup.pressIsNext) { guide.sendSettings() }
    }

    private var dial: some View {
        GeometryReader { g in
            let angles = Look.angles(setup.dial.count), now = min(chosen, setup.dial.count - 1)
            let turn = Double(angles[now]) * .pi / 180
            Knob().fill(Color.primary).frame(width: 101, height: 101).position(x: g.size.width / 2, y: 138)
            Circle().fill(red).frame(width: 12, height: 12).position(x: g.size.width / 2 + sin(turn) * 27, y: 138 - cos(turn) * 27)
            ForEach(Array(setup.dial.enumerated()), id: \.element) { i, id in
                let over = dragged.flatMap { target($0, g.size.width) } == i
                Text(Self.name(id, setup)).font(.subheadline.weight(.semibold)).padding(.horizontal, 14).frame(height: 46)
                    .foregroundStyle(i == now ? Color(uiColor: .systemBackground) : .primary)
                    .background(i == now ? Color.primary : card, in: RoundedRectangle(cornerRadius: 14))
                    .overlay { if over { RoundedRectangle(cornerRadius: 14).stroke(Color.primary, lineWidth: 3) } }
                    .offset(dragged == i ? moved : .zero)
                    .onTapGesture { choose(i) }
                    .gesture(DragGesture(minimumDistance: 8, coordinateSpace: .global)
                        .onChanged { if i > 0 { dragged = i; moved = $0.translation } }
                        .onEnded { _ in
                            if let to = target(i, g.size.width) { setup.dial.swapAt(i, to); changed(to) }
                            dragged = nil
                            moved = .zero
                        })
                    .accessibilityAddTraits(i == now ? [.isButton, .isSelected] : .isButton)
                    .position(spot(i, g.size.width))
                    .zIndex(dragged == i ? 1 : 0)
            }
        }
    }

    private func spot(_ i: Int, _ width: Double) -> CGPoint {
        let k = Look.angles(setup.dial.count)[i] / 30 + 2
        return CGPoint(x: width * [0.15, 0.25, 0.5, 0.75, 0.85][k], y: [120, 66, 26, 66, 120][k])
    }

    /// The screen under the one being dragged, or nil. The first one cannot be swapped.
    private func target(_ i: Int, _ width: Double) -> Int? {
        guard i > 0, i < setup.dial.count, moved != .zero else { return nil }
        let from = spot(i, width), x = from.x + moved.width, y = from.y + moved.height
        func away(_ j: Int) -> Double { let s = spot(j, width); return hypot(s.x - x, s.y - y) }
        guard let best = (1..<setup.dial.count).filter({ $0 != i }).min(by: { away($0) < away($1) }), away(best) < 48 else { return nil }
        return best
    }

    private func choose(_ i: Int) { chosen = i; guide.show(i) }
    private func changed(_ at: Int) { guide.sendSettings(); choose(at) }
    private func remove() {
        guard chosen > 0, chosen < setup.dial.count else { return }
        setup.dial.remove(at: chosen)
        changed(chosen - 1)
    }
    private func add(_ id: Int) {
        setup.dial.insert(id, at: chosen + 1)
        changed(chosen + 1)
    }
}

/// The outline of the dial: a circle with six soft grips.
private struct Knob: Shape {
    func path(in r: CGRect) -> Path {
        var p = Path()
        let full = Double(min(r.width, r.height)) / 2
        for j in 0...160 {
            let a = Double(j) / 80 * .pi, d = full * (0.946 - 0.054 * cos(a * 6))
            let q = CGPoint(x: Double(r.midX) + cos(a) * d, y: Double(r.midY) + sin(a) * d)
            if j == 0 { p.move(to: q) } else { p.addLine(to: q) }
        }
        p.closeSubpath()
        return p
    }
}

struct AlertsPage: View {
    @ObservedObject var setup: Setup
    var body: some View {
        List(Setup.Topic.allCases, id: \.self) { t in
            Toggle(t.name, isOn: Binding(get: { setup.wants(t) }, set: { setup.want(t, $0) })).tint(.switchOn)
        }
        .navigationTitle("Alerts")
        .navigationBarTitleDisplayMode(.inline)
    }
}

struct LockPicture: View {
    @ObservedObject var setup: Setup
    let width: Double
    var body: some View {
        Image(uiImage: setup.preview).resizable().frame(width: width, height: width * 5 / 3)
            .padding(width / 12).background(Color.black, in: RoundedRectangle(cornerRadius: width / 4))
            .overlay(RoundedRectangle(cornerRadius: width / 4).stroke(Color.gray, lineWidth: 2))
            .accessibilityLabel("Lock screen picture")
    }
}

/// The name, phone number and emoji that stay on the screen when Nudge is off.
struct LockPage: View {
    @ObservedObject var guide: Guide
    @ObservedObject var setup: Setup
    @State private var other = ""
    private let emoji = ["\u{1F600}", "\u{1F60E}", "\u{1F970}", "\u{1F431}", "\u{1F436}", "\u{1F418}", "\u{1F6B2}", "\u{1F6F5}", "\u{1F3CD}\u{FE0F}", "\u{2615}", "\u{1F33B}", "\u{2B50}"]

    var body: some View {
        List {
            HStack { Spacer(); LockPicture(setup: setup, width: 108); Spacer() }.listRowBackground(Color.clear)
            Section {
                LabeledContent("Name") { TextField("Name", text: limit($setup.name, 32)).multilineTextAlignment(.trailing).textContentType(.name) }
                LabeledContent("Phone") { TextField("Phone", text: limit($setup.phone, 17)).multilineTextAlignment(.trailing).keyboardType(.phonePad) }
            }
            Section("Emoji") {
                LazyVGrid(columns: Array(repeating: GridItem(.flexible()), count: 6), spacing: 8) {
                    ForEach(emoji, id: \.self) { e in
                        let on = setup.emoji.contains(e)
                        Button { setup.emoji = on ? setup.emoji.filter { $0 != e } : Array((setup.emoji + [e]).suffix(3)) } label: {
                            Text(e).font(.title2).frame(maxWidth: .infinity, minHeight: 46)
                                .overlay { if on { RoundedRectangle(cornerRadius: 12).stroke(Color.primary, lineWidth: 3) } }
                        }.buttonStyle(.plain).accessibilityAddTraits(on ? .isSelected : [])
                    }
                }
                LabeledContent("Other emoji") { TextField("", text: $other).multilineTextAlignment(.trailing).accessibilityLabel("Other emoji") }
            }
            Toggle("Show when off", isOn: $setup.lockScreen).tint(.switchOn)
        }
        .navigationTitle("Lock screen")
        .navigationBarTitleDisplayMode(.inline)
        .onChange(of: other) {
            let found = other.filter { c in c.unicodeScalars.first.map { $0.value > 0x2000 && $0.properties.isEmoji } ?? false }.prefix(3).map(String.init)
            if !found.isEmpty { setup.emoji = found }
        }
        .onChange(of: setup.lockScreen) { guide.sendSettings() }
        .onDisappear { guide.sendPicture() }
    }

    private func limit(_ t: Binding<String>, _ most: Int) -> Binding<String> {
        Binding(get: { t.wrappedValue }, set: { t.wrappedValue = String($0.prefix(most)) })
    }
}

#if DEBUG
/// For testing on a desk: a typed place, a pretend ride, every alert, and the numbers.
struct TestPage: View {
    @ObservedObject var guide: Guide
    @Binding var pretend: Bool
    @State private var typed = ""

    var body: some View {
        List {
            Section {
                TextField("Latitude, longitude", text: $typed)
                Button("Use this place") {
                    if let p = Place.find(typed, title: "") { guide.place = p; guide.problem = "" } else { guide.problem = "Type a place like 9.9312, 76.2673" }
                }.disabled(guide.riding)
                Toggle("Pretend ride, 3 times speed", isOn: $pretend)
                if !guide.problem.isEmpty { Text(guide.problem).foregroundStyle(red) }
            }
            Section("Try an alert") {
                Button("Service road") { guide.alert(.road, .serviceRoad, "Service road", "Keep left") }
                Button("Slow traffic") { guide.alert(.traffic, .slow, "Slow", "1.5 km ahead") }
                Button("Incoming call") { guide.alert(.calls, .call, "Anna", "Incoming") }
                Button("Outgoing call") { guide.alert(.calls, .callOut, "Anna", "Outgoing") }
                Button("Phone battery") { guide.alert(.battery, .phoneBattery, "12%", "Phone battery") }
            }
            Section("Numbers") {
                LabeledContent("Nudge", value: guide.link)
                LabeledContent("Guidance", value: guide.state)
                if !guide.instruction.isEmpty { Text(guide.instruction) }
                if let t = guide.started { LabeledContent("Started") { Text(t, style: .time) } }
                LabeledContent("Updates from Google", value: "\(guide.updates), locked \(guide.lockedUpdates)")
                LabeledContent("Longest gap", value: String(format: "%.1f s, locked %.1f s", guide.longestGap, guide.longestLockedGap))
                LabeledContent("Messages sent", value: "\(guide.sent)")
                LabeledContent("Steps", value: "\(guide.steps)")
                LabeledContent("Mention a service road", value: "\(guide.serviceRoad)")
                LabeledContent("Mention a flyover", value: "\(guide.flyover)")
            }
        }
        .tint(.primary)
        .navigationTitle("Desk test")
        .navigationBarTitleDisplayMode(.inline)
    }
}
#endif
