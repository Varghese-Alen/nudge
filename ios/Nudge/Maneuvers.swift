/// Turns Google's maneuver numbers (0 to 65, the same on Android and iPhone) into Nudge's arrows.
/// Must match Maneuvers.java.
enum Maneuvers {
    private static let ramp: [Packet.Arrow] = [.left, .right, .slightLeft, .slightRight, .slightLeft, .slightRight,
                                               .sharpLeft, .sharpRight, .uTurnRight, .uTurnLeft]

    static func arrow(_ m: Int) -> Packet.Arrow {
        switch m {
        case 22...31: return ramp[m - 22]
        case 33...42: return ramp[m - 33]
        case 43...62: return .roundabout
        case 2, 3, 4: return .destination
        case 6: return .left
        case 7: return .right
        case 8, 10, 17, 19: return .slightLeft
        case 9, 11, 18, 20: return .slightRight
        case 12: return .sharpLeft
        case 13: return .sharpRight
        case 14: return .uTurnRight  // clockwise
        case 15: return .uTurnLeft
        case 1, 5, 16, 21, 32, 63, 64, 65: return .straight
        default: return .none        // unknown: show no arrow rather than a wrong one
        }
    }
}
