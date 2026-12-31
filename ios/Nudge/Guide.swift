import CallKit
import CoreLocation
import GoogleNavigation
import UIKit

/// Runs Google's guidance without a map and passes each update to Nudge.
/// Google's instruction text is shown live and never saved: its terms do not allow storing it.
@MainActor
final class Guide: NSObject, ObservableObject {
    @Published var link = "Not connected"
    @Published var open = false                       // the rider pressed Connect
    @Published var device: (view: Int, light: Int)?   // the screen and light on Nudge, nil when it is not connected
    @Published var pairing = Pairing()
    @Published var arrival: Date?
    @Published var place: Place?
    @Published var riding = false
    @Published var state = "Stopped"
    @Published var instruction = ""
    @Published var problem = ""
    @Published var note = ""
    @Published var updates = 0
    @Published var lockedUpdates = 0
    @Published var longestGap = 0.0
    @Published var longestLockedGap = 0.0
    @Published var sent = 0
    @Published var steps = 0
    @Published var serviceRoad = 0
    @Published var flyover = 0
    @Published var started: Date?
    @Published var signs = ""
    @Published var refused = ""
    @Published var asking = false  // the check says no, and the rider has not answered yet
    private let roads: [RouteCheck.Road]
    private var trip: RouteCheck.Trip?
    private var hasSigns = false
    private var pretend = false

    let setup: Setup
    private let nudge = NudgeLink()
    private let calls = CXCallObserver()
    private var rung: Set<UUID> = []
    private var heading = 0.0
    private var traffic = 0
    private var batteryTold = false
    private let location = CLLocationManager()
    private var session: GMSNavigationSession?
    private var seq: UInt8 = 0
    private var last: Date?
    private var mapAt = Date.distantPast
    private var lastStep = ""
    private var stepNumber = -1
    private var stepRoad = ""
    private var onRoad = ""  // the road you are on now: the one the last step led to
    private var running = false
    private var bicycle = false
    private var line: [CLLocationCoordinate2D] = []  // the route
    private var here: CLLocation?
    private var hereAt = Date.distantPast

    init(setup: Setup) {
        self.setup = setup
        let file = Bundle.main.url(forResource: "checked-routes", withExtension: "txt")
        roads = file.flatMap { try? String(contentsOf: $0, encoding: .utf8) }.flatMap { try? RouteCheck.read($0) } ?? []
        super.init()
        pairing = nudge.pairing
        if roads.isEmpty { problem = "The list of checked roads could not be read" }
        nudge.onStatus = { [weak self] s in self?.link = s }
        nudge.onPairing = { [weak self] p in self?.pairing = p }
        nudge.onName = { [weak self] n in self?.setup.nudgeName = n }
        nudge.onSent = { [weak self] in self?.sent += 1 }
        nudge.onDevice = { [weak self] d in self?.device = d }
        nudge.picture = { MainActor.assumeIsolated { setup.picture } }
        nudge.settings = { MainActor.assumeIsolated { setup.packet(0) } }
        calls.setDelegate(self, queue: .main)
        UIDevice.current.isBatteryMonitoringEnabled = true
        if pairing.paired { connect() }  // our own Nudge connects by itself
    }

    func connect() { open = true; nudge.open() }
    func disconnect() { open = false; nudge.close() }
    func sendSettings() { nudge.sendSettings() }
    func sendPicture() { nudge.sendPicture() }
    func show(_ i: Int) { device?.view = i; nudge.sendAction(Packet.action(seq: next(), .show, i)) }
    func light(_ i: Int) { device?.light = i; nudge.sendAction(Packet.action(seq: next(), .light, i)) }
    func find() { if open { nudge.find() } else { connect() } }
    func pick(_ n: Pairing.Near) { nudge.pick(n) }
    func replace() { nudge.replace(); if !open { connect() } }
    func rename() { if let d = Packet.name(seq: next(), setup.nudgeName) { nudge.sendName(d) } }
    func reset() { nudge.sendAction(Packet.action(seq: next(), .reset, 0)) }
    func turnOff() { nudge.sendAction(Packet.action(seq: next(), .off, 0)) }

