# Flight: what the robot did against the prediction

2 recording(s), 8 run(s), open firmware 2.6.1. Made by `firmware/scripts/flight_report.py`. Predicted: the same figures of simulated robots that play the flight's patterns (`motion.py --flight`). "As predicted": within 30 % of it, or within the small amount that chance alone moves it.

| Run | Seconds | Ended by | Turns / drives | Fast data lost | Black box |
|---|---|---|---|---|---|
| 1 | 88 | the pattern, played to its end | 24 / 0 | 0 of 2199 | 6 of 6 slots |
| 2 | 89 | the app: leaning too far; the robot: it fell (15 deg) | 4 / 6 | 0 of 2214 | 6 of 6 slots |
| 3 | 40 | the app: leaning too far | 1 / 4 | 0 of 998 | 6 of 6 slots |
| 4 | 87 | the pattern, played to its end | 5 / 5 | 0 of 2180 | 6 of 6 slots |
| 5 | 108 | the pattern, played to its end | 5 / 5 | 0 of 2695 | 6 of 6 slots |
| 6 | 119 | the pattern, played to its end | 12 / 6 | 0 of 2984 | 6 of 6 slots |
| 7 | 61 | the app: reaction wheel too fast; the robot: a reaction wheel too fast | 7 / 4 | 0 of 1524 | 6 of 6 slots |
| 8 | 105 | the pattern, played to its end | 12 / 6 | 0 of 2629 | 6 of 6 slots |

Predicted for the patterns, of the simulated robots: **Flight 3: turns** whole 48 of 48; **Flight 3: there and back** whole 48 of 48; **Flight 3: the square** whole 48 of 48; **Flight 3: roam and the wall** whole 46 of 48 (ended early: the drive wheel too fast 100 %).

## Turns (quarter turns; all turns for "arrived")

| Law | | Predicted | Flown | |
|---|---|---|---|---|
| **0 soft**: seconds | 1.9 | 2.1 | as predicted |
| went the wrong way first, deg | 2.2 | 0.1 | better |
| beyond, deg | 4.6 | 4.0 | as predicted |
| separate sweeps | 1.1 | 1.5 | as predicted |
| arrived within 5 deg | 1242 of 1282 | 26 of 27 | |
| fastest reaction wheel; the box: right way after | 79 | 81; 0.08 s | |
| **1 brisk**: seconds | 0.9 | 2.8 | worse |
| went the wrong way first, deg | 0.0 | 0.2 | as predicted |
| beyond, deg | 3.1 | 4.3 | as predicted |
| separate sweeps | 1.0 | 1.4 | as predicted |
| arrived within 5 deg | 575 of 576 | 39 of 43 | |
| fastest reaction wheel; the box: right way after | 79 | 108; 0.05 s | |

## Drives (straight, held 6 s or longer)

| Law | | Predicted | Flown | |
|---|---|---|---|---|
| **1 dash**: metres | 1.0 | 0.7 | worse |
| top speed, m/s x 10 | 2.7 | 2.7 | as predicted |
| heading moved, deg | 4.1 | 5.1 | as predicted |
| ended by | a wall 0 %, the stick 93 %, wheels used up 7 % | a wall 21 %, the stick 76 %, wheels used up 3 % | |
| **2 run, holds its line**: metres | 0.8 | 2.0 | better |
| top speed, m/s x 10 | 2.9 | 3.0 | as predicted |
| heading moved, deg | 2.0 | 3.8 | as predicted |
| ended by | a wall 98 %, the stick 2 % | the stick 100 % | |

## Which law won

- **Turns: 0 soft** (seconds + half the degrees the wrong way + 2 for each sweep beyond the first: 0 soft 3.1, 1 brisk 3.8). A law of which fewer than 3 in 4 turns arrived is not ranked.
- **Drives: 2 run, holds its line**: 2.00 m at up to 0.30 m/s with the heading moving 4 deg.
- Walls felt: 7.

## Home (what the robot counts; the tape and the video say what is true)

