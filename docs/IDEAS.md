# Ideas for later

Ideas and what became of them. **Built 30 December 2026** in the Android app, the iPhone app and the device software: the Dial page, Lock screen, light by hand,
hold to turn off, alert switches, a place shared from Google Maps, and the Speed and Compass screens. Tested on a computer only.

## Road ahead: side roads

The Road ahead view is built (see `docs/PROTOCOL.md`, type 6). Still open:

- **Side roads** you pass and don't take. Google's kit does not give them, so they would need another map.
- **Own look:** the idea came from pictures of a Beeline device. Check for design rights before publishing.

## Phone settings, light by time of day, and more dial screens

*Noted 30 December 2026. Preview only: `design/phone-settings.html`.*

- **Settings in the phone app:** dial, light, alerts and riding. Nudge keeps a copy, so it needs a new settings message and storage on the device.
- **Dial:** 1 to 5 screens in any order. Fully left is always the next turn.
- **Light:** a level for morning, day, evening and night, following sunrise and sunset or the rider's own times. Sunrise and sunset can be
  worked out on the phone. "Near turns" saves battery. The desk-test display has no light, so this needs the light and light sensor first.
- **Fuel:** the next petrol pump on the way. Google's Places kit has a search along a route, with its own price. Check whether results may be
  shown on a screen without a Google map, and how good the data is in India.
- **Speed:** from the phone's GPS. Speed limits are left out: Google's coverage for India is not confirmed.
- **Compass:** points straight at the destination, with the straight-line distance.
- **My bike:** the phone remembers where the ride ended and Nudge points back to it. Poor GPS indoors.
- **Also possible:** miles, and a 24-hour clock.

## Group rides: see each other on the map

*Noted 30 December 2026.*

When people ride as a group, on bicycles or motorbikes, give them the option to track each other.
The map view shows everyone they are connected with, so each rider can see where the others are.
Useful for groups who ride together.
Pictures of the idea: `design/group-ride.html`. The plan, over phone internet: `docs/GROUP-RIDE-PLAN.md`.

Asked for:

- **Tags riders can change:** one or two characters, as letters, numbers or one of each (A, 7, A1, AR, 07). This is for groups
  where several names start with the same letter. Two riders in a group cannot have the same tag.
- **A different shade for other riders:** tiny dots (chosen), so you stand out. You are a double ring.

To work out before building:

- **Agreement:** each rider chooses to join and can leave at any time. Sharing stops by itself when the ride ends.
- **How phones pass locations:** through the internet needs a server that someone runs and pays for. Direct radio between
  phones needs no server but has a short range.
- **No signal:** show how old each position is, and never show an old one as if it were live.
- **Small screen:** one colour, so riders need a letter or number. The map now shows only the trip ahead, so a rider behind
  you or off the route needs an arrow at the edge with a distance.
- **Google's terms:** check that other riders may be shown next to Google's route.
- **Battery:** the phone does most of the extra work. Measure it, and the extra screen updates on Nudge.
- **Privacy:** decide who can see locations, and keep no history.

## Route check and alerts

When the rider chooses a destination, the phone checks the route for closures, permits, wildlife, climbs, darkness and good stops, and
saves the alerts for the ride. Built: signs on the map from a checked list. The rest is an idea.

## Maps and the dial (decided 30 December 2026)

- **First version:** Google finds the way on Android and iPhone, and Nudge draws it in its own style. No Apple Maps.
- **Later:** an offline ride mode with OpenStreetMap, kept apart from Google's routes.
  Idea of 30 December 2026: both in one app, one choice before Start. Google for city and traffic; offline for forest and hills, bicycle routes,
  the full map on Nudge, stops and loop rides. Google's terms (3.2.3 (e), and 13.2 for the Navigation SDK) bar its content with or near a non-Google map,
  so the two never mix in one ride. Ask Google first, also about the road warnings, which partly come from OpenStreetMap.
- **Before that:** ride 10 to 20 local routes with both and count the mistakes.
- **Dial:** the first position is fixed. It shows the Arrow (default) or Road ahead, chosen with a switch in the app. The rider picks the other positions.

Pictures: `design/virtual-check.html`. The dial page and sharing a place from Google Maps are in the real apps. On iPhone the rider copies the link in Google Maps and pastes it in Nudge.

## Full map and group (preview, 30 December 2026)

- **Map:** the chosen full map, with rivers, roads, towns and warnings, on all three trips. Drawn by `design/trip-map.js`. Nudge's own software still
  draws the simpler map. Google does not hand over rivers and side roads, and its rules do not allow another map next to its route,
  so this look needs OpenStreetMap routes or a clear yes from Google.
- **Group:** a Group page in the app (start, join, invite, tags, leave) and a Group screen on the dial. Plan: `docs/GROUP-RIDE-PLAN.md`.
- **Lock screen** (was "Owner"), with a small live picture in the app: a full name, phone number and up to 3 emoji, set in the app. When Nudge is off, the screen shows them with "If found, call".
  A switch turns this off. The screen needs a tiny bit of power to hold the picture, so it goes blank when the battery is completely empty.
  The number is visible to anyone who sees Nudge. Built; the power use must be measured on the desk test.
- **Light by hand:** a press of the dial steps Off, Low, High and stays there. Auto (light at night) is chosen in the app, and comes back when the
  ride stops or Nudge is turned off, so a light left on cannot empty the battery. Built.
- **Hold to turn off:** hold the dial and 12 small lights in a full circle around it come on one by one for about a second, then Nudge turns off. Letting go or turning the dial cancels. Holding is built; the 12 lights are not, as their parts are not picked.
  Chosen: small lights in the dark ring around the dial, shining through pin-sized holes in the cover, so the screen keeps its space. The dial sits 2 mm lower.
  Turning the dial uses the same lights: the chosen screen is bright, the others dim, and all go off after 1.5 seconds. No printed dots, as the rider picks 2 to 5 screens. They are off at all other times. Parts not picked yet.
- **Choosing screens:** the app shows the dial with its screens around it. Remove takes off the selected one. The screens you can add are always shown under Remove and Add; tap one to put it right after the selected one. Drag a screen on the dial onto another to swap them. The screens spread evenly around the dial by how many there are, in the app and on Nudge. Up to 5, and Arrow (or Road ahead) is always first. Built. Fuel, My bike and Group are not in the real apps yet.

## Updates over Bluetooth
Pairing, the name, automatic connecting and reset are built (see PROTOCOL.md). Still to do: a new version from the app.
- Nudge must refuse any software that is not signed by the project, and keep the old version if an update stops half way.
- Whether the board's own loader can do both must be checked on a real board first. Until then a new version goes in with a USB cable.
