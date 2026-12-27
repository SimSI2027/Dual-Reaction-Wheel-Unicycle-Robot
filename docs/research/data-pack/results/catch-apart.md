# The catch, taken apart

*Session F16 (2026-12-27). Written by `scripts/catch_apart.py --write` from the black boxes and the fast data of flights 2 to 5; no robot. The last section is written by hand. It continues [hands.md](hands.md) and [starts.md](starts.md).*

27 starts with a whole start slot and a run of 14 s or more. Every angle counts from where the robot stands later (the middle of its pitch between 6 and 60 s into the run, the drive wheel at rest); the way is the drive wheel's, forward counted up, from the tick the run began.

## The first seconds, all starts

| s after the motors came on | pitch, deg: middle (quartiles) | way, cm: middle (quartiles; least, most) |
|---|---|---|
| 0.0 | -1.81 (-3.25, +0.39) | +0.0 (+0.0, +0.0; +0.0, +0.0) |
| 0.5 | +0.56 (+0.10, +1.73) | +0.0 (-0.4, +0.4; -1.1, +3.0) |
| 1.0 | -0.41 (-0.89, +0.03) | +2.0 (+0.9, +6.1; -1.6, +9.8) |
| 1.5 | -0.47 (-1.22, -0.06) | +4.7 (+2.4, +10.1; -1.0, +17.9) |
| 2.0 | -0.96 (-1.52, -0.42) | +6.5 (+3.9, +10.5; -0.3, +20.9) |
| 2.5 | -0.97 (-1.68, -0.20) | +6.0 (+3.4, +8.9; -0.2, +22.1) |
| 3.0 | -1.01 (-1.21, -0.43) | +5.0 (+1.4, +8.3; -2.4, +20.6) |
| 3.5 | -0.96 (-1.08, -0.42) | +4.2 (-0.7, +7.5; -5.2, +17.7) |
| 4.0 | -0.68 (-0.91, -0.37) | +2.0 (-1.1, +6.0; -5.7, +15.2) |
| 4.5 | -0.64 (-0.86, -0.29) | +0.3 (-1.8, +4.2; -5.4, +14.2) |
| 5.0 | -0.45 (-0.73, -0.11) | -0.2 (-2.3, +3.8; -5.2, +13.5) |
| 5.5 | -0.34 (-0.83, -0.04) | -0.7 (-2.1, +2.9; -4.5, +12.4) |
| 6.0 | -0.33 (-0.63, +0.00) | -0.5 (-2.1, +1.3; -3.9, +10.8) |
| 6.5 | -0.14 (-0.71, +0.03) | -0.5 (-2.2, +1.5; -4.1, +8.8) |
| 7.0 | -0.03 (-0.52, +0.26) | -0.9 (-2.6, +1.2; -4.4, +6.2) |
| 7.5 | -0.04 (-0.26, +1.05) | -0.6 (-2.2, +1.1; -4.7, +6.5) |
| 8.0 | +0.04 (-0.20, +0.93) | -0.1 (-2.2, +2.5; -5.9, +8.0) |

From 8.5 s on the runs' patterns begin to drive.

## Start by start

