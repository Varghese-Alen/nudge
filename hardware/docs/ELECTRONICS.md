# Nudge electronics, board rev A

One board, 0.6 mm thick, 2 layers, all parts in one design. Drawings are in `../pcb/`. Case positions are in `LAYOUT.md`.

You would be building the first one, so test each step. What is calculated and what is still open is listed at the end.

## How it fits together

```
 USB-C --- CC resistors, spark protection --- D+/D- ----------------+
   | 5 V                                                            |
   +--> charger BQ25628E ------> SYS, 3 to 4.25 V ------> module MDBT50Q (nRF52840, Bluetooth)
        |  ^  ^  switching    |                            |  makes 3.3 V for itself, the dial sensor and I2C
        |  |  |  440 mA       |                            +-- dial sensor TMAG5273 (I2C)
        |  |  +--- I2C -------|----------------------------+
        |  +------ CHG_ON ----|----------------------------+
        |                     |                            +-- 12 lights around the dial (4 wires)
   battery 3.7 V, 1000 mAh    +--> 3 front lights <--------+
   with its own heat sensor   +--> switch TPS22917 --> TPS61222 5 V --> screen LS027B7DH01A
                                        ^ SCREEN_ON                       ^ 5 signal wires
```

- The module runs from SYS (pin VDDH) and makes 3.3 V on VDD. 3.3 V, not 3.0 V, because the screen needs at least 2.7 V on its signal wires and the white lights need the voltage.
- SYS comes from USB when USB is in, otherwise from the battery. So Nudge works while it charges, and it also runs from USB with an empty battery.
- The charger is a switching type. It turns 5 V into battery voltage with a coil, so little is lost as heat.
- **Charging is off until the software switches it on** (CHG_ON high). If the module is off, resets or has no software, charging is off.
- The screen's 5 V converter does not cut the battery off when it is switched off, so there is a real switch in front of it. It costs 0.5 uA. The screen can stay on for months.
- There is a 32.768 kHz crystal: less standby current than the module's own clock.

## Pins of the module

| Pin | Name | Net | What it does |
|---|---|---|---|
| 19 | P0.26 | SCREEN_ON | high = 5 V for the screen on |
| 20 | P0.04 | SCLK | screen clock |
| 21 | P0.05 | SI | screen data |
| 22 | P0.06 | SCS | screen select, high = active |
| 23 | P0.07 | EXTCOMIN | only used if R15 is fitted instead of R14, else keep low |
| 24 | P0.08 | DISP | high = picture visible |
| 25 | P1.08 | SDA | dial sensor and charger, 10 k to 3.3 V |
| 26 | P1.09 | SCL | dial sensor and charger, 10 k to 3.3 V |
| 27 | P0.11 | DIAL_INT | dial moved or pressed, low = yes. Use the internal pull-up |
| 29 | P0.12 | CHG_ON | high = charging allowed. Low or open = charging off |
| 41 | P0.17 | CHG_INT | charger reports a change, short low pulse (0.25 ms). Use the internal pull-up |
| 16 | P0.27 | FRONT | high = front lights on, dim with PWM |
| 36 | P0.14 | RING1 | dial lights, wire 1 |
| 37 | P0.13 | RING2 | dial lights, wire 2 |
| 38 | P0.16 | RING3 | dial lights, wire 3 |
| 39 | P0.15 | RING4 | dial lights, wire 4 |
| 17, 18 | P0.00, P0.01 | XL1, XL2 | 32.768 kHz crystal |
| 34, 35 | D-, D+ | USB_D-, USB_D+ | USB data |
| 40 | P0.18 | RESET | pad on the back |
| 51, 53 | SWDIO, SWDCLK | same | programming pads on the back |
| 30 | VDDH | SYS | from USB or the battery |
| 28 | VDD | VDD | 3.3 V out, at most 25 mA for other parts |
| 32 | VBUS | VBUS | USB 5 V, for USB data and "USB is in" |
| 31 | DCCH | open | not used, see below |

All other pins are free and not connected.

**Dial lights.** Light 1 is straight up, then clockwise as seen from the front. To light one, drive its + wire high, its - wire low, and leave the other two wires as inputs. Never more than one at a time; repeat quickly for more.

