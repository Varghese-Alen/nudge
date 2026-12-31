import dev.nudge.app.RouteMap;
import java.util.Random;

public class RouteMapTest {
    static int n = 0, roads = 0;
    static void ok(String what, boolean b) { n++; if (!b) throw new AssertionError(what); }
    static int u(byte b) { return b & 255; }
    static final double M = 1 / 111320.0;

    /** A made-up route: north, then east, then north, with small wiggles. Metres are turned into degrees near 10 N. */
    static double[][] town() {
        double[] x = new double[201], y = new double[201];
        for (int i = 1; i <= 200; i++) {
            double a = i <= 60 ? 0.15 * Math.sin(i / 6.0) : i <= 110 ? 1.45 + 0.2 * Math.sin(i / 7.0) : i <= 160 ? 0.25 * Math.sin(i / 8.0) : -1.2 + 0.1 * Math.sin(i / 5.0);
            x[i] = x[i - 1] + 10 * Math.sin(a); y[i] = y[i - 1] + 10 * Math.cos(a);
        }
        double end = 10 + y[200] * M, k = Math.cos(Math.toRadians(end));
        double[] la = new double[201], lo = new double[201];
        for (int i = 0; i <= 200; i++) { la[i] = 10 + y[i] * M; lo[i] = 76 + x[i] * M / k; }
        return new double[][]{la, lo};
    }

    static void sane(byte[] b) {
        ok("header", b[0] == 1 && b[1] == 3);
        int c = u(b[5]);
        ok("size", c >= 2 && c <= 26 && b.length == 10 + 2 * c && b.length <= 64 && u(b[4]) < c);
        for (int i = 0; i < c; i++) ok("inside the screen", u(b[10 + 2 * i]) >= 26 && u(b[10 + 2 * i]) <= 214 && u(b[11 + 2 * i]) >= 78 && u(b[11 + 2 * i]) <= 246);
    }

    static void saneRoad(byte[] b) {
        ok("road header", b[0] == 1 && b[1] == 6 && (b[3] == 0 || b[3] == 1));
        int c = u(b[4]);
        ok("road size", c >= 2 && c <= 28 && b.length == 5 + 2 * c && u(b[5]) == 128 && u(b[6]) == 208);
        for (int i = 0; i < c; i++) ok("road inside its part of the screen", u(b[6 + 2 * i]) <= 243);
    }

