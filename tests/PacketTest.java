import dev.nudge.app.Packet;
import java.util.Arrays;

/** Run: javac -d out <Packet.java> PacketTest.java && java -cp out PacketTest */
public class PacketTest {
    static int n = 0;
    static void eq(String what, Object a, Object b) { n++; if (!a.equals(b)) throw new AssertionError(what + ": got " + a + ", wanted " + b); }
    static String hex(byte[] b) { StringBuilder s = new StringBuilder(); for (byte x : b) s.append(String.format("%02x", x)); return s.toString(); }
    public static void main(String[] a) {
        eq("known message", hex(Packet.nav(7, Packet.GUIDING, Packet.RIGHT, 0, 420, 3800, 18 * 60 + 42, Packet.LEFT, 80, "Station Road")),
            "010107010300" + "a4010000" + "d80e0000" + "6204" + "02" + "5000" + "0c" + "53746174696f6e20526f6164");
        eq("ride", hex(Packet.ride(9, true, 13.6)), "010409010e");
        eq("ride, speed unknown", hex(Packet.ride(9, false, -1)), "01040900ff");
        eq("trip", hex(Packet.trip(3, 3, 24 * 60, 609, "Ring Rd")), "010503031800610207" + "52696e67205264");
        eq("trip, nothing known", hex(Packet.trip(3, 9, -5, 5000, null)), "0105030000009f0500");
        eq("longest trip", Packet.trip(0, 1, 1L << 40, 0, "x".repeat(200)).length, 29);
        eq("short road", Packet.shortRoad("Station  Road"), "Station Rd");
        eq("long road", Packet.shortRoad("Sahodaran Ayyappan Road"), "Sahodaran Ayyappan");
        eq("one long word", Packet.shortRoad("x".repeat(30)), "x".repeat(20));
        eq("no road", Packet.shortRoad(null), "");
        eq("alert", hex(Packet.alert(1, Packet.CALL, 6, "Anna", "Calling")), "010201050604" + "416e6e61" + "07" + "43616c6c696e67");
        String l = "x".repeat(200);
        eq("longest guidance", Packet.nav(0, 1, 1, 1, 1, 1, 1, 1, 1, l).length, 60);
        eq("longest alert", Packet.alert(0, 1, 5, l, l).length, 47);
        eq("null road", Packet.nav(0, 1, 1, 0, 1, 1, 0, 0, 0, null).length, 20);
        eq("Hindi only", (int) Packet.nav(0, 1, 1, 0, 1, 1, 0, 0, 0, "\u0938\u0921\u093c\u0915")[19], 0);
        eq("mixed scripts", new String(Arrays.copyOfRange(Packet.nav(0, 1, 1, 0, 1, 1, 0, 0, 0, "MG Road \u0938\u0921\u0915"), 20, 27)), "MG Road");
        eq("negative distance", hex(Packet.nav(0, 1, 1, 0, -5, -5, 0, 0, 0, "")).substring(12, 28), "0000000000000000");
        eq("unknown arrival", hex(Packet.nav(0, 1, 1, 0, 0, 0, Packet.NO_TIME, 0, 99999, "")).substring(28, 38), "ffff00ffff");
        eq("counter wraps", hex(Packet.nav(256, 1, 1, 0, 0, 0, 0, 0, 0, "")).substring(4, 6), "00");
        eq("alert seconds", (int) Packet.alert(0, 1, 99, "", "")[4], 20);
        eq("settings", hex(Packet.settings(5, new int[]{0, 3, 4, 1}, true, true, true)), "0109050400030401000103");
        eq("reset", hex(Packet.action(2, Packet.RESET, 0)), "010b020400");
        eq("name", hex(Packet.name(4, " Red bike ")), "010d0408" + "5265642062696b65");
        eq("long name", Packet.name(0, "x".repeat(40)).length, 16);
        eq("no name", Packet.name(0, " \u0938 ") == null, true);
        eq("action", hex(Packet.action(2, Packet.LIGHT, 3)), "010b020203");
        eq("pointer", hex(Packet.pointer(6, 95, 50, 300)), "010c06202c010000");
        eq("pointer behind and left", hex(Packet.pointer(6, 10, 260, 0.4)), "010c064e00000000");
        eq("pointer almost ahead", hex(Packet.pointer(6, 359.9, 0, 1)), "010c060001000000");
        byte[] pic = new byte[12000]; for (int i = 0; i < pic.length; i++) pic[i] = (byte) (i * 7);
        java.io.ByteArrayOutputStream all = new java.io.ByteArrayOutputStream();
        for (int i = 0; i < Packet.PIECES; i++) { byte[] p = Packet.piece(i, pic, i); eq("piece", p.length <= 64 && (p[3] & 255) == i, true); all.write(p, 4, p.length - 4); }
        eq("whole picture", Arrays.equals(all.toByteArray(), pic), true);
        System.out.println(n + " checks passed");
    }
}
