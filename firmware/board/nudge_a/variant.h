// The real Nudge board, rev A: Raytac MDBT50Q-1MV2 (nRF52840). Pin numbers are the chip's own: P0.04 is 4, P1.08 is 40.
// The list of wires is in hardware/docs/ELECTRONICS.md.
#pragma once
#define NUDGE_BOARD_A
#define VARIANT_MCK (64000000ul)
#define USE_LFXO  // 32.768 kHz crystal
#include "WVariant.h"

#define PINS_COUNT 48
#define NUM_DIGITAL_PINS 48
#define NUM_ANALOG_INPUTS 0
#define NUM_ANALOG_OUTPUTS 0

// no lights or buttons for the board package to use: 48 means none
#define PIN_LED 48
#define LED_BUILTIN 48
#define LED_RED 48
#define LED_GREEN 48
#define LED_BLUE 48
#define LED_STATE_ON 1
#define PIN_BUTTON1 48
#define PIN_NEOPIXEL 48
#define NEOPIXEL_NUM 0

#define PIN_SCREEN_ON 26
#define PIN_DISP 8
#define PIN_SCS 6
#define PIN_EXTCOMIN 7
#define PIN_DIAL_INT 11
#define PIN_CHG_ON 12
#define PIN_CHG_INT 17
#define PIN_FRONT 27
#define PIN_RING1 14
#define PIN_RING2 13
#define PIN_RING3 16
#define PIN_RING4 15

#define SPI_INTERFACES_COUNT 1
#define PIN_SPI_SCK 4
#define PIN_SPI_MOSI 5
#define PIN_SPI_MISO 45  // P1.13, connected to nothing: the screen never answers
static const uint8_t SS = PIN_SCS, MOSI = PIN_SPI_MOSI, MISO = PIN_SPI_MISO, SCK = PIN_SPI_SCK;

#define WIRE_INTERFACES_COUNT 1
#define PIN_WIRE_SDA 40
#define PIN_WIRE_SCL 41
static const uint8_t SDA = PIN_WIRE_SDA, SCL = PIN_WIRE_SCL;

// the board package wants a serial port; these two pins are connected to nothing
#define PIN_SERIAL1_RX 46
#define PIN_SERIAL1_TX 47
