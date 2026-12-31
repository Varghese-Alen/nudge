# Nudge Bluetooth message, version 1

The phone writes; Nudge only draws. All numbers are little-endian. Text is plain ASCII.
A message is never longer than 64 bytes. Unknown versions, unknown types and messages
that are cut short are ignored.

Service `6e750001-6e75-4d67-a1b2-6e7564676531`. The phone writes to `6e750002-...` and reads the status from `6e750003-...`.

## Pairing

Only one phone owns a Nudge. Both characteristics need an encrypted link made with a code (LE Secure Connections, passkey entry).
Nudge shows 6 numbers and the phone asks for them in its own window.

- A new phone can pair only for 2 minutes after the dial is held for 10 seconds, or after a reset. Until a new phone has paired, the old one stays the owner.
- Only then does Nudge send out its name and the service above. An app must list these and let the rider choose.
- At any other time Nudge hangs up on every phone that is not the owner. With no owner, Bluetooth is off.
- If the owner's phone connects by itself while the status says "pairing", it should leave: the rider may want another phone. If the rider chooses that Nudge again, send action 5.
- When the owner's Nudge has not been seen in pairing mode for 10 seconds, pairing is over and the phone may connect again.
- After action 4, forget Nudge only when the status says "pairing": that is the sign that the reset was done.

## Type 1: guidance, about once a second

| Byte | Size | Meaning |
|---|---|---|
| 0 | 1 | Version, always 1 |
| 1 | 1 | Type, 1 |
| 2 | 1 | Counter, goes up by 1 each message |
| 3 | 1 | State: 0 stopped, 1 guiding, 2 finding a new route, 3 no GPS, 4 arrived |
| 4 | 1 | Arrow (table below) |
| 5 | 1 | Roundabout exit number, 0 if none |
| 6 | 4 | Metres to the turn |
| 10 | 4 | Metres to the destination |
| 14 | 2 | Arrival, minutes after local midnight. 65535 = unknown |
| 16 | 1 | Arrow after that one, 0 if none |
| 17 | 2 | Metres between the two turns |
| 19 | 1 | Road name length, 0 to 40 |
| 20 | n | Road name |

Arrows: 0 none, 1 straight, 2 left, 3 right, 4 slight left, 5 slight right, 6 sharp left,
7 sharp right, 8 U-turn (to the right), 9 U-turn (to the left), 10 roundabout, 11 destination.

## Type 2: alert

| Byte | Size | Meaning |
|---|---|---|
| 0-2 | 3 | Version, type 2, counter |
| 3 | 1 | Kind: 1 service road, 2 flyover, 3 slow, 4 new route, 5 incoming call, 6 phone battery, 7 outgoing call, 8 animals, 9 no entry, 10 night, 11 rocks, 12 rough road, 13 bends, 14 climb, 15 food, 16 fuel, 17 view, 18 leopard |
| 4 | 1 | Seconds to show, 1 to 20 |
| 5 | 1 | Length of line 1, 0 to 20 |
| 6 | n | Line 1 |
| 6+n | 1 | Length of line 2, 0 to 20 |
| 7+n | m | Line 2 |

## Type 3: route map, every 5 seconds while guiding

The rest of the trip, from you to the end. The phone works out the picture; Nudge only joins the dots.
The way you face is at the top, in 16 steps, so small bends do not turn the map.

| Byte | Size | Meaning |
|---|---|---|
| 0-2 | 3 | Version, type 3, counter |
| 3 | 1 | Where north is, clockwise: 0 up, 64 right, 128 down, 192 left |
| 4 | 1 | Which point is you, counted from 0 |
| 5 | 1 | Number of points, 2 to 26 |
| 6 | 4 | Marks. Bit n: point n is on the road named in message type 5. Bit 31: the last point is the destination |
| 10 | 2 each | Points in pixels: x (0 to 239), then y (0 to 250) |

It holds only the shape of your own route. No streets, names or places are sent.

## Type 4: ride, every 5 seconds while guiding

| Byte | Size | Meaning |
|---|---|---|
| 0-2 | 3 | Version, type 4, counter |
| 3 | 1 | 0 scooter or motorbike, 1 bicycle |
| 4 | 1 | Speed in km/h, 255 = unknown |

## Type 5: trip, every 5 seconds while guiding

