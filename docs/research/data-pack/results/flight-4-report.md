# Flight: what the robot did against the prediction

1 recording(s), 6 run(s), open firmware 2.9.0. Made by `firmware/scripts/flight_report.py`. Predicted: the same figures of simulated robots that play the flight's patterns (`motion.py --flight`). "As predicted": within 30 % of it, or within the small amount that chance alone moves it.

| Run | Seconds | Ended by | Turns / drives | Fast data lost | Black box |
|---|---|---|---|---|---|
| 1 | 275 | the pattern, played to its end | 12 / 0 | 66 of 9719 | 6 of 6 slots |
| 2 | 78 | the pattern, played to its end | 16 / 0 | 0 of 1938 | 6 of 6 slots |
| 3 | 201 | the pattern, played to its end | 12 / 0 | 0 of 5011 | 6 of 6 slots |
| 4 | 81 | the pattern, played to its end | 8 / 0 | 0 of 2029 | 6 of 6 slots |
| 5 | 147 | the pattern, played to its end | 0 / 0 | 0 of 3678 | 6 of 6 slots |
| 6 | 92 | the pattern, played to its end | 16 / 0 | 1 of 2299 | 6 of 6 slots |

Predicted for the patterns, of the simulated robots: **Flight 3: turns** whole 48 of 48; **Flight 3: there and back** whole 48 of 48; **Flight 3: the square** whole 48 of 48; **Flight 3: roam and the wall** whole 46 of 48 (ended early: the drive wheel too fast 100 %).

## Turns (quarter turns; all turns for "arrived")

| Law | | Predicted | Flown | |
|---|---|---|---|---|
| **1 brisk**: seconds | 0.9 | 1.0 | as predicted |
| went the wrong way first, deg | 0.0 | 0.3 | as predicted |
| beyond, deg | 3.1 | 3.8 | as predicted |
| separate sweeps | 1.0 | 1.1 | as predicted |
| arrived within 5 deg | 575 of 576 | 63 of 64 | |
| fastest reaction wheel; the box: right way after | 79 | 82; 0.05 s | |

## Quarter turns by the wheels' room

Clean: it stood within 5 deg of its aim in 2.0 s, in one movement, with less than 4 deg the wrong way. Spent: the mean of A and B on the side the sweep takes them to, when the turn was asked. A turn in whose time "Come home" begins is left out.

| Wheels when the turn was asked | Turns | Clean | Seconds | Wait | Wrong way first, middle (worst) | Beyond | Sweeps |
|---|---|---|---|---|---|---|---|
| room: spent -10 or less | 2 | 2 | 1.0 | 0.30 | 0.2 (0) | 1.9 | 1.00 |
| near rest: -10 to 10 | 22 | 21 | 1.0 | 0.32 | 0.3 (7) | 3.6 | 1.05 |
| spent 10 to 25 | 2 | 2 | 1.1 | 0.28 | 0.1 (0) | 4.2 | 1.00 |
| spent more than 25 | 4 | 1 | 2.4 | 1.30 | 2.4 (4) | 6.1 | 1.00 |
| all | 30 | 26 (87 %) | | | | | |

## Drives (straight, held 6 s or longer)

| Law | | Predicted | Flown | |
|---|---|---|---|---|

## Which law won

- **Turns: 1 brisk** (seconds + half the degrees the wrong way + 2 for each sweep beyond the first: 1 brisk 1.3). A law of which fewer than 3 in 4 turns arrived is not ranked.
- Walls felt: 0.

## Home (what the robot counts; the tape and the video say what is true)

| Run | At its end, m from home | Faces, deg off home's direction | Come home | It then said: mm, deg off | Seconds |
|---|---|---|---|---|---|
| 1 | 0.01 | +1.0 | asked, arrived or gave up | 10, -0.1 | 1 |
| 2 | 0.01 | -1.1 | asked, arrived or gave up | 14, -0.8 | 1 |
| 3 | 0.03 | +0.8 | asked, arrived or gave up | 25, +0.1 | 1 |
| 4 | 0.02 | -0.9 | asked, arrived or gave up | 16, -1.2 | 1 |
| 5 | 0.01 | -0.6 | asked, arrived or gave up | 5, +0.0 | 15 |
| 6 | 0.07 | -0.5 | asked, arrived or gave up | 51, +3.0 | 13 |

Predicted in the owner's room (`room.py`, the simulation's truth, not the robot's count): **Flight 3: turns** whole 48 of 48, 0.01 m from home (worst 0.04), 1.0 deg off (worst 3.3); **Flight 3: there and back** whole 48 of 48, 0.02 m from home (worst 0.11), 1.2 deg off (worst 7.4); **Flight 3: the square** whole 48 of 48, 0.02 m from home (worst 0.42), 0.9 deg off (worst 6.1); **Flight 3: roam and the wall** whole 48 of 48, 0.02 m from home (worst 0.08), 1.1 deg off (worst 8.6).

## Smooth as silk (`silk.py`; each figure the smaller the smoother)

| | Flown | Predicted in the room | Flight 2 |
|---|---|---|---|
| a turn: jolt, deg/s2 (peak) | 355 (975) | 199 (515) | 327 (875) |
| a turn: largest step of a command, PWM, A or B / C | 420 / 384 | 448 / 384 | 588 / 384 |
| a drive's beginning: jolt, deg/s2 (peak) | 262 (704) | 99 (269) | 134 (489) |
| a drive's beginning: largest step of a command, PWM, A or B / C | 336 / 384 | 392 / 384 | 476 / 384 |
| the last 3 s: jolt, deg/s2 (peak) | 112 (356) | 97 (262) | 544 (2927) |
| the last 3 s: largest step of a command, PWM, A or B / C | 70 / 384 | 378 / 384 | 756 / 384 |
| standing: sway, deg | 0.51 | 0.24 | 0.29 |
| standing: the heading wanders, deg in 4 s | 2.2 | 1.8 | 9.0 |
| wait before a turn moves / a drive moves, s | 0.3 / - | 0.9 / 0.7 | 0.3 / 0.7 |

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
