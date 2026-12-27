# Flight: what the robot did against the prediction

1 recording(s), 6 run(s), open firmware 2.9.0. Made by `firmware/scripts/flight_report.py`. Nothing was foretold for this flight in the tables' own figures.

| Run | Seconds | Ended by | Turns / drives | Fast data lost | Black box |
|---|---|---|---|---|---|
| 1 | 275 | the pattern, played to its end | 12 / 12 | 66 of 9719 | 6 of 6 slots |
| 2 | 78 | the pattern, played to its end | 16 / 0 | 0 of 1938 | 6 of 6 slots |
| 3 | 201 | the pattern, played to its end | 12 / 12 | 0 of 5011 | 6 of 6 slots |
| 4 | 81 | the pattern, played to its end | 8 / 0 | 0 of 2029 | 6 of 6 slots |
| 5 | 147 | the pattern, played to its end | 0 / 4 | 0 of 3678 | 6 of 6 slots |
| 6 | 92 | the pattern, played to its end | 16 / 0 | 1 of 2299 | 6 of 6 slots |

## Seconds that shake

A second shakes if the drive's command changes its way by 700 or more at least six times in it (25 readings a second).

| Run | creeps (1.5 to 6 counts a tick) | drives | first 6 s | stands | all |
|---|---|---|---|---|---|
| 1 | 19 of 73 | 1 of 49 | 0 of 5 | 39 of 144 | 59 of 271 (22 %) |
| 2 | - | - | 2 of 5 | 0 of 71 | 2 of 76 (3 %) |
| 3 | 10 of 43 | 0 of 50 | 1 of 5 | 8 of 101 | 19 of 199 (10 %) |
| 4 | 1 of 1 | - | 2 of 5 | 1 of 74 | 4 of 80 (5 %) |
| 5 | 8 of 25 | 0 of 72 | 1 of 5 | 8 of 44 | 17 of 146 (12 %) |
| 6 | 8 of 14 | - | 1 of 5 | 32 of 72 | 41 of 91 (45 %) |
| all | 46 of 156 | 1 of 171 | 7 of 30 | 88 of 506 | 142 of 863 (16 %) |

## Turns (quarter turns; all turns for "arrived")

| Law | | Predicted | Flown | |
|---|---|---|---|---|
| **1 brisk**: seconds | - | 1.0 | not foretold |
| went the wrong way first, deg | - | 0.3 | not foretold |
| beyond, deg | - | 3.8 | not foretold |
| separate sweeps | - | 1.1 | not foretold |
| arrived within 5 deg | - of - | 63 of 64 | |
| fastest reaction wheel; the box: right way after | - | 82; 0.05 s | |

## Quarter turns by the wheels' room

Clean: it stood within 5 deg of its aim in 2.0 s, in one movement, with less than 4 deg the wrong way. Spent: the mean of A and B on the side the sweep takes them to, when the turn was asked. A turn in whose time "Come home" begins is left out.

| Wheels when the turn was asked | Turns | Clean | Seconds | Wait | Wrong way first, middle (worst) | Beyond | Sweeps |
|---|---|---|---|---|---|---|---|
| room: spent -10 or less | 2 | 2 | 1.0 | 0.30 | 0.2 (0) | 1.9 | 1.00 |
| near rest: -10 to 10 | 22 | 21 | 1.0 | 0.32 | 0.3 (7) | 3.6 | 1.05 |
| spent 10 to 25 | 2 | 2 | 1.1 | 0.28 | 0.1 (0) | 4.2 | 1.00 |
| spent more than 25 | 4 | 1 | 2.4 | 1.30 | 2.4 (4) | 6.1 | 1.00 |
| all | 30 | 26 (87 %) | | | | | |

## Half and full turns, left and right apart

| Turn | Asked | Within 5 deg at the end | In 2.5 s | In 3 s | Seconds, middle (longest) | Wheels when asked, on the side of the sweep | Fastest wheel | Sweeps |
|---|---|---|---|---|---|---|---|---|
| 180 deg left | 14 | 14 | 10 | 12 | 2.3 (3.7) | -21 | 81 | 1.1 |
| 180 deg right | 14 | 14 | 1 | 2 | 4.5 (8.1) | +13 | 81 | 1.8 |
| 360 deg left | 2 | 2 | 0 | 0 | 8.6 (9.8) | -52 | 81 | 3.5 |
| 360 deg right | 2 | 2 | 0 | 0 | 8.1 (10.4) | -28 | 80 | 2.5 |

## Drives by distance (command 65)

| Law | Asked | Drives | Ended by | Off by, cm, middle (most), by its own count | Seconds until there | Waits before it sets out, s, middle (longest) | Top m/s | Heading moved, deg |
|---|---|---|---|---|---|---|---|---|
| 1 dash | +0.83 m | 12 | there 100 % | +2.6 (5.9) | 14.2 | 3.8 (19.2) | 0.24 | 2.0 |
| 1 dash | +1.66 m | 4 | there 100 % | +1.3 (5.5) | 12.2 | 1.2 (3.2) | 0.26 | 1.3 |
| 2 run, holds its line | +0.83 m | 12 | there 100 % | +2.7 (6.1) | 7.5 | 1.3 (7.6) | 0.24 | 1.1 |

## Which law won

