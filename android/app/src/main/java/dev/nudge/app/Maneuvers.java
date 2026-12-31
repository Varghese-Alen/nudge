package dev.nudge.app;

import static dev.nudge.app.Packet.*;

/** Turns Google's maneuver numbers (0 to 65, the same on Android and iPhone) into Nudge's arrows. */
public final class Maneuvers {
    private Maneuvers() {}

    private static final int[] RAMP = {LEFT, RIGHT, SLIGHT_LEFT, SLIGHT_RIGHT, SLIGHT_LEFT, SLIGHT_RIGHT,
            SHARP_LEFT, SHARP_RIGHT, UTURN_RIGHT, UTURN_LEFT};

    public static int arrow(int m) {
        if (m >= 22 && m <= 31) return RAMP[m - 22];
        if (m >= 33 && m <= 42) return RAMP[m - 33];
        if (m >= 43 && m <= 62) return ROUNDABOUT;
        switch (m) {
            case 2: case 3: case 4: return DESTINATION;
            case 6: return LEFT;
            case 7: return RIGHT;
            case 8: case 10: case 17: case 19: return SLIGHT_LEFT;
            case 9: case 11: case 18: case 20: return SLIGHT_RIGHT;
            case 12: return SHARP_LEFT;
            case 13: return SHARP_RIGHT;
            case 14: return UTURN_RIGHT;  // clockwise
            case 15: return UTURN_LEFT;
            case 1: case 5: case 16: case 21: case 32: case 63: case 64: case 65: return STRAIGHT;
            default: return NONE;  // unknown: show no arrow rather than a wrong one
        }
    }
}
