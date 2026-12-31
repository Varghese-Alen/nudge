// The rules of the charger chip, BQ25628E. Charging is off until every line is written, read back and right.
// The chip is reached through Bus, so the rules can be tested on a computer. Each value is explained in hardware/docs/ELECTRONICS.md.
#pragma once
#include <math.h>
#include <stdint.h>

struct Rule { uint8_t reg; uint16_t value; uint8_t bytes; };
const Rule RULES[] = {{0x02, 0x0160, 2}, {0x04, 0x0D20, 2}, {0x06, 0x0190, 2}, {0x08, 0x0E60, 2}, {0x0E, 0x0A00, 2}, {0x10, 0x0050, 2}, {0x12, 0x0018, 2},
                      {0x14, 0x06, 1}, {0x15, 0x0C, 1}, {0x16, 0xA3, 1}, {0x18, 0x04, 1}, {0x19, 0x84, 1}, {0x1A, 0x02, 1}, {0x1B, 0x54, 1}, {0x1C, 0x2B, 1}};
const uint8_t CHIP_HOT = 0x17, CHIP_HOT_OFF = 0x41;  // these two bits must be 0: slow down at 60 C, stop above 6.3 V
const int SENSOR_BROKEN = 850, SENSOR_SHORT = 230, TOO_HOT = 389;  // 389 is 55 C, smaller is hotter

// The battery's sensor in degrees C: 10 k at 25 C, B 3435, between 5.23 k and 30.1 k.
inline float batteryHeat(int reading) {
  const float share = reading * .000961f, both = 5230 * share / (1 - share), r = 1 / (1 / both - 1 / 30100.f);
  return 1 / (1 / 298.15f + logf(r / 10000) / 3435) - 273.15f;
}

template <class Bus> struct Charger {
  Bus &bus;
  bool usb = false, on = false;
  uint32_t at = 0;
  explicit Charger(Bus &b) : bus(b) {}

  bool setAll() {
    for (const Rule &r : RULES) if (!bus.write(r.reg, r.value, r.bytes)) return false;
    uint16_t v;
    return bus.read(CHIP_HOT, v, 1) && bus.write(CHIP_HOT, v & ~CHIP_HOT_OFF, 1);
  }
  bool allRight() {
    uint16_t v;
    for (const Rule &r : RULES) if (!bus.read(r.reg, v, r.bytes) || v != r.value) return false;
    return bus.read(CHIP_HOT, v, 1) && !(v & CHIP_HOT_OFF);
  }

  // The sensor's reading, or -1 without an answer, or when it is broken or shorted.
  int sensor() {
    uint16_t v;
    if (!bus.write(0x27, 0xFB, 1) || !bus.write(0x26, 0xD0, 1)) return -1;
    for (int i = 0; ; i++) {
      bus.wait(10);
      if (!bus.read(0x1D, v, 1)) return -1;
      if (v & 0x40) break;
      if (i == 9) return -1;
    }
    if (!bus.read(0x34, v, 2)) return -1;
    v &= 0xFFF;
    return v > SENSOR_BROKEN || v < SENSOR_SHORT ? -1 : v;
  }

  void stop() { bus.allow(false); on = false; }
  void start() {
    stop();
    if (setAll() && allRight() && sensor() > TOO_HOT) { bus.allow(true); on = true; }
  }

  // Call often. USB just in: write everything. Every minute: check everything again. Something wrong: stop, and try again after 10 s.
  void tick(bool usbNow, uint32_t t) {
    if (!usbNow) { if (usb || on) stop(); usb = false; return; }
    if (!usb) { usb = true; at = t; start(); return; }
    if (t - at < (on ? 60000u : 10000u)) return;
    at = t;
    if (!on) start();
    else if (!bus.write(0x16, 0xA7, 1) || !allRight() || sensor() <= TOO_HOT) stop();
  }
};
