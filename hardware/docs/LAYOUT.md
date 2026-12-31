# Nudge layout, rev A

The case and the board meet here. Change this file first, then the scripts. All sizes in mm.
X to the right and Y up, seen from the front. X = 0 is the middle, Y = 0 the bottom edge, Z = 0 the back face, Z = 12.5 the front glass.

## Case
| What | Size |
|---|---|
| Body | X -25..25, Y 0..95, Z 0..12.5, corner radius 8 |
| Tub (back and sides in one piece) | back 1.8 thick, walls 2.5 |
| Inside of the tub | X -22.5..22.5, Y 2.5..92.5, corner radius 5.5 |
| Ledge for the window tape | 1.5 wide, top at Z 11.25; rim 0.8 wide up to Z 12.5 |
| Window | 48.0 x 93.0 x 1.0, strengthened glass (plastic for test prints), Z 11.5..12.5, on 0.25 waterproof tape |
| Window print, light version | black frame X -20.9..20.9, Y 27.7..87.9, corner radius 0.8; clear opening X -20.5..15.38, Y 28.1..87.5; the rest light. See MATERIALS.md |
| Middle frame | shelf Z 8.0..9.2 under the screen, up to Z 11.25 around the dial |
| Screws | 6 x M1.6, from the front, under the window: (-18.7, 88.8) (18.7, 88.8) (-20.3, 28.4) (20.6, 28.4) (-19, 5.6) (19, 5.6) |

## Screen, Sharp LS027B7DH01A
Glass X -22.2..20.62, Y 26.4..89.2, Z 9.5..11.15. Picture 35.28 x 58.8, middle at X -2.56, Y 57.8.
The tail leaves the right side at Y 57.8 (9.5 wide), folds back under the glass and enters its connector from the right.
Space for the fold: X 20.6..22.5. Shelf opening over the connector: X 12.9..22.5, Y 51..64.5.

## Dial
Middle X 0, Y 14.6. Cap radius 7.5, window hole 7.75, flange 8.2, pocket 8.4. Pocket floor is solid: Z 6.6..7.8. Dial top Z 13.7, press 0.4. Red mark: a groove 0.8 wide and 0.4 deep, from the finger dish to the grip at the top, filled with red paint.
Magnet 6 x 2.5, magnetised across, Z 9.0..11.5 at rest. The sensor sits on the board right under it.
Twelve lights on radius 10.4, first one straight up, 30 degrees apart. Light holes 1.0 wide.
Front light: three lights at X -13, -2.56 and 7.9, Y 26.15, with openings 2.4 x 1.25 through the frame below the glass.

## Battery
Jauch LP523450JU or same size: 53.0 x 34.5 x 5.8 (swollen). X -22.2..12.3, Y 31.2..84.2, Z 2.0..7.8. Wires leave at the bottom end (Y 31).

## Board
0.6 thick, Z 4.3..4.9. "Front" faces the dial, "back" faces the back of the case.
* Main part X -20.4..21.4, Y 3.2..30.2. Stay 0.4 inside the tub's corner radius (corner centres X +-17, Y 8, radius 5.1).
* Arm for the screen X 13.2..21.4, Y 30.2..65.
* Screw holes 2.0 wide at (-19, 5.6) (19, 5.6) (-20.3, 28.4: open notch at the edge) (20.6, 28.4: open notch). Keep parts and copper 2.2 from the middle, both sides.
* Room in front of the board: 1.6 inside radius 8.6 of the dial (up to Z 6.5), 2.8 elsewhere (up to Z 7.8); arm 2.9.
* Room behind the board: 2.3 (down to Z 2.0).
* Dial sensor, front: its sensing point is at (0, 14.6). That is not the middle of the chip, which is at (0.12, 15.0).
* Twelve lights 0402, front, on the ring above.
* USB-C GCT USB4720-03-A on the right side, middle Y 18, Z 5.25, opening to +X. Its tongue ends at X 23.07, its rubber ring starts at X 22.27.
* The case wall has a pad inside at X 21.55 with a groove down to X 22.07 (outside 9.64 x 3.86, lip 9.14 x 3.35). The rubber ring is pressed 0.2 against the bottom of the groove. The board slides 1.7 to the right to push it in.
* Bluetooth module on the back, left, antenna towards -X at the board edge. No copper on any layer beside the antenna.
* Screen connector on the arm, front, middle Y 57.8, opening to +X, mouth at X 17.1 (Panasonic AYF531035, contacts on both sides).
* Battery connector or solder pads near X -5..10, Y 27..30.

## Heat sheet
Graphite, 0.1 thick, glued to the inside of the back: X -21.5..21.5, Y 32..84, Z 1.8..1.9. It stops 1.8 above the board, away from the Bluetooth antenna. Holes 3.2 wide at (14.5, 62.6) and (17.3, 45).

## Rain
Tape around the whole window, tape ring around the dial (radius 8.5..9.7), solid wall under the dial, sealed USB socket, one stick-on vent (Gore VE70308 or VE90308) on the back outside, 7.6 wide, over a 1.0 hole at (0, 14.6).