| Run | At its end, m from home | Faces, deg off home's direction | Come home | It then said: mm, deg off | Seconds |
|---|---|---|---|---|---|
| 1 | 0.08 | +1.0 | asked, arrived or gave up | 79, +1.7 | 9 |
| 2 | 0.08 | -166.0 | asked | - | - |
| 3 | 0.37 | +90.3 | not asked | - | - |
| 4 | 1.28 | +0.5 | asked, arrived or gave up | 1277, -1.1 | 24 |
| 5 | 0.03 | -0.1 | asked, arrived or gave up | 23, -0.6 | 24 |
| 6 | 1.33 | +7.7 | asked, arrived or gave up | 1253, +0.9 | 22 |
| 7 | 0.92 | -129.6 | not asked | - | - |
| 8 | 0.27 | -0.4 | asked, arrived or gave up | 115, +0.3 | 14 |

Predicted in the owner's room (`room.py`, the simulation's truth, not the robot's count): **Flight 3: turns** whole 48 of 48, 0.01 m from home (worst 0.04), 1.0 deg off (worst 3.3); **Flight 3: there and back** whole 48 of 48, 0.02 m from home (worst 0.11), 1.2 deg off (worst 7.4); **Flight 3: the square** whole 48 of 48, 0.02 m from home (worst 0.42), 0.9 deg off (worst 6.1); **Flight 3: roam and the wall** whole 48 of 48, 0.02 m from home (worst 0.08), 1.1 deg off (worst 8.6).

## Smooth as silk (`silk.py`; each figure the smaller the smoother)

| | Flown | Predicted in the room | Flight 2 |
|---|---|---|---|
| a turn: jolt, deg/s2 (peak) | 424 (1072) | 199 (515) | 327 (875) |
| a turn: largest step of a command, PWM, A or B / C | 504 / 384 | 448 / 384 | 588 / 384 |
| a drive's beginning: jolt, deg/s2 (peak) | 171 (447) | 99 (269) | 134 (489) |
| a drive's beginning: largest step of a command, PWM, A or B / C | 476 / 384 | 392 / 384 | 476 / 384 |
| the last 3 s: jolt, deg/s2 (peak) | 218 (1045) | 97 (262) | 544 (2927) |
| the last 3 s: largest step of a command, PWM, A or B / C | 560 / 384 | 378 / 384 | 756 / 384 |
| standing: sway, deg | 0.54 | 0.24 | 0.29 |
| standing: the heading wanders, deg in 4 s | 3.9 | 1.8 | 9.0 |
| wait before a turn moves / a drive moves, s | 0.7 / 1.0 | 0.9 / 0.7 | 0.3 / 0.7 |

The roughest moments that were no crash and no wall: a turn at 295.3 s (jolt peak 2584, steps 812 / 384); a turn at 160.9 s (jolt peak 1486, steps 476 / 384); a turn at 207.3 s (jolt peak 1396, steps 588 / 384).

## What to change next

