# Flight: what the robot did against the prediction

7 recording(s), 13 run(s). Made by `firmware/scripts/flight_report.py`. Predicted: the same figures of simulated robots that play the flight's patterns (`motion.py --flight`). "As predicted": within 30 % of it, or within the small amount that chance alone moves it.

| Run | Seconds | Ended by | Turns / drives | Fast data lost | Black box |
|---|---|---|---|---|---|
| 1 | 23 | the app, the pattern or Space | 0 / 0 | 0 of 562 | 0 of 0 slots |
| 2 | 3 | reason 21 | 0 / 0 | 0 of 63 | 0 of 0 slots |
| 3 | 3 | reason 21 | 0 / 0 | 0 of 64 | 0 of 0 slots |
| 4 | 3 | reason 21 | 0 / 0 | 0 of 62 | 0 of 0 slots |
| 5 | 3 | reason 21 | 0 / 0 | 0 of 62 | 0 of 0 slots |
| 6 | 3 | reason 21 | 0 / 0 | 0 of 62 | 6 of 6 slots |
| 7 | 27 | reason 21 | 0 / 0 | 0 of 667 | 6 of 6 slots |
| 8 | 90 | reason 21 | 14 / 0 | 0 of 4491 | 0 of 0 slots |
| 9 | 23 | the app, the pattern or Space | 4 / 0 | 0 of 1158 | 0 of 0 slots |
| 10 | 15 | the app, the pattern or Space | 2 / 0 | 0 of 735 | 0 of 0 slots |
| 11 | 123 | the link was lost | 24 / 0 | 0 of 3075 | 6 of 6 slots |
| 12 | 127 | the app, the pattern or Space | 2 / 9 | 0 of 3174 | 0 of 0 slots |
| 13 | 1 | the link was lost | 0 / 0 | 0 of 16 | 6 of 6 slots |

Predicted for the patterns, of the simulated robots: **Flight: turns** whole 96 of 96; **Flight: drives** whole 92 of 96 (ended early: a reaction wheel too fast 25 %, it fell (15 deg) 25 %, the drive wheel too fast 50 %); **Flight: curves** whole 94 of 96 (ended early: it fell (15 deg) 50 %, the drive wheel too fast 50 %); **Flight: roam** whole 96 of 96; **Flight: roam, fast** whole 81 of 96 (ended early: a reaction wheel too fast 7 %, it fell (15 deg) 7 %, the drive wheel too fast 87 %).

## Turns (quarter turns; all turns for "arrived")

| Law | | Predicted | Flown | |
|---|---|---|---|---|
| **0 wound up**: seconds | 4.6 | 3.3 | as predicted |
| went the wrong way first, deg | 5.6 | 5.9 | as predicted |
| beyond, deg | 11.7 | 6.1 | better |
| separate sweeps | 2.3 | 2.1 | as predicted |
| arrived within 5 deg | 573.0 of 576 | 16 of 18 | |
| fastest reaction wheel; the box: right way after | 76 | 65; - s | |
| **1 at once**: seconds | 3.4 | 2.7 | as predicted |
| went the wrong way first, deg | 0.2 | 0.0 | as predicted |
| beyond, deg | 14.5 | 9.8 | better |
| separate sweeps | 2.4 | 2.0 | as predicted |
| arrived within 5 deg | 1644.0 of 1688 | 14 of 14 | |
| fastest reaction wheel; the box: right way after | 83 | 79; 0.06 s | |
| **2 rolling**: seconds | 4.3 | 4.6 | as predicted |
| went the wrong way first, deg | 0.3 | 0.4 | as predicted |
| beyond, deg | 13.5 | 11.6 | as predicted |
| separate sweeps | 2.4 | 2.2 | as predicted |
| arrived within 5 deg | 570.0 of 576 | 7 of 8 | |
| fastest reaction wheel; the box: right way after | 93 | 84; 0.04 s | |
| **3 kept**: seconds | 0.9 | 1.2 | as predicted |
| went the wrong way first, deg | 0.2 | 0.0 | as predicted |
| beyond, deg | 1.9 | 1.3 | as predicted |
| separate sweeps | 1.3 | 1.0 | as predicted |
| arrived within 5 deg | 6083.0 of 6454 | 6 of 6 | |
| fastest reaction wheel; the box: right way after | 83 | 62; 0.04 s | |