    // ---------- a place copied from Google Maps ----------
    /// Google's short link leads to a long one with the place in it. Only Google's own addresses are opened.
    func use(_ text: String) async {
        problem = ""
        if let p = Place.find(text, title: ""), Place.link(text) == nil { place = p; return }
        guard var link = Place.link(text) else { problem = "Copy a place's link in Google Maps first"; return }
        let title = Place.title(text)
        var words: String?
        for _ in 0..<6 {
            if let p = Place.find(link, title: title) { place = p; return }
            words = Place.words(link) ?? words
            guard let url = URL(string: link), let to = await Redirect.next(url) else { break }
            if let p = Place.find(to, title: title) { place = p; return }
            words = Place.words(to) ?? words
            guard let more = Place.link(to) else { break }
            link = more
        }
        // some links have only a name and an address: the phone looks it up, and the rider sees the address before starting
        if let words, let found = try? await CLGeocoder().geocodeAddressString(words).first, let at = found.location {
            let address = [found.thoroughfare, found.locality, found.administrativeArea].compactMap { $0 }.joined(separator: ", ")
            place = Place(name: (words.split(separator: ",").first.map(String.init) ?? words) + "\n" + address, lat: at.coordinate.latitude, lng: at.coordinate.longitude)
        } else { problem = "Could not read this place. Drop a pin in Google Maps and copy that" }
    }

    func start(pretend: Bool) {
        guard let p = place else { return }
        problem = ""
        note = ""
        bicycle = setup.bicycle
        connect()
        location.requestAlwaysAuthorization()
        let options = GMSNavigationTermsAndConditionsOptions(companyName: "Nudge")
        GMSNavigationServices.showTermsAndConditionsDialogIfNeeded(with: options) { [weak self] accepted in
            Task { @MainActor in
                guard let self else { return }
                if accepted { await self.route(.init(latitude: p.lat, longitude: p.lng), pretend) }
                else { self.problem = "Google's terms were not accepted" }
            }
        }
    }

    private func route(_ to: CLLocationCoordinate2D, _ pretend: Bool) async {
        if session == nil { session = GMSNavigationServices.createNavigationSession() }
        guard let session, let navigator = session.navigator, let end = GMSNavigationWaypoint(location: to, title: "Destination") else {
            problem = "Google navigation did not start"; return
        }
        session.isStarted = true
        session.travelMode = bicycle ? .cycling : .twoWheeler
        navigator.avoidsHighways = false
        session.roadSnappedLocationProvider?.allowsBackgroundLocationUpdates = true
        _ = session.roadSnappedLocationProvider?.remove(self)
        session.roadSnappedLocationProvider?.add(self)
        session.roadSnappedLocationProvider?.startUpdatingLocation()
        navigator.voiceGuidance = .silent
        navigator.isVibrationEnabled = false
        _ = navigator.remove(self)
        navigator.add(self)
        var status = await ask(navigator, end)
        if bicycle {
            note = "Google's cycling directions are in beta. Take care: streets may be missing or not suit a bicycle."
            if status == .noRouteFound || status == .travelModeUnsupported {  // no cycling routes in India, for example
                session.travelMode = .twoWheeler
                navigator.avoidsHighways = true
                status = await ask(navigator, end)
                note = "Google has no cycling route here. This is a scooter route that avoids highways. It does not know cycle lanes, and some roads may not suit a bicycle."
            }
        }
        guard status == .OK else { problem = "No route (\(status.rawValue))"; note = ""; return }
        self.pretend = pretend
        let path = navigator.currentRouteLeg?.path
        let points = (0..<(path?.count() ?? 0)).compactMap { path?.coordinate(at: $0) }
        let c = RouteCheck.moment(), time = navigator.timeToNextDestination
        let t = RouteCheck.trip(roads, lat: points.map(\.latitude), lng: points.map(\.longitude), today: c.day, zone: c.zone)
        trip = t
        signs = t.words(seconds: time.isFinite ? time : -1, now: c.minute)
        refused = t.refused ?? ""
        if t.refused != nil { asking = true } else { begin() }
    }

