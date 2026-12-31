package dev.nudge.app;

import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Finds a place in what Google Maps shares, or in a typed "latitude, longitude". Must match Place.swift. */
public final class Place {
    public final String name;
    public final double lat, lng;

    Place(String name, double lat, double lng) { this.name = name; this.lat = lat; this.lng = lng; }

    public static Place of(String name, double lat, double lng) { return new Place(name, lat, lng); }

    private static final String N = "(-?\\d{1,3}(?:\\.\\d+)?)";
    // the pin itself first; "@" is only the middle of the map
    private static final Pattern[] SPOTS = {
        Pattern.compile("!3d" + N + "!4d" + N), Pattern.compile("[?&](?:q|query|destination|daddr|ll)=(?:loc:)?" + N + ",\\s*" + N),
        Pattern.compile("/(?:search|place|dir)/(?:[^@]*/)?" + N + ",[+\\s]*" + N), Pattern.compile("@" + N + "," + N)};
    private static final Pattern TYPED = Pattern.compile("\\s*" + N + "\\s*,\\s*" + N + "\\s*");
    private static final Pattern LINK = Pattern.compile("https://(?:maps\\.app\\.goo\\.gl|goo\\.gl/maps|(?:www\\.|maps\\.)?google\\.(?:com|co\\.in))[/?]\\S*");

    /** The Google Maps link in a shared text, or null. Only Google's own addresses are ever opened. */
    public static String link(String text) {
        Matcher m = LINK.matcher(text == null ? "" : text);
        return m.find() ? m.group() : null;
    }

    /** The place in a link or typed text, or null if there is none. title: the words shared with the link, or "" */
    public static Place find(String text, String title) {
        if (text == null) return null;
        Matcher typed = TYPED.matcher(text);
        if (typed.matches()) return at(title, "", typed);
        String t = decode(text);
        for (Pattern p : SPOTS) {
            Matcher m = p.matcher(t);
            if (m.find()) { Place x = at(title, t, m); if (x != null) return x; }
        }
        return null;
    }

    /** The name and address in a link that has no coordinates, to look up. Null if there is none. */
    public static String words(String link) {
        Matcher m = Pattern.compile("(?:[?&](?:q|query|destination|daddr)=|/place/)([^&/@?]+)").matcher(link == null ? "" : link);
        if (!m.find()) return null;
        String w = decode(m.group(1)).trim();
        return w.isEmpty() || w.startsWith("place_id:") ? null : w;
    }

    private static Place at(String title, String link, Matcher m) {
        double a = Double.parseDouble(m.group(1)), b = Double.parseDouble(m.group(2));
        if (Math.abs(a) > 90 || Math.abs(b) > 180) return null;
        String name = title == null ? "" : title.trim();
        Matcher in = Pattern.compile("/place/([^/@]+)").matcher(link);
        if (name.isEmpty() && in.find() && !TYPED.matcher(in.group(1)).matches()) name = in.group(1).split(",")[0].trim();
        return new Place(name.isEmpty() ? "Pinned place" : name, a, b);
    }

    /** The words before the link: Google Maps shares the name of the place on the first line. */
    public static String title(String text) {
        String link = link(text), first = text == null ? "" : text.trim().split("\n")[0].trim();
        if (link != null) { int i = first.indexOf("https://"); if (i >= 0) first = first.substring(0, i).trim(); }
        return TYPED.matcher(first).matches() || first.length() > 80 ? "" : first;
    }

    private static String decode(String s) {
        try { return URLDecoder.decode(s, StandardCharsets.UTF_8.name()); } catch (Exception e) { return s; }
    }
}
