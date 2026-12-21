# The reaction wheels' motors and their drivers

Made by `scripts/motors.py` from 55 runs recorded at 200 a second: the first 33 (stock program and firmware 1.0.0), 2026-12-19 (1.0.0) and 2026-12-20 (open firmware 2.0.0). Errors are of the wheel's speed, in units, RMS over the half second after a window's start, from the recorded commands alone.

| Wheel | Model | the first 33 runs | 1.0.0, 19 December | 2.0.0, 20 December | held out, stock and 1.0.0 | held out, 2.0.0 |
|---|---|---|---|---|---|---|
| A | as it was, no driver | 1.00 | 0.86 | 18.03 | 0.99 | 18.11 |
| A | fitted again, no driver | 2.47 | 1.56 | 3.84 | 2.62 | 3.98 |
| A | fitted again, with the driver's rise | 0.97 | 0.72 | 3.75 | 0.97 | 4.21 |
| B | as it was, no driver | 0.97 | 0.77 | 16.94 | 1.00 | 16.77 |
| B | fitted again, no driver | 2.51 | 1.55 | 3.47 | 2.55 | 3.46 |
| B | fitted again, with the driver's rise | 0.98 | 0.79 | 3.60 | 1.10 | 3.34 |

"As it was" for 2.0.0 is the finding: 17 units where the older programs give 1. Fitted again without a driver, no set of numbers serves both. With the driver's rise the older runs are told as well as before or better, and 2.0.0's four times better; what is left there is in the fastest build-ups (wheels at 35 to 55 while the command jumps by 1500 PWM from tick to tick), where the robot's wheels gained more than the model's: the model is the careful side.

| Number | Wheel A, was | is | Wheel B, was | is |
|---|---|---|---|---|
| push, units/s2 per PWM | 0.9185 | 1.074 | 0.8441 | 0.8556 |
| PWM a unit of speed needs | 4.784 | 4.753 | 4.614 | 4.631 |
| dead band, PWM | 146.6 | 166.7 | 142.5 | 147 |
| brake, units/s2 per PWM | 0.7588 | 1.108 | 1.077 | 1.141 |
| brake dead band, PWM | 88.31 | 61.91 | 101.7 | 108.9 |
| friction, driver on, units/s2 | 45.24 | 34.48 | 12.54 | 12.25 |
| friction, driver off | 44.51 | 43.24 | 10.62 | 10.41 |
| delay, ticks | 2.472 | 0.795 | 2.472 | 0.795 |
| the driver's rise, PWM a tick | 0 | 80.98 | 0 | 105.7 |

### The delay

Left free, the half-second windows put it at 1.04 (A) and 2.74 (B) ticks, and hardly care: they see the wheels' speed after many ticks. The phase of the wheels' answer to 2.0.0's commands at 40 to 50 Hz does care: degrees by which the model answers sooner (+) or later (-) than the robot.

| Delay, ticks | 0.3 | 0.5 | 0.7 | 0.9 | 1.1 | 1.3 | 1.5 | 1.7 | 1.9 | 2.1 |
|---|---|---|---|---|---|---|---|---|---|---|
| Wheel A | +53 | +49 | +31 | -13 | -28 | -31 | -35 | -52 | -97 | -113 |
| Wheel B | +38 | +34 | +18 | -31 | -43 | -46 | -50 | -66 | -115 | -127 |

