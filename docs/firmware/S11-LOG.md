# S11 log: the drive-wheel rule (Q29), heading drift, the campaign again, softer hands

Running log of session S11 (2026-12-16 and after) for the **Dual-Reaction-Wheel Unicycle Robot**, newest entry last. Clean-room rules:
[CLEANROOM.md](../firmware-spec/CLEANROOM.md). Branch `cleanroom/fw2-framework`. Software only: no robot, no flashing, no signing key. Plans: [FABLE-S10](FABLE-S10.md).

## Start

- **Owner's decision (2026-12-16): Q29 approved.** The third clause of SF-5 is added as written in FABLE-S10, then proven against false stops. If it stops a healthy robot it is refined, never removed.
- `protocol/recording-format.md` is not on `main` (looked at the start): step 5 waits for it.

## Step 1: SF-5's third clause (Q29)

**Built** as approved, tests first: H1 (`test_drive_in_vain`), M19 (both drives, 90 runs each), a case on the linked program (`test_rules.py`, "SF-5 motor in vain"). One older H1 line changed: "never at 5999 for
3000 ticks" became 199 ticks, because the new clause rightly stops what that line allowed. M19 accepts reason 6 too: that is SF-5's command clause.

**What the proof needed.** The simulated floor had neither rolling resistance nor slope. Both are in `plant.py`, `dyn.py` and `plant_port.c` now (checked against each other, test PORT, and against statics, test FLOOR;
0 = as before). `false_stops.py` plays each robot with the clause switched off and, where its stretch reaches the limit, again with it on.

**As first written it stopped healthy robots**: 3 of 10,000 in steady driving with the belt (101473, 102228, 104719), 3 with the older drive (105387, 107299, 109241). One cause for all six: a heavy carpet (1.1 to 3.8° of
lean) and a drive motor at 63 to 81 %. The motor works at 5000 to 5700 for seconds and drives the robot along steadily, so the pitch stands still.

**Refined, first try (commit "Open firmware S11: SF-5's third clause"), and wrong.** A tilt-rate condition does not tell them apart: smoothed over 8 ticks, the pitch rate scatters by 0.6 to 1.6 °/s in those robots and by 0.5 to 1.5 in lifted ones.
On the floor the motor's torque has the body's weight against it, so the body leans *into* the work: 2.8° or more in every stretch of 100 ticks and longer (8 sets of 4000 robots). I took ticks with 2.00° of lean into the work out of the
count and wrote that in the air nothing makes it lean. **That was not so**, and step 4's softer hands showed it: the balance law always drives towards the lean, so a robot lifted while it leans works "into" it as well. Robot 3659 (older
drive) ran its wheel at 5600 to 6000 for 4.2 s in the air, and my exception was what hid it.

**The simulation had hidden it, too**: its accelerometer felt the drive wheel even in the air. A real one does not; the filter then takes out a push that is not there, and the pitch is off by 1° and more. Put right, M19 failed with my
exception (7.46 s) and passed with the clause as first written (2.33 s at most).

**Refined, as it is now.** The exception needs all of: told to drive by the joystick (or less than 1 s ago), and 2.50° or more of lean into the work. Who is not told to drive gets the clause exactly as approved. Robot 3659: 1.45 s instead of
5.16. The six healthy robots stand; they are kept in `rare_robots.py`.

**M14 failed as well** with the sensor put right: started in the air, the wheel reached 34 (limit 25), because SF-21's start rule looked at the estimated pitch. It now asks the gyro's own angle too, which only adds stops (question Q31).
M14: 22 at most. No limit was changed. Keeping the filter from being misled was tried first and does not work: healthy robots disagree with their accelerometer by up to 23° for 0.1 s, lifted ones by 7 to 12.

## Step 2: the heading and the warm gyro

**Cause.** The heading's bias could move by only 0.03 °/s from the one found at rest; a warm gyro drifts by up to 1.5. A limit that simply grows with time (FABLE-S10, plan 3) would also learn a body that really creeps round, which an existing
test forbids. The sensor's own thermometer, read all along and thrown away, tells the two apart.

**Built.** Temperature from `imu_read()` to the attitude filter; 0.3 °/s more per degree away from the rest (datasheet), 3 °/s at most. The line through the held seconds became a Kalman filter with two states, so that it keeps up with a
sensor that warms. A thermometer that stands still, or shows nonsense, leaves the old limit (tests first: `test_warm_gyro`; all older heading tests unchanged). Question Q30. The bench program's live line shows the temperature.

**Measured** in a first look, 48 robots for half an hour: the heading creeps by 1.4° a minute in the middle (was 47), 14 in 19 of 20, 22.5 at worst (was 170). With a broken thermometer 33 in the middle.
**Limit:** the simulated thermometer follows the gyro's drift exactly. How closely the real one does is for the bench (E11) and the first recordings.

The page that said "an hour" (CONTROL.md) says "a minute" since S10; no other page has it.
