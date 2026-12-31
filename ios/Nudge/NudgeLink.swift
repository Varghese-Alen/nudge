import CoreBluetooth

/// What the pages need to know about pairing.
struct Pairing {
    struct Near: Identifiable { let id: UUID; let name: String; let strength: Int }
    var near: [Near] = []   // Nudges in pairing mode, the closest first
    var picking = ""        // the one being paired now
    var choose = false      // our Nudge is in pairing mode, so the rider chooses again
    var looking = false     // searching now
    var paired = false      // a Nudge belongs to this phone
    var problem = ""
    var software = ""       // the version on Nudge
    var hot = 0             // 1 hot, 2 too hot
}

/// Pairs one Nudge, connects to it by itself after that, and sends messages. Everything runs on the main queue.
/// iPhone asks for the 6 numbers in its own window; this app never sees them.
final class NudgeLink: NSObject, CBCentralManagerDelegate, CBPeripheralDelegate {
    private let service = CBUUID(string: "6e750001-6e75-4d67-a1b2-6e7564676531")
    private let inbox = CBUUID(string: "6e750002-6e75-4d67-a1b2-6e7564676531")
    private let statusID = CBUUID(string: "6e750003-6e75-4d67-a1b2-6e7564676531")
    private var central: CBCentralManager?
    private var nudge: CBPeripheral?
    private var target: CBCharacteristic?
    private var nextNav: Data?  // only the newest guidance matters
    private var nextMap: Data?
    private var nextRide: Data?
    private var nextTrip: Data?
    private var nextRoad: Data?
    private var nextSigns: Data?
    private var alerts: [Data] = []
    private var actions: [Data] = []
    private var nextSettings: Data?
    private var nextPointer: Data?
    private var sending = Data()   // the lock screen
    private var piece = -1         // the next piece of it, -1 = nothing to send
    private var tries = 0
    private var nudgeCrc: UInt32?  // the picture Nudge has, nil = not known
    private var turnedOff = false
    private var closed = true
    private var characteristic: CBCharacteristic?
    private var seen: [UUID: CBPeripheral] = [:]
    private var picked: Pairing.Near?   // being paired now
    private var resetting = false
    private var askedReset = false
    private var ownSeen = Date()  // when our own Nudge was last seen in pairing mode
    private let off = "Bluetooth is off"
    private var refused = 0
    private var wait: DispatchWorkItem?    // giving up on a pairing, or going back to our own Nudge
    private var enough: DispatchWorkItem?  // the end of a search
    private let saved = UserDefaults.standard
    private var owned: UUID? {
        get { saved.string(forKey: "nudge").flatMap { UUID(uuidString: $0) } }
        set { saved.set(newValue?.uuidString, forKey: "nudge"); pairing.paired = newValue != nil }
    }
    private(set) lazy var pairing = Pairing(paired: saved.string(forKey: "nudge") != nil) { didSet { onPairing(pairing) } }
    var onPairing: (Pairing) -> Void = { _ in }
    /// The name of the Nudge that was just paired.
    var onName: (String) -> Void = { _ in }
    /// The lock screen and the settings the rider chose now.
    var picture: () -> Data = { Data() }
    var settings: () -> Data = { Data() }
    /// The screen on Nudge now, and its light. Nil when it is not connected.
    var onDevice: ((view: Int, light: Int)?) -> Void = { _ in }
    var onStatus: (String) -> Void = { _ in }
    var onSent: () -> Void = {}

    func open() {
        closed = false
        if central == nil {
            central = CBCentralManager(delegate: self, queue: .main,
                                       options: [CBCentralManagerOptionRestoreIdentifierKey: "nudge-link"])
        } else { search() }
    }

    func close() {
        closed = true
        wait?.cancel()
        stopScan()
        picked = nil
        drop()
        pairing.near = []; pairing.picking = ""; pairing.choose = false; pairing.problem = ""
        onStatus("Not connected")
    }

    /// The old one is lost or sold: forget it and look for another.
    func replace() {
        wait?.cancel()
        drop()
        owned = nil
        refused = 0
        pairing.choose = false; pairing.problem = ""
        find()
    }

