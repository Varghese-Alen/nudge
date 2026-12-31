// Runs the real message, panel and drawing code against a pretend Sharp display.
// The pretend display follows the datasheet: least significant bit first, chip select high, VCOM flips every time.
#include <vector>
#include "../../firmware/nudge/device.h"

SPIClass SPI;
static std::vector<uint8_t> wire;
static uint8_t glass[240][50];
static int checks = 0, lastVcom = -1, rowsSeen = 0;
#define CHECK(x) do { checks++; if (!(x)) { printf("FAILED line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
static uint8_t flip(uint8_t b) { uint8_t r = 0; for (int i = 0; i < 8; i++) if (b >> i & 1) r |= 0x80 >> i; return r; }

uint8_t SPIClass::transfer(uint8_t b) { wire.push_back(b); return 0; }
void digitalWrite(int, int v) {
  if (v) { wire.clear(); return; }
  if (wire.empty()) return;
  uint8_t mode = flip(wire[0]);  // bit 0 write, bit 1 VCOM, bit 2 clear
  int vcom = mode >> 1 & 1;
  CHECK(vcom != lastVcom); lastVcom = vcom;
  rowsSeen = 0;
  if (mode & 4) { memset(glass, 0xFF, sizeof glass); CHECK(wire.size() == 2); }
  else if (mode & 1) {
    CHECK((wire.size() - 2) % 52 == 0);
    for (size_t i = 1; i + 52 < wire.size() + 0; i += 52) {
      int row = flip(wire[i]);
      CHECK(row >= 1 && row <= 240 && wire[i + 51] == 0);
      memcpy(glass[row - 1], &wire[i + 1], 50);
      rowsSeen++;
    }
  } else CHECK(wire.size() == 2);
  wire.clear();
}

static bool lit(int x, int y) { int X = 399 - y, Y = x; return glass[Y][X / 8] >> (7 - X % 8) & 1; }  // tall picture to panel, rotation 1
static void save(const char *name) {
  char f[80]; snprintf(f, sizeof f, "%s.pgm", name);
  FILE *o = fopen(f, "wb"); fprintf(o, "P5 240 400 255\n");
  for (int y = 0; y < 400; y++) for (int x = 0; x < 240; x++) fputc(lit(x, y) ? 224 : 8, o);
  fclose(o);
}

