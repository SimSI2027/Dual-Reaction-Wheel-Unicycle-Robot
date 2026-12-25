# The model fitted to flights 1 and 2

*Written by `firmware/scripts/fit_flights.py --write`; do not edit.* Session F10. Flight 1 (2.3.0, the long hard floor) and flight 2 (2.4.0, the owner's room) of 2026-12-24:
14 runs with fast data, 20 minutes on its wheels, and the turns and drives of their black boxes. **Held out: flight 2, run 1, the third try** (`2026-12-24-k`, run 2: 112 s, all four turning
laws, 24 turns): the fit never saw it.

## 1. The tyre, from the recordings alone

The heading foretold 2 s ahead from the wheels' speeds alone, with no firmware in the loop, in every stretch of every run (1945 stretches of the fitted runs and 18 black-box turns and drives; 209 and 3 of the run held out).

| | Before (F7's fit to 2026-12-23) | **Fitted** | What it means |
|---|---|---|---|
| The patch holds, deg/s2 | 202 | **334** | a standing tyre holds 1.7 times as hard before it slides |
| It twists before it slides, deg | 1.98 | **1.00** | stiffer: 334 deg/s2 for a degree (before 102) |
| It lets go within, drive counts of rolling | 384 | **16** | 1.1 mm of rolling on, not 26: **a wheel that creeps one way holds almost nothing** |
| A wheel that only rocks keeps its hold within, counts | - | **35** | 2.4 mm to and fro: new in the model (`dyn.patch`, `patch_rocks`). Fresh rubber comes under the wheel only as it rolls on one way |
| Viscous, 1/s | 0.55 | **0.71** | |
| The body gets, deg/s2 for a unit/s2 of A + B | 2.60 | **3.16** | the wheels turn the body 1.22 times as hard |
| A rolling wheel twists, deg/s2 at speed | 20 | **21** | as flight 1 said (F8) |

All four starts of the fit end at the same tyre: holds 344, twists 1.21, lets go in 20, rocks within 27, kz 3.13; holds 341, twists 1.08, lets go in 17, rocks within 33, kz 3.16; holds 334, twists 1.00, lets go in 16, rocks within 35, kz 3.16; holds 338, twists 1.03, lets go in 16, rocks within 35, kz 3.17.
The steady twist of each fitted run, deg/s2: -16, -2, +20, -4, +12, -1, +1, +13, -2, +1, -12, +5, +6 (the model's robots have one of 0 with a spread of 10).

Error of the heading 2 s ahead, deg, root mean square (the middle error), by what the robot was doing. "Moved": how far the heading really moved in those 2 s.

| | Stretches | Moved | Before | **Fitted** | | Held out: stretches | Moved | Before | **Fitted** |
|---|---|---|---|---|---|---|---|---|---|
| standing | 543 | 3.2 | 2.9 (0.7) | **2.3 (0.8)** | | 61 | 2.8 | 1.9 (0.9) | **2.2 (1.4)** |
| winding | 223 | 6.9 | 7.2 (2.8) | **4.1 (1.6)** | | 18 | 5.9 | 3.6 (3.1) | **1.6 (1.0)** |
| turning | 576 | 63.8 | 19.4 (7.9) | **12.2 (5.6)** | | 126 | 56.1 | 14.1 (7.1) | **8.7 (4.2)** |
| driving | 603 | 9.3 | 2.0 (0.5) | **2.5 (1.4)** | | 4 | 41.4 | 13.2 (0.5) | **8.2 (2.9)** |
| black box: turns, 1.2 s ahead | 10 | 84.1 | 17.9 (17.6) | **17.0 (10.3)** | | 2 | 72.9 | 19.4 (18.9) | **3.3 (3.2)** |
| black box: drives' beginnings, 1.2 s ahead | 1 | 4.6 | 9.1 (9.1) | **5.1 (5.1)** | | 0 | - | - | **-** |

The fitted runs are foretold with their own steady twist, the held-out run with none. **Where it is not better, the same table says so**: standing and driving, the middle error grew (0.9 to 1.4 deg standing in the held-out run): the fitted tyre lets a slowly rolling wheel's heading go a little where the real one kept it. What it is for is the two lines in between: winding and turning.
**One thing was added to the model's form** (`patch_rocks`): without it the fit already found this tyre, but simulated robots then crept twice as far as the real one while their wheels wound (part 2's line: 5.3 deg against 2.4 flown and 1.5 held out), because every count of rocking let the patch go. With it the winding stretches of the held-out run are foretold a quarter better (2.0 to 1.6 deg). Three other forms of letting go (a speed above which no more is let go, two ways; a patch that also creeps with time) were tried on the fitted runs and did not foretell the held-out run better: not taken.

## 2. Flown against model: flight 2's run 1, the firmware that flew

2.4.0's own code on 16 simulated robots, playing the pattern the app played. Flown: the two fitted runs of that pattern, and the one held out.
The same code measures both, **up to the pattern's first drive** (24 turns with four laws: walls ended the flown drives, the simulated floor has none). Middle values; quarter turns.

| | Flown, fitted runs (2) | **Flown, held out** | Model before | **Model fitted** |
|---|---|---|---|---|
| Turning law 2, **kept and soft**: seconds | 1.4 | 1.3 | 1.2 | 1.2 |
| the wrong way first, deg | 0.1 | 0.2 | 0.4 | 0.1 |
| sweeps; arrived within 5 deg | 1.1; 12 of 12 | 1.0; 6 of 6 | 2.3; 86.0 of 96 | 1.2; 96.0 of 96 |
| Turning law 0, kept: seconds | 1.0 | 2.6 | 0.9 | 0.9 |
| the wrong way first, deg | 0.0 | 0.0 | 0.7 | 0.4 |
| sweeps; arrived within 5 deg | 1.6; 12 of 12 | 1.5; 6 of 6 | 2.9; 82.0 of 96 | 3.1; 94.0 of 96 |
| Turning law 1, kept, rolling: seconds | 1.8 | 1.0 | 1.5 | 1.5 |
| the wrong way first, deg | 0.3 | 0.3 | 1.4 | 0.4 |
| sweeps; arrived within 5 deg | 1.6; 11 of 12 | 1.5; 5 of 6 | 4.0; 88.0 of 96 | 2.2; 89.0 of 96 |
| Turning law 3, soft, rolling: seconds | 1.4 | 3.8 | 1.8 | 1.8 |
| the wrong way first, deg | 0.4 | 1.7 | 0.8 | 0.5 |
| sweeps; arrived within 5 deg | 2.0; 10 of 12 | 2.5; 5 of 6 | 3.5; 85.0 of 96 | 2.3; 90.0 of 96 |
| **Standing, nothing wound: the heading moves in 2 s, deg** | 1.0 (9 in 10 under 5.7; 90 stretches) | 0.8 (9 in 10 under 3.0; 65 stretches) | 1.4 (9 in 10 under 5.7; 2633 stretches) | 0.7 (9 in 10 under 5.0; 1385 stretches) |
| **Standing while the wheels wind** (A + B by more than 25 units in 2 s)**: the heading moves, deg** | 2.4 (9 in 10 under 13.2; 49 stretches) | 1.5 (9 in 10 under 11.0; 18 stretches) | 4.5 (9 in 10 under 9.9; 524 stretches) | 2.9 (9 in 10 under 13.0; 370 stretches) |
| units of A + B wound in those 2 s | 44 | 36 | 33 | 41 |
| *Not fitted: the first seconds.* The heading 6 s after the motors came on, from where it was after 0.6 s, deg | 2.3 | 0.8 | 0.4 | 1.0 |
| *The same thing:* the heading wanders in 4 s of standing, deg (`silk.py`: in these runs that is seconds 2 to 4.4 after the motors came on) | 7.9 | 7.3 | 2.3 | 1.0 |
| The drive wheel rocks in those stretches, counts a tick (middle; 9 in 10 under) | 2.4; 4.6 | 1.7; 4.5 | 1.2; 3.8 | 2.2; 4.2 |
| Wait before a turn moves, s | 0.32 | 0.34 | 0.24 | 0.24 |
| Whole runs | walls ended all three | | 16 of 16 | 16 of 16 |

**The twist that wanders** is judged on the fitted runs' heading, standing and in the long drives below, each as a share of what was flown. Standing with nothing wound the fitted runs' heading moved 1.0 deg in 2 s (the held-out run: 0.8); in the long drives 3.6, 1.9, 2.7 deg. The simulated robots, by the size of the wandering twist: **0 deg/s2**: standing 0.7, drives 2.4, 2.1, 8.8, whole runs 16 and 15 of 16 (apart 1.21); **10 deg/s2**: standing 0.6, drives 2.6, 2.8, 6.7, whole runs 13 and 13 of 16 (apart 1.09); **20 deg/s2**: standing 0.7, drives 3.3, 3.1, 9.2, whole runs 15 and 14 of 16 (apart 1.32); **30 deg/s2**: standing 0.8, drives 3.8, 3.2, 10.7, whole runs 14 and 12 of 16 (apart 1.42); **40 deg/s2**: standing 1.0, drives 2.6, 6.4, 16.1, whole runs 13 and 14 of 16 (apart 2.54). Taken: **0** (`motion.WANDER`): the smallest size that is not clearly further off than the nearest (within 0.25; 16 robots tell no closer). **Nothing in the flights asks for a twist that wanders.**

**What the 9.0 deg were.** `silk.py`'s wander (9.0 deg in 4 s over flight 2's seven runs, 2.4 in the model) counts only stretches 2 s away from every move, and in these runs that leaves the seconds just after the start: the hands let go 0.5 to 2.6 s after the motors came on, and the body was turned by the catch and by 2.4.0 winding its wheels at once. Over all seven runs of flight 2 the heading stood 0.1, 0.8, 0.9, 3.8, 8.2, 12.3, 16.3 deg from its first direction after 6 s. **The model has no hands and is not fitted to a start**: its robots are let go at rest. Away from the start the standing robot's heading moves as the table's two bold lines say, and there model and flight agree.

### The drives, again (flight 2's run 2, long drives: a fitted run)

| Driving law | Flown: m in 12 s; heading moved; ended early | Model before | Model fitted |
|---|---|---|---|
| 1 dash | 2.7 m; 3.6 deg; 0 of 4 | 2.7 m; 3.7 deg; 7 of 52 | 2.8 m; 2.4 deg; 9 of 63 |
| 2 run, holds its line | 3.0 m; 1.9 deg; 0 of 4 | 2.7 m; 2.8 deg; 6 of 40 | 2.8 m; 2.1 deg; 1 of 43 |
| 3 run, keeps its speed | 3.0 m; 2.7 deg; 0 of 4 | 2.8 m; 7.9 deg; 2 of 53 | 2.8 m; 8.8 deg; 1 of 51 |

Whole runs of that pattern: before 15 of 16, fitted 15 of 16 (flown: a hand ended it after 255 s, at a wall).

## 3. What the fit changes in what was believed, and what it does not show

- **"The soft turn: flown 1.4 s, the model said 3.1"** was not the model's tyre. The 3.1 s (`figures/flight-2-predictions.json`) are the middle of 989 simulated turns over all four patterns of flight 2, most of them after a drive, when the wheels have to be wound first; the 1.4 s flown are run 1's turns, one after the other, from wheels the turn before had left ready. On that same pattern the model said 1.2 s before the fit and says 1.2 s now (the table above).
- **"It began after 0.3 s and crept 0.1 deg"** is true of those turns, and they began with their wheels already wound: 2.4.0 wound them while the robot stood (84 to 103 units of A + B before a quarter turn), and the heading crept then, not in the turn: the table's line "standing while the wheels wind". **How far a body creeps for a unit wound is what the fit moved most**: the model before let a standing tyre creep 4.5 deg in such a stretch, the fitted one 2 to 3, the robot 2.4 and 1.5.
- **The older flight** (2026-12-23, 2.1.1, another floor; `fit_flight.py`, `results/flight-1223.md`): the fitted robots score 0.47 there and 0.51 against its held-out run. F7's own fit to that flight scored 0.41 and 0.60, and that flight is 0.64 from itself: the new tyre is no worse a model of the older floor.
- **Not fitted, not shown**: a start in the hands (the first seconds, above); a wall and a carpet (the flown drives that walls ended are cut off); other floors than these two; anything front to back and sideways. The drives' heading is foretold no better than before (table 1, and the run that keeps its speed strays 8.8 deg in the model where it flew 2.7). One run was held out, of one pattern, on one floor: it shows that the tyre is not fitted to noise, not that the next floor is like this one.

