#pragma once
#include "Arduino.h"
#define MSBFIRST 1
#define SPI_MODE0 0
struct SPISettings { SPISettings(uint32_t, int, int) {} };
struct SPIClass {
  void begin() {}
  void beginTransaction(SPISettings) {}
  void endTransaction() {}
  uint8_t transfer(uint8_t b);
  void transfer(void *p, size_t n) { for (size_t i = 0; i < n; i++) ((uint8_t *)p)[i] = transfer(((uint8_t *)p)[i]); }
};
extern SPIClass SPI;
