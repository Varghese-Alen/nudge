import GoogleMaps
import GoogleNavigation
import SwiftUI

final class AppDelegate: NSObject, UIApplicationDelegate {
    static var hasKey = false
    func application(_ a: UIApplication, didFinishLaunchingWithOptions o: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        let key = Bundle.main.object(forInfoDictionaryKey: "MapsKey") as? String ?? ""
        AppDelegate.hasKey = !key.isEmpty && GMSServices.provideAPIKey(key)
        return true
    }
}

@main
struct NudgeApp: App {
    @UIApplicationDelegateAdaptor(AppDelegate.self) private var delegate
    @StateObject private var guide: Guide
    init() { _guide = StateObject(wrappedValue: Guide(setup: Setup())) }
    var body: some Scene { WindowGroup { Home(guide: guide, setup: guide.setup) } }
}

/// Google asks for its licence text to be available in the app.
struct NavigationLicences: View {
    @State private var show = false
    var body: some View {
        Button("Licences") { show = true }
            .sheet(isPresented: $show) { ScrollView { Text(GMSNavigationServices.openSourceLicenseInfo()).font(.caption).padding() } }
    }
}
