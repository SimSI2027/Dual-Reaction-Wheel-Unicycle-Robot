# F18: smooth turns, open firmware 2.9.4, and the app, the tools and the pages for flight 6

Session F18, 2026-12-27, clean-room mode, unattended, no robot, nothing written to a chip. The owner's order: check a finding of the chief of
staff's about F17's turn table, make the turns soft again if it holds, prove it with the same gyro for every version, then build what flight 6
needs. **2.9.4 has not run on the robot.** The plan of the flight: [FLIGHT-6.md](FLIGHT-6.md). The law as it is:
[CONTROL.md](../CONTROL.md#294-what-it-does-differently-f18). The rules: [CT-35 and CT-36](../../firmware-spec/03-control.md).

**2.9.4: 119,600 bytes, SHA-256 `c452a39ddf86faf8f1e9c20a7aa0cb796ca7224b2470c7f715f9a0fa333e6e86`**, from the sources of commit `398a174` (`fill_and_build.py` gives this sum).

## 1. The finding holds: F17 credited the turning law with what the calibration does

F17's table set 2.9.2 with a gyro up to 3 % off beside 2.9.3 with a calibrated one. A half turn with a gyro 1.5 % off is 2.7° off in truth
whatever the law does, so most of "within 1°: 17 becomes 61 in 100" was the calibration. Flown again with the same perfect gyro for all, 2.9.3's
turns are a little more exact than 2.9.2's and much rougher: it winds its wheels up before a sweep, goes up to 8° beyond, comes back, and adds a
small sweep.

One thing had to be put right first: with `--gyro 0` the campaign never told the firmware its scale, and 2.9.3 then turns the way it is asked and
not the way its wheels pay for. `room.py` now tells a perfect gyro too (`--gyro 0 --known 0`).

**What of F17 stays true**: a gyro's scale can be told, and a calibration makes each turn true (any version that takes one; 2.9.2 cannot); the
line that no longer drifts; and the shorter waits, which are the law's own.

## 2. What 2.9.4 changes

- **A half turn is one soft movement again.** Its wheels come down inside it only as far as the drive after it sets out with: 55 of A + B on the
  side a drive forward winds them further, 75 on the other (2.9.3: 10 and 50). It goes at most 3° beyond (8).
- **A let-down ends exact.** While the body still stands beyond its course the wheels go on down, to 10 at most: that turns it back the last half
  degree without a movement of its own.
- **Nothing is wound up before a sweep** that the wheels can pay for as they stand, and a sweep is planned at most 4.5° beyond, as in 2.9.2.
- **The last small sweep stays for full turns only** (over 270°). The order asked whether it can: yes. A full turn is several movements anyway, and
  with it 60 in 100 end within 1° for 46 with 2.9.2.
- **A drive by distance sets out with fuller wheels**: up to 60 of A + B on the winding side and 85 on the other (25 and 70). That is why the waits
  stay short although half turns leave more in the wheels.

Everything else is 2.9.3's: the scale, the way round, the swing rule, the firm stop after a lost link.

## 3. The proof: the same gyro for every version, robots no choice was made on

`python firmware/scripts/campaign17.py 2.9.2 2.9.3 now --robots 24 --first 140000 --gyro 0 --known 0` with all eight patterns (the wall and the
square too) and ten classes: 1,920 flights a version. The settings were chosen on robots 99000 to 99500.

| | 2.9.2 | 2.9.3 | **2.9.4** |
|---|---|---|---|
| Half turns clean | 76 % | 33 % | **69 %** |
| A half turn takes; goes beyond | 3.2 s; 3.1° | 4.9 s; 5.7° | **3.3 s; 3.0°** |
| Quarter turns after one the same way, clean | 79 % | 70 % | **79 %** |
| Within 1° at 45, 90, 180, 360° | 77, 68, 52, 46 % | 82, 71, 60, 64 % | **77, 68, 59, 60 %** |
| A drive waits more than 1 s | 44 % | 16 % | **15 %** |
| Six laps out and back | 232 s | 199 s | **201 s** |
| Whole runs; fell | 1,828; 31 (1.6 %) | 1,814; 42 (2.2 %) | **1,813; 39 (2.0 %)** |
| The wall: whole of 240; fell | 219; 9 | 204; 14 | **209; 15** |
| The square: whole of 240; fell | 208; 18 | 212; 19 | **206; 17** |
| Seconds that shake (laps; the wall) | 1.0 % (0.2; 3.5) | 1.0 % (0.2; 4.1) | **1.5 % (0.7; 5.1)** |

**It holds**: against 2.9.3 twice as many half turns are clean and a half turn takes a third less time, with the waits and the falls level. It was
taken.

**What it costs, against 2.9.3**: exactness at 45, 90 and 360° (5, 3 and 4 in 100 fewer within 1°; the square's quarter turns, which follow a
drive, 52 for 61); half a per cent more of the seconds shake, in the laps and at the wall; 3 of 1,920 flights more end at a wheel's speed stop
(4 for 3 at a reaction wheel, 31 for 31 at the drive wheel).

**Against 2.9.2, which is on the robot**: the drives set out at once (15 for 44) and a half and a full turn are more exact (59 for 52, 60 for 46);
half turns are a little less often clean (69 for 76), 8 of 1,920 flights more end in a fall, and a wall run is 4 in 100 worse. Falls at the wall
and in the square are above 3 in 100 with every version (6 and 7 with 2.9.4); over all patterns they are 2.0, and in flight 6's four patterns 6 of
960.

**Without a calibration** (12 plain flights only, robots from 141000, the gyro up to 3 % off and nobody told it): the last of six laps ends 3.6 cm
(8.1) beside its line, 2.9.3 2.1 cm (6.2), 2.9.2 18.0 cm (40.2). So the line holds without one, on few flights; but the turns are then asked left and
right, half of them against what the wheels can pay for, and only 31 in 100 half turns of the laps are clean. **The calibration is what makes 2.9.4's
half turns soft.**

## 4. The app: the calibration by voice and flight 6's day

Everything of [APP-CHANGES](../APP-CHANGES.md), row 21; what was decided is [decision 65](../../development/decisions.md).

- **The calibration**: "Calibrate the gyro at a wall" on the Drive page, and the first and the last thing of "Fly the day". Motors off, nothing armed. The app says when to turn, hears from the fast data when he stands at the
  wall again, asks for a half again when it was not three turns or leaned too far, and says what it found.
- **The one new frame** (`79 78 66 LL RR`) goes out by itself, through `SafetyController` only: after a connection, if a calibration of this robot is kept, and at a calibration's end. The robot's note 13 says in every run
  what it flies with, and the app compares.
- **Flight 6's four runs**, the eighth turns new; the day begins with the calibration, the test of the link follows it, and after the last run the calibration comes again and the two results are compared (0.2 %).
- **The simulator** plays 2.9.4 with a gyro 1.4 % off that creeps, and has hands that turn it.

## 5. The tools

- **`exact.py`** measures a recording as `campaign17.py` measures the model: a turn's error when the next move is asked for, what its wheels hold, and the wait before each drive. Held against the model's own truth on six simulated
  runs (84 turns, 36 waits): at most 0.35° and 0.12 s off. It says whether a run flew with its scale told, because without one its degrees are the gyro's and not the floor's.
- **`gyro.py`** works a calibration out again from the recording, with the app's own rules, and says whether the app sent the same.
- **`flight_report.py`** has both, flight 6's rows beside its forecast, and the black box's kind 7 (a drive that lost its link) and the notes 11 to 13 by their names.
- **`host_tests.py --only <name>`** refuses a name it does not have; it said ALL PASSED.

**Flight 5 read with them**: 20 of its 25 drives by distance waited more than a second, 82 s together, 9.9 s at most. By its own gyro 19 of 33 quarter turns and 11 of 24 half turns ended within 1°; in truth nobody knows, for no scale was told.

## 6. Both pages

- **Flight 5's five runs** can be replayed beside flight 4's, each with its black box. Run 2 is laid together from the nine pieces that its four lost links left, by the robot's own clock.
- **The app in the browser** flies flight 6's day, and a visitor can calibrate the gyro himself: by a button, or by dragging the robot three times round.
- The pages open with 2.9.2, flown, beside 2.9.4, which has not flown.

## 7. The rehearsal of flight 6's day

Three ways, none with the robot:

- **As tests** (`Flight6RehearsalTests`: the app's whole core against its simulated robot): the day clean; two turns for three; Space between runs; a link lost at the wall; a firmware before 2.9.3.
- **In the browser's app**: the whole day from the typed sentence to "The flight is flown", four of four runs whole, both calibrations 1.4 % and in agreement; flown again from the same seed with the same endings.
- **On the screen, the real program in demo mode with nobody at the PC** (new: `BalanceControl.exe --screenshots <folder> --shot flight-light`, and `flightrough-light` with a day's troubles). It writes down every word with its time and keeps a picture of each.
  **The clean day**: 4 of 4 runs whole, both calibrations 1.4 % and in agreement, 11 minutes from the wall to "The flight is flown". **The rough day**: two turns for three were asked for again; the first run was tipped over and the
  day went on; the link was lost for 12 s in the laps, "It holds its place", and the run ended whole; "Battery low" was said in the last run; the calibrations agree; 12 minutes. Space between two runs was tried in the tests only.

**What the screen found that the tests had not**: "Fly the day" refuses while the fast data is switched off in the settings, and the plan did not say so (it does now). And the demo's simulated owner let go of the robot at the second wall, because he still
remembered letting go in the last run: the app rightly went on asking for the wall. That was the stand-in's fault, not the app's; it is mended. And once the clean day lost its second run to the
dead-man: five browsers under test had frozen the app's window for more than 300 ms. On a quiet computer it did not happen again; the plan says that nothing heavy runs beside a flight.

## 8. What flight 6 is foretold

1,280 flights of its four runs a version, ten classes, robots from 131000, each gyro off by up to 3 %, 2.9.4 told its scale to 0.1 %: [the plan's table](FLIGHT-6.md#what-is-foretold). In short, 2.9.2 and 2.9.4: a drive waits over a second in 66 and 20 of 100;
the last of six laps ends 20.6 and 2.3 cm beside its line; half turns clean 53 and 80 in 100; quarter turns within 1° in truth 35 and 76. **Worse**: out and back is whole in 89 of 100 for 92, because the drive wheel's own stop (reason 5) ends 12 of 320 for 3.

## 9. Not proven

- **Nothing of 2.9.4 has run on the robot**, and the app has not spoken to a real 2.9.4. No real wall, no real hand, no real gyro: how exact a calibration by hand is, nobody knows.
- The model has neither the long catch nor the swing 9 times a second after it, so the rule against it (CT-37) is unproven; the catch and the shake are not mended.
- The wall: a wall run is whole in 87 of 100 for 91 with 2.9.2. Flight 6 meets none.
- "The line holds without a calibration" rests on 12 flights.
- The pages were tried in Chrome or Edge only, the voice of the calibration was not heard in this session: the screen's rehearsal is silent.

**The quick suite**: it failed once, on two tests that still named the old version (the status line's 293, the Simulator page's switch), and passed the second time in 10.0 minutes: 1,402 C# tests, 623 Python tests, the host tests, the chip's build.
