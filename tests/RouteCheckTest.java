package dev.nudge.app;

import java.nio.file.*;
import java.time.LocalDate;
import java.util.*;

/** Usage: RouteCheckTest routes/checked-routes.txt design/real-trip.js [file for the iPhone test] */
public class RouteCheckTest {
    static int n = 0;
    static void ok(String what, boolean b) { n++; if (!b) throw new AssertionError(what); }
    static final LocalDate DAY = LocalDate.of(2026, 12, 30);
    static double[] turned(double[] a) { double[] b = new double[a.length]; for (int i = 0; i < a.length; i++) b[i] = a[a.length - 1 - i]; return b; }
    static double[] moved(double[] a, double by) { return Arrays.stream(a).map(v -> v + by).toArray(); }
    static boolean bad(String text) { try { RouteCheck.read(text); return false; } catch (IllegalArgumentException e) { return true; } }
    static double off(double[] sun, double rise, double set) { return Math.max(Math.abs(sun[0] - rise), Math.abs(sun[1] - set)); }
    static String words(byte[] b) { return b == null ? "" : new String(b, 6, b[5]) + "/" + new String(b, 7 + b[5], b[6 + b[5]]); }
    static String hex(byte[] b) { if (b == null) return "-"; StringBuilder s = new StringBuilder(); for (byte x : b) s.append(String.format("%02x", x)); return s.toString(); }

    /** All the big signs of one ride at 25 km/h, in order. */
    static List<String> ride(RouteCheck.Trip t, int start) {
        List<String> out = new ArrayList<>();
        for (double gone = 0; gone < t.length; gone += 50) {
            String w = words(t.alert(0, t.length - gone, (t.length - gone) / 7, start + (int) (gone / 7 / 60), 500));
            if (!w.isEmpty()) out.add(w);
        }
        return out;
    }

