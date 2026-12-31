# Software for the real Nudge board

Version 1.2. It is compiled and its rules are tested on a computer. **It has never run on a real board**, because none has been built.

## Make the files

You need [arduino-cli](https://arduino.github.io/arduino-cli/), Python, the board package **Seeed nRF52 Boards 1.1.13** and the **Adafruit GFX Library**.

```
python firmware/build.py board
```

This makes two files in `firmware/out/board`: `nudge.uf2` for updates and `nudge.hex`, which goes into the first file for a new board.

## New board, once

A new module is empty. The first software goes in over the five pads on the back of the board (CLK, DIO, RST, 3V3, GND) with an nRF52840 programmer such as a J-Link. Power the board from USB or the battery.

1. Run `python firmware/build.py board` as above.
2. Get three downloads and unpack each into its own folder: the [Adafruit nRF52 bootloader 0.11.0](https://codeload.github.com/adafruit/Adafruit_nRF52_Bootloader/zip/refs/tags/0.11.0), [nrfx](https://codeload.github.com/NordicSemiconductor/nrfx/zip/7a4c9d946cf1801771fc180acdbf7b878f270093) and [tinyusb](https://codeload.github.com/hathach/tinyusb/zip/9775e76910d569ec73b8dd946f3fa5fe5414acdb). Then make the starter program, with the `arm-none-eabi-gcc` that came with the board package:

   ```
   python firmware/starter.py <bootloader> <nrfx> <tinyusb> <bin folder of arm-none-eabi-gcc>
   ```

   This makes `first.hex` in `firmware/out/board`: Nordic's Bluetooth part S140 7.3.0, Nudge and the starter program in one file. Erase the module and write this file.
3. The first start sets the module to 3.3 V. Measure it before you connect the screen.
4. Follow the safe first tests for the screen and the charger in [ELECTRONICS.md](../hardware/docs/ELECTRONICS.md).
5. Nudge says "Red mark up, Press". Turn the red mark straight up and press the dial. It remembers this for good.

Do not use the starter program of the XIAO. Its lights are on the wires that switch the screen.

## Update, any time

1. Connect Nudge to a computer with a USB-C data cable.
2. Hold the dial for 20 seconds, until it says "USB, Update". Let go.
3. A drive called NUDGE appears.
4. Copy `nudge.uf2` onto it. Nudge starts again by itself.

If the cable comes out halfway, connect it again and copy the file again. Nudge does not start half a program.

If the software ever hangs, connect Nudge to a computer. Within about 10 seconds the same drive appears.

The phone, name and settings should stay. Use only files you trust: the starter program does not check who made them.

Updating from the phone does not exist yet. It needs signed files first, so that nobody else can change your Nudge.

## What to try first on a real board

- Turn right: the light must move clockwise. If it moves the other way, the sign in `Dial::raw` is wrong.
- Press the dial with a riding glove. Pressing is the point at 1.12 times the resting field.
- Pull USB out while charging: charging must stop within a second.
- Start an update and wait a minute before you copy the file. The drive must stay.
- Pull the cable out halfway through an update, then copy the file again.
- Measure the current while riding, parked and off.
