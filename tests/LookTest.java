package dev.nudge.app;
import java.util.Arrays;

/** The dial, the lock screen picture and places shared from Google Maps. */
public class LookTest {
    static int n = 0;
    static void eq(String what, Object a, Object b) { n++; if (!String.valueOf(a).equals(String.valueOf(b))) throw new AssertionError(what + ": got " + a + ", wanted " + b); }
    static String at(String text, String title) { Place p = Place.find(text, title); return p == null ? "none" : p.name + " " + p.lat + " " + p.lng; }
    public static void main(String[] a) {
        eq("dial", Arrays.toString(Look.dial("0,3,1")), "[0, 3, 1]");
        for (String bad : new String[]{null, "", "1,0", "0,1,1", "0,9", "0,x", "0,-1"}) eq("bad dial " + bad, Arrays.toString(Look.dial(bad)), "[0, 1, 2]");
        for (int i = 1; i < 6; i++) { int[] g = Look.angles(i); eq("count", g.length, i); for (int k = 0; k < i; k++) eq("balanced", g[k], -g[i - 1 - k]); }
        // names and places below are made up or public landmarks
        eq("typed", at(" 9.33 , 76.70 ", "Home"), "Home 9.33 76.7");
        eq("typed, no name", at("9.33,76.70", ""), "Pinned place 9.33 76.7");
        eq("the pin, not the middle of the map", at("https://www.google.com/maps/place/Kakki+Dam/@9.1,77.2,15z/data=!3m1!4b1!4m5!3m4!1s0x0:0x0!8m2!3d9.3412!4d77.1503", ""), "Kakki Dam 9.3412 77.1503");
        eq("query", at("https://maps.google.com/?q=9.5,76.5", "Tea shop"), "Tea shop 9.5 76.5");
        eq("encoded comma", at("https://www.google.com/maps/search/?api=1&query=9.5%2C76.5", ""), "Pinned place 9.5 76.5");
        eq("dropped pin", at("https://www.google.com/maps/search/9.5,+76.5?entry=tts", ""), "Pinned place 9.5 76.5");
        eq("south and west", at("https://www.google.com/maps/@-33.8,-70.6,12z", ""), "Pinned place -33.8 -70.6");
        eq("words only", at("Kozhencherry", ""), "none");
        eq("no such latitude", at("99.1, 76.5", ""), "none");
        eq("name without a spot", at("https://www.google.com/maps/place/Gavi", ""), "none");
        String shared = "Kakki Dam\nhttps://maps.app.goo.gl/AbC123?g_st=ac";
        eq("link", Place.link(shared), "https://maps.app.goo.gl/AbC123?g_st=ac");
        eq("title", Place.title(shared), "Kakki Dam");
        eq("title on one line", Place.title("Kakki Dam https://maps.app.goo.gl/AbC123"), "Kakki Dam");
        eq("no title", Place.title("https://maps.app.goo.gl/AbC123"), "");
        for (String bad : new String[]{"https://example.com/maps", "http://maps.app.goo.gl/x", "https://google.com.example.com/maps", "https://maps.app.goo.gl.example.com/x", null})
            eq("not Google's " + bad, Place.link(bad), null);
        eq("words", Place.words("https://www.google.com/maps?q=Tea+Shop,+Main+Rd,+Kozhencherry&ftid=0x1:0x2"), "Tea Shop, Main Rd, Kozhencherry");
        eq("words in a place", Place.words("https://www.google.com/maps/place/Gavi/data=!4m2"), "Gavi");
        eq("no words", Place.words("https://maps.app.goo.gl/AbC"), null);
        // the picture
        int[] c = new int[96000];
        eq("empty", Look.crc(Look.dots(c, 170)), Look.crc(new byte[12000]));
        Arrays.fill(c, 0xffffffff);
        byte[] d = Look.dots(c, 170);
        boolean full = true; for (byte b : d) full &= b == -1;
        eq("all light", full, true);
        Arrays.fill(c, 0xff808080);
        d = Look.dots(c, 170);
        int lit = 0; for (int i = 0; i < 170 * 30; i++) lit += Integer.bitCount(d[i] & 255);
        eq("half grey is about a third to a half", lit > 40800 * .3 && lit < 40800 * .5, true);
        Arrays.fill(c, 0); c[399 * 240 + 239] = -1; c[180 * 240] = -1;
        d = Look.dots(c, 170);
        eq("corner", d[11999], 1); eq("left", d[180 * 30], -128);
        eq("crc", Integer.toHexString(Look.crc("123456789".getBytes())), "cbf43926");
        double[] t = Look.toward(9, 76, 10, 76); eq("north", Math.round(t[0] / 100) + " " + Math.round(t[1]), "1112 0");
        t = Look.toward(0, 76, 0, 75); eq("west", Math.round(t[1]), 270);
        System.out.println(n + " checks passed");
    }
}
