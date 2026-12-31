// Draws the screens: light on black, 240 wide and 400 tall. The lowest part is left for the dial.
// Style: Swiss grid, Apple-like shapes. Everything starts on one left line; one line weight; a light card for the next turn.
#pragma once
#include "inter.h"
#include "panel.h"
#include "protocol.h"

const uint16_t BLACK = 0, WHITE = 1;
const int LEFT_EDGE = 14, WIDE = 214;

struct Pt { float x, y; };

// A bicycle is slower, so everything happens closer to the turn.
static Ride ride = {0, 255};
static uint32_t nowAt() { return ride.bicycle ? 25 : 50; }     // metres: the whole screen lights up
static inline uint32_t closeAt() { return ride.bicycle ? 60 : 100; }  // the arrow hides everything else
static uint32_t barFull() { return ride.bicycle ? 250 : 500; }

// ---------- lines with round ends ----------
static void dot(Panel &p, float x, float y, float r, uint16_t col) { p.fillCircle(lroundf(x), lroundf(y), lroundf(r), col); }

static void line(Panel &p, Pt a, Pt b, float w, uint16_t col) {
  float dx = b.x - a.x, dy = b.y - a.y, l = sqrtf(dx * dx + dy * dy);
  dot(p, a.x, a.y, w / 2 - 0.5f, col);
  dot(p, b.x, b.y, w / 2 - 0.5f, col);
  if (l < 0.5f) return;
  float nx = -dy / l * w / 2, ny = dx / l * w / 2;
  auto r = [](float v) { return (int)lroundf(v); };
  p.fillTriangle(r(a.x + nx), r(a.y + ny), r(a.x - nx), r(a.y - ny), r(b.x + nx), r(b.y + ny), col);
  p.fillTriangle(r(a.x - nx), r(a.y - ny), r(b.x - nx), r(b.y - ny), r(b.x + nx), r(b.y + ny), col);
}

// A line through the points with rounded corners and an open arrowhead at the end.
static void path(Panel &p, const Pt *q, int n, float cx, float cy, float s, bool mirror, uint16_t col) {
  const float w = 20 * s;
  auto at = [&](int i) { return Pt{cx + (mirror ? -q[i].x : q[i].x) * s, cy + q[i].y * s}; };
  Pt from = at(0);
  for (int i = 1; i < n; i++) {
    Pt to = at(i);
    if (i < n - 1) {  // round the corner with a small curve
      Pt next = at(i + 1);
      float l1 = hypotf(to.x - from.x, to.y - from.y), l2 = hypotf(next.x - to.x, next.y - to.y);
      float r = min(30 * s, min(l1, l2) * 0.5f);
      Pt a = {to.x + (from.x - to.x) / l1 * r, to.y + (from.y - to.y) / l1 * r};
      Pt b = {to.x + (next.x - to.x) / l2 * r, to.y + (next.y - to.y) / l2 * r};
      line(p, from, a, w, col);
      Pt last = a;
      for (int k = 1; k <= 8; k++) {
        float t = k / 8.f, u = 1 - t;
        Pt c = {u * u * a.x + 2 * u * t * to.x + t * t * b.x, u * u * a.y + 2 * u * t * to.y + t * t * b.y};
        line(p, last, c, w, col);
        last = c;
      }
      from = b;
    } else {
      line(p, from, to, w, col);
      float a = atan2f(to.y - from.y, to.x - from.x);
      for (float side = -0.75f; side < 1; side += 1.5f) line(p, to, {to.x - cosf(a + side) * 46 * s, to.y - sinf(a + side) * 46 * s}, w, col);
    }
  }
}

// ---------- text ----------
static const GFXfont *const sizes[] = {&Inter24, &Inter35, &Inter47, &Inter70, &Inter94, &Inter24Medium};
const int LABEL = 5;  // the lighter letters, for second-rank text
enum Align { LEFT, CENTRE };

static int widthOf(Panel &p, const char *t, int size) {
  int16_t x, y; uint16_t w, h;
  p.setTextWrap(false);
  p.setFont(sizes[size]);
  p.getTextBounds(t, 0, 0, &x, &y, &w, &h);
  return w;
}

static void put(Panel &p, const char *t, int x, int baseline, int size, uint16_t col, Align align = LEFT) {
  int16_t bx, by; uint16_t w, h;
  p.setTextWrap(false);
  p.setFont(sizes[size]);
  p.setTextColor(col);
  p.getTextBounds(t, 0, 0, &bx, &by, &w, &h);
  p.setCursor(x - bx - (align == CENTRE ? w / 2 : 0), baseline);
  p.print(t);
}

// Starts at the biggest allowed size and steps down until it fits; as a last resort drops the last words.
static void text(Panel &p, const char *t, int x, int baseline, int maxW, int size, uint16_t col, Align align = LEFT) {
  char b[42];
  strncpy(b, t, sizeof b - 1);
  b[sizeof b - 1] = 0;
  while (b[0] && widthOf(p, b, size) > maxW) {
    if (size > 0) { size--; continue; }
    char *space = strrchr(b, ' ');
    if (space) *space = 0; else b[strlen(b) - 1] = 0;
  }
  put(p, b, x, baseline, size, col, align);
}

static void label(Panel &p, const char *t, int x, int baseline, int maxW, uint16_t col) {
  char b[42];
  strncpy(b, t, sizeof b - 1);
  b[sizeof b - 1] = 0;
  while (b[0] && widthOf(p, b, LABEL) > maxW) {
    char *space = strrchr(b, ' ');
    if (space) *space = 0; else b[strlen(b) - 1] = 0;
  }
  put(p, b, x, baseline, LABEL, col);
}

