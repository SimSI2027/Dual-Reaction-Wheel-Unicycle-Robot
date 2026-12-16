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

**The proof, on the clause as it is now** (`false_stops.py`, robots 120000 to 129999, every set on both drives, [figures/false-stops.json](figures/false-stops.json)): **0 false stops in 160,000 robots.**

| Set, 10,000 robots a drive | Stood without the clause: belt | older drive | Longest stretch of those ticks (200 stop): belt | older drive |
|---|---|---|---|---|
| steady: 8 s forward, 8 s back; carpet up to 4°, slopes up to ±4°, motors at 60 to 100 % | 8591 | 3712 | 132 | 186 |
| carpet: the same, 2 to 4° and motors at 60 to 85 % | 7038 | 1032 | 123 | 230 (it fell anyway) |
| starts: ten presses to and fro | 8387 | 3878 | 112 | 173 |
| pushed: six of 400 to 1000 °/s², two while driving | 7736 | 2965 | 126 | 176 |
| weak: motors at 35 to 60 %, no healthy robot | 1692 | 40 | 284 (it fell anyway) | 321 (it fell anyway) |
| normal, mixed, twice as hard (hard floor) | 9960, 9959, 9841 | 9955, 9955, 9942 | 18 | 108 |

Where the clause did stop a robot, that robot fell or was stopped a moment later without it, too.

**What it is for:** lifted with a motor that ends at 20 to 25 counts a tick, 24 of 18,010 robots ran on for more than 3 s without the clause, **4 with it** (122706, 123049, 125496, 127226). All four were lifted in perfect balance, every wheel at
rest for seconds (no hazard, Q27); once the drive wheel ran they were stopped within about 2 s. 127226 never began.
The margin on the older drive is small (186 of 200 ticks); on the belt, the closer model, it is a third.

**Found on the way, about the robot and not the rule:** on the older drive model two robots in three do not last through 8 s of driving to and fro on such floors with such motors; with the belt, one in seven. One at a time, on the older drive: a motor at 80 % costs
15 of 100, a carpet of 3° 34 of 100 (200 robots each); slopes of 4° next to nothing. The simulation's carpet is statics, not a fit. First long drive: hard floor, full battery.

## Step 2: the heading and the warm gyro

**Cause.** The heading's bias could move by only 0.03 °/s from the one found at rest; a warm gyro drifts by up to 1.5. A limit that simply grows with time (FABLE-S10, plan 3) would also learn a body that really creeps round, which an existing
test forbids. The sensor's own thermometer, read all along and thrown away, tells the two apart.

**Built.** Temperature from `imu_read()` to the attitude filter; 0.3 °/s more per degree away from the rest (datasheet), 3 °/s at most. The line through the held seconds became a Kalman filter with two states, so that it keeps up with a
sensor that warms. A thermometer that stands still, or shows nonsense, leaves the old limit (tests first: `test_warm_gyro`; all older heading tests unchanged). Question Q30. The bench program's live line shows the temperature.

**Measured** in a first look, 48 robots for half an hour: the heading creeps by 1.4° a minute in the middle (was 47), 14 in 19 of 20, 22.5 at worst (was 170). With a broken thermometer 33 in the middle.
**Limit:** the simulated thermometer follows the gyro's drift exactly. How closely the real one does is for the bench (E11) and the first recordings.

The page that said "an hour" (CONTROL.md) says "a minute" since S10; no other page has it.

## Step 4: softer hands (FABLE-S10, plan 5)

**Built:** `held` with `hands = (Hz, damping ratio, play)` in `plant.py`, `dyn.py` and `plant_port.c`: a spring with a damper and some play on all three angles, from where the robot was taken. In the air the drive wheel neither pushes nor turns the
body. Tests `HANDS` (statics) and `PORT`. `soft_hands.py` plays `fault_campaign.py`'s grabbed and lifted robots 0 to 39999 with five kinds of hands; the 20 late robots of S9 are among them. M15, M16 and M19 keep their clamp, the harder case
for the limits they set; they pass.

