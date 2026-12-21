# What turns the robot, and what turning does to its idea of upright

*Written by `scripts/turning.py`; do not edit.*

Bench day 6, firmware 2.0.2, the three runs of the test pattern, 200 a second.

## The two halves of the sensor do not agree about upright

| Run | axis of turning in the gyro's frame, to the left, ° | the accelerometer says | misfit | to the front, ° | the accelerometer says | misfit |
|---|---|---|---|---|---|---|
| 2026-12-21-a-00 | 0.90 ± 0.12 | 2.86 | **1.96** | 0.48 ± 0.10 | -0.11 | **-0.59** |
| 2026-12-21-a-01 | 0.67 ± 0.08 | 2.88 | **2.21** | 0.55 ± 0.36 | 0.08 | **-0.48** |
| 2026-12-21-b-00 | 0.14 ± 0.07 | 2.61 | **2.46** | 0.29 ± 0.36 | -0.22 | **-0.52** |

Balancing, the body turns about the vertical through its wheel's contact. An MPU6050's accelerometer zero may be 50 mg off, 2.9°; its gyro may have 2 % of cross-axis error, 1.1°. Which of the two it is does not matter: turning the gyro's rates by the misfit makes them agree. Without that every degree turned adds 0.04° of false pitch, the drive wheel rolls after it, and where it rolls the floor holds less.

## The heading

798 windows, two seconds ahead. Errors: turn rate, deg/s, and heading after the two seconds, deg (RMS).

| Model | kz | most, deg/s2 | reach, deg | counts | viscous | kyv | steady push for each run, deg/s2 | error |
|---|---|---|---|---|---|---|---|---|
| until S25 | 2.72 | 202 | 1.36 | 170 | 2.6 | -2.4 | -25 | 9.46, 11.75 |
| fitted, no push from rolling | 2.8 | 220.8 | 1.5 | 111.4 | 4.6 | 0.0 | +18, +7, +52 | 8.07, 9.61 |
| **fitted** | 2.6 | 404.5 | 3.3 | 63.6 | 2.2 | -18.3 | +13, +8, +37 | 7.77, 7.49 |

`kyv`: deg/s2 for every count a tick the wheel rolls. Rolling forward turns the body to the right, backward to the left. A drive of 1 s reaches 9 counts a tick: some 160 deg/s2, as much as both reaction wheels give at 60 units/s2, and the rolling tyre holds little against it.

## What is left

The push each window needs to end where the robot did, deg/s2, and how it goes with the way the cable was wound up:

| Run | mean | scatter | standing still or nearly | rolling faster than 2 counts a tick | for 100° more to the left |
|---|---|---|---|---|---|
| 2026-12-21-a-00 | +9 | 37 | 34 | 58 | -2 |
| 2026-12-21-a-01 | +11 | 51 | 47 | 59 | +15 |
| 2026-12-21-b-00 | +42 | 67 | 64 | 80 | +5 |

A wound-up cable would push back: less for more to the left. It does not show. A cable that drags now and then could still be a part of the scatter; the runs of bench day 7 without it will tell.

## What the model takes

```json
{"kz": 2.6, "kyv": -18.0, "patch": [405.0, 3.3, 64.0, 2.2, 20.0], "unrest": [5.0, 8.0, 2.5], "wander": [5.0, 15.0, 0.04], "tilt": [2.2, -0.5], "tyre": [60.0, 30.0, 4.0]}
```

`tilt` is the misfit. `wander`: a push that wanders about the vertical, 5 deg/s2 and 15 more for each count a tick, over about 4 s: chosen from the scatter above, not fitted. `unrest` (slow pushes: deg/s2 front to back, sideways, and up to how many Hz) was 14, 16 and 1 (S23): with that a simulated 2.0.2 rolled to and fro over 480 counts in the first nine seconds, the robot over 78 to 215. Chosen by playing 2.0.2 against 16 calm stretches of 9 s of the real runs. `tyre` (what resists rolling, tyre.md had 36 over 25 counts): 60 over 30 counts standing, and half of it at 4 counts a tick. Standing needs that much, and the pattern's drives went as far as they did (2800 counts) only with less than half of it.