| Byte | Size | Meaning |
|---|---|---|
| 0-2 | 3 | Version, type 5, counter |
| 3 | 1 | Traffic: 0 unknown, 1 heavy, 2 medium, 3 light (Google's numbers) |
| 4 | 2 | Minutes left |
| 6 | 2 | Time now, minutes after local midnight |
| 8 | 1 | Road name length, 0 to 20 |
| 9 | n | The road you will spend the most distance on, shortened ("Station Rd") |

## Type 6: road ahead, about once a second while guiding

Only sent if the rider chose Road ahead in the phone app. A close-up of the next stretch of the route, sent just before type 1.
The phone finds your place on the route, turns the picture in 64 steps so the way you face is up, and zooms in until the
next turn just fits.

| Byte | Size | Meaning |
|---|---|---|
| 0-2 | 3 | Version, type 6, counter |
| 3 | 1 | 1 if the last point is the destination, otherwise 0 |
| 4 | 1 | Number of points, 2 to 28 |
| 5 | 2 each | Points: x + 8 (0 to 255), then y + 8 (0 to 243), in pixels. The first point is you |

The 8 extra pixels let the line run off the edge of the screen. If you are more than 60 m from the route, nothing is sent.

## Type 7: signs on the map, with each route map

Only sent on a trip with signs from `routes/checked-routes.txt`, or if it gets dark on the way.

| Byte | Size | Meaning |
|---|---|---|
| 0-2 | 3 | Version, type 7, counter |
| 3 | 1 | Number of signs, 0 to 6 |
| 4 | 3 each | Kind (3 busy, or 8 to 17 as in type 2), then x (0 to 239) and y (0 to 250) of its middle |

The phone also sends a type 2 alert once, about 1 km before each warning.

## Type 9: settings, on connecting and after each change

| Byte | Size | Meaning |
|---|---|---|
| 0-2 | 3 | Version, type 9, counter |
| 3 | 1 | Number of screens on the dial, 1 to 5 |
| 4 | 5 | The screens in order, then zeros: 0 next turn (always first), 1 map, 2 trip, 3 speed, 4 compass. None twice |
| 9 | 1 | A press of the dial: 0 light, 1 next screen |
| 10 | 1 | Bit 0: show the lock screen when off. Bit 1: it is dark outside |

Type 8 is kept for group rides.

## Type 10: lock screen picture, only if Nudge has another one

The phone draws the picture, so any language and any emoji works. 240 by 400 dots, 1 = light, row by row from the top left,
the first dot in the highest bit: 12,000 bytes in 215 pieces, sent in order. Nudge changes the picture only when all pieces have arrived.

| Byte | Size | Meaning |
|---|---|---|
| 0-2 | 3 | Version, type 10, counter |
| 3 | 1 | Piece, 0 to 214 |
| 4 | 56 | The dots. The last piece has 16 bytes |

## Type 11: do something now

| Byte | Size | Meaning |
|---|---|---|
| 0-2 | 3 | Version, type 11, counter |
| 3 | 1 | 1 show a screen, 2 light, 3 turn off, 4 reset, 5 this phone stays the owner: stop pairing |
| 4 | 1 | Screen: its place on the dial from 0. Light: 0 auto, 1 off, 2 low, 3 high. The others: 0 |

## Type 12: pointer, about once a second while guiding, only with Compass on the dial

| Byte | Size | Meaning |
|---|---|---|
| 0-2 | 3 | Version, type 12, counter |
| 3 | 1 | Where the destination is from the way you face, clockwise: 0 ahead, 64 right, 128 behind, 192 left |
| 4 | 4 | Metres in a straight line |

With Speed on the dial, type 4 is also sent about once a second.

## Type 13: name, when the rider changes it

| Byte | Size | Meaning |
|---|---|---|
| 0-2 | 3 | Version, type 13, counter |
| 3 | 1 | Length, 1 to 12 |
| 4 | n | Name |

## Status, read by the phone and sent when it changes

| Byte | Size | Meaning |
|---|---|---|
| 0 | 1 | Version, always 1 |
| 1 | 1 | The screen now, its place on the dial from 0 |
| 2 | 1 | Light, as in type 11 |
| 3 | 4 | CRC-32 of the lock screen picture Nudge has, 0 if none |
| 7 | 1 | 1 while a new phone can pair, otherwise 0 |
| 8 | 2 | Version of the software on Nudge, for example 1 and 2 |
| 10 | 1 | 0 normal, 1 hot, 2 too hot. Software 1.0 does not send this byte |

## Rules on the device

1. While guiding, no message for 5 seconds: remove the arrow and show "Phone lost".
2. Closer than 100 m to a turn (60 m on a bicycle): the arrow hides any alert.
3. The map needs both type 3 and type 5. If either is older than 15 seconds, the arrow takes its place.
   The road name loses its last words, or is left out, if it would cover the route.
4. Road ahead takes the arrow's place while type 6 is less than 4 seconds old. In the last 50 m (25 m on a bicycle) the
   "Now" screen still takes over.
5. Redraw only when something on the screen changes.
6. Speed and Compass need a type 4 or type 12 message less than 5 seconds old. If not, the next turn takes their place.
7. Off: Bluetooth and light are off and the lock screen stays on the display. Only a press of the dial turns Nudge on, so the phone cannot.
8. A light set by hand goes back to auto when the ride stops or Nudge is turned off. Auto is low when it is dark, otherwise off.
9. Settings, the picture, the name and the owner are kept when the battery is empty.
10. Holding the dial: 1.4 seconds turns Nudge off. Still holding, at 3 seconds it says "Keep holding", and at 10 seconds pairing starts. Letting go in between leaves it off. On the real board, with USB in, holding on to 20 seconds starts an [update](UPDATE.md).
11. The desk test measures its chip once a minute, the real board measures the battery every 30 seconds. From 50 °C it shows "Hot" for 8 seconds, and again every 10 minutes until it is 45 °C or
    less. From 54 °C (55 °C on the real board) it says "Too hot", every 2 minutes. A close turn still comes first. Nothing is shown while Nudge is off.