**The model takes 0.80 ticks**, where both together are right; the curves above are fitted with it. (The firmware's design took 2.47.)

## The frame rings

A rigid body's roll rate follows the reaction wheels' speeds apart (A - B) by one number at every frequency, 0.75 deg/s a unit. Measured under 2.0.0, whose commands swing at 40 to 50 Hz (roll gyro against A - B, 6 runs):

| Hz | 5 | 10 | 20 | 30 | 40 | 44 | 47 | 50 | 55 | 60 |
|---|---|---|---|---|---|---|---|---|---|---|
| deg/s a unit | 0.70 | 0.55 | 0.29 | 1.05 | 3.95 | 10.97 | 17.64 | 8.51 | 3.69 | 1.56 |
| the fitted mode | 0.73 | 0.65 | 0.28 | 0.69 | 3.99 | 8.20 | 13.46 | 13.87 | 8.95 | 6.67 |
| coherence | 0.99 | 0.93 | 0.39 | 0.32 | 0.30 | 0.49 | 0.65 | 0.29 | 0.17 | 0.11 |

Twenty times the rigid body's answer near 47 Hz, and the phase turns through it as a resonance's does. One mode tells it (dyn.ring()): **48.1 Hz, damping 0.077, 2.25 deg/s2 at the sensor for each unit/s2 of A - B**, with the sensor read 4.3 ms late as the firmware's tests take it. The wheels' reading is whole units, noise on the input of this measurement, so the true gain lies between that and 1/0.68 of it (the coherence at the peak): the model takes the upper end, **3.32**, the careful side (simulated 2.0.0 still swings less than the robot's did). Run by run:

| Run | Hz | Damping | Gain |
|---|---|---|---|
| 2026-12-20-d-02 | 47.9 | 0.043 | 1.62 |
| 2026-12-20-d-03 | 49.6 | 0.065 | 1.93 |
| 2026-12-20-g-00 | 48.1 | 0.093 | 2.95 |
| 2026-12-20-g-01 | 48.7 | 0.058 | 1.74 |
| 2026-12-20-h-01 | 47.3 | 0.068 | 2.10 |
| 2026-12-20-i-00 | 47.5 | 0.086 | 2.89 |

Under the stock program and 1.0.0 the same line is there (40 to 46 Hz in the roll gyro, a tenth as strong): their commands hardly feed it. 2.0.0's did: its wheel command jumped across the motors' dead band with every change of sign of a small wish, the sensor read the frame's ringing as roll rate, and the loop closed on it at 47 Hz. That swing used up the drivers' rise, so the wheels gave a third of what the control law asked (see above).

## What the motors can do, as measured

### The command that holds a speed (back-EMF)

| Wheel | Speed, units | Stretches | Command that held it, PWM | The model's | Share of the full command (3500) |
|---|---|---|---|---|---|
| A | 10 (5 to 15) | 441 | 245 | 247 | 7 % |
| A | 19 (15 to 25) | 543 | 288 | 290 | 8 % |
| A | 28 (25 to 40) | 107 | 331 | 333 | 9 % |
| A | 47 (40 to 60) | 13 | 428 | 422 | 12 % |
| A | 70 (60 to 80) | 4 | 556 | 531 | 16 % |
| B | 12 (5 to 15) | 94 | 207 | 219 | 6 % |
| B | 23 (15 to 25) | 68 | 245 | 266 | 7 % |
| B | 30 (25 to 40) | 159 | 281 | 299 | 8 % |

The fastest a wheel was ever recorded: **113 units**. Up to there the holding command grows in a straight line, 4.75 and 4.63 PWM a unit: no sign of the motors running out.

### The hardest sustained pushes on record

| Run | Wheel | Ticks | Mean command, PWM | Speed from, to | units/s2 |
|---|---|---|---|---|---|
| 2026-12-14-s4-00 | A | 17 | 1543 | 39, 83 | 550 |
| 2026-12-14-s4-07 | A | 27 | 1179 | 34, 101 | 515 |
| 2026-12-14-s4-01 | A | 24 | 1205 | 41, 98 | 496 |
| 2026-12-13-u9b-00 | A | 20 | 1420 | 0, 47 | 495 |
| 2026-12-20-g-01 | A | 8 | 1104 | 3, 17 | 400 |
| 2026-12-20-h-01 | A | 8 | 1177 | 8, 21 | 371 |
| 2026-12-14-s4-00 | B | 15 | 1466 | 64, 100 | 514 |
| 2026-12-13-u9b-00 | B | 26 | 1276 | 0, 63 | 504 |
| 2026-12-14-s4-07 | B | 23 | 1242 | 44, 97 | 482 |
| 2026-12-14-s4-01 | B | 27 | 1088 | 41, 101 | 462 |
| 2026-12-20-g-01 | B | 8 | 1271 | 8, 21 | 371 |
| 2026-12-20-g-01 | B | 9 | 1385 | 21, 35 | 350 |

The six hardest gave 495 to 550 units/s2, with 1179 to 1543 PWM of 3500, up to a speed of 101: **the motors have never been asked for half of their command, and at 100 units they still pushed as hard as at 40.**

### Where the push fades

The push a wheel has left at a speed, with the full command, by the fitted line. Measured up to 113 units and 1500 PWM; beyond that the line is carried on, not measured.

| Speed, units | To hold it, PWM (A / B) | Push left at 3500 PWM, units/s2 (A / B) | Of the push at rest |
|---|---|---|---|
| 0 | 199 / 161 | 3547 / 2856 | 100 % / 100 % |
| 30 | 341 / 300 | 3393 / 2738 | 96 % / 96 % |
| 60 | 484 / 439 | 3240 / 2619 | 91 % / 92 % |
| 70 | 532 / 485 | 3189 / 2579 | 90 % / 90 % |
| 85 | 603 / 555 | 3113 / 2520 | 88 % / 88 % |
| 100 | 674 / 624 | 3036 / 2460 | 86 % / 86 % |
| 110 | 722 / 671 | 2985 / 2421 | 84 % / 85 % |
| 150 *(carried on)* | 912 / 856 | 2781 / 2262 | 78 % / 79 % |
| 200 *(carried on)* | 1149 / 1088 | 2525 / 2064 | 71 % / 72 % |
| 300 *(carried on)* | 1625 / 1551 | 2015 / 1668 | 57 % / 58 % |

By that line the push is gone at 695 and 721 units: seven times what the control law of 2.0.0 allowed (70). What limits a quick answer is not the speed but the driver's rise: 81 and 106 PWM a tick, so 17400 and 18088 units/s2 more every second, and nothing at all for the ticks it takes to climb past the holding command after a reversal: 3 ticks at 10, 4 ticks at 40, 6 ticks at 70, 8 ticks at 100.

### The battery

By what a run's commands must be multiplied for the model to tell its wheels best (1.00: as the model; less: weaker motors), against the battery just before the start. Runs of 5 s or more.

| Run | Firmware | Battery, V | Wheel A | Wheel B |
|---|---|---|---|---|
| 2026-12-19-a-02 | rework 1.0.0 |  | 1.02 | 1.02 |
| 2026-12-19-a-03 | rework 1.0.0 |  | 1.00 | 1.00 |
| 2026-12-20-d-02 | open 2.0.0 | 24.61 | 1.02 | 0.94 |
| 2026-12-20-d-03 | open 2.0.0 | 24.59 | 1.02 | 0.94 |
| 2026-12-20-g-00 | open 2.0.0 | 24.55 | 1.06 | 0.96 |
| 2026-12-20-g-01 | open 2.0.0 | 24.39 | 0.98 | 0.96 |
| 2026-12-20-h-01 | open 2.0.0 |  | 0.98 | 1.00 |
| 2026-12-20-i-00 | open 2.0.0 | 24.18 | 1.02 | 1.04 |

Between 24.61 and 24.18 V the motors answered with 0.97 to 1.03 of the model's strength, and not weaker at the lower voltage (-8 % a volt in these runs; a motor fed through a duty cycle alone would give +4 % a volt, 2 % over the day). **The battery does not explain the late failures.**

Sag under load, from the state frames of 2026-12-20 (one a second, the firmware's own reading): standing costs 0.15 to 0.35 V while the motors run and comes back within seconds; the falls with both wheels at 70 and the drive motor working pulled it down by up to 1.2 V (24.16 to 22.99 V in run i-01) for under a second. The low-battery stop (22.2 V for 5 s) was never near.