    public static void main(String[] a) {
        double[][] t = town();
        byte[] b = RouteMap.build(1, t[0], t[1], 1800, 400, 900);
        sane(b);
        int marks = u(b[6]) | u(b[7]) << 8 | u(b[8]) << 16 | (b[9] & 127) << 24;
        ok("three places for the name", Integer.bitCount(marks) == 3);
        ok("you come first", u(b[4]) == 0);
        ok("the destination is last", (b[9] & 128) != 0);
        ok("the road ahead goes up", u(b[13]) < u(b[11]));
        ok("the name points at the road going right", u(b[10 + 2 * Integer.numberOfTrailingZeros(marks)]) > u(b[10]));
        ok("no name, no marks", (RouteMap.build(1, t[0], t[1], 1800, -1, 1800)[6] & 255) == 0);

        // straight east: north must point left (three quarters of a turn), and the line must go straight up
        double[] la = {10, 10}, lo = {76, 76.02};
        b = RouteMap.build(1, la, lo, 1500, 0, 1500);
        sane(b);
        ok("north is on the left when facing east", u(b[3]) == 192);
        for (int i = 1; i < u(b[5]); i++) ok("straight road stays straight", Math.abs(u(b[10 + 2 * i]) - u(b[10])) <= 1);
        // 5 degrees off east must not turn the map
        ok("small bends do not turn the map", u(RouteMap.build(1, new double[]{10, 10.0017}, lo, 1500, 0, 1500)[3]) == 192);

        double[] from = {0, 400, 1900, 2000};
        ok("longest road", RouteMap.mainRoad(from, new String[]{"A", "B", "C", "D"}, 2300) == 1);
        ok("longest road without a name is skipped", RouteMap.mainRoad(from, new String[]{"A", "", "C", "D"}, 2300) == 0);
        ok("no names", RouteMap.mainRoad(from, new String[]{"", null, "", ""}, 2300) == -1);
        ok("no route", RouteMap.build(1, new double[]{10}, new double[]{76}, 5, -1, 0) == null);
        ok("same point twice", RouteMap.build(1, new double[]{10, 10}, new double[]{76, 76}, 5, -1, 0) == null);

        // the road ahead: 300 m before the turn to the east
        b = RouteMap.ahead(2, t[0], t[1], t[0][30], t[1][30], 1700, 300);
        saneRoad(b);
        ok("you are at the bottom middle", u(b[5]) == 128 && u(b[6]) == 208);
        ok("the road goes up first", u(b[8]) < u(b[6]));
        ok("then it leaves on the right", u(b[b.length - 2]) == 255 && b[3] == 0);
        b = RouteMap.ahead(2, t[0], t[1], t[0][195], t[1][195], 50, 50);
        saneRoad(b);
        ok("the end is in view", b[3] == 1);
        ok("30 m beside the road still works", RouteMap.ahead(2, la, lo, 10 + 30 * M, 76.01, 1000, 500) != null);
        ok("80 m away does not", RouteMap.ahead(2, la, lo, 10 + 80 * M, 76.01, 1000, 500) == null);
        // out and back on the same road: the distance left decides which way is up
        double[] ba = {10, 10.01, 10}, bo = {76, 76, 76};
        b = RouteMap.ahead(2, ba, bo, 10.005, 76, 1670, 600);
        ok("on the way out you see the road to the far end", u(b[8]) < 208 && b[3] == 0);
        b = RouteMap.ahead(2, ba, bo, 10.002, 76, 223, 223);
        saneRoad(b);
        ok("on the way back you see the end", b[3] == 1);
        b = RouteMap.build(1, ba, bo, 1670, -1, 0);
        int top = 255;
        for (int i = 0; i < u(b[5]); i++) top = Math.min(top, u(b[11 + 2 * i]));
        ok("the trip map keeps a U-turn on the same road", u(b[5]) >= 3 && top == 78);
        // your exact place must win over a distance left that is 120 m wrong
        byte[] x1 = RouteMap.ahead(2, t[0], t[1], t[0][30], t[1][30], 1700, 300), x2 = RouteMap.ahead(2, t[0], t[1], t[0][30], t[1][30], 1820, 300);
        ok("a wrong distance left does not move you", java.util.Arrays.equals(x1, x2));
        ok("no route ahead", RouteMap.ahead(2, new double[]{10}, new double[]{76}, 10, 76, 5, 5) == null);
        ok("same point twice, ahead", RouteMap.ahead(2, new double[]{10, 10}, new double[]{76, 76}, 10, 76, 5, 5) == null);
        ok("no place known", RouteMap.ahead(2, la, lo, Double.NaN, 76, 5, 5) == null);

        Random r = new Random(1);
        for (int j = 0; j < 3000; j++) {  // any route must give a valid message
            int c = 2 + r.nextInt(400);
            double[] p = new double[c], q = new double[c];
            double h = 0, y = r.nextDouble() * 120 - 60, x = r.nextDouble() * 300 - 150, step = Math.pow(10, r.nextDouble() * 3) * M;
            for (int i = 0; i < c; i++) { h += r.nextGaussian() * r.nextDouble(); y += Math.cos(h) * step; x += Math.sin(h) * step; p[i] = y; q[i] = x; }
            double d1 = r.nextDouble() * 900;
            b = RouteMap.build(j, p, q, r.nextDouble() * 50000 - 100, d1 - 100, d1 + r.nextDouble() * 9000);
            if (b != null) sane(b);
            int w = r.nextInt(c);
            b = RouteMap.ahead(j, p, q, p[w] + r.nextGaussian() * 20 * M, q[w], r.nextDouble() * 50000 - 100, r.nextDouble() * 3000);
            if (b != null) { saneRoad(b); roads++; }
        }
        ok("most random places give a road", roads > 2500);
        System.out.println(n + " checks passed");
        if (a.length > 0) {
            for (byte v : RouteMap.build(1, t[0], t[1], Double.parseDouble(a[0]), 400, 900)) System.out.printf("0x%02x,", v);
            System.out.println();
            for (byte v : RouteMap.ahead(2, t[0], t[1], t[0][30], t[1][30], 1700, 300)) System.out.printf("0x%02x,", v);
        }
    }
}
