// What Nudge knows and which screen it shows. No Bluetooth or board calls here, so it can be tested on a computer.
#pragma once
#include "protocol.h"
#include "screens.h"

const uint32_t LOST_MS = 5000, MAP_MS = 15000, ROAD_MS = 4000, LAMP_MS = 1500;
const uint32_t HOLD_OFF = 1400, HOLD_LONG = 3000, HOLD_PAIR = 10000, HOLD_UPDATE = 20000, PAIR_MS = 120000;
const uint8_t SOFTWARE[2] = {1, 2}, STATUS = 11;
// Too warm: the battery's limit is 60 C and the chip's own thermometer can be 5 C wrong, so the warning comes at 50 C.
// In the sun the battery is 3 to 6 C warmer than the chip, so at 54 C it is close to its limit.
const int HOT_ON = 50, HOT_OFF = 45, HOT_MAX = 54;
const uint32_t HOT_MS = 8000, HOT_AGAIN = 600000, HOT_SOON = 120000;

struct Device {
  Nav nav = {};
  Alert alert = {};
  RoutePic routePic = {};
  Trip trip = {};
  RoadPic roadPic = {};
  Signs signs = {};
  Pointer pointer = {};
  Settings settings = {3, {S_NEXT, S_MAP, S_TRIP}, 0, 1};
  uint8_t picture[PICTURE];  // the lock screen
  uint32_t pictureCrc = 0;   // 0 = no picture
  uint8_t view = 0;          // place on the dial, counted from 0
  uint8_t light = 0;         // 0 auto, 1 off, 2 low, 3 high
  bool off = false, lamp = false, havePointer = false, haveRide = false;
  uint32_t lampAt = 0, pointerAt = 0, rideAt = 0;
  bool paired = false;       // one phone owns this Nudge, nobody else can connect
  bool pairing = false;      // for 2 minutes a new phone may connect
  bool longHold = false, wipe = false, keep = false, renamed = false;  // the last three are for nudge.ino to act on
  uint32_t pairAt = 0;
  uint8_t hot = 0;           // 1 hot, 2 too hot
  int tooHot = HOT_MAX;      // the real board measures the battery itself and sets its own limit
  uint32_t hotAt = 0;        // when the warning was last shown
  char code[7] = "", name[NAME + 1] = "Nudge", firstName[NAME + 1] = "Nudge";
  bool haveNav = false, haveMap = false, haveTrip = false, haveRoad = false;
  uint32_t navAt = 0, mapAt = 0, tripAt = 0, roadAt = 0, alertAt = 0, signsAt = 0;

  void turn(int by) { if (!off) view = constrain(view + by, 0, settings.count - 1); }

  // 0 off, 1 low, 2 high
  uint8_t level() const { return off ? 0 : light ? light - 1 : settings.flags >> 1 & 1; }

  void press(uint32_t t) {
    if (off) { off = false; return; }
    if (settings.press) { view = (view + 1) % settings.count; return; }
    light = light ? light % 3 + 1 : level() ? 1 : 2;
    lamp = true; lampAt = t;
  }

  // Holding the dial: off after 1.4 s, pairing after 10 s. True when pairing starts.
  bool hold(uint32_t ms, uint32_t t) {
    if (!off && ms >= HOLD_OFF && ms < HOLD_PAIR) turnOff();
    longHold = ms >= HOLD_LONG;
    if (ms < HOLD_PAIR) return false;
    startPairing(t);
    return true;
  }
  void letGo(uint32_t ms, uint32_t t) { longHold = false; if (ms < HOLD_OFF) press(t); }

  // The old phone stays the owner until a new one is paired.
  void startPairing(uint32_t t) { turnOff(); off = longHold = false; pairing = true; pairAt = t; }
  void tick(uint32_t t) { if (pairing && !code[0] && t - pairAt >= PAIR_MS) pairing = false; }

  // Everything the rider set is gone, and a new phone can be paired.
  void reset(uint32_t t) {
    settings = {3, {S_NEXT, S_MAP, S_TRIP}, 0, 1};
    pictureCrc = 0; view = 0; paired = false;
    memcpy(name, firstName, sizeof name);
    startPairing(t);
  }

  void turnOff() { off = true; pairing = false; code[0] = 0; lamp = false; light = 0; haveNav = haveMap = haveTrip = haveRoad = havePointer = haveRide = false; alert.kind = AL_NONE; signs.count = 0; }

  void setPicture(const uint8_t *dots) { memcpy(picture, dots, PICTURE); pictureCrc = crc32(picture, PICTURE); }

  void setSettings(const Settings &s) { settings = s; if (view >= s.count) view = s.count - 1; }

  // The temperature inside, in whole degrees C. The warning shows for 8 s, and again every 10 minutes while it stays hot, or every 2 when too hot.
  void heat(int c, uint32_t t) {
    if (hot ? c <= HOT_OFF : c < HOT_ON) { hot = 0; return; }
    const uint8_t now = c >= tooHot || (hot == 2 && c > tooHot - 3) ? 2 : 1;
    if (now > hot || t - hotAt >= (now == 2 ? HOT_SOON : HOT_AGAIN)) hotAt = t;
    hot = now;
  }

  // What the phone reads back, see docs/PROTOCOL.md
  void status(uint8_t out[STATUS]) const {
    out[0] = 1; out[1] = view; out[2] = light;
    for (int i = 0; i < 4; i++) out[3 + i] = pictureCrc >> 8 * i;
    out[7] = pairing; out[8] = SOFTWARE[0]; out[9] = SOFTWARE[1]; out[10] = hot;
  }

