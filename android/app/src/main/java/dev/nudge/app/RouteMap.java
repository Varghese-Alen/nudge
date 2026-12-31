package dev.nudge.app;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.List;

/**
 * Turns the rest of the trip into a small picture for Nudge: one line from you to the end, and which way is north.
 * The way you face is at the top. Plain Java, so it can be tested without a phone. See docs/PROTOCOL.md, type 3.
 */
public final class RouteMap {
    private RouteMap() {}

    static final int MAX_POINTS = 26;
    // where the line may go on the screen, in pixels: below the compass and clock, above the trip card
    static final double LEFT = 26, RIGHT = 214, TOP = 78, BOTTOM = 246;

    private static final class P {
        final double x, y, s;  // metres east, metres north, metres along the route
        final int mark;        // 0 ordinary, 1 on the named road, 2 you, 3 destination
        P(double x, double y, double s, int mark) { this.x = x; this.y = y; this.s = s; this.mark = mark; }
    }

    /**
     * The road you will spend the most distance on.
     * @param from metres from here to where each road starts, nearest first
     * @param names their names; roads without one are skipped
     * @return its place in the list, or -1
     */
    public static int mainRoad(double[] from, String[] names, double toEnd) {
        int best = -1;
        double most = 0;
        for (int i = 0; i < from.length; i++) {
            double len = (i + 1 < from.length ? from[i + 1] : toEnd) - from[i];
            if (len > most && names[i] != null && !names[i].isEmpty()) { most = len; best = i; }
        }
        return best;
    }

    /**
     * @param toEnd metres still to go. Your place on the line is measured back from its end.
     * @param roadFrom metres from here to where the named road starts, negative if there is no name to show
     * @param roadTo metres from here to where it ends
     * @return the message, or null if there is no usable route
     */
    public static byte[] build(int seq, double[] lat, double[] lng, double toEnd, double roadFrom, double roadTo) {
        int n = Math.min(lat.length, lng.length);
        if (n < 2) return null;
        double k = Math.cos(Math.toRadians(lat[n - 1])), m = 111320;
        double[] x = new double[n], y = new double[n], s = new double[n];
        for (int i = 0; i < n; i++) {
            x[i] = (lng[i] - lng[n - 1]) * m * k;
            y[i] = (lat[i] - lat[n - 1]) * m;
            if (i > 0) s[i] = s[i - 1] + Math.hypot(x[i] - x[i - 1], y[i] - y[i - 1]);
        }
        double total = s[n - 1];
        if (!(total > 1)) return null;
        double me = Math.max(0, Math.min(total - 1, total - Math.max(0, toEnd)));

        List<P> line = new ArrayList<>();
        line.add(at(x, y, s, me, 2));
        for (int i = 0; i < n; i++) if (s[i] > me + 0.5 && s[i] < total - 0.5) line.add(new P(x[i], y[i], s[i], 0));
        line.add(at(x, y, s, total, 3));
        if (roadFrom >= 0) for (int q = 1; q < 4; q++) {  // three places on the named road where its name may point
            double d = me + roadFrom + (roadTo - roadFrom) * q / 4;
            if (d > me + 1 && d < total - 1) insert(line, at(x, y, s, d, 1));
        }

        P here = line.get(0), next = at(x, y, s, Math.min(total, me + 25), 0);
        // Clockwise from north, in 16 steps: small bends in the road must not turn the whole map.
        double h = Math.round(Math.atan2(next.x - here.x, next.y - here.y) / (Math.PI / 8)) * (Math.PI / 8);
        List<P> flat = new ArrayList<>();
        for (P p : line) {
            double dx = p.x - here.x, dy = p.y - here.y;
            flat.add(new P(dx * Math.cos(h) - dy * Math.sin(h), -(dx * Math.sin(h) + dy * Math.cos(h)), p.s, p.mark));
        }
        double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
        for (P p : flat) { x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y); }
        double scale = Math.min((RIGHT - LEFT) / Math.max(1, x1 - x0), (BOTTOM - TOP) / Math.max(1, y1 - y0));
        scale = Math.min(scale, 1);  // never closer than one metre for each pixel

