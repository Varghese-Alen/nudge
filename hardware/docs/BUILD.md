# Build a Nudge

You would be building the first one, so test each step. Print and fit the case first, before you pay for boards.

## 1. Print
All files are in `../cad/stl`. Sizes are in mm.

| Part | Material | How to lay it | Note |
|---|---|---|---|
| Tub | light ASA | back down, support only under the three lugs | 0.12 layers, 4 walls, 100 % filled |
| Frame | black ASA or PETG | dial side up | 0.12 layers |
| Dial | light ASA | top down | 0.08 layers |
| Click spring | PETG | flat | 0.10 layers, print three, they are thin |
| Window | cut from 1.0 mm clear sheet | | do not 3D print it. Its colours: see Window print in [MATERIALS.md](MATERIALS.md) |
| Holder | ASA or PETG | bar side down | |
| Strap, USB plug | TPU | flat | |

The thin click spring and the USB groove (its lip is only 0.35 thick) come out best from a resin print. A normal print will not seal there.

## 2. Try it dry
1. The frame drops into the tub without force.
2. The six screws bite. Do not turn them hard: 0.05 Nm.
3. The dial turns, clicks and springs back when you press it.
4. The tub goes into the holder, turns 60 degrees and clicks.
5. The strap holds on your bar. Shake it.

## 3. The board
Order it from `../pcb/fab`: 2 layers, 0.6 mm thick, gold finish. See [ELECTRONICS.md](ELECTRONICS.md). The parts are small, so let the maker solder them.

Before you connect a battery:
1. Look for solder bridges.
2. Give it 3.7 V from a lab supply with the limit at 50 mA.
3. Load the firmware through the small programming pads.
4. Without the screen: check that its connector gets 4.8 to 5.1 V on pads 6 and 7 and 0 V on 8 to 10. A wrong wire destroys the screen.
5. Then check the screen, the lights, the dial and charging.

The software for this board is written (version 1.2) but has never run on one. Steps: [UPDATE.md](../../docs/UPDATE.md).

## 4. Put it together
1. Fill the small groove on top of the dial with red paint (acrylic, a fine brush). Wipe the rim clean and let it dry.
2. Press the magnet into the dial. A drop of epoxy.
3. Lay the board into the tub 1.7 mm to the left, then push it to the right until the USB socket's rubber ring sits in its groove. The screw holes must line up.
4. Glue the graphite sheet on the inside of the back, above the board. It conducts: keep it off all wires and pads.
5. Lay the battery on the sheet with thin double sided foam tape. Connect it.
6. Put the frame in. Six screws.
7. Click spring, then the dial.
8. Connect the screen, fold its tail under it, lay it in the frame.
9. Switch it on and check everything now. Hold the window in place: the black must be equally wide on the left, top and bottom of the picture. The window does not come off easily later.
10. Clean the tape faces with alcohol. Lay the tape ring around the dial and the tape around the window.
11. Press the window down evenly for 30 seconds. Leave it for three days.
12. Stick the vent on the outside of the back. Push the USB plug in.

## 5. Rain
See [RAIN_TEST.md](RAIN_TEST.md). Test an empty case first.

## Care with the battery
Use only a cell with its own protection circuit. Never bend, press or puncture it. Charge between 0 and 45 C. Do not leave Nudge in the sun when you park: take it with you.