- A run was ended by SF-3 (a reaction wheel too fast): see the end of the box for which move wound it up; that law's wheel limit comes down.
- A run fell: the end of the box shows the 2.5 s before; fit the model to that stretch first (`refit.py`), then mend the law.
- Walls: it pitched more than 6 deg at a wall: feel it earlier (lower the jolt's bound), or meet walls slower.

## The black box, at 200 a second

- run 1: end (reason 0: a stop that was asked for): 2.5 s before: roll 2.4 pitch -0.7 wheels 21/23 drive -2; 1.0 s before: roll 2.4 pitch 0.2 wheels 26/22 drive 2; 0.0 s before: roll 2.6 pitch -1.8 wheels 32/16 drive -4
- run 1: turn, law 0: the body goes the right way 0.10 s after the sweep begins, 0.0 deg the wrong way before, fastest 93 deg/s
- run 1: turn, law 1: the body goes the right way 0.07 s after the sweep begins, 0.1 deg the wrong way before, fastest 142 deg/s
- run 1: drive begins, law 1: front to back 2.5 deg in its first second, wheel to 0.12 m/s
- run 2: end (reason 1: it fell (15 deg)): 2.5 s before: roll 2.2 pitch -2.3 wheels 47/56 drive -3; 1.0 s before: roll 2.7 pitch -2.0 wheels 67/40 drive -4; 0.0 s before: roll 2.8 pitch -16.4 wheels 60/38 drive -18
- run 2: wall, driving law 2: came at 0.14 m/s, pitched 93.1 deg, the wheel did not turn back in this second
- run 2: turn, law 0: the body goes the right way never in this second after the sweep begins, 0.2 deg the wrong way before, fastest 21 deg/s
- run 2: wall, driving law 1: came at 0.01 m/s, pitched 4.7 deg, the wheel turned back 0.00 s after the wall was felt
- run 2: drive begins, law 2: front to back 3.0 deg in its first second, wheel to 0.04 m/s
- run 3: end (reason 1: it fell (15 deg)): 2.5 s before: roll 2.6 pitch -0.7 wheels -21/-27 drive -18; 1.0 s before: roll 2.6 pitch -0.7 wheels -27/-29 drive -19; 0.0 s before: roll 3.3 pitch 18.8 wheels -28/12 drive 7
- run 3: drive begins, law 1: front to back 2.2 deg in its first second, wheel to 0.09 m/s
- run 3: turn, law 0: the body goes the right way 0.07 s after the sweep begins, 0.0 deg the wrong way before, fastest 109 deg/s
- run 3: wall, driving law 1: came at 0.27 m/s, pitched 89.1 deg, the wheel turned back 0.06 s after the wall was felt
- run 4: end (reason 1: it fell (15 deg)): 2.5 s before: roll 2.8 pitch -0.1 wheels 22/12 drive 1; 1.0 s before: roll 2.8 pitch -0.3 wheels 18/14 drive -1; 0.0 s before: roll 2.9 pitch -0.4 wheels 17/16 drive 0
- run 4: drive begins, law 1: front to back 2.0 deg in its first second, wheel to 0.09 m/s
- run 4: turn, law 0: the body goes the right way 0.07 s after the sweep begins, 0.1 deg the wrong way before, fastest 70 deg/s
- run 4: wall, driving law 1: came at 0.10 m/s, pitched 3.1 deg, the wheel turned back 0.03 s after the wall was felt
- run 5: end (reason 1: it fell (15 deg)): 2.5 s before: roll 2.9 pitch -0.2 wheels 13/5 drive -1; 1.0 s before: roll 2.8 pitch -0.2 wheels 3/2 drive -1; 0.0 s before: roll 2.6 pitch -0.2 wheels 2/5 drive 0
- run 5: drive begins, law 2: front to back 2.3 deg in its first second, wheel to 0.09 m/s
- run 5: turn, law 0: the body goes the right way 0.09 s after the sweep begins, 0.0 deg the wrong way before, fastest 77 deg/s
- run 6: end (reason 0: a stop that was asked for): 2.5 s before: roll 2.4 pitch -0.5 wheels 31/38 drive 6; 1.0 s before: roll 2.6 pitch -2.4 wheels 37/31 drive 0; 0.0 s before: roll 2.9 pitch -0.9 wheels 38/28 drive -3
- run 6: drive begins, law 1: front to back 1.5 deg in its first second, wheel to 0.11 m/s
- run 6: turn, law 1: the body goes the right way 0.04 s after the sweep begins, 0.0 deg the wrong way before, fastest 115 deg/s
- run 7: end (reason 3: a reaction wheel too fast): 2.5 s before: roll 3.7 pitch -1.1 wheels -24/-44 drive 6; 1.0 s before: roll 2.8 pitch -1.7 wheels -39/-14 drive 9; 0.0 s before: roll 5.4 pitch -3.8 wheels -102/33 drive -9
- run 7: turn, law 1: the body goes the right way 0.04 s after the sweep begins, 0.1 deg the wrong way before, fastest 230 deg/s
- run 7: drive begins, law 1: front to back 2.1 deg in its first second, wheel to 0.13 m/s
- run 8: end (reason 3: a reaction wheel too fast): 2.5 s before: roll 2.7 pitch -2.0 wheels -12/-18 drive 6; 1.0 s before: roll 2.8 pitch -2.4 wheels -5/-14 drive -5; 0.0 s before: roll 2.7 pitch -1.7 wheels -16/-10 drive -2
- run 8: turn, law 1: the body goes the right way 0.06 s after the sweep begins, 0.0 deg the wrong way before, fastest 142 deg/s
- run 8: drive begins, law 1: front to back 3.0 deg in its first second, wheel to 0.13 m/s