// A road name: one line if it fits, otherwise two smaller ones.
static void roadName(Panel &p, const char *t, int x, int maxW, uint16_t col) {
  if (widthOf(p, t, 1) <= maxW) { put(p, t, x, 346, 1, col); return; }
  if (widthOf(p, t, 0) <= maxW) { put(p, t, x, 342, 0, col); return; }
  char first[42];
  strncpy(first, t, sizeof first - 1);
  first[sizeof first - 1] = 0;
  char *space;
  while (widthOf(p, first, 0) > maxW && (space = strrchr(first, ' '))) *space = 0;
  text(p, first, x, 330, maxW, 0, col);
  if (strlen(first) < strlen(t)) text(p, t + strlen(first) + 1, x, 358, maxW, 0, col);
}

static uint32_t rounded(uint32_t m) { return m < 1000 ? (m + 5) / 10 * 10 : (m + 50) / 100 * 100; }

static void distanceText(uint32_t m, char *out, size_t n) {
  m = rounded(m);
  if (m < 1000) snprintf(out, n, "%lu m", (unsigned long)m);
  else if (m < 10000) snprintf(out, n, "%lu.%lu km", (unsigned long)(m / 1000), (unsigned long)(m % 1000 / 100));
  else snprintf(out, n, "%lu km", (unsigned long)((m + 500) / 1000));
}

static void clockText(uint16_t minute, char *out, size_t n) { snprintf(out, n, "%u:%02u", (minute / 60 + 11) % 12 + 1, minute % 60); }

// A big number with a smaller unit on the same line.
static void distance(Panel &p, uint32_t m, int x, int baseline, int maxW, int size, uint16_t col) {
  char d[16];
  distanceText(m, d, sizeof d);
  char *unit = strchr(d, ' ');
  *unit++ = 0;
  const int gap = 7;
  while (size > 0 && widthOf(p, d, size) + gap + widthOf(p, unit, max(0, size - 3)) > maxW) size--;
  int w = widthOf(p, d, size);
  put(p, d, x, baseline, size, col);
  put(p, unit, x + w + gap, baseline, max(0, size - 3), col);
}

// ---------- signs ----------
static void arrow(Panel &p, uint8_t kind, uint8_t exitNo, float x, float y, float s, uint16_t col) {
  // Drawn turning right; the left ones are mirrored.
  static const Pt straight[] = {{0, 70}, {0, -58}};
  static const Pt turn[] = {{-40, 70}, {-40, -24}, {50, -24}};
  static const Pt slight[] = {{-22, 70}, {-22, 14}, {32, -48}};
  static const Pt sharp[] = {{-38, 70}, {-38, -60}, {42, 28}};
  static const Pt uturn[] = {{-38, 70}, {-38, -50}, {34, -50}, {34, 34}};
  const uint16_t back = col == WHITE ? BLACK : WHITE;
  switch (kind) {
    case A_STRAIGHT: path(p, straight, 2, x, y, s, false, col); break;
    case A_LEFT: case A_RIGHT: path(p, turn, 3, x, y, s, kind == A_LEFT, col); break;
    case A_SLIGHT_LEFT: case A_SLIGHT_RIGHT: path(p, slight, 3, x, y, s, kind == A_SLIGHT_LEFT, col); break;
    case A_SHARP_LEFT: case A_SHARP_RIGHT: path(p, sharp, 3, x, y, s, kind == A_SHARP_LEFT, col); break;
    case A_UTURN_LEFT: case A_UTURN_RIGHT: path(p, uturn, 4, x, y, s, kind == A_UTURN_LEFT, col); break;
    case A_ROUNDABOUT: {
      line(p, {x, y + 34 * s}, {x, y + 70 * s}, 20 * s, col);
      dot(p, x, y - 8 * s, 58 * s, col);
      dot(p, x, y - 8 * s, 40 * s, back);
      if (exitNo) { char e[4]; snprintf(e, sizeof e, "%u", exitNo); int z = s > 1 ? 3 : 0; put(p, e, x, y - 8 * s + (z ? 25 : 9), z, col, CENTRE); }
      break;
    }
    case A_DESTINATION: {
      for (int i = 0; i <= 12; i++) dot(p, x, y - 20 * s + i * 7 * s, (46 - i * 3.4f) * s, col);
      dot(p, x, y - 20 * s, 17 * s, back);
      break;
    }
  }
}

// Where to put an arrow so that its left side sits on the grid line x.
static float onGrid(uint8_t kind, float x, float s) {
  static const uint8_t reach[] = {0, 44, 60, 50, 46, 32, 53, 48, 48, 77, 58, 46};
  return x + reach[kind <= A_DESTINATION ? kind : 0] * s;
}

// How close the turn is: a bar on the grid line that shrinks over the last 500 m (250 m on a bicycle).
static void bar(Panel &p, uint32_t toTurn) {
  int w = max(8, (int)(212 * min(rounded(toTurn), barFull()) / barFull()));
  p.fillRoundRect(LEFT_EDGE, 372, w, 8, 4, WHITE);
}

enum Icon { I_PHONE, I_PHONE_LOST, I_READY, I_ROUTE, I_NO_GPS, I_DONE, I_CALL, I_CALL_OUT, I_BATTERY, I_BICYCLE, I_HOT };

