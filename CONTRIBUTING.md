# Helping with this project

Real measurements help the most.

Open an issue with:

- the step from the [build guide](hardware/docs/BUILD.md) or the [desk test](docs/BUILD.md)
- the result, and how you measured it
- your printer, material and layer height
- a photo

Good first jobs:

- print the case and check the fit
- spray an empty case with water, as in the [rain test](hardware/docs/RAIN_TEST.md)
- measure the current of the desk test kit
- build the iPhone app
- add a road you know to `routes/checked-routes.txt`

Never share a ride log, a key or your home address.

Run the message tests before you send a change:

```
javac -encoding UTF-8 -d out android/app/src/main/java/dev/nudge/app/*.java tests/*.java
java -cp out PacketTest
java -cp out ManeuversTest
java -cp out RouteMapTest
java -cp out dev.nudge.app.LookTest
java -cp out dev.nudge.app.RouteCheckTest routes/checked-routes.txt design/real-trip.js
```

By sending a change you agree to share it under the licence of the part you changed.