    /// The rider's answer when the check says no.
    func answer(ride: Bool) {
        asking = false
        if ride { begin() } else {
            signs = ""; note = ""
            session?.navigator?.clearDestinations()
            session?.roadSnappedLocationProvider?.stopUpdatingLocation()
            session?.isStarted = false
        }
    }

    private func begin() {
        guard let session, let navigator = session.navigator else { return }
        resetNumbers()
        running = true
        riding = true
        traffic = 0
        navigator.isGuidanceActive = true
        if pretend {
            session.locationSimulator?.speedMultiplier = 3
            session.locationSimulator?.simulateLocationsAlongExistingRoute()
        }
    }

    private func ask(_ n: GMSNavigator, _ end: GMSNavigationWaypoint) async -> GMSRouteStatus {
        await withCheckedContinuation { done in n.setDestinations([end]) { done.resume(returning: $0) } }
    }

    func stop() { finish(.stopped) }

    private func finish(_ s: Packet.State) {
        guard running else { return }
        running = false
        riding = false
        arrival = nil
        signs = ""; note = ""
        session?.locationSimulator?.stopSimulation()
        session?.navigator?.clearDestinations()
        session?.roadSnappedLocationProvider?.stopUpdatingLocation()
        session?.isStarted = false
        state = s == .arrived ? "Arrived" : "Stopped"
        instruction = ""
        last = nil
        nudge.sendNav(Packet.nav(seq: next(), state: s, arrow: s == .arrived ? .destination : .none, exit: 0, toTurn: 0, toEnd: 0,
                                 arrivalMinute: Packet.noTime, nextArrow: .none, nextGap: 0, road: nil))
    }

    func alert(_ about: Setup.Topic, _ kind: Packet.Alert, _ a: String, _ b: String) {
        guard setup.wants(about) else { return }
        nudge.sendAlert(Packet.alert(seq: next(), kind: kind, seconds: 6, line1: a, line2: b))
    }

    private func next() -> UInt8 { seq &+= 1; return seq }

    private func resetNumbers() {
        updates = 0; lockedUpdates = 0; longestGap = 0; longestLockedGap = 0; sent = 0
        steps = 0; serviceRoad = 0; flyover = 0; last = nil; lastStep = ""; stepNumber = -1; onRoad = ""; started = Date()
    }

    private func received(_ n: GMSNavigationNavInfo) {
        guard running else { return }
        let locked = UIApplication.shared.applicationState == .background
        if let last {
            let gap = Date().timeIntervalSince(last)
            longestGap = max(longestGap, gap)
            if locked { longestLockedGap = max(longestLockedGap, gap) }
        }
        last = Date()
        updates += 1
        if locked { lockedUpdates += 1 }

        let s: Packet.State = n.navState == .enroute ? .guiding : n.navState == .rerouting ? .rerouting : .stopped
        state = s == .guiding ? "Guiding" : s == .rerouting ? "Finding a new route" : "Stopped"
        let step = n.currentStep
        if n.routeChanged { onRoad = ""; stepNumber = -1; line = []; mapAt = .distantPast }
        if let step {
            count(step)
            if stepNumber >= 0 && Int(step.stepNumber) != stepNumber { onRoad = stepRoad }
            stepNumber = Int(step.stepNumber)
            stepRoad = Packet.shortRoad(step.simpleRoadName)
        }
        let after = n.remainingSteps.first
        // before the guidance, so a new turn never shows with the old road
        if s == .guiding && setup.roadAhead { sendRoad(n) }
        if n.timeToFinalDestinationSeconds.isFinite { arrival = Date().addingTimeInterval(n.timeToFinalDestinationSeconds) }
        let at = Calendar.current.dateComponents([.hour, .minute], from: Date().addingTimeInterval(n.timeToFinalDestinationSeconds))
        nudge.sendNav(Packet.nav(
            seq: next(), state: s,
            arrow: step.map { Maneuvers.arrow(Int($0.maneuver.rawValue)) } ?? .none,
            exit: step.map { Int($0.roundaboutTurnNumber) } ?? 0,
            toTurn: whole(n.distanceToCurrentStepMeters), toEnd: whole(n.distanceToFinalDestinationMeters),
            arrivalMinute: UInt16((at.hour ?? 0) * 60 + (at.minute ?? 0)),
            nextArrow: after.map { Maneuvers.arrow(Int($0.maneuver.rawValue)) } ?? .none,
            nextGap: after.map { whole($0.distanceFromPrevStepMeters) } ?? 0,
            road: step?.simpleRoadName))
        if s == .guiding { sendDial(); sendMap(n) }
    }