    /// Lists the Nudges in pairing mode.
    func find() {
        guard !closed, picked == nil, let central, central.state == .poweredOn else { return }
        stopScan()
        pairing.near = []
        pairing.looking = true
        onStatus("Looking for Nudge")
        // the same Nudge may report again, so the closest one stays on top
        central.scanForPeripherals(withServices: [service], options: [CBCentralManagerScanOptionAllowDuplicatesKey: true])
        enough = later(150) { [weak self] in self?.stopScan(); self?.pairing.near = [] }  // searching costs phone battery
    }

    /// The rider chose this one.
    func pick(_ n: Pairing.Near) {
        guard picked == nil, let p = seen[n.id], let central else { return }
        stopScan()
        drop()
        picked = n
        pairing.picking = n.name
        pairing.problem = ""
        nudge = p  // must be kept, or the connection is dropped
        p.delegate = self
        central.connect(p)
        wait?.cancel()
        wait = later(60) { [weak self] in self?.fail("Try again") }
    }

    private func fail(_ why: String) {
        guard picked != nil else { return }
        picked = nil
        pairing.picking = ""
        pairing.problem = why
        drop()
        stepAside()
        find()
    }

    /// Nobody new was paired: our own Nudge connects again when its 2 minutes are over.
    private func stepAside() {
        wait?.cancel()
        pairing.choose = owned != nil
        guard owned != nil else { return }
        ownSeen = Date()
        waitForSilence()
        // our timers stand still while iPhone pauses the app, this wish does not
        if central?.state == .poweredOn, let id = owned, let p = central?.retrievePeripherals(withIdentifiers: [id]).first {
            nudge = p
            p.delegate = self
            central?.connect(p, options: [CBConnectPeripheralOptionStartDelayKey: 130])
        }
    }

    /// Nudge shows itself only while pairing, so when it falls silent the pairing is over.
    private func waitForSilence() {
        wait = later(2) { [weak self] in
            guard let self, self.pairing.choose, self.picked == nil, self.pairing.looking else { return }
            if Date().timeIntervalSince(self.ownSeen) > 10 { self.drop(); self.search() } else { self.waitForSilence() }
        }
    }

    private func later(_ seconds: Double, _ what: @escaping () -> Void) -> DispatchWorkItem {
        let w = DispatchWorkItem(block: what)
        DispatchQueue.main.asyncAfter(deadline: .now() + seconds, execute: w)
        return w
    }

    private func stopScan() { enough?.cancel(); central?.stopScan(); if pairing.looking { pairing.looking = false } }

    private func drop() {
        if let nudge { central?.cancelPeripheralConnection(nudge) }
        nudge = nil
        forget()
    }

    func sendNav(_ d: Data) { nextNav = d; pump() }
    func sendMap(_ d: Data) { nextMap = d; pump() }
    func sendRoad(_ d: Data) { nextRoad = d; pump() }
    func sendTrip(_ d: Data) { nextTrip = d; pump() }
    func sendRide(_ d: Data) { nextRide = d; pump() }
    func sendSigns(_ d: Data) { nextSigns = d; pump() }
    func sendAlert(_ d: Data) { if target != nil && alerts.count < 4 { alerts.append(d) }; pump() }

    func sendPointer(_ d: Data) { nextPointer = d; pump() }
    func sendSettings() { guard target != nil else { return }; nextSettings = settings(); pump() }
    func sendAction(_ d: Data) {
        guard target != nil else { return }
        if d[3] == Packet.Action.off.rawValue { turnedOff = true }
        if d[3] == Packet.Action.reset.rawValue { askedReset = true }
        actions.append(d)
        pump()
    }

    func sendName(_ d: Data) { guard target != nil else { return }; actions.append(d); pump() }

    /// Sends the lock screen, but only if Nudge has another one.
    func sendPicture() { tries = 0; checkPicture() }

    private func checkPicture() {
        let p = picture()
        guard let nudgeCrc, p.count == 12000, nudgeCrc != Look.crc(p), tries < 3 else { return }
        tries += 1
        sending = p
        piece = 0
        pump()
    }

    /// The lock screen goes last, so it never holds up a turn. Nudge tells when it has all of it; if not, it is sent again.
    private func nextPiece() -> Data? {
        guard piece >= 0 else { return nil }
        let d = Packet.piece(seq: 0, picture: sending, piece)
        piece = piece == Packet.pieces - 1 ? -1 : piece + 1
        if piece < 0 {
            DispatchQueue.main.asyncAfter(deadline: .now() + 4) { [weak self] in
                if let self, self.piece < 0 { self.checkPicture() }
            }
        }
        return d
    }