static void curve(Panel &p, Pt a, Pt mid, Pt b, float w, uint16_t col) {
  Pt last = a;
  for (int k = 1; k <= 14; k++) {
    float t = k / 14.f, u = 1 - t;
    Pt c = {u * u * a.x + 2 * u * t * mid.x + t * t * b.x, u * u * a.y + 2 * u * t * mid.y + t * t * b.y};
    line(p, last, c, w, col);
    last = c;
  }
}

static void frame(Panel &p, float x, float y, float w, float h, float r, float thick) {
  p.fillRoundRect(x, y, w, h, r, WHITE);
  p.fillRoundRect(x + thick, y + thick, w - 2 * thick, h - 2 * thick, r - thick, BLACK);
}

// One family: 11 pixel lines, round ends, about 100 pixels high. x is the left side, y the middle.
static void icon(Panel &p, Icon kind, float x, float y) {
  const float W = 11;
  switch (kind) {
    case I_PHONE: case I_PHONE_LOST:
      frame(p, x + (kind == I_PHONE ? 0 : 18), y - 52, 62, 104, 17, W);
      p.fillRoundRect(x + (kind == I_PHONE ? 21 : 39), y + 27, 20, 6, 3, WHITE);
      break;
    case I_READY: case I_NO_GPS: {  // a location arrow, outline only
      const Pt q[] = {{x + 92, y - 43}, {x + 7, y - 9}, {x + 45, y + 4}, {x + 58, y + 42}};
      for (int i = 0; i < 4; i++) line(p, q[i], q[(i + 1) % 4], W, WHITE);
      break;
    }
    case I_ROUTE:
      curve(p, {x + 16, y + 34}, {x + 78, y + 40}, {x + 50, y}, W, WHITE);
      curve(p, {x + 50, y}, {x + 22, y - 40}, {x + 84, y - 34}, W, WHITE);
      dot(p, x + 16, y + 34, 16, WHITE);
      dot(p, x + 84, y - 34, 16, WHITE);
      dot(p, x + 84, y - 34, 7, BLACK);
      break;
    case I_DONE:
      dot(p, x + 52, y, 52, WHITE);
      dot(p, x + 52, y, 52 - W, BLACK);
      line(p, {x + 32, y + 2}, {x + 46, y + 17}, W, WHITE);
      line(p, {x + 46, y + 17}, {x + 73, y - 15}, W, WHITE);
      break;
    case I_CALL: case I_CALL_OUT: {  // a handset, outline only, with an arrow: in for incoming, out for outgoing
      const Pt q[] = {{13, 14}, {35, 14}, {45, 38}, {32, 49}, {40, 61}, {52, 69}, {63, 56}, {87, 66}, {87, 88}};
      auto at = [&](int i) { return Pt{x - 6 + q[i].x, y - 51 + q[i].y}; };
      for (int i = 1; i < 9; i++) line(p, at(i - 1), at(i), W - 1, WHITE);
      curve(p, at(8), {x + 6, y + 42}, at(0), W - 1, WHITE);
      const Pt low = {x + 60, y - 9}, high = {x + 94, y - 43}, tip = kind == I_CALL ? low : high;
      const float d = kind == I_CALL ? 23 : -23;
      line(p, low, high, W - 1, WHITE);
      line(p, tip, {tip.x + d, tip.y}, W - 1, WHITE);
      line(p, tip, {tip.x, tip.y - d}, W - 1, WHITE);
      break;
    }
    case I_BATTERY:
      frame(p, x, y - 31, 100, 62, 18, W);
      p.fillRoundRect(x + 18, y - 13, 14, 26, 5, WHITE);
      p.fillRoundRect(x + 105, y - 12, 8, 24, 4, WHITE);
      break;
    case I_HOT:  // a thermometer, nearly full
      frame(p, x + 14, y - 52, 38, 84, 19, W);
      dot(p, x + 33, y + 28, 30, WHITE);
      dot(p, x + 33, y + 28, 30 - W, BLACK);
      p.fillRect(x + 14 + W, y - 4, 38 - 2 * W, 24, BLACK);
      dot(p, x + 33, y + 28, 11, WHITE);
      line(p, {x + 33, y - 22}, {x + 33, y + 28}, 8, WHITE);
      for (int i = 0; i < 3; i++) line(p, {x + 70, y - 38 + i * 20}, {x + 84, y - 38 + i * 20}, 9, WHITE);
      break;
    case I_BICYCLE: {
      const float F = 8;
      for (float wx = x + 25; wx < x + 94; wx += 68) { dot(p, wx, y + 18, 25, WHITE); dot(p, wx, y + 18, 17, BLACK); }
      const Pt rear = {x + 25, y + 18}, front = {x + 93, y + 18}, crank = {x + 55, y + 18}, seat = {x + 43, y - 18}, head = {x + 80, y - 18};
      line(p, rear, crank, F, WHITE); line(p, crank, seat, F, WHITE); line(p, seat, rear, F, WHITE);
      line(p, seat, head, F, WHITE); line(p, crank, head, F, WHITE); line(p, {x + 76, y - 32}, front, F, WHITE);
      line(p, seat, {x + 39, y - 30}, F, WHITE); line(p, {x + 30, y - 31}, {x + 49, y - 31}, F, WHITE);
      line(p, {x + 76, y - 32}, {x + 90, y - 36}, F, WHITE);
      break;
    }
  }
  if (kind == I_PHONE_LOST || kind == I_NO_GPS) {
    line(p, {x + 6, y - 44}, {x + 94, y + 44}, W + 16, BLACK);
    line(p, {x + 6, y - 44}, {x + 94, y + 44}, W, WHITE);
  }
}

