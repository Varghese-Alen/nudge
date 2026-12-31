# What is inside Nudge

All parts, what they are connected to, and which file runs them. Exact values and pins: [ELECTRONICS.md](ELECTRONICS.md). Order list: [nudge_board_parts.csv](../pcb/fab/nudge_board_parts.csv).

## Main parts

| Part | Which one | What it does | Connected by | Software |
|---|---|---|---|---|
| Circuit board | own design, 2 layers, 0.6 mm | carries everything | | |
| Microcontroller | Nordic nRF52840, inside the Raytac MDBT50Q-1MV2 module | runs Nudge | | `nudge.ino`, `device.h` |
| Bluetooth | in the same chip, antenna on the module | talks to the phone | radio, Bluetooth Low Energy | `nudge.ino`, `protocol.h` |
| Screen | Sharp LS027B7DH01A, 2.7 inch, 400 x 240 | shows the way | 5 wires (SPI) through a Panasonic AYF531035 socket | `panel.h`, `screens.h` |
| Dial sensor | TI TMAG5273A1 | feels the magnet in the dial: turn and press | 2 wires (I2C), address 0x35 | `dial.h`, `board.h` |
| Charger | TI BQ25628E | charges the battery, measures its heat | the same 2 wires, address 0x6A, plus CHG_ON | `charger.h` |
| Battery | 3.7 V, 1000 mAh, Jauch LP523450JU or same size | power | 3 wires: plus, minus, heat sensor | `charger.h` |
| USB-C socket | GCT USB4720-03-A | charging and updates | 5 V to the charger, data to the module | `board.h` |
| Dial lights | 12 white, XL-1005UWC | show the chosen screen | 4 wires, one light at a time | `board.h` |
| Front light | 3 white, XL-1005UWC | lights the screen at night | 1 wire, through Q1 | `nudge.ino` |

## Small helpers

| Part | Which one | What it does |
|---|---|---|
| Screen switch | TI TPS22917 | cuts the screen off completely |
| 5 V maker | TI TPS61222 | battery voltage to 5 V for the screen |
| Spark protection | ST USBLC6-2SC6 | guards the USB data wires |
| Clock crystal | Epson, 32.768 kHz | keeps time while asleep |
| Two small switches | onsemi BSS138 | front light, charging on or off |
| Coils | Murata, 4.7 uH and 1 uH | for the 5 V maker and the charger |
| Resistors, capacitors | see the order list | |
| Magnet | 6 x 2.5 mm, magnetised across | sits in the dial |

There is no GPS and no SIM card inside. The phone does that work, which is why the battery lasts.

## How it is connected

```
phone  ~~ Bluetooth ~~  MICROCONTROLLER
                          |-- 5 wires --> screen <-- 5 V maker <-- switch
                          |-- 2 wires --> dial sensor   (magnet in the dial)
                          |          \--> charger <--> battery with heat sensor
                          |-- 4 wires --> 12 dial lights
                          |-- 1 wire  --> front light
USB-C -- 5 V --> charger  '-- data ------ USB-C (updates)
```

## Pins

| Pin | Goes to | | Pin | Goes to |
|---|---|---|---|---|
| P0.04 | screen clock | | P1.08 | I2C data |
| P0.05 | screen data | | P1.09 | I2C clock |
| P0.06 | screen select | | P0.12 | charging allowed |
| P0.08 | screen visible | | P0.27 | front light |
| P0.26 | screen power | | P0.14, 13, 16, 15 | dial lights 1 to 4 |
| P0.11 | dial sensor signal, spare | | P0.17 | charger signal, spare |

## Programming

- Language: C++ (Arduino, with the Seeed nRF52 board package). All of it is in `firmware/nudge`.
- `firmware/board/nudge_a` tells the tools which pin is which.
- Building, first programming and updates: [UPDATE.md](../../docs/UPDATE.md).
- Messages between phone and Nudge: [PROTOCOL.md](../../docs/PROTOCOL.md).

Nothing here has been built or measured yet.
