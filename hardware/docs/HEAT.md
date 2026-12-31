# Heat check

A calculation, not a measurement. No real Nudge has been measured yet.

**Take Nudge with you when you park.** Never leave it on the bike in the sun, and never in a closed car.

## Parked in full sun, 42 °C air
| Battery, °C | Light | Dark |
|---|---|---|
| Old design | 67 | 73 |
| **New glass, colours and heat sheet** | **59 to 62** | **64 to 67** |
| Slow traffic, 45 °C air | 57 | 59 |

* The limit is 60. The light one is about 5 °C cooler than the dark one. **Neither is safe in the sun.**
* The higher number: weaker materials.
* The screen gets 63 to 68 (light) or 69 to 72 °C (dark), and it may work up to 70 °C.
* An old plain black Nudge reached 60 °C in 15 minutes. The old light one needed 21.

## Where the heat comes from
In the light Nudge, half of the sun's heat comes in through the screen, and most of the rest through the border. Its own electronics make less than 1 %. So saving power does not cool it.

## What each change does
| Change | Battery gets cooler by |
|---|---|
| New glass and colours, light | about 7 °C |
| Heat sheet | less than 1 °C |

The values for the materials are estimates. Nobody has measured them on this screen.

## Charging
| | Charger, hottest spot | Battery |
|---|---|---|
| Old charger, 200 mA, 25 °C room | 84 | 28 |
| **New charger, 440 mA, 25 °C room** | **39** | 26 |
| **New charger, 176 mA, 40 °C room** | **45** | 40 |

The inside of the chip is up to 10 °C hotter than the spot shown. The new charger slows down above 35 °C and stops above 44 °C and below 1 °C.

## How it was done
* `sun_model.py` is the newer model, with colours, side sun, a hot road, the sky and the holder. It gives the older model's result again (59.0 and 59.1 °C). Heat in and heat out agree within 0.2 % in every case. All numbers: `../thermal/results/sun.json`.
* Wind, sun and colour values are chosen by us. Real temperatures can be about 5 °C higher or lower.
* `heat_model.py` cuts the real 3D parts into small blocks (1 x 1 x 0.25 mm) and solves the heat flow, with wind, heat radiation and 950 W/m² of sun.
* Two cases, in simpler form, were solved again in **Ansys Fluent** with the same blocks: charger 62.6 and 62.6 °C, screen in the sun 80.8 and 80.8 °C. This checks our arithmetic only, with simpler parts. It does not check the wind, sun and material numbers, which we chose.
* Finer blocks change the results by 3.4 °C or less.
* Ansys Icepak was not available on this computer. It uses the Fluent solver.
* The air inside is treated as still, and the board as one material.

Pictures: `../thermal/results`.