// Warnings and stops, in a box of 100 pixels when s is 1. x, y is the middle. Drawn small on the map and big as an alert.
// Round and friendly: filled shapes, soft corners. Faces and other small parts only show when there is room for them.
static void sign(Panel &p, uint8_t kind, float x, float y, float s, uint16_t ink) {
  const uint16_t back = ink == WHITE ? BLACK : WHITE;
  const bool big = s > 0.5f;
  const float gap = max(5.f, 1.4f / s);  // the thin line between two filled shapes, never lost at the small size
  auto at = [&](float a, float b) { return Pt{x + a * s, y + b * s}; };
  auto seg = [&](float a, float b, float c, float d, float w, uint16_t col) { line(p, at(a, b), at(c, d), max(2.f, w * s), col); };
  auto bow = [&](float a, float b, float mx, float my, float c, float d, float w, uint16_t col) { curve(p, at(a, b), at(mx, my), at(c, d), max(2.f, w * s), col); };
  auto spot = [&](float a, float b, float r, uint16_t col) { dot(p, x + a * s, y + b * s, max(1.f, r * s), col); };
  auto box = [&](float a, float b, float w, float h, float r, uint16_t col) {
    p.fillRoundRect(lroundf(x + a * s), lroundf(y + b * s), max(1L, lroundf(w * s)), max(1L, lroundf(h * s)), lroundf(r * s), col); };
  auto soft = [&](Pt a, Pt b, Pt c, float r, uint16_t col) {  // a triangle with round corners
    p.fillTriangle(lroundf(a.x), lroundf(a.y), lroundf(b.x), lroundf(b.y), lroundf(c.x), lroundf(c.y), col);
    line(p, a, b, 2 * r * s, col); line(p, b, c, 2 * r * s, col); line(p, c, a, 2 * r * s, col);
  };
  switch (kind) {
    case AL_ANIMALS:  // a little elephant's face
      spot(-31, -14, 23, ink); spot(31, -14, 23, ink);
      spot(-29, 2, 16, ink); spot(29, 2, 16, ink);
      spot(0, -10, 29 + gap, back);
      spot(0, -10, 29, ink);
      bow(0, 8, 0, 44, 22, 38, 17 + 2 * gap, back);
      box(-19, -8, 38, 22, 11, ink);
      bow(0, 6, 0, 44, 22, 38, 17, ink);
      spot(-12, -12, 4.5f, back); spot(12, -12, 4.5f, back);
      if (big) { seg(-3, 21, 6, 20, 2, back); seg(-1, 28, 8, 25, 2, back); }
      break;
    case AL_LEOPARD:  // a little leopard's face
      spot(-29, -28, 15, ink); spot(29, -28, 15, ink);
      spot(-29, -28, 6.5f, back); spot(29, -28, 6.5f, back);
      spot(-9, 2, 34, ink); spot(9, 2, 34, ink); spot(0, 6, 36, ink);
      if (big) {
        spot(0, -23, 4.5f, back); spot(-14, -19, 4, back); spot(14, -19, 4, back); spot(-6, -12, 3, back); spot(6, -12, 3, back);
        spot(-35, 6, 3.5f, back); spot(35, 6, 3.5f, back); spot(-32, 17, 3, back); spot(32, 17, 3, back);
        spot(-16, 1, 5, back); spot(16, 1, 5, back);
        soft(at(-5, 14), at(5, 14), at(0, 19), 2.5f, back);
        seg(0, 19, 0, 25, 3, back); bow(0, 25, -6, 32, -12, 27, 3, back); bow(0, 25, 6, 32, 12, 27, 3, back);
      } else {
        spot(0, -20, 5, back); spot(-15, -15, 5, back); spot(15, -15, 5, back);
        spot(-14, 6, 6, back); spot(14, 6, 6, back); spot(0, 22, 7, back);
      }
      break;
    case AL_NO_ENTRY:
      spot(0, 0, 46, ink);
      box(-28, -9, 56, 18, 9, back);
      break;
    case AL_NIGHT:  // a sleeping moon
      spot(-4, 4, 42, ink);
      spot(17, -12, 33, back);
      spot(24, -26, 6, ink);
      if (big) { spot(39, -5, 4, ink); bow(-31, 10, -24, 18, -17, 10, 4, back); bow(-19, 25, -13, 29, -8, 25, 4, back); }
      break;
    case AL_ROCKS:  // round rocks rolling down
      soft(at(-42, -34), at(-42, 38), at(2, 38), 8, ink);
      spot(-6, -26, 13, ink);
      spot(27, 15, 21, ink);
      if (big) { spot(20, 11, 3, back); spot(33, 11, 3, back); bow(22, 21, 26.5f, 25, 31, 21, 3, back); seg(20, -34, 27, -18, 4, ink); seg(36, -34, 39, -20, 4, ink); }
      break;
    case AL_ROUGH: {  // a road with a crack
      const float w = max(8.f, gap);
      soft(at(-17, -36), at(-42, 36), at(42, 36), 4, ink);
      soft(at(-17, -36), at(17, -36), at(42, 36), 4, ink);
      seg(4, -46, -7, -22, w, back); seg(-7, -22, 9, -8, w, back); seg(9, -8, -9, 12, w, back); seg(-9, 12, 8, 24, w, back); seg(8, 24, -3, 48, w, back);
      if (big) { seg(9, -8, 24, 0, 6, back); seg(-9, 12, -25, 18, 6, back); }
      break;
    }
    case AL_BENDS:
      bow(-24, 42, -26, 8, 0, 1, 14, ink);
      bow(0, 1, 26, -6, 24, -34, 14, ink);
      seg(24, -40, 4, -21, 13, ink); seg(24, -40, 44, -21, 13, ink);
      break;
    case AL_CLIMB:  // two snowy hills
      soft(at(6, 32), at(40, 32), at(24, 2), 9, ink);
      soft(at(-40, 32), at(18, 32), at(-12, -30), 9 + gap, back);
      soft(at(-40, 32), at(18, 32), at(-12, -30), 9, ink);
      if (big) { bow(-27, -10, -20, 0, -13, -9, 5, back); bow(-13, -9, -6, 0, 2, -10, 5, back); }
      break;
    case AL_SLOW:  // a small car, from the front
      box(-32, -38, 64, 50, 20, ink); box(-23, -29, 46, 21, 9, back);
      box(-46, -9, 92, 41, 17, ink);
      box(-38, 22, 20, 20, 8, ink); box(18, 22, 20, 20, 8, ink);
      spot(-28, 9, 7, back); spot(28, 9, 7, back);
      if (big) bow(-10, 13, 0, 21, 10, 13, 4, back);
      break;
    case AL_FOOD:  // a cup of tea
      spot(27, 6, 17, ink); spot(27, 6, 8, back);
      box(-40, -14, 64, 50, 22, ink); box(-40, -14, 64, 24, 7, ink);
      if (big) {
        spot(-19, 7, 3.5f, back); spot(3, 7, 3.5f, back); bow(-14, 15, -8, 21, -2, 15, 3.5f, back);
        bow(-20, -44, -30, -36, -21, -25, 5, ink); bow(5, -44, -5, -36, 4, -25, 5, ink);
      } else { seg(-20, -40, -20, -30, 9, ink); seg(5, -40, 5, -30, 9, ink); }
      break;
    case AL_FUEL:
      box(-40, -42, 56, 84, 15, ink); box(-29, -31, 34, 23, 8, back);
      bow(14, 8, 34, 6, 34, 20, 8, ink); bow(34, 20, 44, 30, 44, 8, 8, ink); seg(44, 8, 42, -16, 8, ink); seg(42, -16, 28, -30, 8, ink);
      break;
    case AL_VIEW:  // a camera
      box(-22, -38, 44, 30, 12, ink); box(-46, -26, 92, 64, 21, ink);
      spot(0, 6, 21, back); spot(0, 6, 12, ink);
      if (big) { spot(-4, 2, 4, back); spot(32, -12, 4, back); }
      break;
  }
}

