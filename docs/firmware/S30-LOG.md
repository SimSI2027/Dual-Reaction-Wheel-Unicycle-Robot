# S30 log: smooth motion

Running log of session S30 (from 2026-12-22, clean-room mode, unattended, no robot, no flashing). Newest entry last. For each idea: what it was, what came out, kept or
dropped, the next step. The goal (owner): motion that looks and feels smooth; drives go straight; a turn turns on the spot; standing is calm; and **no picture or
simulation is smoothed to look better than the data**. Goals to report against, not gates: a quarter turn in one start and under 5 s; under 2 cm of rolling in a turn;
under 3° of heading swing in a drive of 2 s; the soak green. Every stop, limit and frame stays as it is.

## A. Measured

**Tools.** `firmware/scripts/smoothness.py`: the same measures for recordings and simulation, both read from the robot's own USB frames (so the sensor's noise is in
both). `firmware/scripts/versions.py`: every finished version's own C code from its commit, on today's robot model.

**What a "start" is.** The CoS's first look counted the gyro's readings that cross 10°/s. That count (column "raw") has the noise and every wobble of a burst in it. Here a
start is: the turn rate rises over 10°/s after it was below 3°/s for 0.1 s. By that, **2.0.3 on the robot sets off 3 times in a quarter turn, not 15 to 70; 2.0.2 did 14 times.** The
first look's other numbers hold: peaks 116 to 140°/s, heading swing 4 to 16° in a drive of 1 s, 8 to 12 reversals of the drive wheel a second.

Middle, and 5 to 95 % in brackets. Simulated: 24 bench robots each with the USB cable in, as those real runs had it; the same robots and random numbers for every version.

| Turns by 90° | turns | starts | raw | path (1 = never back) | peak, °/s | jerk, 1000°/s³ | took, s | off, ° | rolled, cm |
|---|---|---|---|---|---|---|---|---|---|
| 2.0.2, robot | 17 | 14 (5 to 25) | 38 | 3.2 | 63 | 4.7 | 25 (8 to 46) | 1.8 | 13.5 |
| 2.0.2, simulated | 120 | 14 (8 to 27) | 40 | 3.1 | 64 | 5.1 | 29 (12 to 46) | 2.1 | 9.9 |
| **2.0.3, robot** | 11 | 3.0 (1.5 to 5) | 57 | 5.1 | 118 | 9.3 | 18 (6 to 28) | 1.4 | 0.9 |
| 2.0.3 and 2.0.4, simulated | 144 | 3.0 (1 to 6) | 42 | 2.7 | 119 | 11.1 | 9.3 (6 to 22) | 2.6 | 1.2 |

| Drives of 1 s | drives | swing, ° | left over, ° | jerk at the start, m/s³ | at the end | pitched, ° | top, counts a tick |
|---|---|---|---|---|---|---|---|
| 1.0.0, robot (0.3 s) | 2 | 0.6 | 0.3 | 15.7 | 13.9 | 3.0 | 7.3 |
| 2.0.2, robot | 6 | 23 (14 to 37) | 17.5 | 6.6 | 1.8 | 2.6 | 7.7 |
| 2.0.2, simulated | 40 | 16.8 (4 to 91) | 7.4 | 7.0 | 2.3 | 2.5 | 7.8 |
| **2.0.3, robot** | 4 | 8.8 (4 to 16) | 5.5 | 4.0 | 4.3 | 1.9 | 1.9 (1.4 to 2.8) |
| 2.0.3 and 2.0.4, simulated | 48 | 5.5 (2 to 21) | 2.3 | 6.0 | 3.8 | 1.8 | 4.5 (2.1 to 11) |

| Standing | stands | reversals a second | rocking sideways, ° | front to back, ° | wheel, mean | heading, ° in 10 s |
|---|---|---|---|---|---|---|
| 1.0.0, robot | 7 | 5.2 | 0.09 | 0.41 | 22 | 0.8 |
| 2.0.0, robot / simulated | 5 / 42 | 11.4 / 10.3 | 0.27 / 0.14 | 0.43 / 0.48 | 18 / 12 | 12 / 15 |
| 2.0.2, robot / simulated | 6 / 40 | 10.4 / 5.8 | 0.14 / 0.13 | 0.32 / 0.26 | 13 / 19 | 5 / 9 |
| **2.0.3, robot / simulated** | 4 / 48 | 8.5 / 6.7 | 0.09 / 0.09 | 0.18 / 0.19 | 11 / 8 | 11 / 9 |

2.0.1 never ran on the robot. Runs with five readings a second (Bluetooth) are left out: they cannot show any of this.

**Does the model show the same jerkiness? Yes.** Nothing of it was fitted to these measures, and version for version starts, path, peak and jerk of the turns are the robot's.
The turn rate's spectrum in a turn (right turn of `2026-12-21-e-01` beside one simulated robot), °/s RMS: 0 to 2 Hz 37.5 and 37.2; 2 to 5 Hz 17.0 and 14.0; 5 to 10 Hz 7.6 and
7.0; 10 to 16 Hz 3.9 and 4.0; above 16 Hz 1.0 and 0.9.

**Where it does not: 2.0.3's drives.** The real wheel got to 1.9 counts a tick, the simulated one to 4.5. Tried: 31 variants of motor strength (1, 0.85, 0.7), tyre resistance (1, 1.3,
1.7), how it fades with speed (1, 1.5, 2.5) and builds up (0.6, 1, 1.6), judged on both versions' drives and stands at once (six measures, mean logarithmic error). **The
model as it is comes out best (0.30; the next 0.33).** What slows 2.0.3's drives also ruins 2.0.2's, which fit. **Dropped, the model stays.** Every drive law below is tried on robots with
a tyre that resists 1.3 times as much and longer too.

**What the shape of a turn already says.** The tyre takes some 405°/s² for as long as the body turns, and 2.2/s of its rate. So the change of A + B a sweep of angle θ in T seconds costs is
(405 T + 2.2 θ) / 2.6: for 90°, 230 units in 1 s and **390 in 2 s**. A slow sweep is the dear one. The order's rough idea (2 to 3 s) does not fit the wheels; about 1 s does.