The first version of my `PORT` cases compared nothing: the robot had fallen before the hands took hold. Now it is in the hands from the start. Inside the play a body falls freely, so rounding grows 28,000-fold in 1.25 s; those cases are short.

**Measured**, both drives together ("right": as M15 and M16 say, with M15's clock that waits; times in s after the hands took it: middle, 99 %, worst; belt / older drive):

| Hands | Grabbed: right | never stopped | times | Lifted: right | never stopped | times |
|---|---|---|---|---|---|---|
| a clamp | 3985 of 3986 | 0 | 1.0, 2.1, 8.8 / 1.0, 2.2, 10.1 | 3981 of 3983 | 1 | 0.3, 1.6, 2.9 / 0.4, 1.6, 2.5 |
| firm: 5 Hz, damping 0.7, no play | 3986 of 3986 | 1 | 1.2, 2.4, 14.4 / 1.2, 2.4, 10.9 | 3982 of 3983 | 0 | 0.3, 1.7, 3.5 / 0.4, 1.7, 2.7 |
| loose: 2 Hz, damping 0.2, no play | 3922 of 3986 | 0 | 2.1, 4.4, 7.2 / 2.1, 4.7, 12.4 | 3978 of 3983 | 0 | 0.3, 2.2, 3.3 / 0.3, 2.0, 4.0 |
| with play: 3 Hz, damping 0.3, 1 deg | 764 of 3986 | 3295 | 3.3, 11.6, 12.6 / 3.5, 11.3, 14.6 | 3977 of 3983 | 0 | 0.2, 0.7, 3.7 / 0.3, 1.9, 4.3 |
| chance | 2264 of 3986 | 1614 | 2.1, 13.5, 14.8 / 2.1, 13.9, 14.8 | 3957 of 3983 | 1 | 0.3, 3.0, 10.6 / 0.4, 2.0, 6.3 |

- **Firm hands are like the clamp.** Loose ones without play (2 Hz) take twice as long in the middle; 64 of 3986 grabbed robots miss the limits; the latest stop of all came after 12.4 s.
- **Grabbed with play, most robots are not stopped at all, because they balance in it**: with 1° to move in, the body answers the reaction wheels as it does when it stands free. The reaction wheels turn at 26 on average (rms; just before the grab 2 to 28 in the seven robots traced), at most 79 for moments.
  That is a robot that still stands, between two hands. Whether M15 should ask for more is question Q32.
- **Lifted robots are stopped whatever the hands are like**: all but 2 of 19,915. 37 took longer than 3 s. In the two that were traced (659, 939) the drive wheel rested for seconds, then ran up, and the stop came within half a second of that. The two: 14699 (clamp, older
  drive) with every wheel at rest, 24659 (belt) with the drive wheel at rest and the reaction wheels at 38 on average, 61 at most.
- Two robots (12698, 38099; older drive, clamp) are stopped after 0.03 s with reason 8: the clamp stops a body that turns at 150 °/s within one tick, SF-8 takes that for false readings. Real hands cannot do that. Stopped is right.

What these hands brought to light in the third clause is in step 1.

## Step 5: recordings

`protocol/recording-format.md` is not on `origin/main` (looked at the start and again during step 4; `main` has nothing this branch lacks). No importer, no re-fit. Skipped, as ordered.

## Step 6: bench readiness

- [BENCH-GUIDE](BENCH-GUIDE.md) read against every change since S7. Corrected: the battery goes on at E12, not E9; a drive step counts only once it ran with the battery on (S9, finding 1); a push is also timed by the chip's own clock (S9,
  finding 2); after a watchdog reset only switching off and on allows pushes again, not RST (S9, finding 3); the second direction of the drive may need 100 more (S9); the live line shows the temperature (S11); the tools are installed first.
- **The bench program builds reproducibly**: twice on the PC from nothing and once by CI on Linux, the same bytes. Sums in the guide, A2.