// The light card that keeps the next turn in view.
static void card(Panel &p, const Nav &n) {
  p.fillRoundRect(6, 270, 228, 90, 26, WHITE);
  arrow(p, n.arrow, n.exitNo, onGrid(n.arrow, 22, 0.46f), 315, 0.46f, BLACK);
  distance(p, n.toTurn, 92, 333, 134, 2, BLACK);
  bar(p, n.toTurn);
}

// ---------- screens ----------
static bool isNow(const Nav &n) { return n.toTurn <= nowAt() && n.arrow != A_DESTINATION && n.arrow != A_NONE; }

// The road's name, or the turn after this one if it follows quickly.
static void nameOrThen(Panel &p, const Nav &n, int x, int wide, uint16_t ink) {
  if (!isNow(n) && n.nextArrow != A_NONE && n.nextGap > 0 && n.nextGap <= (ride.bicycle ? 80 : 150) && n.toTurn <= barFull()) {
    char g[16];
    distanceText(n.nextGap, g, sizeof g);
    p.fillRoundRect(6, 314, 228, 48, 24, WHITE);
    put(p, "Then", 24, 347, 0, BLACK);
    arrow(p, n.nextArrow, 0, 118, 338, 0.24f, BLACK);
    put(p, g, 148, 347, 0, BLACK);
  } else {
    roadName(p, n.road, x, wide, ink);
  }
}

static void drawTurn(Panel &p, const Nav &n) {
  const bool now = isNow(n);
  uint16_t ink = now ? BLACK : WHITE;
  if (now) p.fillRoundRect(0, 0, 240, 386, 40, WHITE);
  const int x = now ? 20 : LEFT_EDGE, wide = now ? 200 : WIDE;
  arrow(p, n.arrow, n.exitNo, onGrid(n.arrow, x, 1.32f), 110, 1.32f, ink);
  if (now) text(p, "Now", x, 298, wide, 4, ink); else distance(p, n.toTurn, x, 298, WIDE + 6, 4, ink);
  nameOrThen(p, n, x, wide, ink);
  if (!now) bar(p, n.toTurn);
}

