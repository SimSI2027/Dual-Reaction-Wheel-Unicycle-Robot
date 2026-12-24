# Flight: what the robot did against the prediction

4 recording(s), 7 run(s), open firmware 2.4.0. Made by `firmware/scripts/flight_report.py`. Predicted: the same figures of simulated robots that play the flight's patterns (`motion.py --flight`). "As predicted": within 30 % of it, or within the small amount that chance alone moves it.

| Run | Seconds | Ended by | Turns / drives | Fast data lost | Black box |
|---|---|---|---|---|---|
| 1 | 94 | the app: leaning too far; the robot: the drive wheel too fast | 24 / 1 | 7 of 2338 | 6 of 6 slots |
| 2 | 152 | the app: leaning too far; the robot: a reaction wheel too fast | 24 / 3 | 60 of 3735 | 6 of 6 slots |
| 3 | 255 | the app: leaning too far; the robot: the drive wheel too fast | 10 / 12 | 0 of 6362 | 6 of 6 slots |
| 4 | 18 | the app: leaning too far; the robot: it fell (15 deg) | 0 / 2 | 0 of 459 | 6 of 6 slots |
| 5 | 37 | the app: leaning too far | 2 / 3 | 0 of 916 | 6 of 6 slots |
| 6 | 91 | the app: leaning too far | 7 / 8 | 0 of 2265 | 6 of 6 slots |
| 7 | 112 | the app: leaning too far; the robot: it fell (15 deg) | 24 / 1 | 14 of 2768 | 6 of 6 slots |

Predicted for the patterns, of the simulated robots: **Flight: turns and drives** whole 48 of 48; **Flight: long drives** whole 46 of 48 (ended early: it fell (15 deg) 50 %, its 420 s 50 %); **Flight: curves and roam** whole 46 of 48 (ended early: the drive wheel too fast 100 %); **Flight: the wall** whole 45 of 48 (ended early: the drive wheel too fast 100 %).

## Turns (quarter turns; all turns for "arrived")

| Law | | Predicted | Flown | |
|---|---|---|---|---|
| **0 kept**: seconds | 2.1 | 1.7 | as predicted |
| went the wrong way first, deg | 3.1 | 0.1 | better |
| beyond, deg | 1.9 | 1.1 | as predicted |
| separate sweeps | 1.5 | 1.6 | as predicted |
| arrived within 5 deg | 2281 of 2418 | 35 of 37 | |
| fastest reaction wheel; the box: right way after | 92 | 78; 0.05 s | |
| **1 kept, rolling**: seconds | 1.5 | 1.5 | as predicted |
| went the wrong way first, deg | 1.2 | 0.3 | as predicted |
| beyond, deg | 0.8 | 0.9 | as predicted |
| separate sweeps | 3.5 | 1.6 | better |
| arrived within 5 deg | 263 of 288 | 16 of 18 | |
| fastest reaction wheel; the box: right way after | 89 | 78; 0.04 s | |
| **2 kept, soft**: seconds | 3.1 | 1.4 | better |
| went the wrong way first, deg | 4.2 | 0.1 | better |
| beyond, deg | 1.7 | 1.1 | as predicted |
| separate sweeps | 1.6 | 1.1 | better |
| arrived within 5 deg | 934 of 989 | 18 of 18 | |
| fastest reaction wheel; the box: right way after | 80 | 76; 0.09 s | |
| **3 kept, soft, rolling**: seconds | 1.8 | 1.9 | as predicted |
| went the wrong way first, deg | 0.9 | 0.6 | as predicted |
| beyond, deg | 0.6 | 1.2 | as predicted |
| separate sweeps | 3.0 | 2.2 | as predicted |
| arrived within 5 deg | 262 of 288 | 15 of 18 | |
| fastest reaction wheel; the box: right way after | 87 | 79; 0.10 s | |

## Drives (straight, held 6 s or longer)

