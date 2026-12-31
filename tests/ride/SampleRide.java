import dev.nudge.app.Packet;
import dev.nudge.app.RouteMap;
import java.io.*;
import java.util.*;

/**
 * A ride from Thiruvalla to Kozhencherry, as the messages the phone app would send. Roads and turns come from
 * design/real-trip.js (OpenStreetMap). Speed, times and traffic are made up. Used by the virtual test in design/virtual-test.html.
 * Usage: SampleRide <folder> <real-trip.js>. Output, for each step: number of messages, then for each one its length and its bytes.
 * Steps are 10 metres near the start and the end, and 100 metres on the long road between.
 */
public class SampleRide {
    record Leg(int metres, int arrow, String road) {}
    static final Map<String, Integer> ARROWS = Map.of("right", Packet.RIGHT, "slight", Packet.SLIGHT_RIGHT, "left", Packet.LEFT, "end", Packet.DESTINATION);

    static String field(String js, String name) {
        var m = java.util.regex.Pattern.compile("(?m)^" + name + ":'([^']*)'").matcher(js);
        if (!m.find()) throw new IllegalStateException(name);
        return m.group(1);
    }

    public static void main(String[] a) throws IOException {
        String js = java.nio.file.Files.readString(java.nio.file.Path.of(a[1]));
        String[] road = field(js, "road").split(" ");
        double[] vx = new double[road.length], vy = new double[road.length], cum = new double[road.length];
        for (int i = 0; i < road.length; i++) {
            String[] q = road[i].split(",");
            vx[i] = Integer.parseInt(q[0]) * 1.0984;
            vy[i] = Integer.parseInt(q[1]) * 1.1132;
            if (i > 0) cum[i] = cum[i - 1] + Math.hypot(vx[i] - vx[i - 1], vy[i] - vy[i - 1]);
        }
        List<Leg> legs = new ArrayList<>();
        int total = 0;
        for (String t : field(js, "turns").split(";")) {
            String[] q = t.split("\\|");
            int at = (int) Math.round(cum[Arrays.asList(road).indexOf(q[0])] / 10) * 10;
            legs.add(new Leg(at - total, ARROWS.get(q[1]), q[2]));
            total = at;
        }
        final Leg[] LEGS = legs.toArray(new Leg[0]);
        double[] lat = new double[total / 10 + 1], lng = new double[lat.length];
        for (int n = 0, i = 1; n < lat.length; n++) {
            while (i < road.length - 1 && cum[i] < n * 10) i++;
            double f = Math.min(1, (n * 10 - cum[i - 1]) / (cum[i] - cum[i - 1]));
            lat[n] = 9.3 + (vy[i - 1] + (vy[i] - vy[i - 1]) * f) / 111320;
            lng[n] = 76.5 + (vx[i - 1] + (vx[i] - vx[i - 1]) * f) / 109840;
        }
        List<Integer> steps = new ArrayList<>();
        for (int g = 0; g < total; g += g < 700 || g >= total - 1000 ? 10 : 100) steps.add(g);
        try (PrintWriter w = new PrintWriter(new File(a[0], "steps.txt"))) { w.print(steps.toString().replaceAll("[\\[\\] ]", "")); }
        for (boolean bicycle : new boolean[]{false, true}) {
            double speed = bicycle ? 5 : 10;  // metres a second
            try (DataOutputStream o = new DataOutputStream(new FileOutputStream(new File(a[0], bicycle ? "bicycle.bin" : "motor.bin")))) {
                int seq = 0;
                for (int s = 0; s < steps.size(); s++) {
                    int gone = steps.get(s), i = 0, end = LEGS[0].metres;
                    while (gone >= end) end += LEGS[++i].metres;
                    int toTurn = end - gone, toEnd = total - gone, clock = 18 * 60 + 33 + (int) (gone / speed / 60);
                    Leg now = LEGS[i], next = i + 1 < LEGS.length ? LEGS[i + 1] : null;
                    List<byte[]> out = new ArrayList<>();
                    out.add(RouteMap.ahead(seq++, lat, lng, lat[gone / 10], lng[gone / 10], toEnd, toTurn));
                    out.add(Packet.nav(seq++, Packet.GUIDING, now.arrow, 0, toTurn, toEnd, 18 * 60 + 33 + (int) Math.round(total / speed / 60),
                        next == null ? Packet.NONE : next.arrow, next == null ? 0 : next.metres, now.road));
                    if (gone >= 700 || s % (bicycle ? 2 : 5) == 0) {  // about every 5 seconds
                        out.add(Packet.ride(seq++, bicycle, speed * 3.6));
                        double[] from = new double[LEGS.length - i + 1];
                        String[] names = new String[from.length];
                        names[0] = i == 0 ? "" : Packet.shortRoad(LEGS[i - 1].road);
                        double d = toTurn;
                        for (int j = i; j < LEGS.length; j++) { from[j - i + 1] = d; names[j - i + 1] = Packet.shortRoad(LEGS[j].road); if (j + 1 < LEGS.length) d += LEGS[j + 1].metres; }
                        int main = RouteMap.mainRoad(from, names, toEnd);
                        out.add(RouteMap.build(seq++, lat, lng, toEnd, main < 0 ? -1 : from[main], main >= 0 && main + 1 < from.length ? from[main + 1] : toEnd));
                        out.add(Packet.trip(seq++, gone < 12000 ? 3 : 2, Math.round(toEnd / speed), clock, main < 0 ? "" : names[main]));
                    }
                    o.writeByte(out.size());
                    for (byte[] b : out) { o.writeByte(b.length); o.write(b); }
                }
            }
        }
    }
}
