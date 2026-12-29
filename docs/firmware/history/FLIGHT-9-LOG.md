# Flight 9: log

2026-12-29, 17:18 to 17:42: [its plan](../FLIGHT-9.md). Bench mode, the owner at the robot, one typed sentence for the day.

**The outcome: the algorithm flew for the first time and beat the old law on the real robot. Eight runs with 3.3.0, seven whole, no fall. The eighth was switched off by the app's own 8° rule while the robot was already coming back. Smoother than any flight before: no second of 895 shakes, 3 % of the
standing seconds are jagged (flight 8: 25). The same fourteen orders: 10 done right with set 2 (score 71), all with set 4 (score 100). The owner preferred set 4.**

## The write

3.3.0, 142,088 bytes, SHA-256 `c0e70fc658059b62c7007135ef3b213d60735ab6e262c120d02cd40ce5198ab3`, 114 s, 0 bytes different when read back; confirmed by itself. The way back is 3.1.1. The write tool is locked again.

## Every run

50 readings a second, all black boxes whole. "Home" is the robot's own count. Score: orders done right of 100, in brackets simulated.

| # | Run | On its wheels | Result | Score | Home |
|---|---|---|---|---|---|
| 1 | the lab, the pairs | 223 s | whole; the robot keeps **set 2** | - | 2 cm, 0.0° |
| 2 | orders, set 2 | 92 s | whole; one order never begun, three late | **71** (73) | 3 cm, 0.7° |
| 3 | orders, set 4 | 78 s | whole; handed back once for a second | **100** (95) | 3 cm, 0.4° |
| 4 | to and fro | 103 s | whole; twelve legs of 1.46 m, a push or two in each, 0.51 m/s, 29 s above 0.3 | **100** (99) | 1 cm, 0.2° |
| 5 | hard stops | 8 s | **switched off by the app at 8.7° of lean**, in the first stop from 0.52 m/s | 50 (67) | - |
| 6 | the slalom at speed | 125 s | whole; twelve arcs driven, most 8 to 15° too far | **39** (70) | 3 to 6 cm, 0.7° at most |
| 7 | curves at speed | 120 s | whole; four of four quarter curves | **100** (93) | 3 to 4 cm, 1.1° at most |
| 8 | the eight at speed | 154 s | whole; **six full circles**, 15 to 20 cm, up to 4.9° of lean | **94** (79) | 2 to 5 cm, 1.6° at most |

Battery 25.0 to 24.2 V. The owner ended the day after the eight ("lets work with the data we have for now"), so the second round of the fast ones was not flown.

## Did the algorithm beat the old law?

The lab's eight pairs, points by which the new set was better (the less a slot scores, the better; the old law's mean is 11.5):

| New set | Its pairs | Mean lead | Its slots' mean | How sure (one-sided) |
|---|---|---|---|---|
| **2**, the first algorithm | 1.4, 6.1, 2.9, 10.1 | **5.1** | 7.1 | 96 in 100 |
| 4, the one that answers | 4.8, 9.9, 2.8, −3.9 | 3.4 | 7.3 | 84 in 100: not sure by itself |
| both together | seven of eight pairs better | 4.3 | 7.2 | **98 in 100** |

- **Between 2 and 4 the lab cannot tell** (four pairs each): 2 won by a hair. Jagged standing seconds in the slots: old law 4 of 51, set 2 none of 29, set 4 none of 27.
- **What tells them apart is orders**: set 2 did not move for −62 cm, and waited 4.7, 1.7 and 1.8 s in three others. Set 4 began every order within 0.9 s. Its standing starts reach 0.08 m/s in 0.3 to 0.6 s; to and fro 0.4 s twelve times out of twelve.
- **"Took back"** (the old law had the robot for a second): three times, never two in a run: runs 3 and 8 as it rolled, run 6 in the catch.

## As smooth as before?

| | Flight 6 | Flight 7 | Flight 8 | **Flight 9** |
|---|---|---|---|---|
| Seconds that shake | 2 of 1,547 | 59 of 1,138 | 7 of 802 | **0 of 895** |
| Jagged seconds while it stands ([jagged.py](../../research/data-pack/scripts/jagged.py)) | 51 of 548 (9 %) | 287 of 707 (41 %) | 103 of 420 (25 %) | **9 of 358 (3 %)** |
| The body's rate front to back, deg/s | 2.0 | 3.0 | 2.2 | **1.4** |

