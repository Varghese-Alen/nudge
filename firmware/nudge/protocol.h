// Reads the messages described in docs/PROTOCOL.md. No Arduino calls here, so it can be tested on a computer.
#pragma once
#include <stdint.h>
#include <string.h>

enum State : uint8_t { STOPPED, GUIDING, REROUTING, NO_GPS, ARRIVED };
enum Arrow : uint8_t { A_NONE, A_STRAIGHT, A_LEFT, A_RIGHT, A_SLIGHT_LEFT, A_SLIGHT_RIGHT, A_SHARP_LEFT,
                       A_SHARP_RIGHT, A_UTURN_RIGHT, A_UTURN_LEFT, A_ROUNDABOUT, A_DESTINATION };
enum AlertKind : uint8_t { AL_NONE, AL_SERVICE, AL_FLYOVER, AL_SLOW, AL_ROUTE, AL_CALL, AL_BATTERY, AL_CALL_OUT,
                          AL_ANIMALS, AL_NO_ENTRY, AL_NIGHT, AL_ROCKS, AL_ROUGH, AL_BENDS, AL_CLIMB, AL_FOOD, AL_FUEL, AL_VIEW, AL_LEOPARD,
                          AL_HOT };  // Nudge itself is too warm. Never sent by the phone

struct Nav {
  uint8_t state, arrow, exitNo, nextArrow;
  uint32_t toTurn, toEnd;
  uint16_t arrival, nextGap;  // arrival: minutes after midnight, 65535 = unknown
  char road[41];
};
struct RoutePic {
  uint8_t north, you, count;  // north: 0 = up, 64 = right, 128 = down, 192 = left
  uint32_t marks;             // bit n = point n is on the named road, bit 31 = the last point is the destination
  uint8_t xy[26][2];
};
struct Ride { uint8_t bicycle, speed; };  // speed in km/h, 255 = unknown
struct Trip { uint8_t traffic; uint16_t minutes, now; char road[21]; };  // traffic: 0 unknown, 1 heavy, 2 some, 3 light
struct RoadPic { uint8_t end, count, xy[28][2]; };  // the road ahead, from you; pixels + 8. end 1 = the last point is the destination
struct Signs { uint8_t count, at[6][3]; };  // small signs on the map: kind, x, y
struct Alert { uint8_t kind, seconds; char line1[21], line2[21]; };

enum Screen : uint8_t { S_NEXT, S_MAP, S_TRIP, S_SPEED, S_COMPASS };
struct Settings { uint8_t count, screens[5], press, flags; };  // press: 0 light, 1 next screen. flags: 1 show the lock screen, 2 it is dark
struct Pointer { uint8_t bearing; uint32_t metres; };  // bearing: 0 = ahead, 64 = right
enum Action : uint8_t { DO_SHOW = 1, DO_LIGHT, DO_OFF, DO_RESET, DO_KEEP };
const uint8_t NAME = 12;  // the longest name of a Nudge
const uint16_t PICTURE = 12000, PIECE = 56;  // the lock screen: 240 x 400 dots

static inline uint16_t rd16(const uint8_t *p) { return p[0] | (uint16_t)p[1] << 8; }
static inline uint32_t rd32(const uint8_t *p) { return rd16(p) | (uint32_t)rd16(p + 2) << 16; }

static inline void copyText(char *to, const uint8_t *from, uint8_t n) {
  for (uint8_t i = 0; i < n; i++) to[i] = (from[i] >= 32 && from[i] < 127) ? (char)from[i] : ' ';
  to[n] = 0;
}

// All return false and leave the output alone if anything is wrong with the message.
static inline bool readNav(const uint8_t *d, uint16_t len, Nav &out) {
  if (len < 20 || d[0] != 1 || d[1] != 1 || d[3] > ARRIVED || d[4] > A_DESTINATION || d[16] > A_DESTINATION) return false;
  if (d[19] > 40 || len < 20 + d[19]) return false;
  Nav n;
  n.state = d[3]; n.arrow = d[4]; n.exitNo = d[5];
  n.toTurn = rd32(d + 6); n.toEnd = rd32(d + 10);
  n.arrival = rd16(d + 14); n.nextArrow = d[16]; n.nextGap = rd16(d + 17);
  copyText(n.road, d + 20, d[19]);
  out = n;
  return true;
}

static inline bool readAlert(const uint8_t *d, uint16_t len, Alert &out) {
  if (len < 7 || d[0] != 1 || d[1] != 2 || d[3] < AL_SERVICE || d[3] > AL_LEOPARD || d[4] < 1 || d[4] > 20) return false;
  uint8_t a = d[5];
  if (a > 20 || len < 7 + a) return false;
  uint8_t b = d[6 + a];
  if (b > 20 || len < 7 + a + b) return false;
  Alert t;
  t.kind = d[3]; t.seconds = d[4];
  copyText(t.line1, d + 6, a);
  copyText(t.line2, d + 7 + a, b);
  out = t;
  return true;
}

