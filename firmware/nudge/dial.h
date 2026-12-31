// The dial: a magnet turns above a sensor that measures its field in two directions, X and Y.
// The angle gives the screen, a stronger field means pressed. No board calls here, so it can be tested on a computer.
#pragma once
#include <math.h>
#include <stdint.h>

// Where the lights of 1 to 5 screens are, in degrees from straight up, clockwise.
const int8_t SPOTS[6][5] = {{0}, {0}, {-30, 30}, {-60, 0, 60}, {-60, -30, 30, 60}, {-60, -30, 0, 30, 60}};
const float FIELD_MIN = 15, FIELD_MAX = 78;  // mT, outside this the magnet is missing or the sensor is broken

struct Dial {
  float zero = 0;     // the angle the sensor sees while the red mark points up, learnt once
  float angle = 0;    // of the red mark, -180 to 180, clockwise
  float rest = 0;     // the field while nobody presses, learnt all the time
  bool down = false, good = false;
  uint8_t spot = 0;   // the chosen screen, counted from 0
  uint32_t downAt = 0;

  static float turnOf(float a) { while (a > 180) a -= 360; while (a <= -180) a += 360; return a; }
  static float raw(float x, float y) { return atan2f(y, x) * 57.29578f; }

  uint8_t nearest(uint8_t count) const {
    uint8_t best = 0;
    for (uint8_t i = 1; i < count; i++) if (away(i, count) < away(best, count)) best = i;
    return best;
  }
  float away(uint8_t i, uint8_t count) const { return fabsf(turnOf(angle - SPOTS[count][i])); }

  // x and y in mT, t in milliseconds. True when the dial has moved to another screen.
  bool read(float x, float y, uint8_t count, uint32_t t) {
    const float field = sqrtf(x * x + y * y);
    good = field > FIELD_MIN && field < FIELD_MAX;
    if (!good) { down = false; return false; }
    if (!rest) rest = field;
    // Pressing brings the magnet closer: 43 mT becomes about 52.
    if (down ? field < rest * 1.07f : field > rest * 1.12f) { down = !down; downAt = t; }
    if (down) { if (t - downAt > 30000) { rest = field; down = false; } }  // nobody presses for 30 s: the rest value was wrong
    else rest += (field - rest) * (field < rest * .95f ? .25f : .01f);
    if (down) return false;
    angle = turnOf(raw(x, y) - zero);
    if (spot >= count) { spot = nearest(count); return true; }
    const uint8_t n = nearest(count);
    if (n == spot || away(n, count) + 6 > away(spot, count)) return false;  // 6 degrees of play, so it never flickers between two
    spot = n;
    return true;
  }
};