| start | hands on, s | in his hands, deg | raised at, deg/s | pitch at 2 to 3.5 s, deg | way at 2 to 2.5 s, cm | way in the slot, cm | wheel as it counts as running, counts a tick |
|---|---|---|---|---|---|---|---|
| 2026-12-25-b:3 | 0.48 | +1.92 | +38 | -1.92 | +19.1 | +16.0 | +7.4 |
| 2026-12-25-b:2 | 0.54 | -0.09 | +27 | -1.83 | +7.5 | +6.9 | +3.6 |
| 2026-12-25-a:4 | 0.14 | +2.24 | +33 | -1.73 | +20.9 | +20.7 | +11.4 |
| 2026-12-27-e:4 | 0.44 | +1.82 | +34 | -1.51 | +11.0 | +10.5 | +2.6 |
| 2026-12-26-a:6 | 0.28 | +0.91 | +33 | -1.49 | +22.1 | +21.5 | +11.6 |
| 2026-12-27-e:2 | 0.29 | +1.56 | +42 | -1.49 | +12.5 | +10.4 | +6.8 |
| 2026-12-27-e:3 | 0.41 | +1.94 | +42 | -1.42 | +15.7 | +11.9 | +6.0 |
| 2026-12-26-a:4 | 0.29 | +0.21 | +35 | -1.36 | +12.3 | +12.2 | +1.6 |
| 2026-12-25-a:1 | 0.71 | -0.20 | +27 | -1.19 | +3.8 | +3.1 | +3.2 |
| 2026-12-27-a:1 | 0.91 | -0.77 | +34 | -1.16 | +7.8 | +3.1 | +5.4 |
| 2026-12-25-a:3 | 0.52 | +0.46 | +40 | -1.14 | +5.1 | +5.1 | +1.6 |
| 2026-12-26-a:5 | 1.49 | -0.09 | +38 | -1.09 | +8.3 | +1.8 | +1.4 |
| 2026-12-24-j:2 | 1.02 | -0.42 | +34 | -1.01 | +5.5 | +4.8 | +4.4 |
| 2026-12-24-j:3 | 0.59 | +0.54 | +36 | -0.96 | +8.8 | +5.6 | +6.8 |
| 2026-12-25-a:2 | 0.38 | -0.25 | +33 | -0.87 | +4.1 | +3.8 | +0.4 |
| 2026-12-24-j:1 | 0.06 | +0.89 | +36 | -0.72 | +6.7 | +6.7 | +3.4 |
| 2026-12-25-b:1 | 0.52 | +1.80 | +43 | -0.69 | +8.0 | +4.1 | +7.6 |
| 2026-12-26-a:2 | 0.89 | +0.33 | +24 | -0.63 | +4.6 | +3.0 | +2.6 |
| 2026-12-26-a:1 | 0.26 | -0.14 | +19 | -0.55 | +3.8 | +3.7 | +3.4 |
| 2026-12-24-h:1 | 0.34 | +1.98 | +44 | -0.55 | +14.2 | +12.8 | +10.6 |
| 2026-12-26-a:3 | 1.35 | +0.04 | +45 | -0.52 | +4.1 | +0.3 | -0.4 |
| 2026-12-24-i:1 | 0.69 | -0.33 | +31 | -0.52 | +3.3 | +3.0 | +2.6 |
| 2026-12-24-c:2 | 0.42 | +0.10 | +0 | -0.51 | +6.8 | +6.5 | +0.0 |
| 2026-12-24-f:1 | 0.58 | +0.00 | +1 | -0.15 | +0.2 | +0.9 | +0.4 |
| 2026-12-24-k:1 | 0.28 | -0.01 | +37 | -0.05 | +6.1 | +5.3 | +3.0 |
| 2026-12-25-a:5 | 0.41 | -1.67 | +19 | +0.13 | +0.0 | +0.6 | +0.4 |
| 2026-12-24-k:2 | 1.72 | +0.74 | -29 | +1.00 | +5.3 | -0.4 | +0.0 |

"Hands on": from the tick the motors come on to the first full push of a reaction wheel. "In his hands": the pitch in the 0.2 s before that. "Raised at": how fast the pitch came up in the last 0.5 s before the run began.

## In numbers

- The wheel rolls forward in 25 of 27 starts: 6.8 cm in the middle at 2 to 2.5 s, 22.1 at most.
- His hands stay on for 0.48 s in the middle (0.06 to 1.72); in them the pitch is +0.21 deg in the middle (quartiles -0.11 and +1.23, extremes -1.67 and +2.24).
- At 2 to 3.5 s the pitch reads -0.96 deg in the middle (quartiles -1.39 and -0.53); behind in 25 of 27.
- The way against that reading: r = -0.64, -5.7 cm a degree, 3.4 cm at none.
- That reading against the raise's speed: r = -0.63; -0.0256 deg for every deg/s and -0.13 at none; through nought -0.0291 s, and 0.50 deg of scatter are left.

## What this says (F16)

- **The wheel rolls forward, and comes back.** In 22 of 23 start slots the drive wheel rolls forward (in 21 by more than 0.5 cm): 5.5 to 6 cm in the
  middle by 2 to 2.5 s after the motors came on, up to 22 cm, and never back by more than 1.6 cm. Then it comes back: it is where it began at 5 s. That is the flown "8 cm in the first 3 s",
  and it is one slow swing, not a shake.
