# Nudge, a pocket bike navigator

A small screen for your handlebar that shows the next turn while your phone stays in your pocket.

**[Project page](https://varghese-alen.github.io/#/project/nudge) · [User manual](https://varghese-alen.github.io/nudge/) · [Build guide](hardware/docs/BUILD.md) · [Download](https://github.com/Varghese-Alen/nudge/archive/refs/heads/main.zip)**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/pictures/hero-dark.webp">
  <img src="media/pictures/hero-light.webp" alt="Nudge, a slim upright device with a cream front, a black screen with a right turn arrow and a round dial below">
</picture>

**Status: designed and simulated, first build is next.** The weight and battery life are calculated.

## At a glance

| | |
|---|---|
| Size | 50 × 95 × 12.5 mm |
| Weight | 65 g without wires, tape and screws |
| Screen | 2.7 inch memory display, 400 × 240, one colour, always on |
| Control | one dial: turn, press, hold |
| Light | twelve small lights around the dial |
| Battery | 1000 mAh, about 1800 hours of riding with the light off |
| Rain | designed for IP65 and IP67. A test lab has to certify that |
| Phone | Android and iPhone, over Bluetooth |

## How it works

1. Choose a place in Google Maps and share it with the Nudge app.
2. The app follows the route and sends the next turn over Bluetooth.
3. Nudge draws it: an arrow, the distance and the road name.
4. Turn the dial for the map, the trip, your speed or a compass.
5. It comes off when you park, and goes into your pocket.

| The dial changes the screen | The next turn counts down |
|---|---|
| <a href="media/clips/dial-light.mp4"><picture><source media="(prefers-color-scheme: dark)" srcset="media/clips/dial-anim-dark.webp"><img src="media/clips/dial-anim-light.webp" alt="The dial turns and the screen changes from arrow to map to trip"></picture></a> | <a href="media/clips/turn-light.mp4"><picture><source media="(prefers-color-scheme: dark)" srcset="media/clips/turn-anim-dark.webp"><img src="media/clips/turn-anim-light.webp" alt="The distance to a right turn counts down until the screen says Now"></picture></a> |

Click a clip for the full video. Watch the one minute ad: [day](media/ad/nudge-ad2-light-1080-sound.mp4) or [night](media/ad/nudge-ad2-dark-1080-sound.mp4). Map data © OpenStreetMap contributors.

<img src="docs/screens.png" alt="The screens of Nudge, drawn on a computer by the real device software">

## The parts

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/pictures/parts-dark.webp">
  <img src="media/pictures/parts-light.webp" alt="All parts of Nudge laid out in the order they are put together">
</picture>

The back and sides are one piece. A glass window is taped on all the way round. The dial has no hole behind it: a sensor reads a small magnet through a solid wall.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/pictures/board-dark.webp">
  <img src="media/pictures/board-light.webp" alt="Front and back of the circuit board">
</picture>

## What the simulation changed

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/pictures/journey-dark.webp">
  <img src="media/pictures/journey-light.webp" alt="Bars of the battery temperature in four steps, from 73 degrees in plain black to 59 to 62 with heat glass and whiter paint. The limit is 60">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/pictures/heat-dark.webp">
  <img src="media/pictures/heat-light.webp" alt="Heat map of Nudge parked in the sun: plain black, dark, and light, with a scale in degrees">
</picture>

| Simulated | Before | Now |
|---|---|---|
| Charger, hottest spot, 25 °C room | 84 °C at 200 mA | 39 °C at 440 mA, with a new charger |
| Battery, parked in full sun at 42 °C | 73 °C, plain black | 59 to 62 °C, light. The limit is 60 °C |

So take Nudge with you when you park. It shows "Hot" when it gets too warm. More in the [heat check](hardware/docs/HEAT.md).

## What is checked, and what is next

| Checked on a computer | Next |
|---|---|
| Parts fit together with no overlaps | Print the case |
| Circuit board: no errors in the KiCad design checks | Make a board |
| Device software and Android app build and pass their tests | Try the device software on a real board |
| iPhone app is written | Build it on a Mac |
| Heat, solved in two ways | Rain test, ride test, real battery time |

## Start here

| | |
|---|---|
| **[Desk test](docs/BUILD.md)** | bought parts on a table, to try the software first |
| **[Build a Nudge](hardware/docs/BUILD.md)** | print, order the board, put it together |
| **[Materials](hardware/docs/MATERIALS.md)** | what to print and why |
| **[Electronics](hardware/docs/ELECTRONICS.md)** | parts, wiring and battery |
| **[Layout](hardware/docs/LAYOUT.md)** | where everything sits |
| **[Rain test](hardware/docs/RAIN_TEST.md)** | how to test an empty case |
| **[User manual](https://varghese-alen.github.io/nudge/)** | how to use it. Without internet, open `manual/index.html` in a browser |

## Files

| Folder | What is inside |
|---|---|
| `hardware/cad/step` | every part and the full assembly |
| `hardware/cad/stl` | print files in millimetres |
| `hardware/pcb` | KiCad board, factory files, parts list |
| `hardware/thermal` | heat check and results |
| `firmware` | software for the device, [how to update it](docs/UPDATE.md) |
| `android`, `ios` | the phone apps |
| `routes` | signs on the map: animals, no entry, broken roads. How to add one is at the top of the file |
| `docs` | desk test, [how Nudge looks](docs/DESIGN.md), [Bluetooth messages](docs/PROTOCOL.md), [ideas for later](docs/IDEAS.md) |
| `design` | screens to try in a browser, such as `design/virtual-test.html` |
| `tests`, `tools` | checks and small helpers |
| `media` | pictures and clips |

3D files are STEP and STL only, so any CAD program opens them.

## Software used

| Software | Used for |
|---|---|
| Creo Parametric | the case |
| KiCad | the circuit board |
| FreeCAD | second fit check |
| Python | heat calculation |
| Ansys Fluent | second heat check |
| Blender | pictures |
| Arduino, Android SDK | device software and Android app |
| Google Navigation SDK | directions |

The device software and the apps were **vibe coded**.

## Good to know

- You need your own Google Maps Platform key. Never put a key in this project.
- Google lists cycling directions as not available in India for this kit. There the bicycle mode uses a scooter route that avoids highways.
- Nudge knows only the signs in `routes/checked-routes.txt`. No sign does not mean a road is fine.
- Riding in a group is an idea for later. It is not in the apps.

## Safety

Do not ride with Nudge until you have built and tested it. Road signs and your own eyes come first. Lithium cells can catch fire: use one with its own protection circuit, never press or bend it, and do not leave Nudge in the sun. You build and use it at your own risk.

## Licence and credit

| Part | Licence |
|---|---|
| Case, circuit board, documents, pictures | [CERN-OHL-P-2.0](LICENSE.txt) |
| Device software, apps, tests, tools | [MIT](LICENSE-SOFTWARE.txt) |
| Map data | © OpenStreetMap contributors, [ODbL](https://opendatacommons.org/licenses/odbl/1-0/) |
| Inter, the letters on the screen | [SIL Open Font License](docs/licences/Inter-OFL.txt) |

Designed by [Alen Mammen Varghese](https://varghese-alen.github.io).

[Notices](NOTICE.md) · [How to help](CONTRIBUTING.md) · [Project page](https://varghese-alen.github.io/#/project/nudge)