- **Turns: 1 brisk** (seconds + half the degrees the wrong way + 2 for each sweep beyond the first: 1 brisk 1.3). A law of which fewer than 3 in 4 turns arrived is not ranked.
- Walls felt: 0.

## Home (what the robot counts; it sees no floor)

| Run | At its end, m from home | Faces, deg off home's direction | Come home | It then said: mm, deg off | Seconds |
|---|---|---|---|---|---|
| 1 | 0.01 | +1.0 | asked, arrived or gave up | 10, -0.1 | 1 |
| 2 | 0.01 | -1.1 | asked, arrived or gave up | 14, -0.8 | 1 |
| 3 | 0.03 | +0.8 | asked, arrived or gave up | 25, +0.1 | 1 |
| 4 | 0.02 | -0.9 | asked, arrived or gave up | 16, -1.2 | 1 |
| 5 | 0.01 | -0.6 | asked, arrived or gave up | 5, +0.0 | 15 |
| 6 | 0.07 | -0.5 | asked, arrived or gave up | 51, +3.0 | 13 |

## Smooth as silk (`silk.py`; each figure the smaller the smoother)

| | Flown |
|---|---|
| a turn: jolt, deg/s2 (peak) | 355 (975) |
| a turn: largest step of a command, PWM, A or B / C | 420 / 384 |
| a drive's beginning: jolt, deg/s2 (peak) | 262 (704) |
| a drive's beginning: largest step of a command, PWM, A or B / C | 336 / 384 |
| the last 3 s: jolt, deg/s2 (peak) | 112 (356) |
| the last 3 s: largest step of a command, PWM, A or B / C | 70 / 384 |
| standing: sway, deg | 0.53 |
| standing: the heading wanders, deg in 4 s | 4.0 |
| wait before a turn moves / a drive moves, s | 0.3 / 1.0 |

The roughest moments that were no crash and no wall: a turn at 1409.0 s (jolt peak 1613, steps 420 / 384); a start at 1331.1 s (jolt peak 1298, steps 504 / 384); a start at 559.8 s (jolt peak 1213, steps 112 / 384).

## What to change next

- Nothing stands out against the predictions: fly the bolder plan (longer legs, the roam without a cushion).

## The black box, at 200 a second

- run 1: end (reason 0: a stop that was asked for): 2.5 s before: roll 2.5 pitch 0.2 wheels 16/15 drive -1; 1.0 s before: roll 2.5 pitch 0.2 wheels 14/17 drive 0; 0.0 s before: roll 2.6 pitch 0.1 wheels 15/17 drive 1
- run 1: drive begins, law 1: front to back 2.2 deg in its first second, wheel to 0.15 m/s
- run 1: turn, law 1: the body goes the right way 0.05 s after the sweep begins, 0.1 deg the wrong way before, fastest 141 deg/s
- run 2: end (reason 0: a stop that was asked for): 2.5 s before: roll 2.3 pitch -0.7 wheels -13/-18 drive -1; 1.0 s before: roll 2.5 pitch -0.7 wheels -9/-22 drive -1; 0.0 s before: roll 2.5 pitch -0.7 wheels -11/-20 drive 0
- run 2: turn, law 1: the body goes the right way 0.04 s after the sweep begins, 0.0 deg the wrong way before, fastest 139 deg/s
- run 3: end (reason 0: a stop that was asked for): 2.5 s before: roll 2.7 pitch -0.2 wheels 18/14 drive 0; 1.0 s before: roll 2.7 pitch -0.2 wheels 15/16 drive 1; 0.0 s before: roll 2.7 pitch -1.6 wheels 16/16 drive -1
- run 3: drive begins, law 2: front to back 1.9 deg in its first second, wheel to 0.07 m/s
- run 3: turn, law 1: the body goes the right way 0.05 s after the sweep begins, 0.0 deg the wrong way before, fastest 136 deg/s
- run 4: end (reason 0: a stop that was asked for): 2.5 s before: roll 2.7 pitch -0.5 wheels -15/-15 drive 0; 1.0 s before: roll 2.6 pitch -0.6 wheels -18/-14 drive -1; 0.0 s before: roll 2.5 pitch -0.4 wheels -19/-12 drive 1
- run 4: turn, law 1: the body goes the right way 0.05 s after the sweep begins, 0.0 deg the wrong way before, fastest 64 deg/s
- run 5: end (reason 0: a stop that was asked for): 2.5 s before: roll 2.5 pitch -0.2 wheels -14/-17 drive -1; 1.0 s before: roll 2.5 pitch -0.1 wheels -14/-17 drive -1; 0.0 s before: roll 2.6 pitch -0.2 wheels -12/-19 drive 1
- run 5: catch: 0.4 deg sideways and 1.7 deg front to back from where it then stood, wheels to 16
- run 5: drive begins, law 1: front to back 1.9 deg in its first second, wheel to 0.11 m/s
- run 6: end (reason 0: a stop that was asked for): 2.5 s before: roll 2.6 pitch 0.6 wheels -4/-9 drive 1; 1.0 s before: roll 2.7 pitch -0.7 wheels -5/2 drive 3; 0.0 s before: roll 2.7 pitch -1.2 wheels -1/3 drive 5
- run 6: turn, law 1: the body goes the right way 0.06 s after the sweep begins, 0.0 deg the wrong way before, fastest 139 deg/s
- run 6: drive begins, law 1: front to back 2.0 deg in its first second, wheel to 0.05 m/s