- **His hands** stay on for 0.06 to 1.7 s after the motors come on (middle 0.5 s), and hold the body within a degree of where it stands later in half the
  starts (quartiles -0.1 and +0.8, extremes -1.7 and +2.2). The way grows with that angle (4 cm a degree), but a start held exactly where the robot
  stands later still rolls 4 to 5 cm.
- **The pitch is what the model lacked.** From 2 to 3.5 s after the motors came on the robot balances with its pitch reading 0.7 to 0.9 deg behind where it reads
  a minute later (21 of 23 starts behind; quartiles 0.5 and 1.2). The wheel rolls on at an even pace meanwhile: the body is not falling, so this is where
  it balances then. It is at 0.45 at 5 s and gone at 7 s. The faster the body was raised, the more (r = -0.61; 0.024 deg for every deg/s, and 0.13 at
  none); the two starts that were held still read 0.15 and 0.5 behind, and the one start raised from its front reads 1.0 in front. So the reading is
  behind after a raise, by 0.027 s of the raise's speed, and takes about 5 s to come right.
- **Why is not known.** The attitude filter after a quick raise (a gyro that reads 4 % short would do it, or the sensor's own acceleration as the hands stop
  the body), or a body that truly balances elsewhere for those seconds: the black box has the filter's angle and no raw sensor, so it cannot say. A start
  recorded over USB at 200 a second with the raw sensor would.
- **What it does to the law.** The law's trim begins at the hand's angle (if held still) or at none, so its aim is 0.7 to 0.9 deg in front of where the robot
  balances. The body tips forward, the wheel follows, and the trim learns from the wheel's roll at 0.09 deg per count a tick: 5 cm of rolling teach it
  0.9 deg. The belt and the drive wheel do nothing odd: the wheel follows its command, and the body never leaves the law (firm for 0.4 to 0.55 s, then
  calm).
- **In the model** (`firmware/scripts/room.py`, `LAGS`): the robot balances behind after the raise, by an amount fitted so that the model's starts read and
  roll as the flown ones, in full for one second and gone at three: 1.0 deg behind at 2 to 3.5 s (flown 0.9), right again at 7 s as flown, 4.8 cm forward
  at 2 to 2.5 s (flown 5.5), forward in 46 of 47 (22 of 23). 2.9.1's catch is then 5.2 cm in the model's measure, where it was 2.6.
- **The mend (2.9.2)**: the trim begins behind by 0.027 deg for every deg/s at which the body comes up (1.2 deg at most), and for the first 3 s of the run
  it learns three times as fast from the wheel's roll. In the model the catch goes from 5.2 to 3.4 cm (`campaign14.py`, 2,640 flights of each version on
  robots no choice was made on: F16-LOG, part 6). The targets (under 3 cm, quiet after 3 s) are not reached: the first 2 cm are the body's own swing as it is let go.
- **Not proven**: the 0.027 is fitted to these 23 starts and has not flown. Were the cause another, the trim would begin up to 1.2 deg wrong the other
  way, and the wheel would roll back as far as it now rolls forward.

## Flight 5: the mend flew, and the catch is not smaller (2026-12-27)

The section above was written before the flight, on 23 starts; the tables now hold flight 5's four long starts too (`2026-12-27-a:1`, `-e:2`, `-e:3`, `-e:4`; the fifth, of "The link", lasted 10 s before
its recording ended).

- **The way at 2 to 2.5 s: 7.8, 12.5, 15.7 and 11.0 cm**, 11.8 in the middle. Flight 4's six (2.9.0) were 3.8 to 22.1, 6.5 in the middle; 2.9.2 was foretold 3.4.
- The pitch then reads 1.2 to 1.5 deg behind, which is more than in most starts before (23 of them: 0.7 to 0.9). These robots were raised at 34 to 42 deg/s, among the fastest, and three of the
  four were held 1.6 to 1.9 deg in front, among the furthest: the starts with the longest ways of the earlier flights were held so, too. So the four are hard starts, and four are few.
- What can be said: the trim that begins behind does not hold the wheel when the body is let go leaning forward. What cannot: whether it would have been worse without it.