static inline bool readMap(const uint8_t *d, uint16_t len, RoutePic &out) {
  if (len < 14 || d[0] != 1 || d[1] != 3 || d[5] < 2 || d[5] > 26 || d[4] >= d[5] || len < 10 + 2 * d[5]) return false;
  for (uint8_t i = 0; i < d[5]; i++) if (d[10 + 2 * i] > 239 || d[11 + 2 * i] > 250) return false;
  out.north = d[3]; out.you = d[4]; out.count = d[5]; out.marks = rd32(d + 6);
  memcpy(out.xy, d + 10, 2 * d[5]);
  return true;
}

static inline bool readSigns(const uint8_t *d, uint16_t len, Signs &out) {
  if (len < 4 || d[0] != 1 || d[1] != 7 || d[3] > 6 || len < 4 + 3 * d[3]) return false;
  for (uint8_t i = 0; i < d[3]; i++) {
    const uint8_t *s = d + 4 + 3 * i;
    if ((s[0] != AL_SLOW && s[0] < AL_ANIMALS) || s[0] > AL_LEOPARD || s[1] > 239 || s[2] > 250) return false;
  }
  out.count = d[3];
  memcpy(out.at, d + 4, 3 * d[3]);
  return true;
}

static inline bool readRide(const uint8_t *d, uint16_t len, Ride &out) {
  if (len < 5 || d[0] != 1 || d[1] != 4 || d[3] > 1) return false;
  out = {d[3], d[4]};
  return true;
}

static inline bool readTrip(const uint8_t *d, uint16_t len, Trip &out) {
  if (len < 9 || d[0] != 1 || d[1] != 5 || d[3] > 3 || rd16(d + 6) > 1439 || d[8] > 20 || len < 9 + d[8]) return false;
  out.traffic = d[3]; out.minutes = rd16(d + 4); out.now = rd16(d + 6);
  copyText(out.road, d + 9, d[8]);
  return true;
}

static inline bool readRoad(const uint8_t *d, uint16_t len, RoadPic &out) {
  if (len < 9 || d[0] != 1 || d[1] != 6 || d[3] > 1 || d[4] < 2 || d[4] > 28 || len < 5 + 2 * d[4]) return false;
  for (uint8_t i = 0; i < d[4]; i++) if (d[6 + 2 * i] > 243) return false;
  out.end = d[3]; out.count = d[4];
  memcpy(out.xy, d + 5, 2 * d[4]);
  return true;
}

static inline bool readSettings(const uint8_t *d, uint16_t len, Settings &out) {
  if (len < 11 || d[0] != 1 || d[1] != 9 || d[3] < 1 || d[3] > 5 || d[4] != S_NEXT || d[9] > 1) return false;
  uint8_t seen = 0;
  for (uint8_t i = 0; i < d[3]; i++) {
    if (d[4 + i] > S_COMPASS || seen >> d[4 + i] & 1) return false;
    seen |= 1 << d[4 + i];
  }
  out.count = d[3];
  memcpy(out.screens, d + 4, 5);
  out.press = d[9]; out.flags = d[10] & 3;
  return true;
}

static inline bool readAction(const uint8_t *d, uint16_t len, uint8_t &what, uint8_t &value) {
  if (len < 5 || d[0] != 1 || d[1] != 11 || d[3] < DO_SHOW || d[3] > DO_KEEP || d[4] > (d[3] == DO_SHOW ? 4 : d[3] == DO_LIGHT ? 3 : 0)) return false;
  what = d[3]; value = d[4];
  return true;
}

static inline bool readName(const uint8_t *d, uint16_t len, char out[NAME + 1]) {
  if (len < 5 || d[0] != 1 || d[1] != 13 || d[3] < 1 || d[3] > NAME || len < 4 + d[3] || d[4] == ' ') return false;
  copyText(out, d + 4, d[3]);
  return true;
}

static inline bool readPointer(const uint8_t *d, uint16_t len, Pointer &out) {
  if (len < 8 || d[0] != 1 || d[1] != 12) return false;
  out = {d[3], rd32(d + 4)};
  return true;
}

// Collects the lock screen picture. The pieces must come in order; piece 0 starts again.
struct PictureIn {
  uint8_t dots[PICTURE];
  uint8_t next = 0;
  // True when the last piece has arrived and the picture is whole.
  bool add(const uint8_t *d, uint16_t len) {
    if (len < 5 || d[0] != 1 || d[1] != 10) return false;
    const uint16_t from = d[3] * PIECE, n = d[3] == 214 ? PICTURE - 214 * PIECE : PIECE;
    if (d[3] == 0) next = 0;
    if (d[3] > 214 || d[3] != next || len != 4 + n) return false;
    memcpy(dots + from, d + 4, n);
    next++;
    return d[3] == 214;
  }
};

static inline uint32_t crc32(const uint8_t *d, uint32_t n) {
  uint32_t c = 0xFFFFFFFF;
  while (n--) { c ^= *d++; for (uint8_t k = 0; k < 8; k++) c = c >> 1 ^ (c & 1 ? 0xEDB88320 : 0); }
  return ~c;
}
