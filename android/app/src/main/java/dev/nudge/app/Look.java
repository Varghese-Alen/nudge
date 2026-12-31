package dev.nudge.app;

/** The dial's order and the one-colour lock screen picture. Plain Java, so it can be tested without a phone. Must match Look.swift. */
public final class Look {
    private Look() {}
    public static final int NEXT = 0, MAP = 1, TRIP = 2, SPEED = 3, COMPASS = 4, W = 240, H = 400;
    private static final int[][] ANGLES = {{}, {0}, {-30, 30}, {-60, 0, 60}, {-60, -30, 30, 60}, {-60, -30, 0, 30, 60}};
    private static final int[] SHADES = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5};

    /** Degrees from the top for each screen, spread evenly by how many there are. */
    public static int[] angles(int count) { return ANGLES[count].clone(); }

    /** The saved order, or the usual one if it makes no sense: the next turn first, nothing twice. */
    public static int[] dial(String saved) {
        try {
            String[] s = saved.split(",");
            int[] d = new int[s.length];
            int seen = 0;
            for (int i = 0; i < s.length; i++) {
                d[i] = Integer.parseInt(s[i]);
                if (d[i] < 0 || d[i] > COMPASS || (seen >> d[i] & 1) == 1) throw new IllegalArgumentException();
                seen |= 1 << d[i];
            }
            if (d[0] == NEXT) return d;
        } catch (RuntimeException e) { /* the usual one */ }
        return new int[]{NEXT, MAP, TRIP};
    }

    /** From colours (ARGB, 240 x 400) to one-colour dots, 12,000 bytes. In the emoji part the shades become fine dots. */
    public static byte[] dots(int[] argb, int emojiBottom) {
        byte[] out = new byte[W * H / 8];
        for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
            int c = argb[y * W + x];
            if ((c >>> 24) < 128) continue;
            double light = ((c >> 16 & 255) * .3 + (c >> 8 & 255) * .59 + (c & 255) * .11) / 255;
            boolean on = y < emojiBottom ? (light - .2) * 1.35 > (SHADES[(y & 3) * 4 + (x & 3)] + .5) / 16 : light > .43;
            if (on) out[(y * W + x) >> 3] |= (byte) (0x80 >> (x & 7));
        }
        return out;
    }

    public static int crc(byte[] d) {
        java.util.zip.CRC32 c = new java.util.zip.CRC32();
        c.update(d);
        return (int) c.getValue();
    }

    /** Straight-line metres and the bearing in degrees, clockwise from north. */
    public static double[] toward(double lat, double lng, double toLat, double toLng) {
        double a = Math.toRadians(lat), b = Math.toRadians(toLat), dl = Math.toRadians(toLng - lng);
        double h = Math.pow(Math.sin((b - a) / 2), 2) + Math.cos(a) * Math.cos(b) * Math.pow(Math.sin(dl / 2), 2);
        double angle = Math.toDegrees(Math.atan2(Math.sin(dl) * Math.cos(b), Math.cos(a) * Math.sin(b) - Math.sin(a) * Math.cos(b) * Math.cos(dl)));
        return new double[]{2 * 6371000 * Math.asin(Math.min(1, Math.sqrt(h))), (angle + 360) % 360};
    }
}