| Law | | Predicted | Flown | |
|---|---|---|---|---|
| **1 dash**: metres | 2.2 | 2.6 | as predicted |
| top speed, m/s x 10 | 3.0 | 3.1 | as predicted |
| heading moved, deg | 2.9 | 5.2 | as predicted |
| ended by | a wall 14 %, the stick 82 %, wheels used up 4 % | a wall 20 %, the stick 80 % | |
| **2 run, holds its line**: metres | 2.2 | 2.7 | as predicted |
| top speed, m/s x 10 | 3.0 | 3.2 | as predicted |
| heading moved, deg | 2.7 | 2.5 | as predicted |
| ended by | a wall 2 %, the stick 91 %, wheels used up 7 % | the stick 100 % | |
| **3 run, keeps its speed**: metres | 2.2 | 3.0 | better |
| top speed, m/s x 10 | 3.0 | 3.1 | as predicted |
| heading moved, deg | 3.4 | 2.7 | as predicted |
| ended by | a wall 5 %, the stick 94 %, wheels used up 1 % | the stick 100 % | |

## Curves

| Law | Metres (predicted) | Turned, deg (predicted) | Top m/s |
|---|---|---|---|
| 1 dash, forward left | 0.05 (1.01) | -3 (25) | 0.05 |
| 1 dash, forward right | 0.75 (0.08) | -89 (-35) | 0.22 |

## Which law won

- **Turns: 2 kept, soft** (seconds + half the degrees the wrong way + 2 for each sweep beyond the first: 0 kept 3.0, 1 kept, rolling 2.8, 2 kept, soft 1.6, 3 kept, soft, rolling 4.5). A law of which fewer than 3 in 4 turns arrived is not ranked.
- **Drives: 3 run, keeps its speed**: 2.97 m at up to 0.31 m/s with the heading moving 3 deg.
- Walls felt: 2.

## Smooth as silk (`silk.py`; each figure the smaller the smoother)

| | Flown |
|---|---|
| a turn: jolt, deg/s2 (peak) | 327 (875) |
| a turn: largest step of a command, PWM, A or B / C | 588 / 384 |
| a drive's beginning: jolt, deg/s2 (peak) | 134 (489) |
| a drive's beginning: largest step of a command, PWM, A or B / C | 476 / 384 |
| the last 3 s: jolt, deg/s2 (peak) | 544 (2927) |
| the last 3 s: largest step of a command, PWM, A or B / C | 756 / 384 |
| standing: sway, deg | 0.29 |
| standing: the heading wanders, deg in 4 s | 9.0 |
| wait before a turn moves / a drive moves, s | 0.3 / 0.7 |

The roughest moments that were no crash and no wall: a drive at 1536.5 s (jolt peak 2892, steps 812 / 384); a turn at 1532.8 s (jolt peak 1235, steps 616 / 384); a drive at 203.1 s (jolt peak 1113, steps 700 / 384).

## What to change next

- A run was ended by SF-5 or SF-21 (the drive wheel): the end of the box shows whether a wall, a hand or a carpet's edge was there, and how fast it was met.
- A run was ended by SF-3 (a reaction wheel too fast): see the end of the box for which move wound it up; that law's wheel limit comes down.
- A run fell: the end of the box shows the 2.5 s before; fit the model to that stretch first (`refit.py`), then mend the law.

## The black box, at 200 a second

