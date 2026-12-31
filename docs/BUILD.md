# Stage 1: build the desk test

The aim is to answer two questions before anyone pays for a case:

1. Does Google's guidance keep updating for an hour with the phone locked?
2. Does the device use less than 1.5 mA while it shows directions?

## 1. Parts

Prices seen on 30 December 2026. Check again before you order.

| Part | Where it was listed | Price |
|---|---|---|
| Adafruit 4694, Sharp 2.7 inch memory display, 400 x 240 | [Fab.to.Lab](https://fabtolab.com/adafruit-4694-sharp-memory-display-breakout-2-7-400-240-monochrome), in stock | ₹5,283 |
| Seeed XIAO nRF52840, **not** the "Sense" | [DigiKey India](https://www.digikey.in/en/products/detail/seeed-technology-co-ltd/102010448/16652893), in stock | ₹971 |
| Six jumper wires, a USB-C data cable | Any electronics shop | small |
| Optional: three push buttons, to stand in for the dial; a small LED and a 1 k resistor, to stand in for the light | Any electronics shop | small |

Shipping and tax may be extra. Both boards need a row of pins soldered on.
Question 2 also needs a 3.7 V LiPo or a power profiler such as the Nordic PPK2. Leave that until question 1 has passed.

## 2. Wiring

Unplug the USB cable first.

| XIAO | Display |
|---|---|
| 3V3 | VIN |
| GND | GND |
| D8 | CLK |
| D10 | DI |
| D7 | CS |

Leave 3v3, EMD, DISP and EIN on the display empty. The optional buttons go between each pin and GND:
D1 is a press of the dial (light; hold 1.4 seconds to turn off, 10 seconds to pair a phone), D2 turns it right, D3 turns it left. The optional LED goes from D6 through the resistor to GND.

## 3. Put the software on the device

1. In Arduino IDE 2, open File > Preferences and add this board address:
   `https://files.seeedstudio.com/arduino/package_seeeduino_boards_index.json`
2. In Boards Manager install **Seeed nRF52 Boards** (not "mbed-enabled").
3. In Library Manager install **Adafruit GFX Library**.
4. On Windows, copy the `firmware` folder to a short path without spaces or brackets, such as `C:\nudge`.
   The board tools fail on paths with spaces. They also need [Python](https://www.python.org/downloads/) added to PATH.
5. Open `firmware/nudge/nudge.ino`, choose **Seeed XIAO nRF52840** and its port, then Upload.
   If the port disappears, press the tiny reset button twice quickly and choose the new port.

The screen should say "To pair, Hold the dial". If it is upside down, change `setRotation(1)` to `setRotation(3)` in `panel.h`.

## 4. Your Google key

1. In the [Google Cloud console](https://console.cloud.google.com/) make a project and add billing. This needs a payment card.
2. Switch on **Navigation SDK**. For iPhone, also switch on **Maps SDK for iOS**.
3. Make a separate key for each app. Restrict each key to its app and to these services.
   Android: package `dev.nudge.app` and your signing certificate's SHA-1. iPhone: bundle ID `dev.nudge.Nudge`.
4. Set a low daily limit under Quotas, and a budget alert.

India's price list gives 7,000 free destinations a month, then $8 per 1,000. Elsewhere it is 1,000 free, then $25 per 1,000.

## 5. The phone app

**Android** (Android 8 or newer): copy `android/secrets.example.properties` to `android/secrets.properties` and add your key.
Open the `android` folder in Android Studio and press Run.

**iPhone** (iOS 17 or newer): needs a Mac with Xcode 26 and [XcodeGen](https://github.com/yonaskolb/XcodeGen).
Copy `ios/Secrets.example.xcconfig` to `ios/Secrets.xcconfig` and add your key. Run `xcodegen` in the `ios` folder,
open `Nudge.xcodeproj`, choose your own signing team and press Run. With a free Apple account the app stops after 7 days.

## 6. The test

Stay off the road for this. Use the pretend ride first, then sit as a passenger or walk for real GPS.

0. **Pair:** hold D1 for 10 seconds until the light blinks (without the button: connect D1 to GND with a wire). Open the app, choose the name that is on the screen,
   and type the 6 numbers when the phone asks. Try a wrong code once: it must fail. A second phone must not find Nudge after that.
   Turn Nudge off and on, and close and open the app: it must connect by itself each time. Try a new name, Disconnect, Reconnect, and Reset last of all.
1. Open the desk test page. Android: the second icon, **Nudge desk test**. iPhone: start the app from Xcode with the argument `-deskTest`, then **Desk test** at the top.
   Type a latitude, longitude, press **Use this place** and switch on **Pretend ride**. Then press **Start**.
2. Check that the arrow, distance and road name on Nudge match the phone.
3. On the desk test page, try each alert. Within 100 m of a turn, the arrow should hide the alert.
4. Turn the dial right once to see the map. It shows the whole trip with you at the double ring, and the way you face is up. The shape, time left, arrival and traffic should match Google Maps, and the named road should be the one you spend the most distance on.
5. In the app, under **Dial**, change **First screen** to **Road ahead**. The arrow should become a close-up of the road within a few seconds,
   and its bends should match the road you are on. Change back to **Arrow** and the big arrow should return.
   Measure the current with each one: Road ahead sends one more message a second.
6. Turn Bluetooth off. Within about 5 seconds Nudge must say "Phone lost". Turn it on again and check that it reconnects.
7. Set a destination on a road in `routes/checked-routes.txt`. Its signs must be on the map, and each warning must show big once, about 1 km before.
   On the road to Gavi the phone must ask before it starts.
8. **Dial:** add Speed and Compass, swap two screens, and check that Nudge follows. Unplug Nudge and plug it in: the order must still be there.
9. **Lock screen:** fill it in and go back. Within about a minute hold D1: Nudge must show the same picture. Press D1 to turn it on. Measure the current while it is off.
10. **Light:** press D1 four times: Low, High, Off, Low. Stop the ride: it must go back to Auto.
11. **Google Maps:** share a place to Nudge (on iPhone: copy its link, then Paste in Nudge). The name and place must be right.
12. The real test: without the pretend ride, start guidance as a passenger, lock the phone for an hour, then read the numbers.

| Pass if | |
|---|---|
| Updates kept arriving while locked | Longest locked gap under 5 seconds |
| Nudge never showed an old arrow | It said "Phone lost" instead |
| Current | Under 1.5 mA, measured on the battery side, never through USB |

Also note the two counts, "Mention a service road" and "Mention a flyover", on routes that have them.
The app keeps only these counts. Google's terms do not allow saving its instruction text.

Then choose **Bicycle** and start again. In a country without Google cycling routes, the app must say that it is using a
scooter route that avoids highways. The trip screen shows your speed.

## Safety

- Anyone who holds Nudge can pair it with their own phone. Pairing keeps strangers nearby out, it does not stop a thief.
- Never connect a LiPo the wrong way round, and never charge a damaged one.