int main() {
  // messages: the same bytes as PacketTest.java
  const uint8_t known[] = {1,1,7,1,3,0,0xa4,1,0,0,0xd8,0x0e,0,0,0x62,4,2,0x50,0,12,'S','t','a','t','i','o','n',' ','R','o','a','d'};
  Nav n = {}; Alert a = {};
  CHECK(readNav(known, sizeof known, n) && n.state == GUIDING && n.arrow == A_RIGHT && n.toTurn == 420 && n.toEnd == 3800);
  CHECK(n.arrival == 18 * 60 + 42 && n.nextArrow == A_LEFT && n.nextGap == 80 && !strcmp(n.road, "Station Road"));
  for (unsigned i = 0; i < sizeof known; i++) { Nav t; CHECK(!readNav(known, i, t)); }
  const uint8_t call[] = {1,2,1,5,6,4,'A','n','n','a',7,'C','a','l','l','i','n','g'};
  CHECK(readAlert(call, sizeof call, a) && a.kind == AL_CALL && !strcmp(a.line1, "Anna") && !strcmp(a.line2, "Calling"));
  for (unsigned i = 0; i < sizeof call; i++) { Alert t; CHECK(!readAlert(call, i, t)); }
  const uint8_t route[] = {0x01,0x03,0x01,0x00,0x00,0x0d,0x38,0x00,0x00,0x80,0x52,0xf6,0x4f,0xdc,0x52,0xb9,0x64,0xb6,0x77,0xb1,0x8a,0xb0,0x9d,0xb1,0xa1,0x9a,0x9b,0x77,0x9d,0x65,0x8e,0x5e,0x75,0x56,0x64,0x4e};  // from RouteMapTest.java
  RoutePic m = {};
  CHECK(readMap(route, sizeof route, m) && m.count == 13 && m.you == 0 && m.marks == 0x80000038);
  for (unsigned i = 0; i < sizeof route; i++) { RoutePic t; CHECK(!readMap(route, i, t)); }
  const uint8_t cycle[] = {1, 4, 9, 1, 14};
  Ride c = {};
  CHECK(readRide(cycle, 5, c) && c.bicycle == 1 && c.speed == 14 && !readRide(cycle, 4, c));
  const uint8_t left[] = {1,5,3,3,24,0,0x61,2,7,'R','i','n','g',' ','R','d'};  // the same bytes as PacketTest.java
  Trip g = {};
  CHECK(readTrip(left, sizeof left, g) && g.traffic == 3 && g.minutes == 24 && g.now == 609 && !strcmp(g.road, "Ring Rd"));
  for (unsigned i = 0; i < sizeof left; i++) { Trip t; CHECK(!readTrip(left, i, t)); }
  const uint8_t ahead[] = {0x01,0x06,0x02,0x00,0x07,0x80,0xd0,0x81,0xb1,0x8c,0x81,0x8e,0x68,0xaa,0x69,0xe1,0x5f,0xff,0x5f};  // from RouteMapTest.java
  RoadPic h = {};
  CHECK(readRoad(ahead, sizeof ahead, h) && h.count == 7 && h.end == 0 && h.xy[0][0] == 128 && h.xy[0][1] == 208);
  for (unsigned i = 0; i < sizeof ahead; i++) { RoadPic t; CHECK(!readRoad(ahead, i, t)); }
  const uint8_t marks[] = {1, 7, 4, 3, 8, 110, 190, 10, 158, 177, 9, 157, 119};
  Signs k = {};
  CHECK(readSigns(marks, sizeof marks, k) && k.count == 3 && k.at[2][0] == AL_NO_ENTRY && k.at[2][2] == 119);
  for (unsigned i = 0; i < sizeof marks; i++) { Signs t; CHECK(!readSigns(marks, i, t)); }
  { uint8_t b[sizeof marks]; Signs t; memcpy(b, marks, sizeof b); b[4] = 7; CHECK(!readSigns(b, sizeof b, t)); b[4] = 18; CHECK(readSigns(b, sizeof b, t)); b[4] = 19; CHECK(!readSigns(b, sizeof b, t)); b[4] = 3; CHECK(readSigns(b, sizeof b, t)); b[3] = 7; CHECK(!readSigns(b, sizeof b, t)); }
  srand(1);
  for (int i = 0; i < 200000; i++) {  // random messages must never write outside the text
    uint8_t d[64]; for (uint8_t &b : d) b = rand(); d[0] = 1; d[1] = 1 + i % 2; if (i % 3) { d[3] %= 6; d[4] %= 12; d[16] %= 12; d[19] %= 45; d[5] %= 24; }
    Nav x; Alert y; int len = rand() % 65;
    RoutePic z; uint8_t e[64]; memcpy(e, d, 64); e[1] = 3; e[4] %= 28; e[5] = i % 30;
    if (readMap(e, len, z) && (z.count < 2 || z.count > 26 || z.you >= z.count)) CHECK(false);
    Trip w; memcpy(e, d, 64); e[1] = 5; e[3] %= 4; e[7] %= 6; e[8] %= 24;
    if (readTrip(e, len, w) && (strlen(w.road) > 20 || w.now > 1439)) CHECK(false);
    RoadPic v; memcpy(e, d, 64); e[1] = 6; e[3] %= 3; e[4] = i % 32;
    if (readRoad(e, len, v) && (v.count < 2 || v.count > 28 || v.end > 1)) CHECK(false);
    Signs u; memcpy(e, d, 64); e[1] = 7; e[3] %= 9; for (int j = 4; j < 22; j += 3) e[j] = 3 + e[j] % 16;
    if (readSigns(e, len, u) && u.count > 6) CHECK(false);
    if (readNav(d, len, x) && strlen(x.road) > 40) CHECK(false);
    if (readAlert(d, len, y) && (strlen(y.line1) > 20 || strlen(y.line2) > 20)) CHECK(false);
  }

  Panel p(7);
  p.begin();
  auto frame = [&](const char *name, auto draw) { p.fillScreen(BLACK); draw(); int r = p.show(); CHECK(r == rowsSeen); save(name); };
  frame("01-turn", [&] { Nav t = n; t.nextArrow = 0; drawTurn(p, t); });
  // the glass must show exactly what was drawn
  for (int y = 0; y < 400; y++) for (int x = 0; x < 240; x++) if (p.getPixel(x, y) != lit(x, y)) CHECK(false);
  checks++;
  p.fillScreen(BLACK); { Nav t = n; t.nextArrow = 0; drawTurn(p, t); }
  CHECK(p.show() == 0);  // same picture again: nothing sent but VCOM
  frame("02-two-turns", [&] { drawTurn(p, n); });
  frame("03-now", [&] { Nav t = n; t.toTurn = 30; drawTurn(p, t); });
  frame("04-long-name", [&] { Nav t = n; t.arrow = A_SLIGHT_LEFT; t.toTurn = 1240; t.nextArrow = 0; strcpy(t.road, "Sahodaran Ayyappan Road Kadavanthra Jn"); drawTurn(p, t); });
  frame("05-roundabout", [&] { Nav t = n; t.arrow = A_ROUNDABOUT; t.exitNo = 2; t.nextArrow = 0; drawTurn(p, t); });
  frame("06-uturn", [&] { Nav t = n; t.arrow = A_UTURN_RIGHT; t.nextArrow = 0; drawTurn(p, t); });
  frame("07-sharp-left", [&] { Nav t = n; t.arrow = A_SHARP_LEFT; t.nextArrow = 0; t.toTurn = 12600; drawTurn(p, t); });
  frame("08-trip", [&] { drawTrip(p, n); });
  auto al = [&](const char *f, uint8_t k, const char *x, const char *y) { frame(f, [&] { Alert t = {}; t.kind = k; strcpy(t.line1, x); strcpy(t.line2, y); drawAlert(p, t, n); }); };
  al("09-service", AL_SERVICE, "Service road", "Keep left");
  al("10-flyover", AL_FLYOVER, "Take flyover", "Keep right");
  al("11-slow", AL_SLOW, "Slow", "1.5 km ahead");
  al("12-call-in", AL_CALL, "Call", "Incoming");
  al("12-call-out", AL_CALL_OUT, "Call", "Outgoing");
  frame("13-lost", [&] { drawMessage(p, I_PHONE_LOST, "Phone lost", "No directions"); });
  frame("14-destination", [&] { Nav t = n; t.arrow = A_DESTINATION; t.nextArrow = 0; t.toTurn = 200; drawTurn(p, t); });
  frame("15-map", [&] { drawMap(p, m, g, n); });
  frame("16-map-long", [&] {
    RoutePic t = {}; t.north = 240; t.count = 7; t.marks = 1u << 31 | 7 << 2;
    const uint8_t xy[7][2] = {{150, 246}, {132, 216}, {112, 190}, {104, 160}, {112, 130}, {96, 104}, {110, 78}}; memcpy(t.xy, xy, sizeof xy);
    Nav u = n; u.toEnd = 86400; Trip v = g; v.minutes = 134; v.traffic = 1; strcpy(v.road, "Sahodaran Ayyappan"); drawMap(p, t, v, u);
  });
  al("17-route", AL_ROUTE, "New route", "4 min longer");
  al("18-battery", AL_BATTERY, "12%", "Phone battery");
  al("63-hot", AL_HOT, "Hot", "Move to shade");
  al("65-too-hot", AL_HOT, "Too hot", "Move to shade");
  frame("64-hot-stopped", [&] { drawMessage(p, I_HOT, "Hot", "Move to shade"); });
  frame("19-straight", [&] { Nav t = n; t.arrow = A_STRAIGHT; t.nextArrow = 0; t.toTurn = 880; drawTurn(p, t); });
  frame("20-waiting", [&] { drawMessage(p, I_PHONE, "Nudge", "Waiting for phone"); });
  frame("21-ready", [&] { drawMessage(p, I_READY, "Ready", "Start on phone"); });
  frame("22-new-route", [&] { drawMessage(p, I_ROUTE, "New route", "Finding the way"); });
  frame("23-no-gps", [&] { drawMessage(p, I_NO_GPS, "No GPS", "No directions"); });
  frame("24-arrived", [&] { drawMessage(p, I_DONE, "Arrived", ""); });
  frame("25-map-east", [&] { RoutePic t = m; t.north = 192; Trip v = g; v.traffic = 0; strcpy(v.road, "Lake Rd"); drawMap(p, t, v, n); });
  frame("25-map-back", [&] {  // the way there starts by going away from it
    RoutePic t = {}; t.north = 128; t.count = 5; t.marks = 1u << 31 | 1 << 3;
    const uint8_t xy[5][2] = {{60, 150}, {60, 84}, {190, 90}, {184, 170}, {180, 240}}; memcpy(t.xy, xy, sizeof xy);
    Trip v = g; v.traffic = 2; drawMap(p, t, v, n);
  });
  // a road's name must never cover the route, you, the end, or leave its part of the screen
  int found = 0;
  for (int k = 0; k < 4000; k++) {
    RoutePic t = {}; t.count = 2 + rand() % 25; t.marks = rand() & 0x3FFFFFF;
    for (int i = 0; i < t.count; i++) { t.xy[i][0] = i ? constrain(t.xy[i-1][0] + rand() % 81 - 40, 26, 214) : 26 + rand() % 189; t.xy[i][1] = i ? constrain(t.xy[i-1][1] + rand() % 61 - 30, 78, 246) : 78 + rand() % 169; }
    Spot q; int w = 40 + rand() % 160;
    if (!nameSpot(t, w, q)) continue;
    found++;
    CHECK(q.x >= 6 && q.x + q.w <= 234 && q.y >= 36 && q.y + q.h <= 260 && !(q.x < 72 && q.y < 72));
    for (int i = 1; i < t.count; i++) for (int j = 0; j <= 100; j++) {
      float X = t.xy[i-1][0] + (t.xy[i][0] - t.xy[i-1][0]) * j / 100.f, Y = t.xy[i-1][1] + (t.xy[i][1] - t.xy[i-1][1]) * j / 100.f;
      if (X > q.x - 5 && X < q.x + q.w + 5 && Y > q.y - 5 && Y < q.y + q.h + 5) CHECK(false);
    }
  }
  CHECK(found > 200);
  frame("32-map-signs", [&] { drawMap(p, m, g, n, k); });
  frame("33-small-signs", [&] { for (int i = 0; i < 11; i++) { int X = 36 + i % 4 * 56, Y = 60 + i / 4 * 60; dot(p, X, Y, 16, WHITE); sign(p, i ? AL_ANIMALS + i - 1 : AL_SLOW, X, Y, 0.24f, BLACK); } });
  {
    static const char *const words[] = {"Elephants", "No two-wheelers", "No night ride", "Landslide", "Broken road", "Hidden bends", "Long climb", "Tea", "Fuel", "Kakki Dam", "Leopard"};
    for (int i = 0; i < 11; i++) { char f[24]; snprintf(f, sizeof f, "%d-sign", i < 10 ? 40 + i : 60); al(f, AL_ANIMALS + i, words[i], "800 m ahead"); }
    for (int i = 0; i < 1000; i++) {  // the road's name must never cover a sign
      Signs t = {}; t.count = 6; for (auto &s : t.at) { s[0] = AL_ANIMALS + rand() % 11; s[1] = 26 + rand() % 189; s[2] = 78 + rand() % 169; }
      RoutePic r = m; r.marks = 0xFFF; Spot q;
      if (nameSpot(r, 90, q, &t)) for (auto &s : t.at) CHECK(s[1] < q.x - 18 || s[1] > q.x + q.w + 18 || s[2] < q.y - 18 || s[2] > q.y + q.h + 18);
    }
  }
  frame("28-road", [&] { Nav t = n; t.toTurn = 300; t.nextArrow = 0; drawRoad(p, h, t); });
  frame("29-road-then", [&] { drawRoad(p, h, n); });
  frame("30-road-end", [&] {
    RoadPic t = {}; t.end = 1; t.count = 4;
    const uint8_t xy[4][2] = {{128, 208}, {130, 150}, {110, 110}, {112, 70}}; memcpy(t.xy, xy, sizeof xy);
    Nav u = n; u.arrow = A_DESTINATION; u.nextArrow = 0; u.toTurn = 90; strcpy(u.road, "Destination"); drawRoad(p, t, u);
  });
  frame("31-road-long-name", [&] { Nav t = n; t.toTurn = 2400; t.arrow = A_ROUNDABOUT; t.exitNo = 2; t.nextArrow = 0; strcpy(t.road, "Sahodaran Ayyappan Road Kadavanthra Jn"); drawRoad(p, h, t); });

  // which screen shows when: the same rules the board runs
  auto same = [&](Device &d, uint32_t t, auto want) {
    d.draw(p, t, true);
    std::vector<uint8_t> got(p.getBuffer(), p.getBuffer() + 12000);
    p.fillScreen(BLACK); want();
    return !memcmp(got.data(), p.getBuffer(), 12000);
  };
  uint8_t near[sizeof known], now[sizeof known], stop[sizeof known];
  memcpy(near, known, sizeof known); near[6] = 80; near[7] = 0;   // 80 m to the turn
  memcpy(now, known, sizeof known); now[6] = 30; now[7] = 0;      // 30 m
  memcpy(stop, known, sizeof known); stop[3] = STOPPED;
  Nav close = n, atTurn = n; close.toTurn = 80; atTurn.toTurn = 30;
  Device d;
  d.paired = true;
  CHECK(same(d, 0, [&] { drawMessage(p, I_PHONE, "Nudge", "Phone connected"); }));
  d.receive(known, sizeof known, 1000);
  CHECK(same(d, 1000, [&] { drawTurn(p, n); }));                  // no road sent: the arrow
  d.receive(ahead, sizeof ahead, 1000);
  CHECK(same(d, 1000, [&] { drawRoad(p, h, n); }));
  CHECK(same(d, 5000, [&] { drawTurn(p, n); }));                  // the road is 4 s old: back to the arrow
  CHECK(same(d, 6001, [&] { drawMessage(p, I_PHONE_LOST, "Phone lost", "No directions"); }));
  d.receive(known, sizeof known, 7000); d.receive(ahead, sizeof ahead, 7000);
  d.receive(route, sizeof route, 7000); d.receive(left, sizeof left, 7000);
  d.turn(1);
  CHECK(same(d, 7000, [&] { drawMap(p, m, g, n); }));
  d.receive(marks, sizeof marks, 7000);
  CHECK(same(d, 7000, [&] { drawMap(p, m, g, n, k); }));
  d.turn(1); d.turn(1);
  CHECK(d.view == 2 && same(d, 7000, [&] { drawTrip(p, n); }));
  uint8_t ring[sizeof call]; memcpy(ring, call, sizeof call);
  d.receive(ring, sizeof ring, 7000);
  CHECK(same(d, 7000, [&] { drawAlert(p, a, n); }));
  d.receive(near, sizeof near, 7100);
  CHECK(same(d, 7100, [&] { drawRoad(p, h, close); }));            // a close turn hides the alert and the trip list
  d.receive(now, sizeof now, 7200);
  CHECK(same(d, 7200, [&] { drawTurn(p, atTurn); }));              // "Now"
  d.receive(stop, sizeof stop, 7300);
  CHECK(!d.haveRoad && !d.haveMap && same(d, 7300, [&] { drawMessage(p, I_READY, "Ready", "Start on phone"); }));
  ride = {1, 14};
  frame("26-bicycle-trip", [&] { Nav t = n; t.toTurn = 180; t.nextArrow = A_SLIGHT_RIGHT; drawTrip(p, t); });
  frame("27-bicycle-ready", [&] { drawMessage(p, I_BICYCLE, "Ready", "Start on phone"); });
  ride = {0, 255};

  // settings, light, lock screen and off
  const uint8_t set[] = {1,9,5,4,0,3,4,1,0,1,3}, point[] = {1,12,6,32,0x2c,1,0,0}, fast[] = {1,4,7,0,42};  // from PacketTest.java
  auto act = [](uint8_t what, uint8_t v) { return std::vector<uint8_t>{1, 11, 0, what, v}; };
  { Settings t; CHECK(readSettings(set, sizeof set, t) && t.count == 4 && t.screens[1] == S_SPEED && t.press == 1 && t.flags == 3);
    for (unsigned i = 0; i < sizeof set; i++) CHECK(!readSettings(set, i, t));
    auto bad = [&](int at, uint8_t v) { uint8_t b[sizeof set]; memcpy(b, set, sizeof b); b[at] = v; return !readSettings(b, sizeof b, t); };
    CHECK(bad(3, 0) && bad(3, 6) && bad(4, 1) && bad(5, 4) && bad(6, 5) && bad(9, 2)); }
  { Pointer t; CHECK(readPointer(point, sizeof point, t) && t.bearing == 32 && t.metres == 300 && !readPointer(point, 7, t)); }
  { uint8_t w, v; auto a = act(6, 0); CHECK(!readAction(a.data(), 5, w, v)); a = act(DO_LIGHT, 4); CHECK(!readAction(a.data(), 5, w, v)); a = act(DO_SHOW, 5); CHECK(!readAction(a.data(), 5, w, v)); }
  CHECK(crc32((const uint8_t *)"123456789", 9) == 0xCBF43926);
  auto tell = [&](Device &d, std::vector<uint8_t> a, uint32_t t) { d.receive(a.data(), a.size(), t); };
  Device e;
  e.paired = true;
  CHECK(e.level() == 0);
  e.press(0); CHECK(e.light == 2 && e.level() == 1);
  e.press(0); CHECK(e.level() == 2);
  e.press(0); CHECK(e.light == 1 && e.level() == 0);
  e.press(0); CHECK(e.level() == 1);
  e.receive(known, sizeof known, 100);
  CHECK(same(e, 100, [&] { drawTurn(p, n); drawLamp(p, 1, 304); }) && same(e, 1600, [&] { drawTurn(p, n); }));
  e.receive(stop, sizeof stop, 200); CHECK(e.light == 0);          // the ride stopped: back to auto
  e.settings.flags = 3; CHECK(e.level() == 1);                      // auto, and it is dark
  e.press(0); CHECK(e.light == 1 && e.level() == 0);
  e.receive(set, sizeof set, 300); CHECK(e.settings.count == 4);
  e.light = 0; e.lamp = false;
  e.press(0); CHECK(e.view == 1 && e.light == 0);                   // press is now "next screen"
  e.receive(known, sizeof known, 400);
  CHECK(same(e, 400, [&] { drawTurn(p, n); }));                     // no speed yet: the next turn
  e.receive(fast, sizeof fast, 400);
  CHECK(same(e, 400, [&] { drawSpeed(p, {0, 42}, n); }));
  e.press(0); e.receive(point, sizeof point, 400);
  CHECK(same(e, 400, [&] { drawCompass(p, {32, 300}, n); }));
  e.receive(known, sizeof known, 5500); CHECK(same(e, 5500, [&] { drawTurn(p, n); }));  // an old direction is never shown
  e.press(0); e.press(0); CHECK(e.view == 0);
  tell(e, act(DO_SHOW, 3), 5500); CHECK(e.view == 3);
  { uint8_t less[sizeof set] = {1,9,5,2,0,3,0,0,0,0,1}; e.receive(less, sizeof less, 5500); CHECK(e.view == 1); }
  tell(e, act(DO_SHOW, 3), 5500); CHECK(e.view == 1);               // there is no fourth screen any more
  tell(e, act(DO_LIGHT, 3), 5500); CHECK(e.level() == 2);
  // the picture, in 215 pieces
  static PictureIn in;
  static uint8_t pic[PICTURE]; for (uint8_t &b : pic) b = rand();
  auto piece = [&](int i) { std::vector<uint8_t> v = {1, 10, 0, (uint8_t)i}; v.insert(v.end(), pic + i * PIECE, pic + min<int>(PICTURE, (i + 1) * PIECE)); return v; };
  auto give = [&](int i) { auto v = piece(i); return in.add(v.data(), v.size()); };
  for (int i = 0; i < 215; i++) if (i != 100) CHECK(!give(i));      // one is missing: no picture
  for (int i = 0; i < 40; i++) CHECK(!give(i));
  for (int i = 0; i < 215; i++) CHECK(give(i) == (i == 214));       // started again and whole
  CHECK(!memcmp(in.dots, pic, PICTURE));
  for (int i = 0; i < 100000; i++) { uint8_t r[64]; for (uint8_t &b : r) b = rand(); r[0] = 1; r[1] = 10; if (i & 1) r[3] = in.next; in.add(r, rand() % 65); }
  e.setPicture(pic);
  uint8_t st[STATUS]; e.status(st); CHECK(st[7] == 0 && st[8] == SOFTWARE[0]); CHECK(st[0] == 1 && st[1] == 1 && st[2] == 3 && rd32(st + 3) == crc32(pic, PICTURE));
  tell(e, act(DO_OFF, 0), 5600);
  CHECK(e.off && e.level() == 0 && e.light == 0);
  CHECK(same(e, 5600, [&] { p.drawBitmap(0, 0, pic, 240, 400, WHITE); }));
  p.fillScreen(BLACK); e.draw(p, 5600, true); CHECK(p.getPixel(0, 0) == (pic[0] >> 7) && p.getPixel(239, 399) == (pic[PICTURE - 1] & 1));
  e.receive(known, sizeof known, 5700); e.turn(1); CHECK(e.off && !e.haveNav && e.view == 1);
  e.settings.flags = 0; CHECK(same(e, 5700, [&] {}));                // "show when off" is switched off: black
  e.press(5800); CHECK(!e.off && same(e, 5800, [&] { drawMessage(p, I_PHONE, "Nudge", "Phone connected"); }));
  // holding the dial, pairing, the name and reset
  {
    Device h;
    strcpy(h.firstName, "Nudge 27"); strcpy(h.name, "Nudge 27");
    CHECK(same(h, 0, [&] { drawBoard(p, "To pair", "Hold the dial"); }));
    h.paired = true;
    CHECK(!h.hold(500, 500) && !h.off); h.letGo(500, 500); CHECK(!h.off && h.light == 2);       // short: the light
    CHECK(!h.hold(1399, 0) && !h.off && !h.hold(1400, 0) && h.off && !h.longHold); h.letGo(1600, 0); CHECK(h.off);  // 1.4 s: off
    CHECK(!h.hold(100, 0)); h.letGo(100, 0); CHECK(!h.off && !h.pairing);                      // a press: on again
    CHECK(!h.hold(1500, 0) && h.off && !h.hold(4000, 0) && h.longHold);
    CHECK(same(h, 4000, [&] { drawBoard(p, "Keep holding", "Pairing"); }));
    h.letGo(9000, 0); CHECK(h.off && !h.pairing && !h.longHold);                               // let go too early: off
    CHECK(!h.hold(9999, 0) && h.hold(10000, 20000) && h.pairing && !h.off && h.paired);         // 10 s from off
    CHECK(same(h, 20000, [&] { drawBoard(p, "Pairing", "Nudge 27"); }));
    uint8_t s[STATUS]; h.status(s); CHECK(s[7] == 1);
    h.tick(139999); CHECK(h.pairing); h.tick(140000); CHECK(!h.pairing && h.paired);           // 2 minutes, the old phone stays
    h.startPairing(0xFFFFFF00u); h.tick(1000); CHECK(h.pairing);                                // the clock starts again from 0
    strcpy(h.code, "012345"); h.tick(200000); CHECK(h.pairing);                                 // not while a code is typed
    CHECK(same(h, 200000, [&] { drawBoard(p, "Code", "012 345"); }));
    h.receive(known, sizeof known, 200000); CHECK(same(h, 200000, [&] { drawBoard(p, "Code", "012 345"); }));
    CHECK(!h.hold(1500, 0) && h.off && !h.pairing && !h.code[0]); h.letGo(1500, 0); h.press(0);
    std::vector<uint8_t> name = {1, 13, 0, 8, 'R', 'e', 'd', ' ', 'b', 'i', 'k', 'e'};
    tell(h, name, 0); CHECK(h.renamed && !strcmp(h.name, "Red bike"));
    for (auto bad : {std::vector<uint8_t>{1, 13, 0, 0, 'x'}, {1, 13, 0, 13, 'x', 'x', 'x', 'x', 'x', 'x', 'x', 'x', 'x', 'x', 'x', 'x', 'x'}, {1, 13, 0, 3, 'a', 'b'}, {1, 13, 0, 1, ' '}, {1, 13, 0}})
      { h.renamed = false; tell(h, bad, 0); CHECK(!h.renamed && !strcmp(h.name, "Red bike")); }
    tell(h, act(DO_KEEP, 0), 0); CHECK(h.keep && !h.wipe && !h.off);
    tell(h, act(DO_RESET, 1), 0); CHECK(!h.wipe);
    tell(h, act(DO_RESET, 0), 0); CHECK(h.wipe && !h.off);
    h.setPicture(pic); h.reset(5); CHECK(!h.paired && h.pairing && !h.pictureCrc && !strcmp(h.name, "Nudge 27") && h.settings.count == 3);
    h.tick(120005); CHECK(!h.pairing && same(h, 120005, [&] { drawBoard(p, "To pair", "Hold the dial"); }));
  }
  {  // the phone comes back: short gaps keep the arrow, long ones clear it
    static Device j;
    j.paired = true;
    j.receive(known, sizeof known, 1000);
    j.joined(4000); CHECK(j.haveNav);
    j.joined(7000); CHECK(!j.haveNav);
  }
  {  // too warm: shown for 8 s, again after 10 minutes, and a close turn comes first
    static Device w;
    w.paired = true;
    uint8_t s[STATUS];
    Alert hot = {AL_HOT, 0, "Hot", "Move to shade"};
    w.heat(49, 0); w.status(s); CHECK(!w.hot && s[10] == 0);
    w.heat(50, 1000); w.status(s); CHECK(w.hot && s[10] == 1);
    CHECK(same(w, 1000, [&] { drawMessage(p, I_HOT, "Hot", "Move to shade"); }) && same(w, 9000, [&] { drawMessage(p, I_PHONE, "Nudge", "Phone connected"); }));
    w.receive(known, sizeof known, 20000); w.heat(46, 20000); CHECK(w.hot && same(w, 20000, [&] { drawTurn(p, n); }));   // told already
    w.receive(known, sizeof known, 601000); w.heat(53, 601000); CHECK(w.hot == 1);
    CHECK(same(w, 601000, [&] { drawAlert(p, hot, n); }));
    w.receive(call, sizeof call, 601000); CHECK(same(w, 601000, [&] { drawAlert(p, hot, n); }));                          // before a call
    w.receive(near, sizeof near, 602000); CHECK(same(w, 602000, [&] { drawTurn(p, close); }));                            // after a turn
    w.heat(45, 603000); w.status(s); CHECK(!w.hot && s[10] == 0);
    w.heat(60, 604000); w.status(s); CHECK(s[10] == 2 && same(w, 610000, [&] { drawMessage(p, I_HOT, "Too hot", "Move to shade"); }));
    w.heat(52, 660000); CHECK(w.hot == 2 && w.hotAt == 604000); w.heat(56, 724000); CHECK(w.hotAt == 724000);              // every 2 minutes
    w.heat(51, 784000); CHECK(w.hot == 1 && w.hotAt == 724000); w.heat(54, 844000); CHECK(w.hot == 2 && w.hotAt == 844000);  // worse again: at once
                      // phone lost, and hot
    w.turnOff(); CHECK(same(w, 844000, [&] {}));                                                                          // off: nothing
    w.off = false; w.startPairing(844000); CHECK(same(w, 844000, [&] { drawBoard(p, "Pairing", w.name); }));
    w.heat(-20, 0); CHECK(!w.hot);
    w.tooHot = 55; w.heat(54, 0); CHECK(w.hot == 1); w.heat(55, 0); CHECK(w.hot == 2); w.heat(53, 0); CHECK(w.hot == 2); w.heat(52, 0); CHECK(w.hot == 1); w.heat(45, 0);  // the real board
    uint8_t fake[sizeof call]; memcpy(fake, call, sizeof call); fake[3] = AL_HOT; Alert t; CHECK(!readAlert(fake, sizeof fake, t));
  }
  // everything at once, in any order: nothing may clash
  {
    static Device z;
    z.paired = true;
    uint32_t t = 0xFFFF0000u;                                      // the clock goes past its end on the way
    for (int i = 0; i < 60000; i++) {
      t += rand() % 3000;
      const Device &c = z;
      switch (rand() % 12) {
        case 0: { const bool was = z.off; const uint32_t ms = rand() % 1400; CHECK(!z.hold(ms, t)); z.letGo(ms, t); CHECK(!z.off && (was || !z.longHold)); break; }
        case 1: { const bool owner = z.paired; for (uint32_t ms = 0; ms < 1400u + rand() % 8600; ms += 200) CHECK(!z.hold(ms, t)); z.letGo(9999, t); CHECK(z.paired == owner && !z.longHold); break; }
        case 2: { const bool owner = z.paired; uint32_t ms = 0; while (!z.hold(ms, t)) ms += 100; CHECK(ms == 10000 && z.pairing && !z.off && z.paired == owner); break; }
        case 3: z.turn(rand() % 2 ? 1 : -1); break;
        case 4: if (z.pairing) strcpy(z.code, "123456"); break;
        case 5: if (z.code[0]) { z.code[0] = 0; if (rand() % 2) { z.paired = true; z.pairing = false; } } break;
        case 6: { const bool p0 = z.pairing, o0 = z.paired; tell(z, act(1 + rand() % 5, 0), t); CHECK(z.paired == o0 && (z.pairing == p0 || z.off)); break; }
        case 7: if (z.wipe) { z.wipe = false; z.reset(t); CHECK(z.pairing && !z.paired); } break;
        case 8: z.receive(call, sizeof call, t); break;
        case 9: z.receive(rand() % 3 ? known : stop, rand() % 3 ? sizeof known : sizeof stop, t); break;
        case 10: z.receive(set, sizeof set, t); break;
        default: z.tick(t); z.heat(rand() % 70, t);
      }
      CHECK(!(c.off && (c.pairing || c.code[0] || c.level() || c.haveNav)));  // off is off
      CHECK(!c.code[0] || c.pairing);                                        // a code only while pairing
      CHECK(c.view < c.settings.count);
      if (i % 20 == 0) { p.fillScreen(BLACK); z.draw(p, t, rand() % 2); }
    }
  }
  frame("57-to-pair", [&] { drawBoard(p, "To pair", "Hold the dial"); });
  frame("58-keep-holding", [&] { drawBoard(p, "Keep holding", "Pairing"); });
  frame("59-pairing", [&] { drawBoard(p, "Pairing", "Nudge 27"); });
  frame("60-long-name", [&] { drawBoard(p, "Pairing", "WWWWWWWWWWWW"); });
  frame("62-connected", [&] { drawMessage(p, I_PHONE, "Nudge", "Phone connected"); });
  frame("61-code", [&] { drawBoard(p, "Code", "645 328"); });
  frame("50-speed", [&] { drawSpeed(p, {0, 42}, n); });
  frame("51-speed-fast", [&] { drawSpeed(p, {0, 128}, n); });
  frame("52-compass", [&] { drawCompass(p, {32, 3400}, n); });
  frame("53-compass-far", [&] { drawCompass(p, {200, 128000}, n); });
  frame("54-light-low", [&] { drawTurn(p, n); drawLamp(p, 1, 304); });
  frame("55-light-high", [&] { drawMap(p, m, g, n); drawLamp(p, 2, 264); });
  frame("56-light-off", [&] { drawTurn(p, n); drawLamp(p, 0, 304); });
  frame("66-red-mark", [&] { drawBoard(p, "Red mark up", "Press"); });
  frame("67-update", [&] { drawBoard(p, "USB", "Update"); });
  printf("%d checks passed\n", checks);
}
