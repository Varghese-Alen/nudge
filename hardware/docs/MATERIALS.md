# Materials

| Part | Test print | Product | Why |
|---|---|---|---|
| Case (tub) | ASA, light colour | PC/ASA, UV stable, UL94 V-0 grade. Light: white or pale cream that sends back 70 % of the sun or more. Dark: a black pigment that sends back infrared | Sun, rain, knocks. Radio passes through. A light colour stays cooler. |
| Middle frame | ASA or PETG, black | PC/ABS, black | Stiff, stops light from leaking between the holes |
| Window | 1.0 mm clear acrylic or polycarbonate, black film behind it | 1.0 mm glass with a hot mirror coat inside: it lets light through and sends infrared back. Printed on the back (see Window print), anti-glare front | Does not bend onto the screen 1 m under water. See the sums below. |
| Dial | ASA, light colour | PC/ASA with a soft touch texture, or turned aluminium | Good grip in gloves |
| Click spring | PETG, 0.5 mm | POM (acetal), or 0.15 mm stainless steel with new arms | Springs many times without cracking |
| USB plug | TPU 85A | Silicone 60A | Soft, seals, lasts in the sun |
| Holder | ASA or PETG | PA12 or PC/ASA with 10 % glass | Tough click springs |
| Heat sheet | none | graphite sheet with glue on one side, 0.1 | Spreads heat over the back |
| Strap | TPU 95A | EPDM or silicone rubber 60A | Grips bars from 22 to 32 mm |
| Screws | 6 x M1.6 x 5, stainless A2, for plastic, low head | same | Hidden under the window |
| Tape | 0.25 mm waterproof acrylic foam tape, 1.5 mm wide | die cut, same | The main rain seal |

A metal case would look good but would block Bluetooth.

## Window print
Light version, "Light, even". Two inks on the back of the glass. Drawing: `window-print.svg`, and one DXF for each ink. In 3D: `nudge_p03_print_light` and `nudge_p03_print_black`, each drawn 0.03 thick. All are seen from the front, so mirror them if you print on the back.

| Ink | Where | Why |
|---|---|---|
| 1. Light, two or three coats | the whole border. Cream with the cream case, white with the metallic look | Takes up less sun, so Nudge stays cooler |
| 2. Black, over the light ink | the frame around the screen, and behind the light ink | Hides the empty 5.5 mm on the right of the screen, so the border is 3.1 on both sides. No light leaks out. |

* Black beside the picture: 0.7 left, top and bottom, 5.8 right.
* The twelve light holes stay clear, 1.2 wide, each inside a black ring 1.9 wide. The lights are white: without the black ring you could not see them on a light border.
* Clear opening for the screen: 0.3 bigger than the picture all round. Centre the picture in it within 0.2.
* No metal ink: it can weaken Bluetooth.
* Test the tape on the printed glass first. It sticks to the ink, not to the glass.

## Cooler glass and colours
| Part | Sun it takes up, light | dark |
|---|---|---|
| Border | 0.22 | 0.60 |
| Screen behind the hot mirror | 0.58 | 0.62 |
| Case | 0.28 | 0.63 |

* These are estimates used in the [heat check](HEAT.md). Ask for the measured value of every paint and glass.
* Best border: a matt white PTFE sheet, laid dry behind clear glass. White ink is simpler and a little warmer.
* The hot mirror glass must be made to order. No price yet. It makes the screen about 4 % darker.
* Ask the maker if the glass can be strengthened as well. If not, it breaks more easily when it falls.

## Window sums
Water 1 m deep pushes with 0.0098 MPa. Plate 45 mm wide, held at its edges:

| Window 1.0 mm | Bends in the middle |
|---|---|
| Polycarbonate (2,350 MPa) | about 1.9 mm: touches the screen, the gap is 0.35 mm |
| Glass (70,000 MPa) | about 0.06 mm: does not touch |

These are hand sums, not a test. Use the plastic window for rain and spray tests, and glass for the 1 m water test.

## Making it in numbers
| Check | Result |
|---|---|
| Thinnest wall | case 0.79 (the lip in the USB groove 0.35, as the socket maker asks), frame 0.57 beside two screw heads, dial 0.87, click spring 0.50 mm |
| Lean of the walls | case 0.5 degrees outside, 1 degree inside, so it leaves a mould |
| Thick spots | frame hollowed to about 1.5 mm, no large solid block |
| Slides in the mould | case: one side slide for USB, three under the twist lock. Holder: three under its tracks |
| Still to do with the mould maker | small draft on the light holes and short ribs, gate position, shrinkage |

For the first 1 to 20 units: MJF or SLS nylon (PA12), dyed and sealed, or good ASA prints. A mould pays off only from some hundreds of units.

## Sizes that matter most
| Place | Size | Limit |
|---|---|---|
| Ledge under the window, and the front of the frame | same height | 0.10 |
| Window opening | 48.4 x 93.4 | +0.10 / 0 |
| USB groove | 9.64 x 3.86 outside, 9.14 x 3.35 inside, see the drawing of USB4720-03-A | 0.03 (a print needs hand finishing here) |
| Dial pocket | 16.8 wide | +0.10 / 0 |
| Tape faces | smooth, below 1.6 micron Ra | no layer lines across the tape |