## The one run that ended early

Hard stops, first stop: 0.52 m/s forward, then "back". It leaned back to **8.70° at 0.3 s before the end, and was at 5.4° and 0.08 m/s when the app's stop reached it**: it had caught itself. The app's limit of 8° did this, not the robot, and it cost the whole run: the reversals from full speed are not measured.
From now on the app lets every pattern made for the algorithm that always answers lean to 14° ([decision 74](../../development/decisions.md)); the owner, that evening: "less rules to stop us from tilting more". The robot's own 15° stay.

## What a turn costs at speed

Units of A + B for a degree of heading, flown, against the model's price:

| | On the spot | 0.25 to 0.33 m/s | above 0.33 m/s |
|---|---|---|---|
| Flown, to the left / to the right (turns, both sides) | 0.74 / 0.87 (18) | 0.36 / 0.56 (9) | 0.23 / 0.50 (4) |
| Mean of the two sides, so that the steady pull to the left falls out | 0.80 | **0.46** | **0.37** |
| The model | - | 0.76 (at 0.3) | 0.50 (at 0.45) |

**At speed a degree costs about half of what it costs on the spot, and less than the model says**: by a quarter to 40 %. Few turns, so a direction, not a number to build on. Between 0.05 and 0.25 m/s the eleven turns scatter too much to say anything.

**The tight radius was refused**: in the curves 20 and 15 cm were asked, the firmware kept 30 (note 22: it wants a wider circle held first) and drove 44 to 64. In the eight it held 15 to 20 cm at 0.22 to 0.26 m/s.

## Which model is the robot?

Asked of this flight before any number was fitted to it (`python algorithm/flight9.py`): the drive wheel's speed a quarter of a second ahead from its command, counts a tick.

| | All | Standing | Above 0.2 m/s |
|---|---|---|---|
| the model before F23 (drive 15 ms) | 3.12 | 0.80 | 4.34 |
| **F23's model**, without play | **1.80** | 0.71 | 2.46 |
| **F23's model**, with play | **1.80** | 0.69 | 2.46 |
| fitted again with this flight (drive 125 ms) | 1.23 | 0.70 | 1.50 |

- **The robot is F23's model, clearly not the one before.** The pessimist's world, in which set 4 falls as often as set 2, is not this robot.
- **With or without play: this flight cannot tell** (gain 0.001, between −0.003 and 0.004). The earlier flights favour play; at speed it does not matter.
- **At speed the drive answers slower than believed**: 125 ms for 80. The new numbers stand beside the old ones ([params-flight9.json](../../../algorithm/params-flight9.json)); two thirds of this flight are in them. The held-out runs 3 and 6 give the same picture (1.79 and 1.22).
- **Nothing to gain from a new law**: computed from the new numbers its gains move by 1 to 3 %, and it bears robots 20 % off worse (10 of 416 unstable, the law that flies 1 of 416). The law stays. `verify_algorithm.py`: 32 PASS, 0 FAIL, 2 KNOWN FAIL.

## How far may it lean?

SIMULATED on the refitted robot with play, full power, no law: the lean front to back from which it can still be caught.

| Speed | Braking, 0.5 m/s | Braking, 0.27 | Standing | Rolling the way it leans, 0.27 | the same, 0.5 |
|---|---|---|---|---|---|
| the fitted robot | 36° | 31° | 24° | 16° | 8° |
| the weakest of 24, 20 % off | **29°** | 24° | 18° | 11° | 4° |

**One limit for all speeds is the wrong rule.** Braking has far more room than the firmware uses: it plans 45 counts a tick a second, 5° of lean; 90 would be 10.5° and stop it from 0.5 m/s in 0.4 s for 0.8. Rolling fast the way it leans has less than 15°.

## The owner's words

- Which was better, run 2 or run 3: "3"
- After the eight: "lets work with the data we have for now and make algo adjustments as required. less rules to stop us from tiltingmore"
- What was exciting, what was boring, what looked bad: asked, not answered when this was written.

The recording and black boxes: [2026-12-29-a](../../research/data-pack/incoming/2026-12-29-a/README.txt).