  // The phone is back. Directions from before it was lost are over, unless it sends new ones.
  void joined(uint32_t t) { if (haveNav && t - navAt > LOST_MS) haveNav = false; }

  // t is the time in milliseconds
  void receive(const uint8_t *d, uint16_t len, uint32_t t) {
    Settings s;
    uint8_t what, value;
    if (off) return;
    const bool riding = haveNav && nav.state != STOPPED && nav.state != ARRIVED;
    if (readNav(d, len, nav)) {
      haveNav = true; navAt = t;
      if (nav.state != GUIDING) { haveMap = haveTrip = haveRoad = havePointer = false; signs.count = 0; }
      if (riding && (nav.state == STOPPED || nav.state == ARRIVED)) light = 0;
    }
    else if (readAlert(d, len, alert)) alertAt = t;
    else if (readMap(d, len, routePic)) { haveMap = true; mapAt = t; }
    else if (readTrip(d, len, trip)) { haveTrip = true; tripAt = t; }
    else if (readRoad(d, len, roadPic)) { haveRoad = true; roadAt = t; }
    else if (readSigns(d, len, signs)) signsAt = t;
    else if (readPointer(d, len, pointer)) { havePointer = true; pointerAt = t; }
    else if (readSettings(d, len, s)) setSettings(s);
    else if (readAction(d, len, what, value)) {
      if (what == DO_SHOW) { if (value < settings.count) view = value; }
      else if (what == DO_LIGHT) light = value;
      else if (what == DO_OFF) turnOff();
      else if (what == DO_RESET) wipe = true;
      else keep = true;
    }
    else if (readName(d, len, name)) renamed = true;
    else if (readRide(d, len, ride)) { haveRide = true; rideAt = t; }
  }

  void draw(Panel &p, uint32_t t, bool connected) {
    const bool alertOn = alert.kind && t - alertAt < alert.seconds * 1000UL;
    if (!alertOn) alert.kind = AL_NONE;
    if (t - signsAt >= MAP_MS) signs.count = 0;
    p.fillScreen(BLACK);
    if (longHold) { drawBoard(p, "Keep holding", "Pairing"); return; }
    if (off) { if (settings.flags & 1 && pictureCrc) p.drawBitmap(0, 0, picture, 240, 400, WHITE); return; }
    if (pairing && code[0]) {
      const char c[] = {code[0], code[1], code[2], ' ', code[3], code[4], code[5], 0};
      drawBoard(p, "Code", c);
      return;
    }
    if (pairing) { drawBoard(p, "Pairing", name); return; }
    if (!paired) { drawBoard(p, "To pair", "Hold the dial"); return; }
    const uint8_t screen = settings.screens[view];
    const bool hotOn = hot && t - hotAt < HOT_MS;
    int top = 304;  // where a card at the bottom begins, if there is one: 264
    if (hotOn && !(haveNav && nav.state == GUIDING && t - navAt <= LOST_MS)) drawMessage(p, I_HOT, hot == 2 ? "Too hot" : "Hot", "Move to shade");
    else if (!haveNav) drawMessage(p, I_PHONE, "Nudge", connected ? "Phone connected" : "Waiting for phone");
    else if (nav.state == STOPPED) drawMessage(p, ride.bicycle ? I_BICYCLE : I_READY, "Ready", "Start on phone");
    else if (nav.state == ARRIVED) drawMessage(p, I_DONE, "Arrived", "");
    else if (t - navAt > LOST_MS) drawMessage(p, I_PHONE_LOST, "Phone lost", "No directions");  // never leave an old arrow up
    else if (nav.state == REROUTING) drawMessage(p, I_ROUTE, "New route", "Finding the way");
    else if (nav.state == NO_GPS) drawMessage(p, I_NO_GPS, "No GPS", "No directions");
    else if (nav.toTurn <= closeAt()) drawNext(p, t);  // a close turn hides everything else
    else if (hotOn) { Alert a = {AL_HOT, 0, "Hot", "Move to shade"}; if (hot == 2) strcpy(a.line1, "Too hot"); drawAlert(p, a, nav); top = 264; }
    else if (alertOn) { drawAlert(p, alert, nav); top = 264; }
    else if (screen == S_MAP && haveMap && haveTrip && t - mapAt < MAP_MS && t - tripAt < MAP_MS) { drawMap(p, routePic, trip, nav, signs); top = 264; }  // an old map falls back
    else if (screen == S_TRIP) drawTrip(p, nav);
    else if (screen == S_SPEED && haveRide && t - rideAt < LOST_MS + 1500 && ride.speed < 255) { drawSpeed(p, ride, nav); top = 264; }
    else if (screen == S_COMPASS && havePointer && t - pointerAt < LOST_MS) { drawCompass(p, pointer, nav); top = 264; }
    else drawNext(p, t);
    if (lamp && t - lampAt < LAMP_MS) drawLamp(p, level(), top); else lamp = false;
  }

  // The first dial position. The phone only sends the road ahead if the rider chose that view; without it the arrow is shown.
  void drawNext(Panel &p, uint32_t t) {
    if (haveRoad && t - roadAt < ROAD_MS && !isNow(nav)) drawRoad(p, roadPic, nav);
    else drawTurn(p, nav);
  }
};
