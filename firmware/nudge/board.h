// The real Nudge board, rev A. Included by nudge.ino, which has the names used here.
// Compiled and tested on a computer only: no board has been built yet. Wires and values: hardware/docs/ELECTRONICS.md.
#pragma once
#include <Wire.h>
#include "charger.h"
#include "dial.h"

const uint8_t PIN_CS = PIN_SCS, PIN_LIGHT = PIN_FRONT;
const uint8_t SENSOR = 0x35, CHARGER = 0x6A;

// ---------- two chips on two wires ----------
struct Chip {
  uint8_t address;
  // Low byte first, as the charger wants it.
  bool write(uint8_t reg, uint16_t value, uint8_t bytes) {
    delayMicroseconds(100);
    Wire.beginTransmission(address);
    Wire.write(reg);
    Wire.write(value & 0xFF);
    if (bytes == 2) Wire.write(value >> 8);
    return !Wire.endTransmission();
  }
  bool get(uint8_t reg, uint8_t *to, uint8_t n) {
    delayMicroseconds(100);
    Wire.beginTransmission(address);
    Wire.write(reg);
    if (Wire.endTransmission(false) || Wire.requestFrom(address, n) != n) return false;
    for (uint8_t i = 0; i < n; i++) to[i] = Wire.read();
    return true;
  }
  bool read(uint8_t reg, uint16_t &v, uint8_t bytes) {
    uint8_t b[2] = {};
    if (!get(reg, b, bytes)) return false;
    v = b[0] | b[1] << 8;
    return true;
  }
  void wait(uint32_t ms) { delay(ms); }
  void allow(bool yes) { digitalWrite(PIN_CHG_ON, yes); }
} sensorChip{SENSOR}, chargerChip{CHARGER};

Charger<Chip> charger(chargerChip);
Dial dial;

void feedWatchdog() { NRF_WDT->RR[0] = WDT_RR_RR_Reload; }
void startWatchdog() {  // 8 s without a sign of life: start again. It cannot be stopped. With a computer on
  // the USB cable the starter program then opens the update drive, so software that hangs can be replaced.
  NRF_WDT->CONFIG = WDT_CONFIG_SLEEP_Run << WDT_CONFIG_SLEEP_Pos;
  NRF_WDT->CRV = 8 * 32768;
  NRF_WDT->RREN = 1;
  NRF_WDT->TASKS_START = 1;
}
bool usbIn() {
  uint32_t v = 0;
  return sd_power_usbregstatus_get(&v) == NRF_SUCCESS && v & POWER_USBREGSTATUS_VBUSDETECT_Msk;
}

// ---------- the screen's 5 V ----------
void screenPower(bool on) {
  static bool now = false;
  if (on == now) return;
  now = on;
  if (!on) { digitalWrite(PIN_DISP, LOW); digitalWrite(PIN_SCREEN_ON, LOW); return; }
  digitalWrite(PIN_SCREEN_ON, HIGH);
  delay(10);
  panel.begin();  // clears the screen's memory, so everything is drawn again
  digitalWrite(PIN_DISP, HIGH);
}
void hardwareBegin() { startWatchdog(); screenPower(true); }  // initVariant() has already set 3.3 V and every output low

// ---------- twelve lights on four wires, one at a time ----------
const uint8_t RING[] = {PIN_RING1, PIN_RING2, PIN_RING3, PIN_RING4};
const uint8_t PLUS[] = {1, 2, 3, 4, 2, 4, 1, 4, 3, 1, 3, 2}, MINUS[] = {2, 3, 4, 2, 4, 1, 4, 3, 1, 3, 2, 1};
uint32_t spotAt = 0;
bool spotOn = false;
void ring(int light) {  // 0 is straight up, then clockwise. -1: none
  for (uint8_t pin : RING) pinMode(pin, INPUT);
  if (light < 0) return;
  const uint8_t plus = RING[PLUS[light] - 1], minus = RING[MINUS[light] - 1];
  digitalWrite(plus, HIGH); digitalWrite(minus, LOW);
  pinMode(plus, OUTPUT_H0H1); pinMode(minus, OUTPUT_H0H1);
}
void lightSpot() {
  if (device.off || device.pairing) return;
  ring((SPOTS[device.settings.count][dial.spot] / 30 + 12) % 12);
  spotOn = true; spotAt = millis();
}
void letGoLights() { ring(-1); spotOn = false; lightSpot(); }