    /// About once a second, only if the rider chose Road ahead: a close-up of the next stretch.
    private func sendRoad(_ n: GMSNavigationNavInfo) {
        guard let here, Date().timeIntervalSince(hereAt) < 4 else { return }
        let toEnd = n.distanceToFinalDestinationMeters, toTurn = n.distanceToCurrentStepMeters
        guard toEnd.isFinite, toTurn.isFinite,
              let d = RouteMap.ahead(seq: next(), lat: line.map(\.latitude), lng: line.map(\.longitude),
                                     myLat: here.coordinate.latitude, myLng: here.coordinate.longitude, toEnd: toEnd, toTurn: toTurn) else { return }
        nudge.sendRoad(d)
    }

    /// About once a second, only for the screens on the dial.
    private func sendDial() {
        guard let here, Date().timeIntervalSince(hereAt) < 5 else { return }
        if setup.dial.contains(Look.speed) { nudge.sendRide(Packet.ride(seq: next(), bicycle: bicycle, speed: here.speed >= 0 ? here.speed * 3.6 : -1)) }
        if setup.dial.contains(Look.compass), let place {
            let t = Look.toward(here.coordinate.latitude, here.coordinate.longitude, place.lat, place.lng)
            nudge.sendPointer(Packet.pointer(seq: next(), bearing: t.bearing, heading: heading, metres: t.metres))
        }
    }

    private func batteryLow() {
        let left = Int((UIDevice.current.batteryLevel * 100).rounded())  // -100 if not known
        if left > 20 { batteryTold = false }
        guard (1...15).contains(left), UIDevice.current.batteryState == .unplugged, !batteryTold else { return }
        batteryTold = true
        alert(.battery, .phoneBattery, "\(left)%", "Phone battery")
    }

    /// Every 5 seconds: bicycle or not, your speed, and the rest of the trip.
    private func sendMap(_ n: GMSNavigationNavInfo) {
        guard Date().timeIntervalSince(mapAt) >= 5 else { return }
        mapAt = Date()
        if setup.look(location.location) { nudge.sendSettings() }
        batteryLow()
        let here = location.location, moving = here.map { Date().timeIntervalSince($0.timestamp) < 10 && $0.speed >= 0 } ?? false
        nudge.sendRide(Packet.ride(seq: next(), bicycle: bicycle, speed: moving ? (here?.speed ?? 0) * 3.6 : -1))
        guard let navigator = session?.navigator, let path = navigator.currentRouteLeg?.path else { return }
        let toEnd = n.distanceToFinalDestinationMeters
        var d = n.distanceToCurrentStepMeters
        var from = [0, d], names = [onRoad, stepRoad]
        for s in n.remainingSteps { d += s.distanceFromPrevStepMeters; from.append(d); names.append(Packet.shortRoad(s.simpleRoadName)) }
        guard d.isFinite, toEnd.isFinite else { return }
        let road = RouteMap.mainRoad(from: from, names: names, toEnd: toEnd)
        let fresh = line.isEmpty, moment = RouteCheck.moment()
        line = (0..<path.count()).map { path.coordinate(at: $0) }
        if fresh || trip == nil { trip = RouteCheck.trip(roads, lat: line.map(\.latitude), lng: line.map(\.longitude), today: moment.day, zone: moment.zone) }
        guard let m = RouteMap.build(seq: next(), lat: line.map(\.latitude), lng: line.map(\.longitude), toEnd: toEnd,
                                     roadFrom: road.map { from[$0] } ?? -1,
                                     roadTo: road.map { $0 + 1 < from.count ? from[$0 + 1] : toEnd } ?? -1) else { return }
        nudge.sendMap(m)
        let left = n.timeToFinalDestinationSeconds.isFinite ? n.timeToFinalDestinationSeconds : -1
        if let g = trip?.map(seq: next(), lat: line.map(\.latitude), lng: line.map(\.longitude), toEnd: toEnd, seconds: left, now: moment.minute),
           g.count > 4 || hasSigns { nudge.sendSigns(g); hasSigns = g.count > 4 }
        if let a = trip?.alert(seq: next(), toEnd: toEnd, seconds: left, now: moment.minute, toTurn: n.distanceToCurrentStepMeters), setup.wants(.road) { nudge.sendAlert(a) }
        let slow = Int(navigator.delayCategoryToNextDestination.rawValue)
        if slow == 1 && traffic != 1 { alert(.traffic, .slow, "Slow traffic", "On the way") }
        traffic = slow
        let now = Calendar.current.dateComponents([.hour, .minute], from: Date())
        nudge.sendTrip(Packet.trip(seq: next(), traffic: slow,
                                   secondsLeft: whole(n.timeToFinalDestinationSeconds),
                                   nowMinute: (now.hour ?? 0) * 60 + (now.minute ?? 0), road: road.map { names[$0] } ?? ""))
    }

