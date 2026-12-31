package dev.nudge.app;

import java.io.*;
import java.nio.file.*;
import java.time.LocalDate;
import java.util.*;

/**
 * Three rides with their signs, as the messages the phone app would send. Each ride starts at 8 am and at 5 pm. Speed is made up.
 * Usage: SignRide routes/checked-routes.txt design/real-trip.js <folder>. Writes signs.bin and signs.txt for SignFrames.cpp and signs.py.
 */
public class SignRide {
    static final Map<String, Integer> ARROWS = Map.of("right", Packet.RIGHT, "slight", Packet.SLIGHT_RIGHT, "left", Packet.LEFT, "sharp", Packet.SHARP_LEFT, "end", Packet.DESTINATION);
    // turns by the OSRM demo server, OpenStreetMap data: metres|arrow|road after the turn
    static final String KONNI = "1031|right|Kummannor Road;1138|left|Kuppakkara Road;2675|right|Thannithode Road;6132|slight|Thannithode Road;9260|left|Thannithode Road;"
        + "11950|left|Mundonmoozhi Bridge;23286|left|Chittar Road;25057|sharp|Chittar;25237|slight|Angamoozhy Road;31042|slight|Angamoozhy Road;34099|left|Angamoozhy Road;36953|end|Angamoozhy";
    static final String GAVI = "19764|left|Vandiperiyar Hwy;55876|end|Gavi";

    static String field(String js, String name) {
        var m = java.util.regex.Pattern.compile("(?m)^" + name + ":'([^']*)'").matcher(js);
        if (!m.find()) throw new IllegalStateException(name);
        return m.group(1);
    }

    static double leg(double[] la, double[] lo, int i) { return Math.hypot((lo[i] - lo[i - 1]) * 109840, (la[i] - la[i - 1]) * 111320); }

    static double full(double[] la, double[] lo) {
        double m = 0;
        for (int i = 1; i < la.length; i++) m += leg(la, lo, i);
        return m;
    }

    public static void main(String[] a) throws IOException {
        List<RouteCheck.Road> roads = RouteCheck.read(Files.readString(Path.of(a[0])));
        String js = Files.readString(Path.of(a[1]));
        String[] q = field(js, "road").split(" ");
        double[] la = new double[q.length], lo = new double[q.length], cum = new double[q.length];
        for (int i = 0; i < q.length; i++) {
            String[] c = q[i].split(",");
            lo[i] = 76.5 + Integer.parseInt(c[0]) / 1e5; la[i] = 9.3 + Integer.parseInt(c[1]) / 1e5;
            if (i > 0) cum[i] = cum[i - 1] + Math.hypot((lo[i] - lo[i - 1]) * 109840, (la[i] - la[i - 1]) * 111320);
        }
        StringBuilder town = new StringBuilder();
        for (String t : field(js, "turns").split(";")) {
            String[] c = t.split("\\|");
            town.append(town.length() > 0 ? ";" : "").append(Math.round(cum[Arrays.asList(q).indexOf(c[0])])).append('|').append(c[1]).append('|').append(c[2]);
        }
        String[] names = {"Konni to Angamoozhy", "Angamoozhy to Gavi", "Thiruvalla to Kozhencherry"}, turns = {KONNI, GAVI, town.toString()};
        double[][][] lines = {{roads.get(1).lat, roads.get(1).lng}, {roads.get(0).lat, roads.get(0).lng}, {la, lo}};
        try (DataOutputStream o = new DataOutputStream(new BufferedOutputStream(new FileOutputStream(new File(a[2], "signs.bin"))));
             PrintWriter w = new PrintWriter(new File(a[2], "signs.txt"), "UTF-8")) {
            for (int r = 0; r < 3; r++) for (int start : new int[]{480, 1020}) {
                double[] lat = lines[r][0], lng = lines[r][1];
                RouteCheck.Trip trip = RouteCheck.trip(roads, lat, lng, LocalDate.of(2026, 12, 30), 330);
                String[] t = turns[r].split(";");
                double[] at = new double[t.length];
                double scale = trip.length / Double.parseDouble(t[t.length - 1].split("\\|")[0]);
                for (int i = 0; i < t.length; i++) at[i] = Double.parseDouble(t[i].split("\\|")[0]) * scale;
                int steps = (int) (trip.length / 200), seq = 0;
                double speed = 7;  // metres a second
                StringBuilder shown = new StringBuilder();
                o.writeShort(steps);
                for (int s = 0; s < steps; s++) {
                    double gone = s * 200, toEnd = trip.length - gone, left = toEnd / speed;
                    int i = 0, now = start + (int) (gone / speed / 60);
                    while (i < t.length - 1 && at[i] <= gone) i++;
                    String[] c = t[i].split("\\|"), next = i + 1 < t.length ? t[i + 1].split("\\|") : null;
                    double toTurn = at[i] - gone;
                    double run = 0, want = gone / trip.length * full(lat, lng);
                    int k = 1;
                    while (k < lat.length - 1 && run + leg(lat, lng, k) < want) run += leg(lat, lng, k++);
                    double f = Math.max(0, Math.min(1, (want - run) / Math.max(1e-9, leg(lat, lng, k))));
                    byte[] ahead = RouteMap.ahead(seq++, lat, lng, lat[k - 1] + (lat[k] - lat[k - 1]) * f, lng[k - 1] + (lng[k] - lng[k - 1]) * f, toEnd, toTurn);
                    List<byte[]> out = new ArrayList<>();
                    if (ahead != null) out.add(ahead);
                    out.add(Packet.nav(seq++, Packet.GUIDING, ARROWS.get(c[1]), 0, Math.round(toTurn), Math.round(toEnd), (start + (int) Math.round(trip.length / speed / 60)) % 1440,
                        next == null ? Packet.NONE : ARROWS.get(next[1]), next == null ? 0 : Math.round(at[i + 1] - at[i]), c[2]));
                    out.add(Packet.ride(seq++, false, speed * 3.6));
                    double[] from = new double[t.length - i + 1];
                    String[] road = new String[from.length];
                    road[0] = i == 0 ? "" : Packet.shortRoad(t[i - 1].split("\\|")[2]);
                    for (int j = i; j < t.length; j++) { from[j - i + 1] = at[j] - gone; road[j - i + 1] = j == t.length - 1 ? "" : Packet.shortRoad(t[j].split("\\|")[2]); }
                    int main = RouteMap.mainRoad(from, road, toEnd);
                    out.add(RouteMap.build(seq++, lat, lng, toEnd, main < 0 ? -1 : from[main], main >= 0 && main + 1 < from.length ? from[main + 1] : toEnd));
                    out.add(trip.map(seq++, lat, lng, toEnd, left, now));
                    out.add(Packet.trip(seq++, 0, Math.round(left), now % 1440, main < 0 ? "" : road[main]));
                    byte[] big = trip.alert(seq++, toEnd, left, now, toTurn);
                    if (big != null) { out.add(big); shown.append(shown.length() > 0 ? ";" : "").append(s).append(',').append(new String(big, 6, big[5])); }
                    o.writeByte(out.size());
                    for (byte[] b : out) { o.writeByte(b.length); o.write(b); }
                }
                w.println(names[r] + "|" + start + "|" + steps + "|" + (trip.refused() == null ? "" : trip.refused()) + "|" + trip.words(trip.length / speed, start) + "|" + shown);
            }
        }
    }
}
