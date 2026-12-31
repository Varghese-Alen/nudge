// Nudge for the Adafruit nRF52 bootloader 0.11.0, the small starter program that makes Nudge a USB drive for updates.
// firmware/starter.py puts this folder in the right place and builds it. How: docs/UPDATE.md.
#pragma once

// No lights and no buttons: the starter touches no pin of the board, so the screen and charging stay off.
// The starter of the XIAO must not be used, its lights are on the wires that switch the screen's 5 V and select the screen.
#define LEDS_NUMBER 0

// The module makes 3.3 V instead of 1.8 V from its very first start.
#define UICR_REGOUT0_VALUE UICR_REGOUT0_VOUT_3V3

#define BLEDIS_MANUFACTURER "Nudge"
#define BLEDIS_MODEL "Nudge rev A"
// 1209:0001 is a public number for private tests only. A Nudge that is given to others needs its own number.
#define USB_DESC_VID 0x1209
#define USB_DESC_UF2_PID 0x0001
#define USB_DESC_CDC_ONLY_PID 0x0001
#define UF2_PRODUCT_NAME "Nudge"
#define UF2_VOLUME_LABEL "NUDGE      "  // always 11 letters
#define UF2_BOARD_ID "nRF52840-Nudge-revA"
#define UF2_INDEX_URL "https://github.com/Varghese-Alen/nudge"
