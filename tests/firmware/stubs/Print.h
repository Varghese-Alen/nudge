#pragma once
#include <cstddef>
#include <cstdint>
class Print {
 public:
  virtual size_t write(uint8_t) = 0;
  virtual size_t write(const uint8_t *b, size_t n) { size_t i = 0; while (i < n) write(b[i++]); return n; }
  size_t print(const char *s) { size_t n = 0; while (*s) { write((uint8_t)*s++); n++; } return n; }
  virtual ~Print() {}
};
