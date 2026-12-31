// The desk test: Seeed XIAO nRF52840, three buttons, one light. Included by nudge.ino, which has the names used here.
#pragma once
#include <Adafruit_SPIFlash.h>

const uint8_t PIN_CS = D7, PIN_PRESS = D1, PIN_RIGHT = D2, PIN_LEFT = D3, PIN_LIGHT = D6;

volatile int8_t turned = 0;
void onPress() { pressed = true; wake(); }
void onRight() { turned = 1; wake(); }
void onLeft() { turned = -1; wake(); }

void hardwareBegin() {
  const uint8_t leds[] = {LED_RED, LED_GREEN, LED_BLUE};
  for (uint8_t led : leds) { pinMode(led, OUTPUT); digitalWrite(led, HIGH); }  // HIGH = off
  pinMode(VBAT_ENABLE, OUTPUT);
  digitalWrite(VBAT_ENABLE, LOW);  // Seeed: leaving it high can overload the battery sense pin while charging
}
void screenPower(bool) {}  // always on
void sleepFlashChip() {
  Adafruit_FlashTransport_QSPI flash;
  flash.begin();
  flash.runCommand(0xB9);  // deep power-down
  delayMicroseconds(5);
  flash.end();
  pinMode(PIN_QSPI_CS, OUTPUT);
  digitalWrite(PIN_QSPI_CS, HIGH);
}
void dialBegin() {
  sleepFlashChip();
  pinMode(PIN_PRESS, INPUT_PULLUP);
  pinMode(PIN_RIGHT, INPUT_PULLUP);
  pinMode(PIN_LEFT, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_PRESS), onPress, FALLING);
  attachInterrupt(digitalPinToInterrupt(PIN_RIGHT), onRight, FALLING);
  attachInterrupt(digitalPinToInterrupt(PIN_LEFT), onLeft, FALLING);
}
bool held() { return !digitalRead(PIN_PRESS); }
void holding(uint32_t) { delay(10); }
void letGoLights() {}
bool canUpdate() { return false; }  // the XIAO has its own reset button for that
void startUpdate() {}

// The chip sleeps while it waits.
bool nextMessage(Msg &m, uint32_t wait) {
  const bool got = xQueueReceive(queue, &m, pdMS_TO_TICKS(wait)) == pdTRUE;
  if (turned) {
    if (millis() - buttonAt > 250) { device.turn(turned); buttonAt = millis(); }
    turned = 0;
  }
  return got;
}

// Once a minute. The chip measures itself, in quarters of a degree, and has hardly any warmth of its own.
void readHeat() {
  static uint32_t at = 0;
  static bool first = true;
  if (!first && millis() - at < 60000) return;
  int32_t quarters;
  if (sd_temp_get(&quarters) != NRF_SUCCESS) return;
  first = false; at = millis();
  device.heat(quarters / 4, at);
}
