# Flight 4: log

2026-12-26, afternoon: [its plan](../FLIGHT-4.md). Bench mode, the owner alone at the robot, one typed sentence for the day. The day's record, with times and the owner's words, is in the owner's private folder.
Figures first, then what they point to; what to do about it is for the next clean-room session (F14). Nothing under `firmware/` is changed.

**The outcome: 2.9.0 is on the robot and stays. 6 starts, 6 taken, 6 whole runs, 14.6 minutes on its wheels; no fall, no stop, home every time (1 to 5 cm by its own count). Quarter turns are clean 27 times in 32, the second one the same way 24 times in 28 (flight 3: 1 in 13).
Three things are not good: a shake at 11 to 16 Hz while it stands or creeps (the owner's "jagged movements"), half turns, above all to the right, after which it stands 4 to 18° off its course for up to 20 s, and the catch, which rolls as far as before.**

## What was done, against the plan

| Step | |
|---|---|
| Before the owner came | The app's part built, the quick suite passed (8.8 min), the sum right; the day rehearsed twice in the app's window (demo): clean, then with a fall, a lost link, an empty battery and Space in a run |
| 1 Write | **2.9.0 written** over 2.6.1: 116,732 bytes, all read back the same, 107 s, SHA-256 `15a4dc75a3ac52a4010382fe7a720332257f9f6c7ad2297becd9b7a1f556fb55`. It confirmed itself. The way back is 2.6.1. The write tool is locked again |
| 2 The link test | 60 s at 50 readings a second, lying: 2998 frames, none lost. The first try ended after 20 s: Space was typed with another window in front, while the robot was armed. As agreed that ends the flight; nothing had moved, and it was begun again |
| 3 to 7, the five runs | all whole, one after the other, nobody at the PC |
| 8 Run 2 once more | flown at 24.4 V, whole |
| The tape | **There is none, and the owner is never to be asked for it again.** The app still said "on or off the tape?" on the day; it is out of the app now. Every place below is the robot's own count |

Battery 25.0 V at the start, 24.3 V at the end. "Battery low" was said once, at the start of the sixth run (22.2 V for a moment while the wheels caught it).

## Every start

Lean: degrees from upright (2.7 / 0.0), sideways / front to back, when the motors came on.

| # | Run | Lean | Fastest wheel in the first 2 s | The drive wheel, to and fro in 3 s, counts | Heading after 6 s, deg | On its wheels, s | Home at its end | Fastest wheel |
|---|---|---|---|---|---|---|---|---|
| 1 | 1, out and back | 2.0 / −1.9 | 59 | 714 | 0 | 275 | 1 cm, 0.1° | 82 |
| 2 | 2, turns the same way | 1.0 / −2.1 | 36 | 926 | 0 | 77 | 1 cm, 0.8° | 76 |
| 3 | 3, out and back, fast | 1.2 / 1.9 | 37 | 914 | 0 | 200 | 3 cm, 0.1° | 80 |
| 4 | 4, half and full turns | −0.8 / −3.8 | 40 | 2034 | −1 | 81 | 2 cm, 1.2° | 81 |
| 5 | 5, the wall | 0.3 / −0.7 | 13 | 1510 | 0 | 147 | 0, 0, 1, 1 cm; 0.1° | 66 |
| 6 | 2 once more | 2.3 / −1.3 | 88 | 3492 | **39** | 92 | 5 cm, 3.0° | 88 |

Start 6 stood out: it left the hands turning, 45° round within 2 s, and its first quarter turn stopped 30° short. The rest of that run was rougher too (below).

## Lap by lap

By the robot's own count, against the plan's tables (the simulation's truth: middle, 9 runs in 10). "On its return" is the place where the drive back stopped; "after the lap" is where the next lap began, turned round again.

| Run 1, after lap | On its return, cm | After the lap, cm | Off its direction, ° | Foretold, cm | Foretold, ° |
|---|---|---|---|---|---|
| 1 | 15 | 1 | 0.5 | 2.7, 8.9 | 0.9, 2.2 |
| 2 | 6 | 2 | 3.3 | 2.4, 8.3 | 0.8, 2.6 |
| 3 | 0 | 11 | 1.1 | 3.0, 7.5 | 1.6, 3.8 |
| 4 | 9 | 5 | −0.6 | 2.7, 10 | 2.2, 6.3 |
| 5 | 4 | 2 | −0.6 | 2.8, 41 | 2.0, 4.6 |
| 6 | 1 | 1 | 2.5 | 3.7, 15 | 3.1, 7.8 |

| Run 3, after lap | On its return, cm | After the lap, cm | Off its direction, ° | Foretold, cm | Foretold, ° |
|---|---|---|---|---|---|
| 1 | 3 | 1 | 1.7 | 3.0, 16 | 1.4, 2.5 |
| 2 | 3 | 2 | 0.3 | 3.5, 15 | 1.1, 4.3 |
| 3 | 0 | 2 | 1.3 | 4.0, 39 | 1.2, 3.4 |
| 4 | 19 | 18 | −1.5 | 3.9, 47 | 1.9, 4.7 |
| 5 | 2 | 2 | −1.1 | 4.0, 51 | 2.4, 5.2 |
| 6 | 2 | 3 | 1.2 | 4.4, 35 | 2.2, 5.8 |

**As predicted, but for lap 3 of run 1 (11 cm).** The errors do not add up from lap to lap. Beside its line it was never more than 6 cm (run 1), 2 cm (run 3). **What the count cannot see**: a tyre that slips sideways in a sweep, and the gyro's scale.
The owner saw it go sideways from its start and mostly come back; if that was more than these few centimetres, it is such a slip.

**A drive by distance works**: 24 drives of 83 cm rolled 85.7 cm in the middle (82.6 to 89.1; foretold 1.6 cm too far, flown 2.7) and ended at most 0.7 cm beside their line. The four of 166 cm: 166.2 to 171.5.

**The other runs**: run 2 turned 16 times and stayed within 5 cm and 2.3° each time. Run 4: 8 of 8 half and full turns arrived, a half turn in 3.3 s, a full one in 8.6 s (middle), the longest 10.4 s.
**Run 5 never met a wall**: it drove 1.64 to 1.75 m four times and touched nothing. So nothing is learnt about walls. In all six runs no note tells of a touch.

## The turns

Clean, as on flight 3: within 5° of its aim in 2.0 s, in one movement, with less than 4° the wrong way.

| Quarter turns | Clean | of these the second the same way | Beyond, middle | |
|---|---|---|---|---|
| Run 2 (24.6 V) | **16 of 16** | 14 of 14 | 3.3° | 1.0 s each |
| Run 6, the same again (24.2 V) | 11 of 16 | 10 of 14 | 5.2° | 1.0 to 3.2 s; the first never arrived |
| Foretold | 79 % | | | 1.2 s |

By the wheels' room (the two turns before "come home" left out): room or near rest 23 of 24, spent 10 to 25: 2 of 2, spent more than 25: **1 of 4**.

**Half turns: left and right are not alike.** Time until it faced its new course for good, runs 1 and 3, each after a drive forward:

| | Turns | Within 2.5 s | Middle | Longest |
|---|---|---|---|---|
| To the left | 12 | **8** | **2.3 s** | 10 s |
| To the right | 12 | **0** | **6.2 s** | 25 s |

- Rolling forward winds A + B up, by about 20 to 60 in a leg. A sweep to the left takes A + B down, so it has room; one to the right takes it further up, so it has none. Eleven of the twelve to the right began with the wheels 6 to 35 on the wrong side.
- **A sweep costs more than 2.9.0 plans with: 96 of A + B for a quarter turn on the spot (86 to 102), not 77.** The 77 was flight 3's, with the wheel rolling; its standing ones cost 89. A half turn then needs about 190, and the two wheels have 160 between them. So it stops short with both wheels at 80.
- **Then it waits off its course.** With the wheels full it stands 4 to 18° off for 4 to 20 s until they have slowed, turns the rest and drives. In run 1 it took 84 s of the 275 until the twelve drives were under way (22 s without the waiting). This is what "still goes off course a little" looks like in the data.

## The jagged movements

They are one thing: **a shake of the whole robot front to back at 11 to 16 Hz, driven by the drive wheel.** The drive command flips between forward and back 10 to 25 times a second, by ±600 to ±1900, the wheel goes 1, 7, 1, 7 counts a tick, the pitch swings by about ±0.4°.
`python docs/research/data-pack/scripts/shake.py` measures it alike on all four flights:

| | Seconds that shake: while it creeps | stands | drives | all | Black box, pitch at 9 to 17 Hz while it creeps: gentle law | firm law |
|---|---|---|---|---|---|---|
| Flight 1 (2.3.0) | 5 % | 18 % | 0 % | 12 % | 0.07° | 0.12° |
| Flight 2 (2.4.0) | 10 % | 6 % | 0 % | **5 %** | 0.02° | 0.15° |
| Flight 3 (2.6.1) | 29 % | 25 % | 5 % | 20 % | 0.04° | 0.18° |
| **Flight 4 (2.9.0)** | **29 %** | **17 %** | **1 %** | **16 %** | **0.05°** | **0.36°** |

- **Rolling at speed is smooth** (1 second in 171). It shakes where the wheel stands or creeps at 1.5 to 6 counts a tick: in the first seconds, before and at the end of a drive, while it waits off its course, on the way home.
- **It lives in the firm law.** With the gentle one the same creeping has a seventh of it. The firm law comes on at 20 °/s of tipping, and a shake of 0.36° at 12 Hz tips at 27 °/s: **once it shakes, it can keep the firm law on by itself.** That is arithmetic and fits every slot; it is not proven.
- By run: 59 s of 272, 2 of 77, 19 of 200, 4 of 81, 17 of 147, **41 of 92**. Run 2 and run 6 are the same pattern: 3 % and 45 %. Between them lie 13 minutes, 0.4 V and a rough start; which of these does it is open.
- The model does not have this shake (F13 looked for it at the start only), so no simulation has judged it.

## The plan's six figures

| | Foretold | Flown | |
|---|---|---|---|
| 1 What a turn leaves (`restless.py`) | near nothing | roll **−0.27 %** of the turn (± 0.04), pitch +0.04 %; flights 1 to 3: +3.2, +0.6, +1.7 %. The wheel's place moves 24 counts a turn (flight 3: 212) | **as predicted** |
| 2 Whole runs | 116 of 120 | 6 of 6; no touch in runs 2 and 4 | **as predicted** |
| 3 Run 2's quarter turns clean | 8 in 10 | 27 in 32 | **better** |
| 4 The catch (`--beginning`) | 300 to 400 counts to and fro, wheels about 45 | **1214 counts** (flight 3: 1032), 2763 for 9 in 10; wheels 34 and 38, once 88 | **not as predicted** |
| 5 A quarter sweep (`sweep_cost.py`) | 77 of A + B | **96** (28 sweeps, 86 to 102) | **not as predicted** |
| 6 The start's shake (the start slots of the black boxes, measured as `shake.py` does) | a question | 0.27° in the middle, 0.49° at worst (flight 3: 0.28 and 0.57; flight 2: 0.04 and 0.37) | unchanged since 2.6.1 |

**The jolt** (`jolt_by_frequency.py`), °/s², nothing of it above 20 Hz:

| | Flight 2 | Flight 3 | Flight 4 | Share between 10 and 20 Hz, flights 2, 3, 4 |
|---|---|---|---|---|
| A start | 145 | 440 | 455 | 44, 55, 48 % |
| A drive's beginning | 134 | 171 | **262** | 6, 12, **56 %** |
| A turn | 327 | 424 | **355** | 6, 12, 3 % |
| The last 3 s | | 132 | 112 | -, 57, 66 % |

[The report's page](../../research/data-pack/results/flight-4-report.md) has the rest. Since F15 it has the drives by distance, half turns left and right apart and the seconds that shake; on the day its "Drives" and "Predicted" columns were empty or flight 3's.

## The owner's words

(Spelling mended.)

> it seemed a lot more smoother. still goes off course a little. the turns seem pretty good. but they can be improved. the robot also eventually goes sideways from the start point, but it almost always comes back to start point. look through the data, it will have all this. it's better, but sometimes it does the jagged movements, should be visible in data collected.

All of it is in the data: the course in the waits after half turns, the turns above, the jagged movements in the table. The way sideways is not: the robot counts 6 cm at most.

## What this points to, for F14

1. **The shake.** Put it into the model first (the drive wheel at 11 to 16 Hz, creeping, firm law), then take it out of the law: a firm law that its own shake cannot hold on, or that is softer on a creeping wheel. Flight 2 had a third of it.
2. **Half turns with room**: after a drive forward turn to the left, or wind down first; plan a standing sweep at 96, not 77; and never start a sweep that must end with both wheels full.
3. **No waiting off the course**: if it must wait, then facing its course.
4. **The catch** still rolls 8 cm; the gentler catch did not show on the robot. The one start that left the hands turning made the worst run.
5. **Sideways**: something outside the robot's own count would have to tell; it cannot see a slip.
6. **The tools**: `restless.py`, `sweep_cost.py` and `jolt_by_frequency.py` need flight 4 in their lists; `flight_report.py` needs drives by distance and flight 4's forecast.

## What broke, and what was mended

| | |
|---|---|
| **50 readings a second held for 1.9 minutes of the first run**, then 33 of 231 frames went missing within 4 s. The app went down to 25 by itself and the run went on, as ordered; the rest was flown at 25 | nothing: it worked as built. Why the link gave way is open; lying still it had carried 50 without a loss |
| The app asked for the tape | taken out of the app, its tests and the pages |
| Space typed to the session ended the first try | as agreed: armed, Space stops from any window |

App: 1,295 C# tests pass.

## The data

`incoming/2026-12-26-a`: six runs, 14.6 minutes; **50 rows a second for the minute lying and the first 1.9 minutes of run 1, 25 for the other 12.6 minutes.** Lost: 67 rows, all but one around the change in run 1, and 2.5 s without any while the app changed over (the export cuts run 1 into five pieces there).
**All six black boxes are there and whole, six slots each.** Way and place are counted from the drive wheel and the gyro's heading; where the wheel slipped they are wrong.