        double slack = 1 / scale;  // drop bends smaller than one pixel, then more until it fits
        List<P> out = thin(flat, slack);
        while (out.size() > MAX_POINTS) { slack *= 1.4; out = thin(out, slack); }

        ByteBuffer b = ByteBuffer.allocate(10 + 2 * out.size()).order(ByteOrder.LITTLE_ENDIAN);
        int you = 0, marks = 0;
        for (int i = 0; i < out.size(); i++) {
            if (out.get(i).mark == 2) you = i;
            if (out.get(i).mark == 1) marks |= 1 << i;
            if (out.get(i).mark == 3) marks |= 1 << 31;
        }
        b.put((byte) 1).put((byte) 3).put((byte) seq).put((byte) Math.round(-h / (2 * Math.PI) * 256));
        b.put((byte) you).put((byte) out.size()).putInt(marks);
        double cx = (LEFT + RIGHT) / 2 - (x0 + x1) / 2 * scale, cy = (TOP + BOTTOM) / 2 - (y0 + y1) / 2 * scale;
        for (P p : out) b.put((byte) Math.round(cx + p.x * scale)).put((byte) Math.round(cy + p.y * scale));
        return b.array();
    }

    static final int MAX_SIGNS = 5;

    /**
     * Where the signs go on the map made by build() from the same route. The most important come first; one without room is left out.
     * @param from metres from here to where each sign starts, or less than 0 if you are already past that
     * @param to metres from here to where it ends. The sign may move along this part to find room
     * @return the message, type 7. It may hold no signs
     */
    public static byte[] signs(int seq, double[] lat, double[] lng, double toEnd, int[] kinds, double[] from, double[] to) {
        byte[] map = build(seq, lat, lng, toEnd, -1, 0);
        if (map == null) return null;
        int n = Math.min(lat.length, lng.length);
        double k = Math.cos(Math.toRadians(lat[n - 1])), m = 111320;
        double[] x = new double[n], y = new double[n], s = new double[n];
        for (int i = 0; i < n; i++) {
            x[i] = (lng[i] - lng[n - 1]) * m * k;
            y[i] = (lat[i] - lat[n - 1]) * m;
            if (i > 0) s[i] = s[i - 1] + Math.hypot(x[i] - x[i - 1], y[i] - y[i - 1]);
        }
        double total = s[n - 1], me = Math.max(0, Math.min(total - 1, total - Math.max(0, toEnd)));
        P here = at(x, y, s, me, 0), next = at(x, y, s, Math.min(total, me + 25), 0);
        double h = Math.round(Math.atan2(next.x - here.x, next.y - here.y) / (Math.PI / 8)) * (Math.PI / 8);
        double x0 = 0, x1 = 0, y0 = 0, y1 = 0;
        for (int i = 0; i < n; i++) {
            if (s[i] <= me) continue;
            double dx = x[i] - here.x, dy = y[i] - here.y, a = dx * Math.cos(h) - dy * Math.sin(h), b = -(dx * Math.sin(h) + dy * Math.cos(h));
            x0 = Math.min(x0, a); x1 = Math.max(x1, a); y0 = Math.min(y0, b); y1 = Math.max(y1, b);
        }
        double scale = Math.min(1, Math.min((RIGHT - LEFT) / Math.max(1, x1 - x0), (BOTTOM - TOP) / Math.max(1, y1 - y0)));
        double cx = (LEFT + RIGHT) / 2 - (x0 + x1) / 2 * scale, cy = (TOP + BOTTOM) / 2 - (y0 + y1) / 2 * scale;
        int last = 10 + 2 * (map[5] - 1), you = 10 + 2 * map[4];
        double[][] taken = new double[MAX_SIGNS + 2][];
        taken[0] = new double[]{map[you] & 255, map[you + 1] & 255, 34};
        taken[1] = new double[]{map[last] & 255, map[last + 1] & 255, 30};
        ByteBuffer d = ByteBuffer.allocate(4 + 3 * MAX_SIGNS);
        int count = 0;
        for (int i = 0; i < kinds.length && count < MAX_SIGNS; i++) {
            double a = Math.max(0, from[i]), b = Math.min(total - me, to[i]), step = Math.max(50, 6 / scale);
            for (double t = a; t <= b; t += step) {
                P p = at(x, y, s, me + t, 0);
                double dx = p.x - here.x, dy = p.y - here.y;
                double px = cx + (dx * Math.cos(h) - dy * Math.sin(h)) * scale, py = cy - (dx * Math.sin(h) + dy * Math.cos(h)) * scale;
                boolean room = true;
                for (int j = 0; j < count + 2; j++) if (Math.hypot(px - taken[j][0], py - taken[j][1]) < taken[j][2]) room = false;
                if (!room) continue;
                taken[count + 2] = new double[]{px, py, 32};
                if (count++ == 0) d.put((byte) 1).put((byte) 7).put((byte) seq).put((byte) 0);
                d.put((byte) kinds[i]).put((byte) Math.round(px)).put((byte) Math.round(py));
                break;
            }
        }
        if (count == 0) return new byte[]{1, 7, (byte) seq, 0};
        d.put(3, (byte) count);
        return java.util.Arrays.copyOf(d.array(), 4 + 3 * count);
    }

    // The road ahead, type 6: where you are on the screen, and how far the line may go (just past the edges).
    static final int MAX_AHEAD = 28;
    static final double ME_X = 120, ME_Y = 200, EDGE = 8, FAR_X = 247, FAR_Y = 235;
    private static final double[] ZOOM = {1.4, 1, 0.7, 0.5, 0.35, 0.22};  // pixels for each metre

    /**
     * A close-up of the next stretch of road. It zooms in until the next turn just fits.
     * @param myLat your place. It is moved onto the route; more than 60 m away from it gives null
     * @param toEnd metres still to go, to choose between two passes of the same place
     * @param toTurn metres to the next turn
     * @return the message, or null if there is nothing to show
     */
    public static byte[] ahead(int seq, double[] lat, double[] lng, double myLat, double myLng, double toEnd, double toTurn) {
        int n = Math.min(lat.length, lng.length);
        if (n < 2) return null;
        double k = Math.cos(Math.toRadians(myLat)), m = 111320;
        double[] x = new double[n], y = new double[n], s = new double[n], off = new double[n], pos = new double[n];
        double near = 1e18;
        for (int i = 0; i < n; i++) {
            x[i] = (lng[i] - myLng) * m * k;
            y[i] = (lat[i] - myLat) * m;
            if (i == 0) continue;
            double dx = x[i] - x[i - 1], dy = y[i] - y[i - 1], len = Math.hypot(dx, dy);
            double t = len > 0 ? Math.max(0, Math.min(1, -(x[i - 1] * dx + y[i - 1] * dy) / (len * len))) : 0;
            s[i] = s[i - 1] + len;
            off[i] = Math.hypot(x[i - 1] + dx * t, y[i - 1] + dy * t);
            pos[i] = s[i - 1] + len * t;
            near = Math.min(near, off[i]);
        }
        double total = s[n - 1];
        if (!(total > 1) || !(near <= 60)) return null;
        // The route may pass here twice. Each pass has one nearest place; take the pass that fits the distance left.
        double me = 0, miss = 1e18;
        for (int i = 1; i < n; i++) {
            if (off[i] > near + 15) continue;
            int best = i;
            while (i + 1 < n && off[i + 1] <= near + 15 && pos[i + 1] - pos[i] <= 2 * (near + 15)) if (off[++i] < off[best]) best = i;
            double d = Math.abs(total - toEnd - pos[best]);
            if (d < miss) { miss = d; me = pos[best]; }
        }
        me = Math.min(me, total - 1);

        P here = at(x, y, s, me, 2), a = at(x, y, s, Math.max(0, me - 10), 0), b = at(x, y, s, Math.min(total, me + 10), 0);
        double h = Math.round(Math.atan2(b.x - a.x, b.y - a.y) / (Math.PI / 32)) * (Math.PI / 32);  // 64 steps
        double scale = ZOOM[ZOOM.length - 1];
        for (double z : ZOOM) if (toTurn * z <= 145) { scale = z; break; }

        List<P> line = new ArrayList<>();
        P last = new P(ME_X, ME_Y, me, 2);
        line.add(last);
        boolean end = false;
        for (int i = 1; i < n; i++) {
            if (s[i] <= me + 0.5 && i < n - 1) continue;
            double dx = x[i] - here.x, dy = y[i] - here.y;
            P p = new P(ME_X + (dx * Math.cos(h) - dy * Math.sin(h)) * scale, ME_Y - (dx * Math.sin(h) + dy * Math.cos(h)) * scale, s[i], i == n - 1 ? 3 : 0);
            double t = Math.min(cut(last.x, p.x, FAR_X), cut(last.y, p.y, FAR_Y));
            if (t < 1) { line.add(new P(last.x + (p.x - last.x) * t, last.y + (p.y - last.y) * t, p.s, 1)); break; }  // leaves the screen
            line.add(p);
            last = p;
            end = i == n - 1;
        }
        double slack = 1;
        List<P> out = thin(line, slack);
        while (out.size() > MAX_AHEAD) { slack *= 1.4; out = thin(out, slack); }
        ByteBuffer d = ByteBuffer.allocate(5 + 2 * out.size());
        d.put((byte) 1).put((byte) 6).put((byte) seq).put((byte) (end ? 1 : 0)).put((byte) out.size());
        for (P p : out) d.put((byte) Math.round(p.x + EDGE)).put((byte) Math.round(p.y + EDGE));
        return d.array();
    }

    /** How much of the way from a to b stays between -EDGE and max: 1 = all of it. */
    private static double cut(double a, double b, double max) {
        return b > max ? (max - a) / (b - a) : b < -EDGE ? (-EDGE - a) / (b - a) : 1;
    }

    private static P at(double[] x, double[] y, double[] s, double d, int mark) {
        int i = 1;
        while (i < s.length - 1 && s[i] < d) i++;
        double len = s[i] - s[i - 1], t = len > 0 ? Math.max(0, Math.min(1, (d - s[i - 1]) / len)) : 0;
        return new P(x[i - 1] + (x[i] - x[i - 1]) * t, y[i - 1] + (y[i] - y[i - 1]) * t, d, mark);
    }

    private static void insert(List<P> line, P p) {
        int i = 0;
        while (i < line.size() && line.get(i).s <= p.s) i++;
        line.add(Math.min(i, line.size() - 1), p);
    }

    /** Keeps every marked point and any bend bigger than the slack (Douglas-Peucker). */
    private static List<P> thin(List<P> in, double slack) {
        List<P> out = new ArrayList<>();
        out.add(in.get(0));
        int a = 0;
        for (int i = 1; i < in.size(); i++) if (in.get(i).mark != 0) { bend(in, a, i, slack, out); out.add(in.get(i)); a = i; }
        return out;
    }

    private static void bend(List<P> in, int a, int b, double slack, List<P> out) {
        P p = in.get(a), q = in.get(b);
        double len = Math.hypot(q.x - p.x, q.y - p.y), worst = slack;
        int at = -1;
        for (int i = a + 1; i < b; i++) {
            P r = in.get(i);
            // distance to the piece between p and q, not to the endless line: a U-turn on the same road must stay
            double t = len < 1e-6 ? 0 : Math.max(0, Math.min(1, ((r.x - p.x) * (q.x - p.x) + (r.y - p.y) * (q.y - p.y)) / (len * len)));
            double d = Math.hypot(r.x - p.x - (q.x - p.x) * t, r.y - p.y - (q.y - p.y) * t);
            if (d > worst) { worst = d; at = i; }
        }
        if (at < 0) return;
        bend(in, a, at, slack, out);
        out.add(in.get(at));
        bend(in, at, b, slack, out);
    }
}