    private func forget() {
        target = nil
        characteristic = nil
        nextNav = nil; nextMap = nil; nextRide = nil; nextTrip = nil; nextRoad = nil; nextSigns = nil; nextSettings = nil; nextPointer = nil
        alerts = []; actions = []
        piece = -1
        nudgeCrc = nil
        onDevice(nil)
        if pairing.hot != 0 { pairing.hot = 0 }
    }

    /// Connects to our own Nudge, or lists the ones that can be paired.
    private func search() {
        guard !closed, picked == nil, let central, central.state == .poweredOn, target == nil else { return }
        guard let id = owned else { find(); return }
        stopScan()
        pairing.choose = false
        guard let p = nudge?.identifier == id ? nudge : central.retrievePeripherals(withIdentifiers: [id]).first else { owned = nil; find(); return }
        nudge = p
        p.delegate = self
        onStatus("Connecting")
        central.connect(p)  // does not time out and works while the phone is locked
    }

    private func pump() {
        guard let nudge, let target else { return }
        while nudge.canSendWriteWithoutResponse {
            let d: Data
            if !actions.isEmpty { d = actions.removeFirst() }
            else if !alerts.isEmpty { d = alerts.removeFirst() }
            else if let s = nextSettings { d = s; nextSettings = nil }
            else if let a = nextRoad { d = a; nextRoad = nil }
            else if let n = nextNav { d = n; nextNav = nil }
            else if let r = nextRide { d = r; nextRide = nil }
            else if let p = nextPointer { d = p; nextPointer = nil }
            else if let m = nextMap { d = m; nextMap = nil }
            else if let g = nextSigns { d = g; nextSigns = nil }
            else if let t = nextTrip { d = t; nextTrip = nil }
            else if let p = nextPiece() { d = p } else { return }
            nudge.writeValue(d, for: target, type: .withoutResponse)
            onSent()
        }
    }

    func centralManagerDidUpdateState(_ c: CBCentralManager) {
        switch c.state {
        case .poweredOn: if pairing.problem == off { pairing.problem = "" }; search()
        case .unauthorized: onStatus("Bluetooth is not allowed"); pairing.problem = "Allow Bluetooth for Nudge in Settings"
        case .poweredOff, .resetting:  // iPhone's old objects are no longer valid after this
            fail(off); wait?.cancel(); forget(); stopScan(); nudge = nil; seen = [:]
            pairing.near = []; pairing.problem = off; onStatus(off)
        default: break
        }
    }

    func centralManager(_ c: CBCentralManager, willRestoreState state: [String: Any]) {
        closed = false
        nudge = (state[CBCentralManagerRestoredStatePeripheralsKey] as? [CBPeripheral])?.first
        nudge?.delegate = self
    }

    func centralManager(_ c: CBCentralManager, didDiscover p: CBPeripheral, advertisementData: [String: Any], rssi: NSNumber) {
        guard pairing.looking else { return }
        seen[p.identifier] = p
        if p.identifier == owned { ownSeen = Date() }
        let name = (advertisementData[CBAdvertisementDataLocalNameKey] as? String ?? "").trimmingCharacters(in: .whitespaces)
        let n = Pairing.Near(id: p.identifier, name: name.isEmpty ? "Nudge" : name, strength: rssi.intValue == 127 ? -127 : rssi.intValue)
        let old = pairing.near.first { $0.id == n.id }
        if let old, old.name == n.name, abs(old.strength - n.strength) < 8 { return }  // nothing worth redrawing
        pairing.near = (pairing.near.filter { $0.id != n.id } + [n]).sorted { $0.strength > $1.strength }
    }

    func centralManager(_ c: CBCentralManager, didConnect p: CBPeripheral) { if p === nudge { p.discoverServices([service]) } }

    func centralManager(_ c: CBCentralManager, didFailToConnect p: CBPeripheral, error: Error?) { if p === nudge { ended(p, error) } }
    func centralManager(_ c: CBCentralManager, didDisconnectPeripheral p: CBPeripheral, error: Error?) { if p === nudge { ended(p, error) } }

