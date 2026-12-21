# Front to back: how the body answers the drive

*Written by `scripts/drive_sway.py`; do not edit.*

33 runs recorded at 200 a second in which the robot stood for 8 s or more: 13 stock, 13 December, 13 1.0.0, 14 to 16 December, 2 1.0.0, 19 and 20 December, 5 2.0.0, 20 December.

## The pitch gyro per count of encoder speed

Deg/s of pitch rate at the sensor per count a tick of the drive encoder, and its phase (180 deg: the body tips against the wheel). A rigid body on the model's drive would show the model's `c` (-5.56) at every frequency above the body's own slow falling.

| Hz | stock, 13 December | 1.0.0, 14 to 16 December | 1.0.0, 19 and 20 December | 2.0.0, 20 December |
|---|---|---|---|---|
| 2 to 4 | 3.2 at +169 deg (0.82) | 4.3 at +168 deg (0.96) | 4.3 at +168 deg (0.98) | 3.0 at +168 deg (0.91) |
| 4 to 6 | 5.4 at +167 deg (0.99) | 5.0 at +167 deg (1.00) | 5.1 at +167 deg (0.99) | 5.6 at +171 deg (0.99) |
| 6 to 8 | 5.8 at +163 deg (0.99) | 5.9 at +162 deg (0.98) | 6.0 at +165 deg (0.99) | 6.3 at +166 deg (0.97) |
| 8 to 10 | 6.6 at +154 deg (0.98) | 6.7 at +153 deg (0.95) | 7.0 at +152 deg (0.92) | 7.1 at +161 deg (0.94) |
| 10 to 12 | 7.8 at +148 deg (0.97) | 9.1 at +143 deg (0.96) | 9.2 at +141 deg (0.96) | 8.7 at +153 deg (0.90) |
| 12 to 14 | 9.1 at +141 deg (0.99) | 11.0 at +139 deg (0.97) | 11.2 at +138 deg (0.96) | 11.7 at +135 deg (0.95) |
| 14 to 16 | 9.3 at +140 deg (1.00) | 11.9 at +140 deg (0.93) | 12.1 at +141 deg (0.90) | 13.3 at +132 deg (0.98) |
| 16 to 18 | 10.4 at +141 deg (0.92) | 12.4 at +140 deg (0.88) | 10.7 at +147 deg (0.80) | 13.1 at +131 deg (0.81) |
| 18 to 22 | 11.3 at +145 deg (0.76) | 12.7 at +143 deg (0.79) | 10.5 at +138 deg (0.70) | 9.2 at +126 deg (0.39) |
| 22 to 28 | 7.0 at +159 deg (0.39) | 9.2 at +153 deg (0.41) | 7.3 at +136 deg (0.35) | 3.0 at +105 deg (0.03) |
| 28 to 36 | 2.2 at +174 deg (0.11) | 3.2 at -172 deg (0.15) | 1.6 at +170 deg (0.07) | 0.6 at +29 deg (0.00) |

In brackets the coherence: 1 means the gyro follows the encoder exactly. The same curve under three firmwares with different control laws: it belongs to the robot. It rises to 2.4 times its low value near 15 to 20 Hz and is gone above 30: the drive train is springy.

## Three ways to pass the drive's motion on to the body

The error of the model's pitch rate a quarter of a second ahead, deg/s RMS, when the recorded encoder speed drives it.

| | stock, 13 December | 1.0.0, 14 to 16 December | 1.0.0, 19 and 20 December | 2.0.0, 20 December |
|---|---|---|---|---|
| the gyro's own change in a piece | 14.7 | 15.3 | 13.2 | 18.0 |
| A: the model before (slack 8.5 counts, lag 5 ms, c -5.56) | 7.07 | 4.96 | 4.74 | 13.30 |
| B: encoder speed through 18.8 Hz, damping 0.19, c -5.10 | 6.20 | 4.71 | 4.21 | 7.15 |
| C: as B behind a slack of its own: 19.4 Hz, 0.17, c -5.12, slack 1.1 counts | 6.17 | 4.76 | 4.00 | 7.29 |

B halves the error on 2.0.0's runs and is better on every other group. C finds a slack of 1.1 counts where the encoder shows 8.5: for the body there is next to none, so the model takes B. The slack stays what it was for the wheel's own motion (how far the robot rolls).

## Each group by itself

| Runs | Hz | Damping | c | Error, deg/s |
|---|---|---|---|---|
| stock, 13 December | 20.8 | 0.21 | -5.08 | 5.94 |
| 1.0.0, 14 to 16 December | 21.3 | 0.29 | -5.10 | 4.48 |
| 1.0.0, 19 and 20 December | 22.0 | 0.30 | -5.14 | 3.95 |
| 2.0.0, 20 December | 17.5 | 0.15 | -4.98 | 6.61 |

2.0.0's commands swung at 14 to 16 Hz, so its runs show the answer there best, and the sharpest. The spread of the model's plants takes these four, one after the other.
