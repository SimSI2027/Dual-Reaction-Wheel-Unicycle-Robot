# The twist about the vertical: cable and robot apart

*Written by `scripts/twist.py`; do not edit.*

## With the cable: the slow part of the twist

The push about the vertical that each window of 2 s needs (the tyre as `turning.py` adopted it), averaged over 10 s. 4 runs give the numbers, one is held out.

| Run | | mean, deg/s2 | sd of the 10 s means | smallest to largest | still there 10 s later | 20 s later |
|---|---|---|---|---|---|---|
| 2026-12-21-a-00 | fit | +9 | 25 | -55 to +81 | 0.29 | 0.19 |
| 2026-12-21-a-01 | fit | +10 | 34 | -45 to +82 | -0.21 | -0.60 |
| 2026-12-21-b-00 | fit | +41 | 47 | -33 to +138 | 0.26 | -0.25 |
| 2026-12-21-e-00 | fit | -38 | 39 | -112 to +11 | 0.76 | 0.62 |
| 2026-12-21-e-01 | held out | -10 | 55 | -104 to +64 | 0.84 | 0.65 |

**The runs share +7 ± 10 deg/s2** (the four in the fit; the error counts stretches that do not know of each other). That is no steady twist: the model's robot gets +0, where it had +20. What is left is as large as 45 deg/s2 (sd), changes its sign within a run, and lasts about 18 s (0.57 of it is there 10 s later, 0.36 after 20 s, 0.31 after 40 s): **the cable's**.

## Judged on the runs that gave no number

Bench day 7's `2026-12-21-e-01` (with the cable) and `2026-12-21-d-00` (without; over Bluetooth), firmware 2.0.3. Beside each the middle of 40 simulated robots, as the model was (a steady twist of +20 and a wandering one for every robot, cable or not) and as it is now (neither of its own; with the cable, the wander and the slow twist above). Robots that made the whole pattern: old 40 of 40, new with the cable 40 of 40, new without 40 of 40.

| | 2026-12-21-e-01, real | old model | new model | 2026-12-21-d-00, real | old model | new model | error old | error new | share |
|---|---|---|---|---|---|---|---|---|---|
| A+B, first stand, units | 17.15 | 6.97 | 6.95 | 2.08 | 6.97 | 1.75 | 7.98 | 7.22 | 0.90 |
| A+B, last minute, units | 15.71 | 8.41 | 10.98 | 0.74 | 8.41 | 2.76 | 7.49 | 3.64 | 0.49 |
| wheel peak, last 50 s, units | 45.00 | 18.50 | 32.00 | 7.00 | 18.50 | 11.50 | 20.43 | 9.73 | 0.48 |
| left turns, s | 17.90 | 8.17 | 9.79 | 6.30 | 8.17 | 8.93 | 7.00 | 6.03 | 0.86 |
| rocking sideways, last minute, deg | 0.18 | 0.09 | 0.10 | 0.06 | 0.09 | 0.10 | 0.07 | 0.07 | 0.98 |

**Combined score 0.71: the new model is better** (below 0.93 better, above 1.07 worse; QUESTIONS.md Q59). A+B is taken without its sign, since a cable twists either way; a turn's time is the firmware's (the app's step, less 0.6 s).

Not in the score, for the eye: the right turn took 5.2 s in 2026-12-21-e-01 (old model 10.4, new 9.6); 7.4 s in 2026-12-21-d-00 (old model 10.4, new 8.8). A+B in the first stand with its sign: -2 without the cable; the old model's robots +5, the new one's -0.

## What the model takes

```json
{"robot_twist": [0.0, 10.0], "cable": [45.0, 18.0], "wander_without_cable": [0.0, 0.0]}
```

`robot_twist`: the steady twist of a simulated robot, deg/s2, and its spread from robot to robot (one robot was measured: the spread is a guess that covers the error above). `cable`: for a simulated run with the USB cable only, sd in deg/s2 and the seconds it lasts. `wander_without_cable`: the twist that wandered in the model (5 deg/s2 standing, 15 more for every count a tick the wheel rolls) is the cable's too: without it the run stood with both wheels within 1 of zero for a minute, and simulated robots come nearest to that with none (F4-LOG, step 4). Runs are made without the cable since bench day 7.

`firmware/scripts/test_pattern.py` (`bench_robot`, `cable_pushes`) has these numbers. `monte_carlo.py`'s robots keep their wider twist (-35 to +45) and their wander: the acceptance campaign stays as hard as a robot with a cable.

**What this does not show**: the twist without a cable while the wheel rolls or the robot turns. A run over Bluetooth had no heading until firmware 2.0.4's fast data, and one run is one run; bench day 8's three will show it.
