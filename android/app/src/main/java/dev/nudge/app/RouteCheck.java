package dev.nudge.app;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * Finds the signs on a trip: animals, no entry, no night ride and so on, from routes/checked-routes.txt, plus where it gets dark.
 * No internet is used. Plain Java, so it can be tested without a phone. A road without signs is not known to be fine.
 */
public final class RouteCheck {
    private RouteCheck() {}

    static final double NEAR = 60;   // metres: the trip is on a checked road when it runs this close to it
    static final double STEP = 50;   // metres between the places compared
    static final int WARN = 1000;    // metres before a sign when Nudge shows it big

    private static final List<String> ICONS = List.of("no-entry", "animals", "leopard", "night", "rocks", "rough", "bends", "climb", "busy", "food", "fuel", "view");
    private static final int[] KINDS = {Packet.NO_ENTRY, Packet.ANIMALS, Packet.LEOPARD, Packet.NIGHT, Packet.ROCKS, Packet.ROUGH, Packet.BENDS, Packet.CLIMB,
        Packet.SLOW, Packet.FOOD, Packet.FUEL, Packet.VIEW};  // the most important first

    static final class Sign {
        int icon;                        // its place in ICONS
        String words = "", label = "", link = "";
        double from, to;                 // km along the road, or metres along the trip
        int finish = -1;                 // minutes after midnight
        LocalDate first, last;
        boolean shown;                   // already shown big on this trip
        int kind() { return KINDS[icon]; }
        boolean night() { return kind() == Packet.NIGHT; }
    }

    public static final class Road {
        String name = "";
        LocalDate checked;
        double km;
        int finish = -1;
        double[] lat = {}, lng = {};
        final List<Sign> signs = new ArrayList<>();
    }

    private static final class Shared { Road road; boolean[] on; double[] pos; }

    public static List<Road> read(String text) {
        List<Road> all = new ArrayList<>();
        Road r = null;
        int number = 0;
        for (String raw : text.split("\n")) {
            number++;
            String s = raw.trim();
            if (s.isEmpty() || s.startsWith("#")) continue;
            int gap = s.indexOf(' ');
            try {
                String key = s.substring(0, gap), rest = s.substring(gap + 1).trim();
                if (key.equals("route")) { r = new Road(); r.name = rest; all.add(r); continue; }
                switch (key) {
                    case "checked": r.checked = LocalDate.parse(rest); break;
                    case "km": r.km = Double.parseDouble(rest); break;
                    case "finish": r.finish = Integer.parseInt(rest.substring(0, 2)) * 60 + Integer.parseInt(rest.substring(3)); break;
                    case "line":
                        String[] q = rest.split(" +");
                        r.lat = new double[q.length]; r.lng = new double[q.length];
                        for (int i = 0; i < q.length; i++) {
                            String[] c = q[i].split(",");
                            r.lat[i] = Double.parseDouble(c[0]); r.lng[i] = Double.parseDouble(c[1]);
                        }
                        break;
                    case "sign":
                        String[] p = rest.split("\\|", -1);
                        for (int i = 0; i < p.length; i++) p[i] = p[i].trim();
                        Sign f = new Sign();
                        String[] at = p[0].split("-");
                        f.from = Double.parseDouble(at[0]); f.to = Double.parseDouble(at[at.length - 1]);
                        f.icon = ICONS.indexOf(p[1]); f.words = p[2]; f.label = p[3];
                        f.link = p[4].equals("-") ? "" : p[4];
                        if (p.length > 5) { String[] d = p[5].split(" to "); f.first = LocalDate.parse(d[0]); f.last = LocalDate.parse(d[1]); }
                        if (f.icon < 0 || f.to < f.from || f.words.isEmpty() || f.words.length() > 20 || f.label.isEmpty()) throw new IllegalArgumentException();
                        r.signs.add(f);
                        break;
                    default: throw new IllegalArgumentException();
                }
            } catch (RuntimeException e) {
                throw new IllegalArgumentException("Checked routes, line " + number + " is not right", e);
            }
        }
        for (Road x : all) if (x.checked == null || !(x.km > 0) || x.lat.length < 2) throw new IllegalArgumentException("Checked routes, \"" + x.name + "\" is not complete");
        return all;
    }

    /** One trip and its signs. Metres are counted from the start of the route line, minutes from midnight on the phone's clock. */
    public static final class Trip {
        final List<Sign> signs = new ArrayList<>();
        double length;
        private double[] sun;
        private boolean darkShown;

        /** The words of a no-entry sign on this trip, or null. If there is one, ask before starting. */
        public String refused() {
            for (Sign s : signs) if (s.kind() == Packet.NO_ENTRY) return s.words;
            return null;
        }

