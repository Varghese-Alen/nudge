#include "variant.h"
#include "wiring_constants.h"
#include "wiring_digital.h"
#include "nrf.h"

const uint32_t g_ADigitalPinMap[] = {
  0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31,
  32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47};

// The board package sets every output to high before it is used, so the level is always written before the pin becomes an output.
static void low(uint8_t pin) { digitalWrite(pin, LOW); pinMode(pin, OUTPUT); }

// From the factory the chip makes 1.8 V, too little for the screen, the dial sensor and the lights. It is set to 3.3 V once, for good.
static void volts() {
  const uint32_t want = UICR_REGOUT0_VOUT_3V3 << UICR_REGOUT0_VOUT_Pos;
  if ((NRF_UICR->REGOUT0 & UICR_REGOUT0_VOUT_Msk) == want) return;
  NRF_NVMC->CONFIG = NVMC_CONFIG_WEN_Wen;
  while (NRF_NVMC->READY != NVMC_READY_READY_Ready) {}
  NRF_UICR->REGOUT0 = (NRF_UICR->REGOUT0 & ~UICR_REGOUT0_VOUT_Msk) | want;
  while (NRF_NVMC->READY != NVMC_READY_READY_Ready) {}
  NRF_NVMC->CONFIG = NVMC_CONFIG_WEN_Ren;
  while (NRF_NVMC->READY != NVMC_READY_READY_Ready) {}
  // If another value was written before, zeros cannot become ones: then go on instead of starting again for ever.
  if ((NRF_UICR->REGOUT0 & UICR_REGOUT0_VOUT_Msk) == want) NVIC_SystemReset();
}

void initVariant() {
  const uint8_t off[] = {PIN_CHG_ON, PIN_SCREEN_ON, PIN_DISP, PIN_SCS, PIN_SPI_SCK, PIN_SPI_MOSI, PIN_EXTCOMIN, PIN_FRONT};
  for (uint8_t pin : off) low(pin);
  volts();
}
