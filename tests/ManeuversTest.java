import dev.nudge.app.Maneuvers;

public class ManeuversTest {
    public static void main(String[] a) {
        // Nudge arrow for every Google maneuver number, 0 to 65
        int[] want = {0, 1, 11, 11, 11, 1, 2, 3, 4, 5, 4, 5, 6, 7, 8, 9, 1, 4, 5, 4, 5,
                1, 2, 3, 4, 5, 4, 5, 6, 7, 8, 9,  1, 2, 3, 4, 5, 4, 5, 6, 7, 8, 9,
                10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 1, 1, 1};
        if (want.length != 66) throw new AssertionError("table has " + want.length);
        for (int i = 0; i < 66; i++) if (Maneuvers.arrow(i) != want[i]) throw new AssertionError("maneuver " + i + " gave " + Maneuvers.arrow(i));
        if (Maneuvers.arrow(66) != 0 || Maneuvers.arrow(-1) != 0) throw new AssertionError("unknown numbers must give no arrow");
        System.out.println("68 checks passed");
    }
}