// Close up: you are the arrow, and the road bends in front of you. The next turn is underneath.
static void drawRoad(Panel &p, const RoadPic &r, const Nav &n) {
  auto at = [&](int i) { return Pt{r.xy[i][0] - 8.f, r.xy[i][1] - 8.f}; };
  for (int i = 1; i < r.count; i++) line(p, at(i - 1), at(i), 15, WHITE);
  if (r.end) { const Pt e = at(r.count - 1); dot(p, e.x, e.y, 16, BLACK); dot(p, e.x, e.y, 13, WHITE); dot(p, e.x, e.y, 6, BLACK); }

  const Pt me = at(0), tip = {me.x, me.y - 20}, right = {me.x + 17, me.y + 17}, dip = {me.x, me.y + 9}, left = {me.x - 17, me.y + 17};
  auto tri = [&](Pt a, Pt b, Pt c, uint16_t col) { p.fillTriangle(lroundf(a.x), lroundf(a.y), lroundf(b.x), lroundf(b.y), lroundf(c.x), lroundf(c.y), col); };
  tri(tip, right, left, BLACK);
  line(p, tip, right, 20, BLACK); line(p, right, left, 20, BLACK); line(p, left, tip, 20, BLACK);
  tri(tip, right, dip, WHITE); tri(tip, dip, left, WHITE);
  line(p, tip, right, 6, WHITE); line(p, right, dip, 6, WHITE); line(p, dip, left, 6, WHITE); line(p, left, tip, 6, WHITE);

  p.fillRect(0, 228, 240, 172, BLACK);
  arrow(p, n.arrow, n.exitNo, onGrid(n.arrow, LEFT_EDGE, 0.48f), 268, 0.48f, WHITE);
  distance(p, n.toTurn, 78, 300, 154, n.toTurn < 100 ? 3 : 2, WHITE);
  nameOrThen(p, n, LEFT_EDGE, WIDE, WHITE);
  bar(p, n.toTurn);
}

static void puck(Panel &p, float x, float y, float r) {
  dot(p, x, y, r + 4, BLACK);
  dot(p, x, y, r, WHITE);
  float k = r / 21;
  p.fillTriangle(x, y - 14 * k, x - 11 * k, y + 11 * k, x + 11 * k, y + 11 * k, BLACK);
  p.fillTriangle(x, y + 5 * k, x - 11 * k, y + 12 * k, x + 11 * k, y + 12 * k, WHITE);
}

// The trip as a line: you at the bottom, then the next turns, then the destination.
static void drawTrip(Panel &p, const Nav &n) {
  const int X = 28, T = 60;
  char d[24];
  auto stop = [&](int y) { dot(p, X, y, 17, BLACK); dot(p, X, y, 13, WHITE); dot(p, X, y, 9, BLACK); dot(p, X, y, 5, WHITE); };
  for (int y = 40; y < 320; y += 16) p.fillRoundRect(X - 1, y, 3, 9, 1, WHITE);

  stop(34);
  distanceText(n.toEnd, d, sizeof d);
  if (n.arrival < 1440) {
    label(p, d, T, 86, 170, WHITE);
    clockText(n.arrival, d, sizeof d);
  }
  put(p, d, T, 51, 2, WHITE);

  if (n.nextArrow != A_NONE && n.nextGap > 0) {
    stop(138);
    arrow(p, n.nextArrow, 0, onGrid(n.nextArrow, T, 0.24f), 138, 0.24f, WHITE);
    distanceText(n.nextGap, d, sizeof d);
    label(p, d, T + 42, 147, 130, WHITE);
  }
  stop(222);
  arrow(p, n.arrow, n.exitNo, onGrid(n.arrow, T, 0.36f), 218, 0.36f, WHITE);
  distance(p, n.toTurn, T + 54, 238, 122, 2, WHITE);
  label(p, n.road, T, 276, 174, WHITE);

  puck(p, X, 330, 19);
  if (ride.bicycle && ride.speed < 100) {
    snprintf(d, sizeof d, "%u", ride.speed);
    put(p, d, T, 347, 2, WHITE);
    label(p, "km/h", T + widthOf(p, d, 2) + 8, 347, 90, WHITE);
  } else put(p, "You", T, 342, 1, WHITE);
  bar(p, n.toTurn);
}

static void drawAlert(Panel &p, const Alert &a, const Nav &n) {
  const float y = 70;
  if (a.kind == AL_SERVICE || a.kind == AL_FLYOVER || a.kind == AL_ROUTE) {
    // The bold road is yours, the dotted one is not.
    static const Pt off[] = {{0, 62}, {0, 30}, {50, 2}, {50, -54}}, ahead[] = {{0, 62}, {0, -52}};
    const float s = 0.98f;
    if (a.kind == AL_FLYOVER) {
      static const Pt other[] = {{-20, 30}, {-34, 20}, {-48, 9}, {-52, -8}, {-52, -26}, {-52, -44}};
      for (const Pt &q : other) dot(p, 100 + q.x, y + 12 + q.y, 4, WHITE);
      path(p, ahead, 2, 100, y + 12, s, false, WHITE);
    } else {
      bool left = a.kind == AL_SERVICE;
      float ax = left ? 104 : 26;
      for (int i = 0; i < 4; i++) dot(p, ax, y + 4 - i * 18, 4, WHITE);
      path(p, off, 4, ax, y + 12, s, left, WHITE);
    }
  } else if ((a.kind >= AL_ANIMALS && a.kind != AL_HOT) || a.kind == AL_SLOW) {
    sign(p, a.kind, LEFT_EDGE + 52, y, 1, WHITE);
  } else {
    icon(p, a.kind == AL_CALL ? I_CALL : a.kind == AL_CALL_OUT ? I_CALL_OUT : a.kind == AL_HOT ? I_HOT : I_BATTERY, LEFT_EDGE, y);
  }
  text(p, a.line1, LEFT_EDGE, 184, WIDE, 2, WHITE);
  text(p, a.line2, LEFT_EDGE, 228, WIDE, 1, WHITE);
  card(p, n);
}

