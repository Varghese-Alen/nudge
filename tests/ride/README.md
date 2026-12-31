# The sample ride

The ride is Thiruvalla to Kozhencherry on real roads. Map data © OpenStreetMap contributors, ODbL. Speed and times are made up.

Makes the pictures for `design/virtual-test.html` from the real phone message code and the real device code.

1. Compile `SampleRide.java` with the Android message code and run it with an output folder and `design/real-trip.js`. It writes `steps.txt`, `motor.bin` and `bicycle.bin`.
2. Compile `RideFrames.cpp` from `tests/firmware` in the same way as `ScreensTest.cpp`, and run it in that folder:
   `ride-frames motor.bin motor 1000` and `ride-frames bicycle.bin bicycle 2000`.
3. Run `python pack.py <folder> design/virtual-test-data.js`.

## The signs page

For `design/virtual-check.html` (the phone in it is a design picture): `SignRide.java` writes the messages, `SignFrames.cpp` draws them with the real device code,
and `signs.py` packs the pictures. Run them again after a change to the signs.