| Light | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| + wire | 1 | 2 | 3 | 4 | 2 | 4 | 1 | 4 | 3 | 1 | 3 | 2 |
| - wire | 2 | 3 | 4 | 2 | 4 | 1 | 4 | 3 | 1 | 3 | 2 | 1 |

About 2 mA each at 3.3 V (white 2.7 V, 200 ohm in the way). They get weaker when the battery is below about 3.5 V.

**Front light.** Three white lights at (-13, 26.15), (-2.56, 26.15) and (7.9, 26.15), fed from SYS, so they do not load the 3.3 V. 6 to 10 mA each at full power.

## Values that were chosen

- Charge current: **440 mA**, set by software. 0.44 C, the battery allows 1 C between 15 and 45 °C. About 3 hours for a full charge (my estimate).
- Charge voltage: 4.20 V, 0.4 % exact.
- Heat while charging at 440 mA, 5 V in, battery 3.7 V: about **0.09 W in the charger and 0.02 W in its coil** (from TI's 95 % curve, figure 7-1; the split is my estimate). The old linear charger made 0.26 W at only 200 mA. Below about 3.2 V the charger makes up to 0.3 W for a few minutes; it slows down by itself at 60 °C.
- Coil L2: 1 uH, the value TI uses. The current in it swings by 0.64 A, so the peak is 0.8 A. The coil takes 4.7 A (seller's data).
- Input limit: R3 = 4.99 k 1 % gives 2500 / 4.99 k = **0.50 A** (0.45 to 0.56 A). No extra filter, TI asks for one only below 400 mA. The software sets 500 mA as well, that one is never more than 500 mA. Full charging needs about 0.43 A at 5 V.
- Capacitors as TI asks: VBUS 1 uF, PMID 0.1 + 10 uF, REGN 4.7 uF, SYS 2 x 10 uF, battery 10 uF, BTST 47 nF.
- CHG_ON: Q2 pulls the charger's CE pin low. R18 (100 k) keeps Q2 off, R17 (100 k) pulls CE up to REGN. REGN is the charger's own 5 V and is there whenever it can charge. The module's pin never sees 5 V.
- I2C: both chips accept 10 k. Use 100 kHz, 10 k is too weak for 400 kHz here. Addresses: dial sensor 0x35, charger 0x6A.
- STAT, PG and QON of the charger are open. QON has its own pull-up inside.
- Heat sensor of the battery (10 k, B 3435): R4 = 5.23 k and R16 = 30.1 k, both 1 %. TI's formula gives 5.13 k and 27.7 k. The values used are a bit higher on purpose: charging stops 1 °C above freezing and slightly earlier when warm.

| Battery | What the charger does by itself, once the rules below are written | Limit with 1 % parts, everything at its worst |
|---|---|---|
| below 1 °C | stops, starts again at 3 °C | -1 to 3 °C |
| below 15 °C | 176 mA, full again at 17 °C | 13.5 to 17 °C |
| 15 to 35 °C | 440 mA | |
| above 35 °C | 176 mA and only 4.10 V, full again at 32 °C | 33 to 36 °C |
| above 44 °C | **stops**, starts again at 43 °C | 43 to 46 °C |

A broken sensor wire looks like deep cold, a short looks like great heat. Both stop charging.

- Module DCCH coil: left out. Nordic's fault list (number 197) warns about this converter when other parts use the 3.3 V, and it would save little: 3.3 V from 3.7 V is already 89 %.
- Crystal: 12.5 pF type, two 20 pF capacitors.

## Screen connector: why pad 1 is where it is

A mistake here destroys the screen, so here is every step. Check it again with the real screen before you power it.

1. The maker's drawing, seen from the front of the screen with the tail pointing down: pin 1 is on the right, pin 10 on the left. The contacts are on the back.
2. In Nudge the screen is turned a quarter to the left (counter-clockwise), so the tail points right. What was right is now up: pin 1 is the highest, pin 10 the lowest.
3. The tail folds back behind the glass. The fold line runs up and down, so nothing changes height: pin 1 stays the highest.
4. After the fold the contacts look to the front, away from the board. The connector AYF531035 has contacts on both sides, so this works.

So on the board, seen from the front, panel pin 1 (SCLK) is the top pad at Y 60.05 and pin 10 (VSSA) the bottom pad at Y 55.55, 0.5 mm apart. A white dot marks pin 1. The pad numbers follow the screen, not the connector's own drawing.

| Pad | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Screen | SCLK | SI | SCS | EXTCOMIN | DISP | VDDA | VDD | EXTMODE | VSS | VSSA |

**Safe first test:** no screen in the connector, SCREEN_ON high, measure 4.8 to 5.1 V on pads 6 and 7 and 0 V on 8, 9 and 10. Then look at the tail: the end wire that sits at the dot must be pin 1.

## Current and battery life

From data sheets, seen from the battery at 3.7 V. "E" = my estimate, not a data sheet value.

| Part | Off, screen dark | Parked, picture stays | Riding |
|---|---|---|---|
| Module asleep, clock and memory kept | 3 uA | 3 uA | 3 uA |
| Bluetooth | 0 | 15 uA E (sends every second) | 40 uA E (connected, 105 to 120 ms, may skip 4) |
| Drawing and sending a picture once a second | 0 | 0 | 320 uA E |
| Turning the screen's voltage once a second | 0 | 1 uA E | in the line above |
| Screen and 5 V converter | 0.01 uA | 26 uA | 70 uA |
| Switch | 0 | 0.5 uA | 0.5 uA |
| Dial sensor, woken and read by the module | 20 uA E (every 400 ms) | 30 uA E (every 250 ms) | 65 uA E (every 120 ms) |
| Charger, on the battery | 1.5 uA | 1.5 uA | 1.5 uA |
| Reading the battery's heat sensor every 30 s | 0 | 1 uA E | 1 uA E |
| **Together** | **about 25 uA** | **about 80 uA** | **about 0.5 mA** |
| **From 1000 mAh (900 used)** | 4 years on paper | about 15 months on paper | about 1800 hours |

On paper: the battery itself loses a few percent a month and its protection circuit uses a little too (not in its data sheet), so expect less than a year parked. The front light at full power takes 20 to 30 mA, so about 30 to 45 hours. A dial light takes 2 mA.

The 3.3 V pin may give 25 mA to other parts. The most this board can take is about 6 mA: dial sensor 2.3, its two resistors 0.7, one dial light 3. Good.

## What the firmware does on this board

Written in software 1.2 (`firmware/nudge/board.h`, `dial.h`, `charger.h`), compiled, tested on a computer, never run on a board. How to put it on: `docs/UPDATE.md`.

1. **First start: write REGOUT0 = 3.3 V** in UICR (value 5), then reset. From the factory it is 1.8 V, too low for the screen, the sensor pull-ups and the lights. Do this before SCREEN_ON.
2. Leave REG0 DC/DC off (no coil on DCCH). REG1 DC/DC stays on: its parts are inside the module.
3. New pin numbers, table above. Clock source: 32.768 kHz crystal.
4. Keep SCREEN_ON, DISP, SCS, SCLK and SI low at start. Then: SCREEN_ON high, wait 10 ms, clear the screen's memory, DISP high. To switch off: DISP low, signals low, SCREEN_ON low.
5. Dial: TMAG5273A1 at address 0x35, range 80 mT. Its results cannot be read while it sleeps by itself, so the module wakes it, lets it measure once and sends it back to sleep. Angle from X and Y; pressed = stronger field (about 43 mT, 52 mT pressed). Learn the rest value; do not use a fixed number. It replaces the three test buttons.
6. The module looks at the dial every 40 ms just after it moved, every 120 ms while riding, 250 ms while parked and 400 ms while off. DIAL_INT and CHG_INT are not used yet. Waking by DIAL_INT could save most of that current later (then use the pin's SENSE, not `attachInterrupt`).
7. Dial lights: one at a time as in the table, high drive pins. Front light: PWM on P0.27. Off at start.
8. Battery level, not in the software yet: ask the charger (register 0x30, bits 12 to 1, 1.99 mV per step). VDDH / 5 is only right while USB is out, with USB in it shows SYS. No VBAT_ENABLE.
9. Charging and battery heat: see below.
10. The watchdog starts Nudge again after 8 s without a sign of life. There is no reset button and the battery is soldered.
11. The screen's voltage must still be turned by software about once a second (R14 fitted). Fitting R15 instead of R14 (never both, that is a short of the 5 V) lets a pin do it.

### Charger rules (BQ25628E, I2C 0x6A)

16 bit registers: low byte first, both bytes in one write. Leave 90 us between two starts on the I2C wires.

Every time USB comes in: keep CHG_ON low, write all lines, read all back, compare. Only if all are right set CHG_ON high. When USB goes out: CHG_ON low at once.

| Register | Write | Meaning |
|---|---|---|
| 0x02 | 0x0160 | 440 mA |
| 0x04 | 0x0D20 | 4.20 V |
| 0x06 | 0x0190 | at most 500 mA from USB. **Goes back to 3200 mA each time USB is pulled out**, R3 still holds 0.5 A |
| 0x08 | 0x0E60 | slows down if USB falls below 4.6 V (as delivered) |
| 0x0E | 0x0A00 | SYS at least 3.20 V. Less heat with a nearly empty battery than the 3.52 V it comes with |
| 0x10 | 0x0050 | 100 mA below 3.0 V |
| 0x12 | 0x0018 | full at 30 mA. TI says the chip may already stop at 40 to 50 mA |
| 0x14 | 0x06 | end of charge on (as delivered) |
| 0x15 | 0x0C | safety timers on, 14.5 hours (as delivered) |
| 0x16 | 0xA3 | charging on, watchdog 200 s |
| 0x17 | clear bits 6 and 0 (0x4F becomes 0x0E) | chip slows itself at **60 °C**; USB above 6.3 V stops it |
| 0x18 | 0x04 | as delivered |
| 0x19 | 0x84 | 1 C rule, R3 active, battery short circuit limit 6 A |
| 0x1A | 0x02 | sensor used; stop above 45 °C; 40 % below 15 °C |
| 0x1B | 0x54 | limits 0, 15, 20 and 35, 45, 50 °C |
| 0x1C | 0x2B | 35 to 45 °C: 40 % and 0.10 V less; 15 to 20 °C: full |

While USB is in, every 60 s: write 0xA7 to 0x16 (feeds the watchdog), read all lines again (the feed bit reads 0). If one is wrong, CHG_ON low and start over.

**If the software hangs:** Nudge's own watchdog resets the module, CHG_ON falls and charging is off. If even that fails, the charger's watchdog ends after about 200 s (136 at the least). Then the current halves to 220 mA, and the sensor, the end of charge, the timers and R3 are switched on even if they were off. The voltage, all temperature limits and the 60 °C stay as written: these fields are not touched by the watchdog. But "charging on" in 0x16 also comes back, so **always stop charging with CHG_ON, never with 0x16 alone**.

**After a loss of power** (USB and battery both gone, or battery below 2.2 V) the charger forgets everything and starts with 320 mA and charging up to 60 °C. That is why CHG_ON is off until the lines are written. The module has lost its power too, so CHG_ON is low then.

### Heat warning from the battery's own sensor

Read the battery's sensor through the charger. Do not use the module's chip temperature, that chip warms itself.

1. Write 0xFB to 0x27 (only the sensor), then 0xD0 to 0x26 (once, 11 bit).
2. Wait until bit 6 of 0x1D is 1, about 15 ms, give up after 100 ms.
3. Read 0x34 (16 bit, use bits 11 to 0). One step is 0.0961 % of the sensor supply.

| Battery | 0 °C | 25 °C | 45 °C | 50 °C | 55 °C | 60 °C |
|---|---|---|---|---|---|---|
| Reads | 767 | 613 | 462 | 425 | 389 | 355 |

- **"Hot"** at 425 or less (50 °C). **"Too hot"** at 389 or less (55 °C). Back to normal at 462 or more (45 °C).
- Above 850 the sensor is broken or missing, below 230 it is shorted. If that happens, or there is no answer: treat as **too hot for charging**, CHG_ON low.
- On battery one reading takes about 0.6 mA for about 50 ms (my estimate; the charger's converter alone is 0.26 mA). Every 30 s that is about 1 uA. It works only above 3.2 V; below that show no heat warning and do not call the sensor broken.
- After reading on battery the charger's watchdog runs and may halve the current. That does no harm, all lines are written again when USB comes in.

First programming goes over the five pads on the back (CLK, DIO, RST, 3V3, GND), with the battery or USB connected. USB alone also powers the board, without a battery.

## Ordering

- Board: `../pcb/fab/nudge_board_gerbers.zip`. **2 layers, 0.6 mm thick (the USB socket needs 0.6 ±0.10), 1 oz copper, gold finish (ENIG).** Smallest track 0.14, gap 0.127, hole 0.3 mm with a 0.59 mm ring (0.5 mm under the charger). Every normal factory can do this. The charger's pads are 0.20 mm wide with 0.20 mm between them, so ask for assembly with X-ray or a microscope check.
- Tell the factory: the slot for the USB socket is part of the outline, inner corners 0.25 mm radius (0.5 mm cutter), copper is allowed to be 0.09 mm from the slot there. The antenna edge is not a mistake: no copper left of X -16.6.
- Under the charger (U3) are three ground holes, not in a pad. They must be covered with solder mask on the back.
- Parts: `nudge_board_parts.csv` and `nudge_board_positions.csv`. Parts are on both sides. R15 stays empty.
- By hand after that: battery wires in the three holes (+ red, T yellow, - black). Put USB in only after the three wires are soldered. Check the colours against your battery with a meter.
- USB socket J1: soldered in its slot; its nose looks out 1.67 mm over the board edge. The middle of the socket is 0.35 mm above the front of the board, so at Z 5.25 in the case.

Making the files again: run in this order from `../pcb/source` with KiCad's own Python: `footprints.py`, `schematic.py`, netlist from kicad-cli, `layout.py`, `route.py`, `check.py`, `fab.py`. The top of each file says what it needs.

`nudge_board.step` uses X and Y of `LAYOUT.md`. Add 4.35 to its Z to put it in the case. The USB socket, the screen connector and the charger are simple boxes in it.

The charger sits on the back, middle at X 11.98, Y 8.41, its coil L2 at X 10.73, Y 14.70. The battery space starts 15 mm above the coil and 21 mm above the chip. Both are away from the antenna, the crystal and the dial sensor. No part and no solder reaches into the battery space (Y 31 and up).

## Checked by program

KiCad 10.0.9: schematic check 0 errors and 0 warnings. Board check 0 errors, 0 open connections, board equals schematic. One warning stays: the module's outline marks that stick out over the board edge were removed from its drawing, so it differs from KiCad's library. `check.py` compares the board with `LAYOUT.md`: outline, screws, antenna strip, part heights, sensor, lights, USB, screen connector. All good.

## Not tested, open points

- Nothing here was measured. Currents, antenna range, heat and light are from data sheets or calculation.
- **Charger, first test:** use a lab supply with a 0.6 A limit and no battery. Check SYS (about 3.7 V) and that CE is at REGN. Then test with the battery: current, end voltage, and the stops at 0, 15, 35 and 45 °C with a resistor in place of the sensor. Do not leave the first charges alone.
- The software for the charger is written but has never met a real charger. Without it Nudge does not charge.
- Below 15 °C the battery allows 200 mA. 176 mA is set, so it stays below even if the chip is 10 % off.
- The charger switches at 1.5 MHz. Its effect on the Bluetooth range and on the dial sensor must be tested while charging.
- Register 0x17: TI's table and its start value disagree about bit 1, so change only the two bits named.
- **Front light:** the frame has openings for the three lights at the lower edge of the screen. How far the light reaches over the screen is not known. This is the least certain part of Nudge. If it is too weak or uneven, a thin light guide film between the glass and the screen is the next thing to try.
- The dial sensor's sensing point is not in the middle of the chip. The chip middle is at (0.12, 15.00) so that the sensing point is at (0, 14.60).
- The + side of the white 0402 lights (XL-1005UWC) must be checked on the first ones: pad 1 is -.
- White lights in this group vary from 2.6 to 3.0 V or more. With a weak battery some dial lights can look darker.
- The antenna is a normal one for the module, but battery, screen and a wet hand are close. Test the range in the closed case.
- No radio or USB approval was done. The module has its own approvals, the finished device does not.