// The compass: a triangle on the ring shows north and moves round as you turn. The arrow in the middle is you.
static void compass(Panel &p, float x, float y, uint8_t north) {
  const float q = 21, a = north * 6.2831853f / 256, s = sinf(a), c = cosf(a);
  auto spin = [&](float dx, float dy) { return Pt{x + dx * c - dy * s, y + dx * s + dy * c}; };
  auto tri = [&](Pt a, Pt b, Pt d, uint16_t col) { p.fillTriangle(lroundf(a.x), lroundf(a.y), lroundf(b.x), lroundf(b.y), lroundf(d.x), lroundf(d.y), col); };
  dot(p, x, y, q + 2, WHITE);
  dot(p, x, y, q - 1, BLACK);
  tri(spin(-11, -q + 5), spin(0, -q - 11), spin(11, -q + 5), BLACK);
  tri(spin(-7.5f, -q + 3.5f), spin(0, -q - 8), spin(7.5f, -q + 3.5f), WHITE);
  tri({x, y - 9}, {x - 7, y + 8}, {x + 7, y + 8}, WHITE);
  tri({x, y + 4}, {x - 7, y + 9}, {x + 7, y + 9}, BLACK);
}

struct Spot { int x, y, w, h; Pt tip; int side; };  // side: 0 left of the road, 1 right, 2 above, 3 below

// Finds a place for the road's name where it covers neither the route nor anything else. False if there is none.
static bool nameSpot(const RoutePic &m, int w, Spot &out, const Signs *g = nullptr) {
  const int H = 34, GAP = 15;
  auto clear = [&](int x, int y, float px, float py, float room) {
    return px < x - room || px > x + w + room || py < y - room || py > y + H + room;
  };
  for (int i = 0; i < m.count; i++) {
    if (!(m.marks >> i & 1)) continue;
    const float ax = m.xy[i][0], ay = m.xy[i][1];
    for (int k = 0; k < 12; k++) {
      const int side = k % 4, slide = (k / 4 + 1) % 3 - 1;  // straight beside the road first, then a little up or down
      const int step = side < 2 ? 10 : w / 3, move = (k / 4 == 0 ? 0 : slide == 0 ? -1 : 1) * step;
      const int x = side == 0 ? ax - GAP - w : side == 1 ? ax + GAP : ax - w / 2 + move;
      const int y = side == 2 ? ay - GAP - H : side == 3 ? ay + GAP : ay - H / 2 + move;
      if (x < 6 || x + w > 234 || y < 36 || y + H > 260 || (x < 72 && y < 72)) continue;  // edges, clock, card and compass
      bool ok = clear(x, y, m.xy[m.you][0], m.xy[m.you][1], 21) && clear(x, y, m.xy[m.count - 1][0], m.xy[m.count - 1][1], 14);
      for (int j = 0; ok && g && j < g->count; j++) ok = clear(x, y, g->at[j][1], g->at[j][2], 19);
      for (int j = m.you + 1; ok && j < m.count; j++) {
        const float x0 = m.xy[j - 1][0], y0 = m.xy[j - 1][1], dx = m.xy[j][0] - x0, dy = m.xy[j][1] - y0;
        const int n = max(1, (int)(hypotf(dx, dy) / 3));
        for (int t = 0; ok && t <= n; t++) ok = clear(x, y, x0 + dx * t / n, y0 + dy * t / n, 8);
      }
      if (ok) { out = {x, y, w, H, {ax, ay}, side}; return true; }
    }
  }
  return false;
}

static void nameTag(Panel &p, const RoutePic &m, const char *road, const Signs &g) {
  Spot s;
  char b[21];
  strncpy(b, road, sizeof b - 1);
  b[sizeof b - 1] = 0;
  while (b[0] && !nameSpot(m, widthOf(p, b, LABEL) + 22, s, &g)) {  // too long for this map: drop the last word
    char *space = strrchr(b, ' ');
    if (space && space - b >= 4) *space = 0; else b[0] = 0;
  }
  if (!b[0]) return;
  p.fillRoundRect(s.x, s.y, s.w, s.h, 12, WHITE);
  put(p, b, s.x + 11, s.y + 26, LABEL, BLACK);
  if (s.side < 2) {
    const int e = s.side == 0 ? s.x + s.w - 1 : s.x, y = constrain((int)s.tip.y, s.y + 13, s.y + s.h - 14);
    p.fillTriangle(e, y - 7, e, y + 7, s.tip.x + (s.side == 0 ? -7 : 7), s.tip.y, WHITE);
  } else {
    const int e = s.side == 2 ? s.y + s.h - 1 : s.y, x = constrain((int)s.tip.x, s.x + 14, s.x + s.w - 15);
    p.fillTriangle(x - 7, e, x + 7, e, s.tip.x, s.tip.y + (s.side == 2 ? -7 : 7), WHITE);
  }
}

