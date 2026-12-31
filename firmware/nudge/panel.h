// Sharp LS027B7DH01 memory display. Sends only the rows that changed.
// The panel needs its VCOM bit flipped about once a second, even when the picture stands still.
#pragma once
#include <Adafruit_GFX.h>
#include <SPI.h>

class Panel : public GFXcanvas1 {
 public:
  explicit Panel(uint8_t cs) : GFXcanvas1(400, 240), cs_(cs) {}

  void begin() {
    pinMode(cs_, OUTPUT);
    digitalWrite(cs_, LOW);  // this panel's chip select is active HIGH
    SPI.begin();
    setRotation(1);          // tall; use 3 if the picture is upside down
    open(CLEAR);
    SPI.transfer(0);
    close();
    memset(shown_, 0xFF, sizeof shown_);  // a cleared panel is all white
  }

  // Returns the number of rows sent. With nothing to send it still flips VCOM.
  int show() {
    const uint8_t *now = getBuffer();
    int sent = 0;
    for (int y = 0; y < 240; y++) {
      const uint8_t *row = now + y * 50;
      if (!memcmp(row, shown_ + y * 50, 50)) continue;
      if (!sent++) open(WRITE);
      uint8_t line[52];
      line[0] = reverse(y + 1);
      memcpy(line + 1, row, 50);
      line[51] = 0;
      SPI.transfer(line, 52);  // overwrites line, so it is a copy
      memcpy(shown_ + y * 50, row, 50);
    }
    if (!sent) open(0);
    SPI.transfer(0);
    close();
    return sent;
  }

 private:
  // Sharp's commands are least significant bit first. The canvas is most significant bit first,
  // so everything goes out MSB first and the commands and row numbers are written reversed.
  static const uint8_t WRITE = 0x80, VCOM = 0x40, CLEAR = 0x20;
  static uint8_t reverse(uint8_t b) {
    b = (b & 0xF0) >> 4 | (b & 0x0F) << 4;
    b = (b & 0xCC) >> 2 | (b & 0x33) << 2;
    return (b & 0xAA) >> 1 | (b & 0x55) << 1;
  }
  void open(uint8_t command) {
    SPI.beginTransaction(SPISettings(2000000, MSBFIRST, SPI_MODE0));
    digitalWrite(cs_, HIGH);
    delayMicroseconds(6);
    SPI.transfer(command | (vcom_ ? VCOM : 0));
    vcom_ = !vcom_;
  }
  void close() {
    delayMicroseconds(2);
    digitalWrite(cs_, LOW);
    SPI.endTransaction();
  }
  uint8_t cs_;
  bool vcom_ = false;
  uint8_t shown_[12000];
};
