package dev.nudge.app;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

/** Builds the messages described in docs/PROTOCOL.md. Plain Java, so it can be tested without a phone. */
public final class Packet {
    private Packet() {}

    public static final int STOPPED = 0, GUIDING = 1, REROUTING = 2, NO_GPS = 3, ARRIVED = 4;
    public static final int NONE = 0, STRAIGHT = 1, LEFT = 2, RIGHT = 3, SLIGHT_LEFT = 4, SLIGHT_RIGHT = 5,
            SHARP_LEFT = 6, SHARP_RIGHT = 7, UTURN_RIGHT = 8, UTURN_LEFT = 9, ROUNDABOUT = 10, DESTINATION = 11;
    public static final int SERVICE_ROAD = 1, FLYOVER = 2, SLOW = 3, NEW_ROUTE = 4, CALL = 5, PHONE_BATTERY = 6, CALL_OUT = 7,
        ANIMALS = 8, NO_ENTRY = 9, NIGHT = 10, ROCKS = 11, ROUGH = 12, BENDS = 13, CLIMB = 14, FOOD = 15, FUEL = 16, VIEW = 17, LEOPARD = 18;
    public static final int NO_TIME = 0xFFFF;

    public static byte[] nav(int seq, int state, int arrow, int exit, long toTurn, long toEnd,
                             int arrivalMinute, int nextArrow, long nextGap, String road) {
        byte[] r = ascii(road, 40);
        ByteBuffer b = ByteBuffer.allocate(20 + r.length).order(ByteOrder.LITTLE_ENDIAN);
        b.put((byte) 1).put((byte) 1).put((byte) seq).put((byte) state).put((byte) arrow);
        b.put((byte) clamp(exit, 255)).putInt((int) clamp(toTurn, Integer.MAX_VALUE)).putInt((int) clamp(toEnd, Integer.MAX_VALUE));
        b.putShort((short) arrivalMinute).put((byte) nextArrow).putShort((short) clamp(nextGap, 65535));
        b.put((byte) r.length).put(r);
        return b.array();
    }

    public static byte[] alert(int seq, int kind, int seconds, String line1, String line2) {
        byte[] a = ascii(line1, 20), c = ascii(line2, 20);
        ByteBuffer b = ByteBuffer.allocate(7 + a.length + c.length);
        b.put((byte) 1).put((byte) 2).put((byte) seq).put((byte) kind).put((byte) Math.max(1, clamp(seconds, 20)));
        b.put((byte) a.length).put(a).put((byte) c.length).put(c);
        return b.array();
    }

    /** speed in km/h, or a negative number if it is not known */
    public static byte[] ride(int seq, boolean bicycle, double speed) {
        return new byte[]{1, 4, (byte) seq, (byte) (bicycle ? 1 : 0), (byte) (speed < 0 || speed > 250 ? 255 : Math.round(speed))};
    }

    /** traffic: 0 unknown, 1 heavy, 2 medium, 3 light, the same numbers Google uses. nowMinute: minutes after local midnight */
    public static byte[] trip(int seq, int traffic, long secondsLeft, int nowMinute, String road) {
        byte[] r = ascii(road, 20);
        int minutes = (int) clamp((Math.max(0, secondsLeft) + 30) / 60, 65535);
        ByteBuffer b = ByteBuffer.allocate(9 + r.length).order(ByteOrder.LITTLE_ENDIAN);
        b.put((byte) 1).put((byte) 5).put((byte) seq).put((byte) (traffic >= 1 && traffic <= 3 ? traffic : 0));
        b.putShort((short) minutes).putShort((short) clamp(nowMinute, 1439)).put((byte) r.length).put(r);
        return b.array();
    }

    /** A road name short enough for the map: "Station Road" becomes "Station Rd". Long names lose their last words. */
    public static String shortRoad(String s) {
        StringBuilder b = new StringBuilder();
        for (String w : new String(ascii(s, 200), StandardCharsets.US_ASCII).split(" ")) {
            String t = switch (w) {
                case "Road" -> "Rd"; case "Street" -> "St"; case "Avenue" -> "Ave"; case "Highway" -> "Hwy";
                case "Expressway" -> "Expy"; case "Junction" -> "Jn"; default -> w;
            };
            if (b.length() + t.length() + (b.length() > 0 ? 1 : 0) > 20) return b.length() > 0 ? b.toString() : t.substring(0, 20);
            if (b.length() > 0) b.append(' ');
            b.append(t);
        }
        return b.toString();
    }

    public static final int PIECES = 215;  // of the lock screen picture
    public static final int SHOW = 1, LIGHT = 2, OFF = 3, RESET = 4, KEEP = 5;

    /** The dial's screens in order: 0 next turn, 1 map, 2 trip, 3 speed, 4 compass. */
    public static byte[] settings(int seq, int[] screens, boolean pressIsNext, boolean lockScreen, boolean dark) {
        byte[] b = new byte[11];
        b[0] = 1; b[1] = 9; b[2] = (byte) seq; b[3] = (byte) screens.length;
        for (int i = 0; i < screens.length; i++) b[4 + i] = (byte) screens[i];
        b[9] = (byte) (pressIsNext ? 1 : 0);
        b[10] = (byte) ((lockScreen ? 1 : 0) | (dark ? 2 : 0));
        return b;
    }

    /** One piece of the lock screen picture, 0 to 214. */
    public static byte[] piece(int seq, byte[] picture, int i) {
        int n = Math.min(56, picture.length - i * 56);
        byte[] b = new byte[4 + n];
        b[0] = 1; b[1] = 10; b[2] = (byte) seq; b[3] = (byte) i;
        System.arraycopy(picture, i * 56, b, 4, n);
        return b;
    }

    public static byte[] action(int seq, int what, int value) { return new byte[]{1, 11, (byte) seq, (byte) what, (byte) value}; }

    /** The name of this Nudge, 1 to 12 letters. Null if nothing is left of it. */
    public static byte[] name(int seq, String name) {
        byte[] n = ascii(name, 12);
        if (n.length == 0) return null;
        return ByteBuffer.allocate(4 + n.length).put((byte) 1).put((byte) 13).put((byte) seq).put((byte) n.length).put(n).array();
    }

    /** Where the destination is, straight across. heading and the result of bearing(): degrees, clockwise from north */
    public static byte[] pointer(int seq, double bearing, double heading, double metres) {
        return ByteBuffer.allocate(8).order(ByteOrder.LITTLE_ENDIAN).put((byte) 1).put((byte) 12).put((byte) seq)
            .put((byte) Math.floorMod((int) Math.floor((bearing - heading) * 256 / 360 + 0.5), 256)).putInt((int) clamp((long) (metres + 0.5), Integer.MAX_VALUE)).array();
    }

    private static long clamp(long v, long max) { return Math.max(0, Math.min(max, v)); }

    /** The device font has English letters only: accents are dropped, other scripts are left out. */
    static byte[] ascii(String s, int max) {
        if (s == null) return new byte[0];
        String t = Normalizer.normalize(s, Normalizer.Form.NFKD).replaceAll("[^\\x20-\\x7E]", "").replaceAll(" +", " ").trim();
        if (t.length() > max) t = t.substring(0, max).trim();
        return t.getBytes(StandardCharsets.US_ASCII);
    }
}