    private func ended(_ p: CBPeripheral, _ error: Error?) {
        let was = target != nil
        if !was && (p.state == .connecting || (error == nil && picked != nil)) { return }  // we ended an older try ourselves
        askedReset = false
        forget()
        if closed { return }
        // an app cannot remove a pairing on an iPhone, only the rider can
        let clear = "In iPhone Settings, Bluetooth, forget this Nudge first"
        let stale = (error as? CBError)?.code == .peerRemovedPairingInformation
        if resetting { resetting = false; nudge = nil; owned = nil; pairing.problem = clear; find(); return }
        if picked != nil { fail(stale ? clear : "Not paired. Try again"); return }
        // Nudge hangs up on a phone it does not know. Again and again means that it belongs to another phone now.
        let code = (error as? CBError)?.code
        refused = was || code == .connectionTimeout ? 0 : refused + 1
        if stale || (refused >= 5 && code == .peripheralDisconnected) { refused = 0; nudge = nil; owned = nil; pairing.problem = clear; find(); return }
        onStatus(turnedOff ? "Nudge is off" : "Not connected")
        turnedOff = false
        // asked at once, with the pause left to iPhone, because our own timers stand still while the app is paused
        central?.connect(p, options: refused == 0 ? nil : [CBConnectPeripheralOptionStartDelayKey: 1 << min(refused, 6)])
    }

    private func again(_ p: CBPeripheral) {
        if picked != nil { fail("Try again") } else { central?.cancelPeripheralConnection(p) }
    }

    func peripheral(_ p: CBPeripheral, didDiscoverServices error: Error?) {
        guard let s = p.services?.first(where: { $0.uuid == service }) else { again(p); return }
        p.discoverCharacteristics([inbox, statusID], for: s)
    }

    func peripheral(_ p: CBPeripheral, didDiscoverCharacteristicsFor s: CBService, error: Error?) {
        characteristic = s.characteristics?.first { $0.uuid == inbox }
        guard characteristic != nil, let status = s.characteristics?.first(where: { $0.uuid == statusID }) else {
            again(p); return
        }
        p.readValue(for: status)  // Nudge answers only its own phone, so this makes iPhone ask for the code the first time
    }

    func peripheral(_ p: CBPeripheral, didUpdateValueFor c: CBCharacteristic, error: Error?) {
        guard p === nudge, c.uuid == statusID else { return }
        guard error == nil, let v = c.value, v.count >= 7 else {
            if picked != nil { fail("Not paired. Try again") } else if target == nil { central?.cancelPeripheralConnection(p) }
            return
        }
        let b = [UInt8](v)
        guard b[0] == 1 else { return }
        let first = target == nil
        if askedReset, b.count > 7, b[7] == 1 { resetting = true }  // Nudge has done it and hangs up now
        if first && !ready(p, c, pairingMode: b.count > 7 && b[7] == 1) { return }
        nudgeCrc = UInt32(b[3]) | UInt32(b[4]) << 8 | UInt32(b[5]) << 16 | UInt32(b[6]) << 24
        if b.count >= 10, pairing.software != "\(b[8]).\(b[9])" { pairing.software = "\(b[8]).\(b[9])" }
        let hot = b.count >= 11 ? Int(b[10]) : 0
        if pairing.hot != hot { pairing.hot = hot }
        onDevice((Int(b[1]), Int(b[2])))
        if first { sendPicture(); pump() }
    }

    /// Nudge let us read its status, so the pairing is good. False if it is not for us now.
    private func ready(_ p: CBPeripheral, _ status: CBCharacteristic, pairingMode: Bool) -> Bool {
        if picked == nil && pairingMode { drop(); stepAside(); find(); return false }  // the rider held the dial: maybe for another phone
        wait?.cancel()
        refused = 0
        stopScan()
        if let n = picked { picked = nil; owned = p.identifier; onName(n.name) }
        pairing.picking = ""; pairing.problem = ""; pairing.choose = false
        target = characteristic
        if pairingMode { actions.append(Packet.action(seq: 0, .keep, 0)) }
        nextSettings = settings()
        p.setNotifyValue(true, for: status)
        onStatus("Connected")
        return true
    }

    func peripheralIsReady(toSendWriteWithoutResponse p: CBPeripheral) { pump() }
}
