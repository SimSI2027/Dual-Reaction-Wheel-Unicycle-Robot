# The model against the flight of 2026-12-23

Session F7 (2026-12-24), part B: at most two hours, good enough to choose between laws, not more. The flight is `incoming/2026-12-23-a`: open firmware 2.1.1,
no USB cable, a hard and smooth synthetic floor, the data day's pattern played by the app, 50 readings a second over Bluetooth. Every earlier fit was to
runs on a table or with the cable in.

**What the flight says that the model did not** (question Q74 in `firmware/QUESTIONS.md`):

- **Rolling twists the body the other way, and less.** For a metre forward the reaction wheels gain about 140 units of A + B (the middle of 8 drives; 90 to
  220 in six of them), and lose as much rolling back. The model had 412 the other way: that was the USB cable's twist.
- **The floor holds less.** A quarter turn takes 4.9 s, goes 8° the wrong way first and 10° beyond; the fastest wheel is 47, not 71. The law itself learned
  a grip of 0.42 to 0.59 of what it began with (`law/2026-12-23-a.csv`).

**What was fitted**: five numbers of the simulated robots (`firmware/scripts/motion.py`, `flight_robot`), no more: what a metre costs the wheels (105 to 190
units, drawn for each robot), and four factors on the tyre's patch: its hold 0.5, the twist at which it holds that 0.6, the rolling that lets a twist go 6,
what it takes for each deg/s 0.25. First by hand from the flight's turns (0.7, 0.4, 6, 0.25), then one constant at a time and twelve combinations of hold and
reach, each on 16 robots that play the same pattern with 2.1.1's own code. No curved path and no steady twist: those were the cable's.

**Fitted to** runs -01 and -02 (whole patterns, 20 turns and 12 drives). **Held out**: run -03 (13 steps, then a stop by the app). The score is the mean
distance of the simulated robots' middle from the flight's, measure by measure, in units of what each is allowed; run -03 against the other two scores 0.64,
so anything near that is as close as the flight is to itself.

**What it is good for, and not.** Good: which law turns faster, which goes further, how the wheels are used up; all of the flight's measures within what
its own steps differ. Not fitted, and so not to be trusted: how the twist grows with speed (the flight drove at 0.09 m/s only; 2.3.0's laws go to 0.3), what
a wall or a cushion does, the left and right of it (one flight, one sign), anything about a start. The first constants held the twist in the tyre at walking
pace (1 unit a metre instead of 140): with them the long drives looked straighter than they will be. The predictions of FLIGHT-1 are made with the second set.

Measures: a turn's seconds until the firmware calls it over, degrees the wrong way first, degrees beyond, what the wheels keep of A + B 1.5 s after it, the
fastest wheel; a drive's units of A + B a metre, the heading's swing, the wheel's top speed in counts a tick.

<!-- fit_flight.py writes below this line -->

| Measure (the middle) | Flown, runs -01 and -02 (steps) | Flown, run -03, held out | the robots before F7 (bench day 6's floor, the twist of the cable days' sign) | F7's flight robots | Allowed |
|---|---|---|---|---|---|
| 90 took | 4.9 (12) | 5.1 | 4.9 | 4.9 | 0.8 |
| 90 wrong | 8.1 (12) | 7.2 | 15.1 | 5.2 | 3 |
| 90 beyond | 9.6 (12) | 3.9 | 14.8 | 8.7 | 3 |
| 90 kept | -23 (12) | 12 | -2 | 5 | 50 |
| 90 wheel | 47 (12) | 40 | 71 | 37 | 10 |
| 45 took | 3.4 (4) | 3.0 | 3.4 | 3.5 | 0.8 |
| 45 wrong | 2.8 (4) | 3.5 | 13.1 | 4.9 | 2 |
| 45 beyond | 7.1 (4) | 3.9 | 14.5 | 7.1 | 2 |
| 15 took | 2.4 (4) | 2.2 | 2.3 | 2.0 | 0.8 |
| 15 beyond | 4.2 (4) | 2.8 | 9.3 | 4.0 | 1.5 |
| drive per m | 138 (8) | 87 | -412 | 106 | 60 |
| drive swing | 1.7 (12) | 1.6 | 2.5 | 1.8 | 2 |
| drive top | 6.8 (12) | 7.0 | 6.5 | 6.5 | 2 |
| **Score** (1: as far off as the flight's own steps differ) | | 0.64 | **2.23** | **0.41** | |
| against the run held out | | | 2.61 | 0.60 | |

| One constant changed | Score (runs -01, -02) | against -03 | 90 took | 90 wrong | 90 beyond | 90 kept | drive per m | whole runs |
|---|---|---|---|---|---|---|---|---|
| F7's flight robots | 0.41 | 0.60 | 4.9 | 5.2 | 8.7 | 4.9 | 106.3 | 32 of 32 |
| floor x 0.5 | 1.75 | 2.02 | 7.6 | 12.0 | 9.5 | 11.0 | 112.3 | 32 of 32 |
| floor x 2 | 0.73 | 0.79 | 4.5 | 4.5 | 9.3 | 11.1 | -18.7 | 32 of 32 |
| reach x 0.5 | 0.57 | 0.49 | 4.6 | 3.4 | 6.1 | 5.2 | 114.4 | 32 of 32 |
| reach x 2 | 0.84 | 0.94 | 5.9 | 8.6 | 6.3 | 13.0 | 112.6 | 32 of 32 |
| counts x 0.5 | 0.45 | 0.65 | 5.0 | 6.0 | 9.1 | 7.5 | 110.7 | 32 of 32 |
| counts x 2 | 0.47 | 0.58 | 5.0 | 5.1 | 9.0 | 7.8 | 56.4 | 32 of 32 |
| viscous x 0.5 | 0.50 | 0.61 | 5.0 | 5.3 | 8.9 | 9.3 | 69.3 | 32 of 32 |
| viscous x 2 | 0.48 | 0.70 | 5.0 | 6.8 | 10.2 | 26.7 | 61.6 | 32 of 32 |
| per metre x 0.6 | 0.56 | 0.69 | 5.0 | 5.2 | 9.0 | 9.4 | 40.9 | 32 of 32 |
| per metre x 1.5 | 0.44 | 0.68 | 4.8 | 5.4 | 8.5 | 8.2 | 155.8 | 32 of 32 |
| per metre, the other sign | 0.72 | 0.90 | 4.9 | 5.4 | 9.5 | 7.1 | -150.8 | 32 of 32 |

32 simulated robots each, with firmware 2.1.1's own code; `python firmware/scripts/fit_flight.py --write`.