    static void sane(byte[] b, byte[] map) {
        ok("header", b[0] == 1 && b[1] == 7 && b[3] >= 0 && b[3] <= 6 && b.length == 4 + 3 * b[3]);
        for (int i = 0; i < b[3]; i++) {
            int k = b[4 + 3 * i], x = b[5 + 3 * i] & 255, y = b[6 + 3 * i] & 255;
            ok("kind", k == 3 || k >= 8 && k <= 18);
            ok("inside the map " + x + "," + y, x >= 25 && x <= 215 && y >= 77 && y <= 247);
            for (int j = 0; j < i; j++) ok("signs do not touch", Math.hypot(x - (b[5 + 3 * j] & 255), y - (b[6 + 3 * j] & 255)) > 30);
            double near = 1e9;  // the sign sits on the line that build() draws
            for (int j = 1; j < map[5]; j++) {
                double ax = map[8 + 2 * j] & 255, ay = map[9 + 2 * j] & 255, dx = (map[10 + 2 * j] & 255) - ax, dy = (map[11 + 2 * j] & 255) - ay, l = dx * dx + dy * dy;
                double t = l > 0 ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / l)) : 0;
                near = Math.min(near, Math.hypot(x - ax - dx * t, y - ay - dy * t));
            }
            ok("on the route " + near, near < 12);
        }
    }

    public static void main(String[] a) throws Exception {
        String file = Files.readString(Path.of(a[0]));
        List<RouteCheck.Road> roads = RouteCheck.read(file);
        ok("three roads", roads.size() == 3 && RouteCheck.read(file.replace("\n", "\r\n")).size() == 3);
        for (RouteCheck.Road r : roads) {
            double len = 0;
            for (int i = 1; i < r.lat.length; i++) len += Math.hypot((r.lng[i] - r.lng[i - 1]) * 109840, (r.lat[i] - r.lat[i - 1]) * 111320);
            ok("length matches the line: " + r.name, Math.abs(len / 1000 / r.km - 1) < 0.04);
            for (RouteCheck.Sign s : r.signs) {
                ok("known label: " + s.words, List.of("Official", "Reported", "Calculated", "From map data").stream().anyMatch(s.label::startsWith));
                ok("a source: " + s.words, !(s.label.startsWith("Official") || s.label.startsWith("Reported")) || s.link.startsWith("https://"));
                ok("inside the road: " + s.words, s.to <= r.km);
                ok("never promises", !(s.words.toLowerCase() + " ").matches(".*\\b(safe|open)\\b.*"));
            }
        }
        RouteCheck.Road gavi = roads.get(0), konni = roads.get(1), pampa = roads.get(2);

        RouteCheck.Trip t = RouteCheck.trip(roads, gavi.lat, gavi.lng, DAY, 330);
        ok("Gavi asks first", "No two-wheelers".equals(t.refused()));
        ok("a few words " + t.words(7200, 480), t.words(7200, 480).equals("No two-wheelers · Elephants · Landslide · Broken road · Long climb"));
        List<String> w = ride(t, 480);
        ok("in riding order " + w, w.toString().startsWith("[No two-wheelers/") && w.indexOf("Landslide/1 km ahead") > 0 && w.size() == 6);
        ok("back from Gavi asks too", RouteCheck.trip(roads, turned(gavi.lat), turned(gavi.lng), DAY, 330).refused() != null);

        t = RouteCheck.trip(roads, konni.lat, konni.lng, DAY, 330);
        ok("Konni does not ask", t.refused() == null);
        ok("the leopard has its own picture", t.signs.stream().filter(x -> x.words.equals("Leopard")).allMatch(x -> x.kind() == Packet.LEOPARD) && t.signs.stream().anyMatch(x -> x.kind() == Packet.LEOPARD));
        w = ride(t, 8 * 60);
        ok("no night sign in the morning " + w, w.stream().noneMatch(s -> s.contains("night") || s.contains("Dark")) && w.contains("Elephants/1 km ahead"));
        w = ride(RouteCheck.trip(roads, konni.lat, konni.lng, DAY, 330), 14 * 60);
        ok("too late " + w, w.contains("No night ride/Off by 3:00 pm"));
        w = ride(RouteCheck.trip(roads, konni.lat, konni.lng, DAY, 330), 17 * 60 + 15);
        ok("one night sign is enough " + w, w.contains("No night ride/Off by 3:00 pm") && w.stream().noneMatch(s -> s.startsWith("Dark")));
        ok("before sunrise", ride(RouteCheck.trip(roads, konni.lat, konni.lng, DAY, 330), 300).contains("No night ride/Off by 3:00 pm"));
        ok("pilgrims in season only", t.words(100, 480).contains("Pilgrim") && !RouteCheck.trip(roads, konni.lat, konni.lng, LocalDate.of(2027, 1, 21), 330).words(100, 480).contains("Pilgrim"));
        ok("20 m to the side still matches", !RouteCheck.trip(roads, moved(konni.lat, 0.00018), konni.lng, DAY, 330).signs.isEmpty());
        ok("300 m to the side does not", RouteCheck.trip(roads, moved(pampa.lat, 0.0027), pampa.lng, DAY, 330).signs.isEmpty());
        t = RouteCheck.trip(roads, konni.lat, konni.lng, DAY, 330);
        ok("a close turn comes first", t.alert(0, t.length, 5000, 900, 149) == null && t.alert(0, t.length, 5000, 900, 150) != null);

        // the trip in the previews shares only its last part with a checked road
        var m = java.util.regex.Pattern.compile("(?m)^road:'([^']*)'").matcher(Files.readString(Path.of(a[1])));
        ok("trip", m.find());
        String[] q = m.group(1).split(" ");
        double[] la = new double[q.length], lo = new double[q.length];
        for (int i = 0; i < q.length; i++) { String[] c = q[i].split(","); lo[i] = 76.5 + Integer.parseInt(c[0]) / 1e5; la[i] = 9.3 + Integer.parseInt(c[1]) / 1e5; }
        t = RouteCheck.trip(roads, la, lo, DAY, 330);
        ok("TK Road", t.refused() == null && t.words(2500, 540).equals("Fast traffic"));
        w = ride(t, 17 * 60 + 50);
        ok("dark on the way " + w, w.get(0).equals("Dark 6:13 pm/On the way") && w.stream().filter(s -> s.startsWith("Dark")).count() == 1);

        // a road that only crosses a checked road has no signs
        int mid = konni.lat.length / 2;
        double[] cla = new double[41], clo = new double[41];
        double ang = Math.atan2(konni.lng[mid + 1] - konni.lng[mid], konni.lat[mid + 1] - konni.lat[mid]) + Math.PI / 2;
        for (int i = 0; i < 41; i++) { cla[i] = konni.lat[mid] + (i - 20) * 0.002 * Math.cos(ang); clo[i] = konni.lng[mid] + (i - 20) * 0.002 * Math.sin(ang); }
        ok("crossing", RouteCheck.trip(roads, cla, clo, DAY, 330).signs.isEmpty());
        t = RouteCheck.trip(roads, new double[0], new double[0], DAY, 330);
        ok("no trip", t.words(-1, 500).isEmpty() && t.map(0, new double[0], new double[0], 0, -1, 500) == null && t.alert(0, 0, -1, 500, 900) == null);

        Random r = new Random(5);
        for (int i = 0; i < 1500; i++) {  // any part of a checked road, both ways, at any time
            RouteCheck.Road x = roads.get(r.nextInt(3));
            int from = r.nextInt(x.lat.length - 1), to = from + 1 + r.nextInt(x.lat.length - from - 1);
            double[] pa = Arrays.copyOfRange(x.lat, from, to + 1), po = Arrays.copyOfRange(x.lng, from, to + 1);
            if (r.nextBoolean()) { pa = turned(pa); po = turned(po); }
            t = RouteCheck.trip(roads, pa, po, DAY.plusDays(r.nextInt(500)), 330);
            double toEnd = t.length * r.nextDouble();
            byte[] map = RouteMap.build(0, pa, po, toEnd, -1, 0), s = t.map(0, pa, po, toEnd, toEnd / 7 - 1, r.nextInt(1440));
            ok("a map for both or neither", (map == null) == (s == null));
            if (s != null) sane(s, map);
        }

        ok("equator, equinox", off(RouteCheck.sun(0, 0, LocalDate.of(2026, 3, 20), 0), 6 * 60 + 4, 18 * 60 + 11) < 3);
        ok("Greenwich, midsummer", off(RouteCheck.sun(51.48, 0, LocalDate.of(2026, 6, 21), 60), 4 * 60 + 43, 21 * 60 + 21) < 4);
        ok("no sunset in the far north", RouteCheck.sun(70, 20, LocalDate.of(2026, 6, 21), 120) == null);
        ok("clock", RouteCheck.clock(0).equals("12:00 am") && RouteCheck.clock(720).equals("12:00 pm") && RouteCheck.clock(1439.6).equals("12:00 am") && RouteCheck.clock(785).equals("1:05 pm"));

        String good = "route A\nchecked 2026-01-01\nkm 1\nline 9,76 9.01,76\n";
        ok("small file", RouteCheck.read("# note\n\n" + good + "sign 0-1 | night | A | Official | -").size() == 1);
        for (String wrong : new String[]{good + "sign 5-2 | night | A | Official | -", good + "sign 1 | night | A | b", good + "hello there", good + "sign 1 | ghost | A | b | -", good + "word", "km 5",
            good.replace("km 1\n", ""), good + "sign 1 | night | A | | -", good + "sign 1 | night | 123456789012345678901 | b | -", good.replace("9.01,76", "9.01"), good + "sign 1 | busy | A | b | - | 2026-01-01"})
            ok("refuses: " + wrong, bad(wrong));
        System.out.println(n + " checks passed");
        if (a.length < 3) return;
        StringBuilder all = new StringBuilder();  // the iPhone test compares its own signs with these
        for (RouteCheck.Road x : roads) for (int back = 0; back < 2; back++) for (int start = 300; start < 1200; start += 180) {
            double[] pa = back == 1 ? turned(x.lat) : x.lat, po = back == 1 ? turned(x.lng) : x.lng;
            t = RouteCheck.trip(roads, pa, po, DAY, 330);
            all.append(t.words(t.length / 7, start)).append('\n');
            for (int i = 0; i < 40; i++) {
                double toEnd = t.length * (1 - i / 40.0);
                int now = start + (int) (i / 40.0 * t.length / 7 / 60);
                all.append(hex(t.map(0, pa, po, toEnd, toEnd / 7, now))).append(' ').append(hex(t.alert(0, toEnd, toEnd / 7, now, 500))).append('\n');
            }
        }
        Files.writeString(Path.of(a[2]), all);
    }
}
