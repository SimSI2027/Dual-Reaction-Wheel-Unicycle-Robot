# The slack of the drive belt

Made by `scripts/belt.py` from the 25 runs of 5 s or more (563 s). Counts are those of the drive encoder, which sits on
the motor, in front of the belt. [Figure 7](../figures/fig7_belt.png).

## 1. At 2144 reversals

Every turning point of the motor with at least 14 counts before and after it.

| From | to | Median | Middle half |
|---|---|---|---|
| the motor turning round | the body being pushed, counts | **7** | 5 to 9 |
| the command changing sign | the first count the other way, ms | **70** | 55 to 95 |
| the first count the other way | the body being pushed, ms | **25** | 15 to 30 |
| the command changing sign | the body being pushed, ms | **105** | 75 to 140 |
| strongest command | before the body is pushed, PWM | **1114** | 949 to 1293 |

"Pushed" = a fifth of the push has arrived. The first 5 to 10 ms of that are the gyro's own filter and the belt's stretch.
Forward and back alike: median 7 and 7 counts.

| Counts since the turning point | 0 | 2 | 4 | 6 | 8 | 10 | 12 | 14 | 16 |
|---|---|---|---|---|---|---|---|---|---|
| Rate given to the body, °/s, median | 0.0 | 0.6 | 0.7 | 2.8 | 6.4 | 10.1 | 14.1 | 17.1 | 19.4 |

## 2. The width that explains the body's motion best

**10 counts** over all runs; runs drawn again at random: 8 to 10 (90 %). It explains 85 % of the body's
acceleration, no slack 81 %. A slack is better than none in 25 of 25 runs.

| Run | Best width | Explained | without slack |
|---|---|---|---|
| 2026-12-13-u8-00 | 9 | 97 % | 95 % |
| 2026-12-13-u9a-00 | 7 | 85 % | 83 % |
| 2026-12-13-u10-1-00 | 8 | 93 % | 84 % |
| 2026-12-13-u10-1-01 | 9 | 89 % | 88 % |
| 2026-12-13-u10-2-00 | 9 | 87 % | 84 % |
| 2026-12-13-u10-3-00 | 1 | 89 % | 87 % |
| 2026-12-13-u10-4-00 | 11 | 87 % | 84 % |
| 2026-12-13-u10-5-00 | 8 | 89 % | 87 % |
| 2026-12-13-u10-5-01 | 9 | 88 % | 86 % |
| 2026-12-13-u10-7-00 | 10 | 89 % | 85 % |
| 2026-12-13-u10-8-00 | 8 | 88 % | 87 % |
| 2026-12-13-u10-9-00 | 10 | 93 % | 91 % |
| 2026-12-13-u10-10-00 | 7 | 85 % | 82 % |
| 2026-12-13-u10-11-00 | 8 | 83 % | 80 % |
| 2026-12-14-s4-02 | 8 | 85 % | 78 % |
| 2026-12-14-s4-03 | 9 | 87 % | 78 % |
| 2026-12-14-s4-04 | 10 | 85 % | 81 % |
| 2026-12-14-s4-05 | 13 | 90 % | 83 % |
| 2026-12-14-s4-08 | 10 | 85 % | 74 % |
| 2026-12-14-s4-09 | 9 | 84 % | 73 % |
| 2026-12-14-s4-10 | 11 | 87 % | 82 % |
| 2026-12-14-s4-11 | 10 | 84 % | 72 % |
| 2026-12-14-s4-12 | 12 | 87 % | 78 % |
| 2026-12-14-s5-00 | 12 | 90 % | 83 % |
| 2026-12-14-s5-01 | 2 | 83 % | 80 % |

## 3. Motor, gap and body from the recorded commands alone

Fitted on 21 runs (`model/belt.json`); the spread comes from 14 fits to runs drawn again at random.

| | Fit | Spread |
|---|---|---|
| slack, counts | 8.5 | 8.1 to 9.4 |
| pure dead time, ms | 9.9 | 9.2 to 11.8 |
| motor's own lag, belt tight, ms | 60 | 56 to 66 |
| the same while the belt is loose, share of it | 0.53 | 0.48 to 0.59 |
| command that starts the motor, PWM | 367 | 360 to 378 |
| counts per tick for 1000 PWM more | 10.9 | 10.6 to 11.3 |
| body's rate per count per tick of wheel speed, °/s | -5.6 | -5.6 to -5.5 |

Predicting 0.15 s of the four runs never used: error 7.7 counts and 6.9 °/s with slack, 9.9 counts and 7.3 °/s
for the best model without.

**Big steps of the command** cannot be timed one by one in these recordings: the old program changed its command because the
body had just been hit, so cause and effect lie on top of each other. The fitted drive answers the question instead. From
standing, a step to 1000 PWM:

| Belt | motor has gone 1 count after | body turns at 1 °/s after |
|---|---|---|
| tight on the side pushed to | 25 ms | 20 ms |
| tight on the other side (a reversal) | 20 ms | 35 ms |

## How sure

- **That there is slack: very.** Three methods, two programs, two days. The third was not told that a motor spins up faster with a
  loose belt, and found it.
- **How much: 8 to 10 counts over all runs, high; 6 to 14 for a single run, medium.** The counts at reversals are fewer because the
  wheel rolls on while the motor already slows down: part of the gap is used up before the motor turns round.
- **Dead time 10 ms: medium.** 0 to 15 ms with a motor lag to match fit nearly as well; the sum of both, about 70 ms, is sure.
- **In degrees or millimetres: unknown.** The counts per turn of the wheel have never been measured (open point O5).
- A tooth that slips, a stretching belt and play in the gearbox look the same from here.
- The belt was as it was on 2026-12-13 and 14. Tightening it changes the width, not the method: run this script on new recordings.