        /** The warnings in a few words, for the phone. */
        public String words(double seconds, int now) {
            StringBuilder t = new StringBuilder();
            for (Sign s : ahead(length, seconds, now)) if (warns(s) && (" · " + t + " · ").indexOf(" · " + s.words + " · ") < 0) t.append(t.length() > 0 ? " · " : "").append(s.words);
            return t.toString();
        }

        /** Message type 7: the signs still ahead, for the map. */
        public byte[] map(int seq, double[] lat, double[] lng, double toEnd, double seconds, int now) {
            List<Sign> all = ahead(toEnd, seconds, now);
            int[] kinds = new int[all.size()];
            double[] from = new double[kinds.length], to = new double[kinds.length];
            for (int i = 0; i < kinds.length; i++) {
                kinds[i] = all.get(i).kind();
                from[i] = all.get(i).from - (length - toEnd); to[i] = all.get(i).to - (length - toEnd);
            }
            return RouteMap.signs(seq, lat, lng, toEnd, kinds, from, to);
        }

        /** The next sign to show big, once, or null. A turn within 150 m comes first. */
        public byte[] alert(int seq, double toEnd, double seconds, int now, double toTurn) {
            if (toTurn < 150) return null;
            double gone = length - toEnd;
            for (Sign s : ahead(toEnd, seconds, now)) {
                if (s.shown || !warns(s)) continue;
                double away = s.from - gone, left = s.to - Math.max(s.from, gone);
                String small;
                if (s.night()) {
                    if (s.finish < 0) { if (darkShown) continue; small = "On the way"; }
                    else {
                        boolean late = now < sun[0] || now > s.finish || seconds >= 0 && now + seconds / 60 * (s.to - gone) / Math.max(1, toEnd) > s.finish;
                        if (!late) continue;
                        small = "Off by " + clock(s.finish);
                    }
                    darkShown = true;
                } else if (away > WARN) continue;
                else small = away > 50 ? far(away) + " ahead" : left >= 500 ? "Next " + far(left) : "Here";
                s.shown = true;
                return Packet.alert(seq, s.kind(), 8, s.words, small);
            }
            return null;
        }

        private static boolean warns(Sign s) { return s.icon < ICONS.indexOf("food"); }

        /** What is still in front of you, the most important first, with the place where it gets dark. */
        private List<Sign> ahead(double toEnd, double seconds, int now) {
            List<Sign> out = new ArrayList<>();
            double gone = length - toEnd;
            for (Sign s : signs) if (s.to >= gone) out.add(s);
            if (sun != null && now >= sun[0] && now < sun[1] && seconds > 0 && now + seconds / 60 > sun[1]) {
                Sign s = new Sign();
                s.icon = ICONS.indexOf("night"); s.words = "Dark " + clock(sun[1]);
                s.from = gone + toEnd * (sun[1] - now) / (seconds / 60); s.to = length;
                out.add(s);
            }
            out.sort((a, b) -> a.icon != b.icon ? a.icon - b.icon : Double.compare(a.from, b.from));
            return out;
        }
    }

    /** @param zone the phone's minutes ahead of UTC */
    public static Trip trip(List<Road> roads, double[] lat, double[] lng, LocalDate today, int zone) {
        Trip t = new Trip();
        int n = Math.min(lat.length, lng.length);
        for (int i = 1; i < n; i++) t.length += metres(lat[i - 1], lng[i - 1], lat[i], lng[i]);
        if (n > 0) t.sun = sun(lat[0], lng[0], today, zone);
        for (Road r : roads) {
            Shared h = share(r, lat, lng, n);
            if (h == null) continue;
            for (Sign s : r.signs) {
                if (s.first != null && (today.isBefore(s.first) || today.isAfter(s.last))) continue;
                Sign o = new Sign();
                o.icon = s.icon; o.words = s.words; o.finish = r.finish; o.from = 1e18; o.to = -1;
                int c = h.on.length - 1;
                for (int i = Math.max(0, (int) Math.floor((s.from - 0.1) / r.km * c)); i <= Math.min(c, Math.ceil((s.to + 0.1) / r.km * c)); i++)
                    if (h.on[i]) { o.from = Math.min(o.from, h.pos[i]); o.to = Math.max(o.to, h.pos[i]); }
                if (o.to >= 0 && t.sun == null && o.night()) continue;
                if (o.to >= 0) t.signs.add(o);
            }
        }
        return t;
    }