// ---------- the dial ----------
// The sensor sleeps between two looks. It does not answer the call that wakes it.
bool field(float &x, float &y) {
  uint8_t b[7];
  Wire.beginTransmission(SENSOR);
  Wire.endTransmission();
  delayMicroseconds(150);
  if (!sensorChip.write(0x01, 0x00, 1)) return false;  // awake
  Wire.beginTransmission(SENSOR);
  Wire.write(0x92);  // bit 7: measure now
  if (Wire.endTransmission()) return false;
  delayMicroseconds(150);
  const bool ok = sensorChip.get(0x12, b, 7) && b[6] & 1;
  sensorChip.write(0x01, 0x01, 1);  // asleep
  x = (int16_t)(b[0] << 8 | b[1]) * 80 / 32768.f;
  y = (int16_t)(b[2] << 8 | b[3]) * 80 / 32768.f;
  return ok;
}
uint32_t dialAt = 0;  // when it last moved
bool lookAtDial() {
  float x, y;
  if (!field(x, y)) { dial.good = dial.down = false; return false; }
  const bool was = dial.down, moved = dial.read(x, y, device.settings.count, millis());
  if (moved || was != dial.down) dialAt = millis();
  if (moved) { device.view = dial.spot; lightSpot(); }
  return moved;
}
bool held() { lookAtDial(); return dial.down; }

// While the dial is held the lights fill the circle: once until Nudge goes off, once more until pairing.
void holding(uint32_t ms) {
  feedWatchdog();
  const uint32_t n = ms < HOLD_OFF ? 1 + ms * 12 / HOLD_OFF : ms < HOLD_PAIR ? 1 + (ms - HOLD_OFF) * 12 / (HOLD_PAIR - HOLD_OFF) : 12;
  for (uint32_t i = 0; i < 12; i++) { ring(i < n ? i : -1); delay(1); }
  ring(-1);
}

// The magnet can be glued in at any angle, so Nudge learns once which way the red mark points.
void learnDial() {
  if (load("dial", &dial.zero, sizeof dial.zero)) return;
  const uint32_t t = millis();
  bool seen = false;
  panel.fillScreen(BLACK);
  drawBoard(panel, "Red mark up", "Press");
  while (!held()) {
    feedWatchdog();
    seen |= dial.good;
    if (!seen && millis() - t > 5000) return;  // no magnet or no sensor: the phone still works
    panel.show();
    delay(50);
  }
  dial.zero = dial.angle;
  save("dial", &dial.zero, sizeof dial.zero);
  while (held()) { feedWatchdog(); delay(50); }
}

void dialBegin() {
  Wire.begin();  // 100 kHz
  Wire.beginTransmission(SENSOR);
  Wire.endTransmission();
  delay(1);
  sensorChip.write(0x01, 0x00, 1);
  sensorChip.write(0x00, 0x20, 1);  // corrects for a neodymium magnet getting weaker with heat
  sensorChip.write(0x02, 0x30, 1);  // X and Y
  sensorChip.write(0x03, 0x02, 1);  // up to 80 mT
  sensorChip.write(0x08, 0x01, 1);  // its wire to the module is not used
  learnDial();
  lookAtDial();
  dial.spot = dial.nearest(device.settings.count);
  device.view = dial.spot;
  dial.down = false;
}

// Looks at the dial while it waits: often just after it moved, seldom while parked or off.
bool nextMessage(Msg &m, uint32_t wait) {
  const uint32_t t = millis();
  while (true) {
    feedWatchdog();
    charger.tick(usbIn(), millis());
    if (lookAtDial()) return false;
    if (dial.down) { pressed = true; return false; }
    if (spotOn && millis() - spotAt > LAMP_MS) { ring(-1); spotOn = false; }
    const uint32_t gone = millis() - t;
    if (gone >= wait) return false;
    const uint32_t look = millis() - dialAt < 10000 ? 40 : device.off ? 400 : Bluefruit.connected() ? 120 : 250;
    if (xQueueReceive(queue, &m, pdMS_TO_TICKS(min(look, wait - gone))) == pdTRUE) return true;
  }
}

// Every 30 s, from the sensor inside the battery.
void readHeat() {
  static uint32_t at = 0;
  static bool first = true;
  if (device.off || (!first && millis() - at < 30000)) return;
  first = false; at = millis();
  device.tooHot = 55;
  const int v = charger.sensor();
  if (v >= 0) device.heat(lroundf(batteryHeat(v)), at);
}

// ---------- new software over USB ----------
// With USB in, holding the dial 10 s more after pairing starts turns Nudge into a USB drive. The new file is copied onto it.
bool canUpdate() { return usbIn(); }
void startUpdate() {
  charger.stop();
  ring(-1);
  panel.fillScreen(BLACK);
  drawBoard(panel, "USB", "Update");
  panel.show();
  delay(1500);
  screenPower(false);
  // Restarts into the starter program, which becomes a drive and feeds the watchdog while it waits.
  sd_power_gpregret_clr(0, 0xFF);
  sd_power_gpregret_set(0, 0x57);
  NVIC_SystemReset();
}