- run 1: end (reason 5: the drive wheel too fast): 2.5 s before: roll 2.8 pitch 0.4 wheels 28/21 drive 20; 1.0 s before: roll 2.8 pitch 0.3 wheels 29/28 drive 22; 0.0 s before: roll 4.9 pitch 0.2 wheels 72/-71 drive -9
- run 1: drive begins, law 1: front to back 1.7 deg in its first second, wheel to 0.09 m/s
- run 1: turn, law 1: the body goes the right way 0.04 s after the sweep begins, 0.1 deg the wrong way before, fastest 130 deg/s
- run 1: turn, law 2: the body goes the right way 0.10 s after the sweep begins, 0.0 deg the wrong way before, fastest 94 deg/s
- run 1: turn, law 3: the body goes the right way 0.10 s after the sweep begins, 0.0 deg the wrong way before, fastest 89 deg/s
- run 2: end (reason 3: a reaction wheel too fast): 2.5 s before: roll 2.5 pitch 0.8 wheels 61/53 drive 22; 1.0 s before: roll 4.0 pitch 1.2 wheels 35/21 drive -13; 0.0 s before: roll -1.8 pitch 15.9 wheels 102/-59 drive 40
- run 2: drive begins, law 1: front to back 2.9 deg in its first second, wheel to 0.12 m/s
- run 2: drive begins, law 2: front to back 1.8 deg in its first second, wheel to 0.05 m/s
- run 2: wall, driving law 2: came at 0.29 m/s, pitched 1.5 deg, the wheel turned back 0.10 s after the wall was felt
- run 2: turn, law 3: the body goes the right way 0.09 s after the sweep begins, 0.1 deg the wrong way before, fastest 92 deg/s
- run 3: end (reason 5: the drive wheel too fast): 2.5 s before: roll 2.7 pitch 0.4 wheels -19/-14 drive 20; 1.0 s before: roll 2.8 pitch 0.1 wheels -9/-13 drive 24; 0.0 s before: roll 2.3 pitch -3.5 wheels 4/-55 drive -3
- run 3: drive begins, law 3: front to back 1.1 deg in its first second, wheel to 0.11 m/s
- run 3: wall, driving law 1: came at 0.15 m/s, pitched 1.6 deg, the wheel did not turn back in this second
- run 3: drive begins, law 2: front to back 1.9 deg in its first second, wheel to 0.09 m/s
- run 3: turn, law 0: the body goes the right way 0.05 s after the sweep begins, 0.0 deg the wrong way before, fastest 131 deg/s
- run 4: end (reason 1: it fell (15 deg)): 2.5 s before: roll 2.2 pitch 0.8 wheels -13/7 drive 12; 1.0 s before: roll 2.1 pitch 0.6 wheels 0/25 drive 16; 0.0 s before: roll 3.5 pitch -17.4 wheels -38/56 drive -1
- run 4: catch: 2.3 deg sideways and 1.0 deg front to back from where it then stood, wheels to 45
- run 4: drive begins, law 1: front to back 2.0 deg in its first second, wheel to 0.09 m/s
- run 5: end (reason 5: the drive wheel too fast): 2.5 s before: roll 2.6 pitch 0.6 wheels -44/-41 drive 22; 1.0 s before: roll 2.7 pitch 0.2 wheels -39/-37 drive 23; 0.0 s before: roll 9.4 pitch -10.1 wheels -74/22 drive -1
- run 5: drive begins, law 2: front to back 2.1 deg in its first second, wheel to 0.09 m/s
- run 5: turn, law 0: the body goes the right way 0.04 s after the sweep begins, 0.0 deg the wrong way before, fastest 129 deg/s
- run 6: end (reason 5: the drive wheel too fast): 2.5 s before: roll 3.4 pitch 0.2 wheels -15/-46 drive -4; 1.0 s before: roll 3.3 pitch 1.5 wheels -8/-34 drive 14; 0.0 s before: roll 3.3 pitch 0.2 wheels -23/-39 drive -20
- run 6: drive begins, law 2: front to back 42.7 deg in its first second, wheel to 0.36 m/s
- run 6: turn, law 0: the body goes the right way 0.06 s after the sweep begins, 0.0 deg the wrong way before, fastest 142 deg/s
- run 7: end (reason 1: it fell (15 deg)): 2.5 s before: roll 3.0 pitch 0.0 wheels 5/10 drive 3; 1.0 s before: roll 2.4 pitch 1.1 wheels -15/15 drive 2; 0.0 s before: roll 21.3 pitch 2.5 wheels -95/98 drive 7
- run 7: catch: 2.1 deg sideways and 0.6 deg front to back from where it then stood, wheels to 38
- run 7: turn, law 3: the body goes the right way 0.10 s after the sweep begins, 0.0 deg the wrong way before, fastest 91 deg/s
- run 7: drive begins, law 1: front to back 1.2 deg in its first second, wheel to 0.09 m/s
- run 7: turn, law 2: the body goes the right way 0.09 s after the sweep begins, 0.0 deg the wrong way before, fastest 91 deg/s