// The whole trip from you to the end, like a watch map. The way you face is up.
static void drawMap(Panel &p, const RoutePic &m, const Trip &t, const Nav &n, const Signs &g = {}) {
  auto at = [&](int i) { return Pt{(float)m.xy[i][0], (float)m.xy[i][1]}; };
  char d[24];
  for (int i = m.you + 1; i < m.count; i++) line(p, at(i - 1), at(i), 10, WHITE);
  const Pt end = at(m.count - 1), me = at(m.you);
  for (int i = 0; i < g.count; i++) {
    const uint8_t *s = g.at[i];
    dot(p, s[1], s[2], 18, BLACK); dot(p, s[1], s[2], 16, WHITE);
    sign(p, s[0], s[1], s[2], s[0] == AL_NO_ENTRY ? 0.25f : 0.22f, BLACK);
  }
  dot(p, end.x, end.y, 13, BLACK); dot(p, end.x, end.y, 10, WHITE); dot(p, end.x, end.y, 4, BLACK);
  dot(p, me.x, me.y, 18, BLACK);  // you: a double ring
  dot(p, me.x, me.y, 15, WHITE); dot(p, me.x, me.y, 12, BLACK); dot(p, me.x, me.y, 8, WHITE); dot(p, me.x, me.y, 4, BLACK);
  nameTag(p, m, t.road, g);
  compass(p, 37, 37, m.north);
  clockText(t.now, d, sizeof d);
  put(p, d, 228 - widthOf(p, d, 0), 27, 0, WHITE);

  // the trip card: time left, arrival, distance, traffic
  static const char *const traffic[] = {"", "Traffic is heavy", "Some traffic", "Traffic is light"};
  const int low = t.traffic ? 0 : 12;
  p.fillRoundRect(6, 264, 228, 96, 24, WHITE);
  if (t.minutes < 60) snprintf(d, sizeof d, "%u min", max<unsigned>(t.minutes, 1));  // never "0 min" while riding
  else snprintf(d, sizeof d, "%u h %u min", t.minutes / 60, t.minutes % 60);
  text(p, d, 20, 296 + low, 200, 1, BLACK);
  int x = 20;
  if (n.arrival < 1440) { clockText(n.arrival, d, sizeof d); put(p, d, x, 324 + low, 0, BLACK); x += widthOf(p, d, 0) + 16; }
  distanceText(n.toEnd, d, sizeof d);
  label(p, d, x, 324 + low, 220 - x, BLACK);
  label(p, traffic[t.traffic & 3], 20, 350, 200, BLACK);

  // the next turn, small, just above the dial
  arrow(p, n.arrow, 0, onGrid(n.arrow, 20, 0.17f), 376, 0.17f, WHITE);
  distanceText(n.toTurn, d, sizeof d);
  put(p, d, 54, 385, 0, WHITE);
}

static void drawSpeed(Panel &p, const Ride &r, const Nav &n) {
  char d[8];
  snprintf(d, sizeof d, "%u", r.speed);
  put(p, d, LEFT_EDGE, 150, 4, WHITE);
  put(p, "km/h", LEFT_EDGE, 200, 1, WHITE);
  card(p, n);
}

// The arrow points straight at the destination, not along the road.
static void drawCompass(Panel &p, const Pointer &to, const Nav &n) {
  const float x = 76, y = 76, a = to.bearing * 6.2831853f / 256, s = sinf(a), c = cosf(a);
  auto spin = [&](float dx, float dy) { return Pt{x + dx * c - dy * s, y + dx * s + dy * c}; };
  auto tri = [&](Pt a, Pt b, Pt d) { p.fillTriangle(lroundf(a.x), lroundf(a.y), lroundf(b.x), lroundf(b.y), lroundf(d.x), lroundf(d.y), WHITE); };
  dot(p, x, y, 62, WHITE);
  dot(p, x, y, 57, BLACK);
  const Pt q[] = {spin(0, -38), spin(26, 26), spin(0, 13), spin(-26, 26)};
  tri(q[0], q[1], q[2]); tri(q[0], q[2], q[3]);
  for (int i = 0; i < 4; i++) line(p, q[i], q[(i + 1) % 4], 7, WHITE);
  distance(p, to.metres, LEFT_EDGE, 208, WIDE, 3, WHITE);
  label(p, "Straight line", LEFT_EDGE, 244, WIDE, WHITE);
  card(p, n);
}

// Shown for a moment after a press: how strong the light is now. 0 off, 1 low, 2 high.
// Everything below `top` makes room for it.
static void drawLamp(Panel &p, uint8_t level, int top) {
  static const char *const words[] = {"Off", "Low", "High"};
  p.fillRect(0, top, 240, 400 - top, BLACK);
  p.fillRoundRect(24, 328, 192, 56, 28, WHITE);
  dot(p, 58, 356, level == 2 ? 8 : 6, BLACK);
  if (!level) dot(p, 58, 356, 3, WHITE);
  for (int i = 0; level && i < 8; i++) {
    const float a = i * 0.7853982f, r = level == 2 ? 18 : 15;
    line(p, {58 + cosf(a) * 12.5f, 356 + sinf(a) * 12.5f}, {58 + cosf(a) * r, 356 + sinf(a) * r}, 3, BLACK);
  }
  put(p, words[level], 90, 365, 0, BLACK);
}

// A small line with a big one below it
static void drawBoard(Panel &p, const char *small, const char *big) {
  label(p, small, LEFT_EDGE, 150, WIDE + 8, WHITE);
  text(p, big, LEFT_EDGE, 200, WIDE + 6, 2, WHITE);
}

static void drawMessage(Panel &p, Icon kind, const char *big, const char *small) {
  icon(p, kind, LEFT_EDGE, 96);
  text(p, big, LEFT_EDGE, 226, WIDE + 6, 2, WHITE);
  label(p, small, LEFT_EDGE, 268, WIDE + 8, WHITE);
}
