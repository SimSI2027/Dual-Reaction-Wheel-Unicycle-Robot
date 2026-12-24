# Flight: what the robot did against the prediction

> **Read with care: this page was made for flight 2 (2.4.0) by a script that still knows flight 1's laws (2.3.0).** Its law names, its "Predicted" columns, its "better / worse" and the paragraph "What to change next"
> belong to 2.3.0. The **numbers** of the laws are right: in 2.4.0 the turning laws are 0 kept, 1 kept on a rolling tyre, 2 kept and soft, 3 soft on a rolling tyre; the driving laws 0 walk, 1 dash, 2 run that holds its line,
> 3 run that keeps its speed. Flown against 2.4.0's own predictions: [flight 2's log](../../../firmware/history/FLIGHT-2-LOG.md).

4 recording(s), 7 run(s). Made by `firmware/scripts/flight_report.py`. Predicted: the same figures of simulated robots that play the flight's patterns (`motion.py --flight`). "As predicted": within 30 % of it, or within the small amount that chance alone moves it.

| Run | Seconds | Ended by | Turns / drives | Fast data lost | Black box |
|---|---|---|---|---|---|
| 1 | 94 | the app: leaning too far; the robot: the drive wheel too fast | 24 / 1 | 7 of 2338 | 6 of 6 slots |
| 2 | 152 | the app: leaning too far; the robot: a reaction wheel too fast | 24 / 3 | 60 of 3735 | 6 of 6 slots |
| 3 | 255 | the app: leaning too far; the robot: the drive wheel too fast | 10 / 12 | 0 of 6362 | 6 of 6 slots |
| 4 | 18 | the app: leaning too far; the robot: it fell (15 deg) | 0 / 2 | 0 of 459 | 6 of 6 slots |
| 5 | 37 | the app: leaning too far | 2 / 3 | 0 of 916 | 6 of 6 slots |
| 6 | 91 | the app: leaning too far | 7 / 8 | 0 of 2265 | 6 of 6 slots |
| 7 | 112 | the app: leaning too far; the robot: it fell (15 deg) | 24 / 1 | 14 of 2768 | 6 of 6 slots |

Predicted for the patterns, of the simulated robots: **Flight: turns** whole 96 of 96; **Flight: drives** whole 92 of 96 (ended early: a reaction wheel too fast 25 %, it fell (15 deg) 25 %, the drive wheel too fast 50 %); **Flight: curves** whole 94 of 96 (ended early: it fell (15 deg) 50 %, the drive wheel too fast 50 %); **Flight: roam** whole 96 of 96; **Flight: roam, fast** whole 81 of 96 (ended early: a reaction wheel too fast 7 %, it fell (15 deg) 7 %, the drive wheel too fast 87 %).

## Turns (quarter turns; all turns for "arrived")

| Law | | Predicted | Flown | |
|---|---|---|---|---|
| **0 wound up**: seconds | 4.6 | 1.7 | better |
| went the wrong way first, deg | 5.6 | 0.1 | better |
| beyond, deg | 11.7 | 1.1 | better |
| separate sweeps | 2.3 | 1.6 | better |
| arrived within 5 deg | 573.0 of 576 | 35 of 37 | |
| fastest reaction wheel; the box: right way after | 76 | 78; 0.05 s | |
| **1 at once**: seconds | 3.4 | 1.5 | better |
| went the wrong way first, deg | 0.2 | 0.3 | as predicted |
| beyond, deg | 14.5 | 0.9 | better |
| separate sweeps | 2.4 | 1.6 | better |
| arrived within 5 deg | 1644.0 of 1688 | 16 of 18 | |
| fastest reaction wheel; the box: right way after | 83 | 78; 0.04 s | |
| **2 rolling**: seconds | 4.3 | 1.4 | better |
| went the wrong way first, deg | 0.3 | 0.1 | as predicted |
| beyond, deg | 13.5 | 1.1 | better |
| separate sweeps | 2.4 | 1.1 | better |
| arrived within 5 deg | 570.0 of 576 | 18 of 18 | |
| fastest reaction wheel; the box: right way after | 93 | 76; 0.09 s | |
| **3 kept**: seconds | 0.9 | 1.9 | as predicted |
| went the wrong way first, deg | 0.2 | 0.6 | as predicted |
| beyond, deg | 1.9 | 1.2 | as predicted |
| separate sweeps | 1.3 | 2.2 | worse |
| arrived within 5 deg | 6083.0 of 6454 | 15 of 18 | |
| fastest reaction wheel; the box: right way after | 83 | 79; 0.10 s | |

## Drives (straight, held 6 s or longer)

| Law | | Predicted | Flown | |
|---|---|---|---|---|
| **1 stride**: metres | 1.4 | 2.6 | better |
| top speed, m/s x 10 | 2.2 | 3.1 | better |
| heading moved, deg | 5.7 | 5.2 | as predicted |
| ended by | a wall 2 %, the stick 56 %, wheels used up 42 % | a wall 20 %, the stick 80 % | |
| **2 run, holds its line**: metres | 1.8 | 2.7 | better |
| top speed, m/s x 10 | 2.9 | 3.2 | as predicted |
| heading moved, deg | 12.4 | 2.5 | better |
| ended by | a wall 1 %, the stick 26 %, wheels used up 73 % | the stick 100 % | |
| **3 run, keeps its speed**: metres | 2.1 | 3.0 | better |
| top speed, m/s x 10 | 3.0 | 3.1 | as predicted |
| heading moved, deg | 79.4 | 2.7 | better |
| ended by | a wall 18 %, the stick 82 % | the stick 100 % | |

## Curves

| Law | Metres (predicted) | Turned, deg (predicted) | Top m/s |
|---|---|---|---|
| 1 stride, forward left | 0.05 (0.83) | -3 (61) | 0.05 |
| 1 stride, forward right | 0.75 (0.21) | -89 (-22) | 0.22 |

## Which law won

- **Turns: 2 rolling** (seconds + half the degrees the wrong way + 2 for each sweep beyond the first: 0 wound up 3.0, 1 at once 2.8, 2 rolling 1.6, 3 kept 4.5). A law of which fewer than 3 in 4 turns arrived is not ranked.
- **Drives: 3 run, keeps its speed**: 2.97 m at up to 0.31 m/s with the heading moving 3 deg.
- Walls felt: 2.

## What to change next

- Turns: the kept turn (3) was predicted to win by far (0.9 s) and did not: read its turns in the box first. Does the heading stay once it has arrived, with the wheels turning on?
- Turns: rolling frees the tyre on this floor: make law 2 the one after power-on, and try a longer roll.
- A run was ended by SF-5 or SF-21 (the drive wheel). At a wall: the bounce off it, predicted for 6 roams in 96 at 0.3 m/s; feel the wall earlier (BUMP_BEHIND, 4 cm), or meet it slower. In a free drive: lower the runs' plan from 21.5, or decide Q72.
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
