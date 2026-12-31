// Just enough Arduino to run the drawing code on a computer.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include "Print.h"
using std::max; using std::min;
typedef bool boolean;
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define constrain(v, lo, hi) ((v) < (lo) ? (lo) : (v) > (hi) ? (hi) : (v))
#define radians(d) ((d) * 0.017453292519943295)
#define PROGMEM
#define pgm_read_byte(a) (*(const unsigned char *)(a))
#define pgm_read_word(a) (*(const unsigned short *)(a))
#define pgm_read_dword(a) (*(const unsigned long *)(a))
class __FlashStringHelper;
class String { public: const char *c_str() const { return ""; } unsigned length() const { return 0; } };
inline void pinMode(int, int) {}
void digitalWrite(int pin, int v);
inline void delayMicroseconds(int) {}
inline void yield() {}