    /** Finds the part of a checked road that the trip follows. A road that only crosses it does not count. */
    private static Shared share(Road r, double[] lat, double[] lng, int n) {
        if (n < 2) return null;
        double k = Math.cos(Math.toRadians(r.lat[0])), m = 111320;
        double[] x = new double[n], y = new double[n], along = new double[n];
        for (int i = 0; i < n; i++) {
            x[i] = (lng[i] - r.lng[0]) * m * k;
            y[i] = (lat[i] - r.lat[0]) * m;
            if (i > 0) along[i] = along[i - 1] + metres(lat[i - 1], lng[i - 1], lat[i], lng[i]);
        }
        double[] rx = new double[r.lat.length], ry = new double[rx.length], s = new double[rx.length];
        double x0 = 1e18, x1 = -1e18, y0 = 1e18, y1 = -1e18;
        for (int i = 0; i < rx.length; i++) {
            rx[i] = (r.lng[i] - r.lng[0]) * m * k;
            ry[i] = (r.lat[i] - r.lat[0]) * m;
            if (i > 0) s[i] = s[i - 1] + Math.hypot(rx[i] - rx[i - 1], ry[i] - ry[i - 1]);
            x0 = Math.min(x0, rx[i]); x1 = Math.max(x1, rx[i]); y0 = Math.min(y0, ry[i]); y1 = Math.max(y1, ry[i]);
        }
        List<Integer> close = new ArrayList<>();  // pieces of the trip anywhere near this road
        for (int i = 1; i < n; i++)
            if (Math.max(x[i], x[i - 1]) > x0 - NEAR && Math.min(x[i], x[i - 1]) < x1 + NEAR && Math.max(y[i], y[i - 1]) > y0 - NEAR && Math.min(y[i], y[i - 1]) < y1 + NEAR) close.add(i);
        if (close.isEmpty()) return null;
        int c = Math.max(2, (int) (s[s.length - 1] / STEP) + 1);
        boolean[] touch = new boolean[c];
        double[] pos = new double[c];
        for (int i = 0, j = 1; i < c; i++) {
            double d = s[s.length - 1] * i / (c - 1);
            while (j < s.length - 1 && s[j] < d) j++;
            double f = s[j] > s[j - 1] ? (d - s[j - 1]) / (s[j] - s[j - 1]) : 0, px = rx[j - 1] + (rx[j] - rx[j - 1]) * f, py = ry[j - 1] + (ry[j] - ry[j - 1]) * f, best = NEAR;
            for (int q : close) {
                double dx = x[q] - x[q - 1], dy = y[q] - y[q - 1], l = dx * dx + dy * dy;
                double t = l > 0 ? Math.max(0, Math.min(1, ((px - x[q - 1]) * dx + (py - y[q - 1]) * dy) / l)) : 0;
                double away = Math.hypot(px - x[q - 1] - dx * t, py - y[q - 1] - dy * t);
                if (away <= best) { best = away; touch[i] = true; pos[i] = along[q - 1] + (along[q] - along[q - 1]) * t; }
            }
        }
        Shared out = new Shared();
        out.road = r;
        out.on = new boolean[c];
        out.pos = pos;
        int count = 0;
        for (int i = 0; i < c; i++) {
            int near = 0, all = 0;
            for (int j = Math.max(0, i - 5); j <= Math.min(c - 1, i + 5); j++) { all++; if (touch[j]) near++; }
            if (!touch[i] || near < all * 0.6) continue;  // half a kilometre side by side, not just a crossing
            out.on[i] = true;
            count++;
        }
        return count * STEP < 400 ? null : out;
    }

    /** Sunrise and sunset in minutes after midnight, or null where the sun does not rise or set that day. */
    static double[] sun(double lat, double lng, LocalDate day, int zone) {
        double g = 2 * Math.PI / 365 * (day.getDayOfYear() - 1 + 0.5);
        double late = 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) - 0.014615 * Math.cos(2 * g) - 0.040849 * Math.sin(2 * g));
        double tilt = 0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g) - 0.006758 * Math.cos(2 * g) + 0.000907 * Math.sin(2 * g)
            - 0.002697 * Math.cos(3 * g) + 0.00148 * Math.sin(3 * g);
        double a = Math.toRadians(lat), c = (Math.cos(Math.toRadians(90.833)) - Math.sin(a) * Math.sin(tilt)) / (Math.cos(a) * Math.cos(tilt));
        if (!(Math.abs(c) <= 1)) return null;
        double half = Math.toDegrees(Math.acos(c)) * 4, noon = 720 - 4 * lng - late + zone;
        return new double[]{noon - half, noon + half};
    }

    static String clock(double minutes) {
        int m = (int) Math.floorMod(Math.round(minutes), 1440L);
        return (m / 60 + 11) % 12 + 1 + ":" + (m % 60 < 10 ? "0" : "") + m % 60 + (m < 720 ? " am" : " pm");
    }


    private static String far(double m) {
        if (m < 950) return Math.max(1, Math.round(m / 100)) * 100 + " m";
        return m < 9950 ? String.format(Locale.US, "%.1f km", m / 1000).replace(".0 ", " ") : Math.round(m / 1000) + " km";
    }

    private static double metres(double a, double b, double c, double d) {
        return Math.hypot((d - b) * Math.cos(Math.toRadians((a + c) / 2)), c - a) * 111320;
    }
}
