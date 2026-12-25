# Flight 3: log

2026-12-25, morning: [its plan](../FLIGHT-3.md). Bench mode, the owner alone at the robot, one typed sentence for the day. The day's record, with times and the owner's words, is in the owner's private folder.
Figures first, then what they point to; what to do about it is for the next clean-room session. Nothing under `firmware/` is changed.

**The outcome: 2.6.1 is on the robot and stays. 8 starts, 8 taken, 5 whole runs, 11.6 minutes on its wheels. For the first time runs were whole, the flight went on from run to run by itself, and the robot came home (2 and 8 cm by its own count).
But a turn is only clean when the reaction wheels have room for it: with the wheels already spent in the turn's own direction no turn of 15 was clean, soft or brisk. "Come home" once began 11 cm from home and drove 1.3 m past it. Two runs fell after touching a wall.**

## What was done, against the plan

| Step | |
|---|---|
| Before the owner came | quick suite passed (8.5 min); 2.6.1 and 2.5.0 built, both sums as in the ledger; the app's real core against 2.6.1's own code: version, frames, black box and "come home" taken. The day flown twice in the app's window (demo): whole, then with a fall, a lost link, an empty battery and Space in a run |
| 1 Write | **2.6.1 written** over 2.4.0: 111,428 bytes, all read back the same, 105 s, SHA-256 `b98c12c5ad35464bad7720dceabb804e931efb4f4411501c00fa724bcbab2f9c`. It confirmed itself. The way back is 2.4.0. The write tool is locked again |
| 2 Space, lying | twice, the app in front: both sent the stop |
| 3 to 6, the four runs | five starts in 12 minutes, nobody at the PC. Run 1 whole; run 2 fell twice and was skipped; runs 3 and 4 whole |
| Added on the day (the owner's order) | a new pattern in the app, **"brisk after drives"**: three times 3 s forward, two quarter turns to the left, 3 s back, two quarter turns, only along the floor; then home. Three starts, two whole |

**The floor** was not the plan's: a landing 3.65 m long and **1.3 m wide**, banisters and walls, doors at the sides (the plan assumed 2.4 m). A leg of 1 m across it cannot end free. In the four runs it also ran out through open doors, onto a carpet and into a bathroom (the owner).

**The tape was not read**: the owner's order for the end of the day left the two questions out. Every "home" below is the robot's own count; the video can still tell.

Battery 25.0 V at the start, 24.6 V at the end. The link held in all eight runs, 0 fast frames lost of 17,423.

## Every start

Lean: degrees from upright (2.7 / 0.0 as it then stood), sideways / front to back, when the motors came on.

| # | Run | Lean | Fastest wheel in the first 2 s | Heading after 6 s, deg | On its wheels, s | Ended by |
|---|---|---|---|---|---|---|
| 1 | Run 1, turns | 1.0 / -2.5 | 46 | 0 | 88 | whole. Home: 8 cm, 1.7° |
| 2 | Run 2, there and back | 2.5 / -3.2 | 53 | -1 | 89 | **fell 1 s after touching a wall** at 0.14 m/s, on the way home |
| 3 | Run 2 again | 3.5 / 0.5 | 38 | 0 | 40 | **fell right after a wall**, met at up to 0.27 m/s. Skipped after that |
| 4 | Run 3, the square | 6.3 / -4.7 | 102 | +4 | 87 | whole, two drives ended by themselves. Home given up 1.28 m away, after a touch |
| 5 | Run 4, roam and the wall | 1.6 / -5.2 | 55 | 0 | 108 | whole. Home: 2 cm, 0.6° |
| 6 | Brisk after drives, first | 2.5 / 1.4 | 51 | +2 | 119 | whole. **Home given up 1.25 m away** |
| 7 | Brisk after drives, second | -1.1 / -2.9 | 46 | +1 | 61 | reaction wheel A at -108: the app and the firmware both stopped it (reason 3) |
| 8 | The same again | 2.7 / -0.8 | 30 | +5 | 105 | whole. Home given up 12 cm away, 0.3° |

**The heading after the hands let go: 0, 1, 0, 4, 0, 2, 1 and 5°.** On flight 2 it was up to 19° (the plan's first wish).

## The turns: what decides them

A quarter turn is called clean here if it stood within 5° of its aim in 2.0 s, in one movement, with less than 4° the wrong way. The last turn of a run is left out (home begins in it). *Spent* is the mean of A and B in the turn's own
direction when it was asked: + means the wheels already run the way this turn needs, − means they run the other way and have room.

| Wheels when the turn was asked | Turns | Clean | Seconds | Wait | Wrong way first, middle (worst) | Beyond |
|---|---|---|---|---|---|---|
| **Room: spent −10 or less** | 18 | **15** | **1.3** | 0.32 | 0.0 (17) | 2.0 |
| Near rest: −10 to 10 | 14 | 8 | 1.7 | 0.32 | 0.1 (27) | 4.3 |
| Spent 10 to 25 | 10 | **1** | 3.4 | 0.58 | 0.0 (5) | 4.7 |
| **Spent more than 25** | 15 | **0** | **4.4** | 1.33 | 6.4 (24) | 5.0 |

Both laws are in every row. **It is not soft against brisk.** Laid side by side:

| | Turns | Arrived | Seconds, middle | Swings, mean | Wrong way first, middle (worst) | Beyond, middle (worst) | Wait | Fastest wheel at its start | Spent | Clean |
|---|---|---|---|---|---|---|---|---|---|---|
| **Soft**, on the spot, run 1 | 8 | 8 | 1.4 | 1.12 | 0.0 (8) | 4.1 (6) | 0.34 | 28 | −20 | 6 |
| **Brisk**, on the spot, run 1 | 7 | 7 | 1.0 | 1.00 | 0.1 (2) | 2.0 (4) | 0.32 | 30 | −18 | 7 |
| **Soft**, runs 2 to 4, 12 of 14 right after a drive | 14 | 13 | 3.4 | 1.71 | 0.1 (27) | 4.0 (11) | 0.33 | 17 | +3 | 4 |
| the same, no wall in the 12 s before | 11 | 11 | 3.2 | 1.55 | 0.1 (27) | 3.9 (6) | 0.32 | 12 | +1 | 4 |
| **Brisk after drives** | 28 | 25 | 3.3 | 1.29 | 0.2 (24) | 4.7 (10) | 0.72 | 26 | +20 | 7 |
| of these, right after a drive | 15 | 15 | 3.2 | 1.40 | 0.0 (17) | 4.7 (10) | 0.55 | 18 | +11 | 6 |
| of these, **the second of two the same way** | 13 | 10 | 4.2 | 1.15 | 6.4 (24) | 4.8 (10) | 1.25 | 41 | +36 | 1 |

- **Why run 1 looked good**: its turns go left and right in turn, so each leaves the wheels wound the right way for the next. Two turns the same way do not: the first leaves them at 25 to 58 in the direction the second needs.
- 2.6.1 lets the wheels down to 50 after a sweep. For a second turn the same way that is not enough; it then winds back for 1 to 4 s with the body going the wrong way (up to 24°), as the owner saw.
- Brisk is quicker and lands closer where the wheels have room (1.0 s, 2.0° beyond). After a drive the two laws cannot be told apart.
- The owner: "it looked smooth", then "turns still arent perfect". Both are in the table.

## The plan's tables, line by line

| | Predicted (2.6.1) | Flown |
|---|---|---|
| **Whole runs** | 192 of 192 | 3 of 5 starts of the plan's runs, 2 of 3 of the added one. **Worse**; the floor was half as wide, and both falls followed a wall |
| **After the 24 turns of run 1**: direction, place | 1.0° (3.3), 1 cm (4) | 1°, **16 cm** before it went home, 1.7° and 8 cm after: direction **as predicted**, place worse; by its own count |
| Home, run 2 | 2 cm, 1.2° | not flown to its end |
| Home, run 3 | 2 cm, 0.9° | 128 cm, 1.1°. **Worse** |
| Home, run 4, after the wall | 2 cm, 1.1° | 2 cm, 0.6°: **as predicted**; it never met the wall there (2.0 m of the run, 14 s) |
| Turning law 0, soft: wait in run 1; in runs 2 to 4 | 0.21 s; 1.10, 0.68, 1.35 s | 0.34 s; 0.33 s in the middle, 1.3 to 3.4 s in 4 of 14 |
| Soft: seconds, beyond, sweeps | 1.9 s, 4.6°, 1.13 | run 1: 1.4 s, 4.1°, 1.12: **as predicted or better**. Runs 2 to 4: 3.4 s, 4.0°, 1.71: **worse** |
| Turning law 1, brisk | 0.9 s, 3.1° beyond, arrives always | run 1: 1.0 s, 2.0°: **as predicted**. After drives: 3.3 s, 4.7°, 25 of 28: **worse** |
| The dash, 4 s | 0.99 m, 0.27 m/s, within 4°; 1 in 10 ends early | along the floor 1.15 to 1.26 m, 0.27 to 0.29 m/s, within 2°: **better**; in the square 0.5 and 0.8 m. 2 of 13 ended early, both after a wall. The 16 of 3 s: 0.68 m in the middle, none ended early, but the course moved 2 to 20° in them |
| The run that holds its line | 0.77 m in 4 s, within 2° | 14 s: 2.0 m, 0.30 m/s, 4° |
| A hard wall | all stand | 7 touches felt; 5 stood, 2 fell |
| Reaction wheels, fastest | 79 in a turn, 77 in a dash | 81 in a turn, 99 in a drive that met a wall, 102 in the hands at one start; **108 in the turn that ended start 7** |

**Smooth as silk** ([the page](../../research/data-pack/results/flight-3-report.md), all eight runs together; each figure the smaller the smoother)

| | Predicted | The four runs | Brisk after drives | Flight 2 |
|---|---|---|---|---|
| A turn: jolt, °/s² (peak) | 199 (515) | 388 (979) | 512 (1486) | 327 (875) |
| A turn: largest step of a wheel command, PWM | 448 | 518 | 504 | 588 |
| A drive's beginning: jolt (peak) | 99 (269) | 139 (348) | 203 (546) | 134 (489) |
| The last 3 s: jolt (peak) | 97 (262) | 132 (596) | 410 (1057) | 544 (2927) |
| Standing: sway | 0.24° | 0.58° | 0.43° | 0.29° |
| Standing: the heading wanders in 4 s | 1.8° | 3.6° | 4.1° | 9.0° |
| Wait before a drive moves | 0.7 s | 0.9 s | 1.0 s | 0.7 s |

## Why the sway reads 0.58° and not 0.24°

**Most of it is where the tool looks.** `silk.py` leaves out everything from an order to the next order, so the only standing it counts is the 2.4 to 3.7 s between 2 s after the motors came on and the first move: one piece a run, five pieces in all.
On the robot that time still holds the end of the owner's hands and the catch; the simulated hands are gone at the first moment. Measured alike on both, in pieces of 2 s:

| | Robot, the four runs | Robot, brisk | Simulated 2.6.1 |
|---|---|---|---|
| First seconds, from 3 s after the motors came on | 0.35° | 0.31° | **0.19°** |
| Every later stand, from 4 s after an order | 0.34° | 0.31° | **0.31° and 0.29°** |
| It rolls meanwhile, cm/s, later stands | 3.7 | 6.4 | 2.2 and 1.5 |

**So: standing in the middle of a run is as calm as predicted; the first seconds are nearly twice as restless**, a slow lean of 0.3 to 1.5° front to back over 2 s, not a tremble. What is truly worse is the rolling: two to four times faster than the model's.

## Come home

Asked 6 times: arrived twice (2 and 8 cm), given up three times (12 cm, and twice at 1.25 m or more), one fall on the way after a touch.

- **Start 6 is a fault, not bad luck**: asked at 11 cm from home (its own note), direction 14° off. It turned slowly, passed home after 3 s and **went on rolling forward at 0.09 to 0.12 m/s for 14 s to 1.37 m**, its own count of the way rising all the time (−11, 13, 51, 95, 133 cm). Then it gave up. No wall was felt.
- Start 5 shows that it works: from 1.8 m away, after a roam, to 2 cm and 0.6°.
- Start 4: it drove 0.4 m of the 1.3 m towards home, felt a touch, rolled back to where it had been and gave up there.

## The wheel that ran away (start 7)

The turn was asked 4 s after a leg back, and the robot was **still rolling at 0.13 m/s** (10 counts a tick) in all the 1.6 s before the sweep. 0.2 s into the sweep the body tipped sideways, from 2.7 to 6.1° in 0.1 s, the drive wheel went from 11 to −8, and A went to −108 while B went to +40.
A drive wheel that is stopped so fast looks like flight 2's walls, 0.88 m behind its start by its own count; no wall was told. Either it touched something, or a sweep begun while rolling throws the body sideways. The video can tell.

## What this points to, for the clean-room session

1. **Before a turn the wheels must have room in its direction.** Of 32 turns with the wheels at 10 or less in the turn's direction 23 were clean, of 25 with more one. This comes before any other work on turns. After a sweep the wheels should be let down for a second turn the same way, not only to 50; for half a turn the way round that the wheels pay for could be taken.
2. **"Come home" must stop at home**: start 6, with its black box and notes. Then start 4.
3. **No sweep while it still rolls**: start 7; and the rolling itself, 4 to 6 cm/s where the model rolls 2.
4. **The wall**: 2 of 7 touches ended the run, at 0.14 and 0.27 m/s.
5. **The first seconds after the hands**: nearly twice the sway.
6. **`silk.py` must count every stand**, not only the first seconds, and "clean" by the wheels' room belongs in `flight_report.py`. `motion.py` needs the pattern "brisk after drives": it is the first that turns twice the same way after a drive.
7. **The next plan must fit 3.65 by 1.3 m**: only along it. The spot that kept 48 of 48 simulated robots off the walls: the middle, 1.4 m from the end behind it, facing the long side.

## What broke, and what was mended

| | |
|---|---|
| **Enter between two runs ended the flight** (found in the rehearsal): "Fly the day" keeps the keyboard's focus and is "End the flight" by then | mended: on a flight day's Drive page Enter is swallowed, but for text boxes and the checklist |
| The belt's teeth and the warning bands in the wheel drawing ran into solid bands | mended: flat ends for the dashes |
| The last 3 s of a whole run were not fetched | mended: slot 0 is fetched last, 13 s more a run |
| The checklist says "a soft mat with 2 m clear all round" | not true on this floor; the owner decided and ticked it. The wording is the owner's to change |

App: 1,294 C# tests pass.

## The data

`incoming/2026-12-25-a` (the four runs, five starts) and `-b` (brisk after drives, three starts): 11.6 minutes, 25 rows a second, no cable. **All eight black boxes are there and whole, six slots each; none is missing.** The importer finds nothing wrong.
Way and place are counted from the drive wheel and the gyro's heading; where the wheel slipped they are wrong.