## Drives (straight, held 6 s or longer)

| Law | | Predicted | Flown | |
|---|---|---|---|---|
| **0 walk**: metres | 0.8 | 0.9 | as predicted |
| top speed, m/s x 10 | 1.2 | 1.2 | as predicted |
| heading moved, deg | 7.3 | 6.0 | as predicted |
| ended by | the stick 100 % | the stick 100 % | |
| **1 stride**: metres | 1.4 | 1.6 | as predicted |
| top speed, m/s x 10 | 2.2 | 2.5 | as predicted |
| heading moved, deg | 5.7 | 2.2 | better |
| ended by | a wall 2 %, the stick 56 %, wheels used up 42 % | the stick 100 % | |
| **2 run, holds its line**: metres | 1.8 | 2.2 | as predicted |
| top speed, m/s x 10 | 2.9 | 3.1 | as predicted |
| heading moved, deg | 12.4 | 2.5 | better |
| ended by | a wall 1 %, the stick 26 %, wheels used up 73 % | the stick 100 % | |
| **3 run, keeps its speed**: metres | 2.1 | 2.2 | as predicted |
| top speed, m/s x 10 | 3.0 | 3.1 | as predicted |
| heading moved, deg | 79.4 | 2.7 | better |
| ended by | a wall 18 %, the stick 82 % | the stick 100 % | |

## Which law won

- **Turns: 3 kept** (seconds + half the degrees the wrong way + 2 for each sweep beyond the first: 0 wound up 8.4, 1 at once 4.7, 2 rolling 7.2, 3 kept 1.2). A law of which fewer than 3 in 4 turns arrived is not ranked.
- **Drives: 3 run, keeps its speed**: 2.24 m at up to 0.31 m/s with the heading moving 3 deg.
- Walls felt: 0.

## What to change next

- Nothing stands out against the predictions: fly the bolder plan (longer legs, the roam without a cushion).

## The black box, at 200 a second

- run 6: end (reason 21: see fw_defs.h): 2.5 s before: roll 3.4 pitch -0.5 wheels 5/-2 drive 2; 1.0 s before: roll 3.3 pitch -0.4 wheels -4/9 drive 3; 0.0 s before: roll 3.0 pitch -0.2 wheels -7/17 drive 4
- run 6: catch: 0.4 deg sideways and 2.7 deg front to back from where it then stood, wheels to 19
- run 7: end (reason 21: see fw_defs.h): 2.5 s before: roll 2.1 pitch 0.4 wheels -6/4 drive 0; 1.0 s before: roll 2.1 pitch -0.3 wheels -5/3 drive 0; 0.0 s before: roll 2.2 pitch 0.7 wheels -6/4 drive 0
- run 7: catch: 3.4 deg sideways and 5.4 deg front to back from where it then stood, wheels to 54
- run 11: end (reason 7: the link was lost): 2.5 s before: roll 2.7 pitch 0.1 wheels 45/31 drive 0; 1.0 s before: roll 2.7 pitch -0.4 wheels 37/25 drive -1; 0.0 s before: roll 2.8 pitch 0.0 wheels 29/20 drive 1
- run 11: catch: 1.3 deg sideways and 1.6 deg front to back from where it then stood, wheels to 19
- run 11: turn, law 3: the body goes the right way 0.04 s after the sweep begins, 0.0 deg the wrong way before, fastest 131 deg/s
- run 11: turn, law 1: the body goes the right way 0.06 s after the sweep begins, 0.0 deg the wrong way before, fastest 142 deg/s
- run 11: turn, law 2: the body goes the right way 0.04 s after the sweep begins, 0.0 deg the wrong way before, fastest 136 deg/s
- run 13: end (reason 7: the link was lost): 2.5 s before: roll 4.2 pitch -0.4 wheels 0/0 drive 0; 1.0 s before: roll 4.2 pitch -0.4 wheels 0/0 drive 0; 0.0 s before: roll 3.1 pitch 0.1 wheels -40/30 drive -2
- run 13: catch: 15.6 deg sideways and 6.0 deg front to back from where it then stood, wheels to 49