    private func whole(_ d: Double) -> Int { d.isFinite ? Int(max(0, min(d, 1e8))) : 0 }

    /// Counts steps that mention a service road or flyover. Only the counts are kept.
    private func count(_ s: GMSNavigationStepInfo) {
        instruction = s.fullInstructionText
        let key = "\(s.stepNumber)|\(s.fullInstructionText)"
        guard key != lastStep else { return }
        lastStep = key
        steps += 1
        let all = "\(s.fullInstructionText) \(s.fullRoadName)".lowercased()
        if all.range(of: "service (road|lane|rd)", options: .regularExpression) != nil { serviceRoad += 1 }
        if all.range(of: "fly ?-?over|overbridge|overpass", options: .regularExpression) != nil { flyover += 1 }
    }
}

extension Guide: GMSRoadSnappedLocationProviderListener {
    nonisolated func locationProvider(_ locationProvider: GMSRoadSnappedLocationProvider, didUpdate location: CLLocation) {
        MainActor.assumeIsolated {
            guard CLLocationCoordinate2DIsValid(location.coordinate) else { return }
            here = location
            hereAt = Date()
            if location.course >= 0 { heading = location.course }  // kept while standing still
        }
    }
}

extension Guide: GMSNavigatorListener {
    // The label must be "didUpdate": with a wrong one the app still builds, but no updates arrive.
    nonisolated func navigator(_ navigator: GMSNavigator, didUpdate navInfo: GMSNavigationNavInfo) {
        MainActor.assumeIsolated { received(navInfo) }
    }
    nonisolated func navigator(_ navigator: GMSNavigator, didArriveAt waypoint: GMSNavigationWaypoint) {
        MainActor.assumeIsolated { finish(.arrived) }
    }
}

extension Guide: CXCallObserverDelegate {
    /// iPhone tells that there is a call, not who it is.
    nonisolated func callObserver(_ o: CXCallObserver, callChanged call: CXCall) {
        let id = call.uuid, over = call.hasEnded, out = call.isOutgoing, talking = call.hasConnected
        MainActor.assumeIsolated {
            if over { rung.remove(id); return }
            guard !talking, rung.insert(id).inserted else { return }
            alert(.calls, out ? .callOut : .call, "Call", out ? "Outgoing" : "Incoming")
        }
    }
}

/// Asks one address where it leads, without going there.
private final class Redirect: NSObject, URLSessionTaskDelegate {
    static func next(_ url: URL) async -> String? {
        let session = URLSession(configuration: .ephemeral, delegate: Redirect(), delegateQueue: nil)
        defer { session.finishTasksAndInvalidate() }
        var ask = URLRequest(url: url, timeoutInterval: 8)
        ask.httpMethod = "HEAD"
        let answer = try? await session.data(for: ask).1 as? HTTPURLResponse
        return answer?.value(forHTTPHeaderField: "Location")
    }
    func urlSession(_ s: URLSession, task: URLSessionTask, willPerformHTTPRedirection r: HTTPURLResponse, newRequest: URLRequest,
                    completionHandler: @escaping (URLRequest?) -> Void) { completionHandler(nil) }
}
