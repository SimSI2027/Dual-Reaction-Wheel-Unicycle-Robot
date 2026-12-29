# Flight 8: log

2026-12-28, 19:06 to 19:39: [its plan](../FLIGHT-8.md). Bench mode, the owner at the robot, one typed sentence for the day. A short log by the owner's order: the analysis is the next session's (clean room, Fable).

**The outcome: 3.1.1 is on the robot and clearly smoother than 3.0.0 was, but not yet as smooth as flight 6 (7 of 802 seconds shake; flight 7: 59 of 1,138; flight 6: 2 of 1,547). The owner: "it seemed awesome". The lab kept set 1, the quiet stand with the hum, a hair before set 0. The sprint reached 0.51 m/s. Curves of 45 and
30 cm and one full circle of 45 cm were driven without a stop. Seven of ten runs whole, three falls, all at 0.4 m/s and more. "Ten spins in a tiny circle" did not happen: it turned once, on the spot.**

## The write

3.1.1, 129,472 bytes, SHA-256 `add14c33caa8ba1d2a6bedb6e00437fdbf639213c6442255bc4b076328b0021d`, 111 s, 0 bytes different when read back; confirmed by itself 63 s after it was written. The way back is 3.0.0. The write tool is locked again.

## Every run

The tension wheel on the belt, page 6 told nothing, 50 readings a second, none of 40,915 rows lost. All black boxes whole. "Home" is the robot's own count.

| # | Run | Battery | On its wheels | Result | Home |
|---|---|---|---|---|---|
| 1 | the lab: which hold | 25.0 V | 218 s | whole; keeps set 1 | 9 cm, 0.1° |
| 2 | the sprint | 24.8 V | 70 s | **swerved by itself in its third leg** (126°, caught), then **fell in the fourth**, askew, most likely at the right-hand wall | - |
| 3 | curves | 24.7 V | 106 s | whole; three curves driven | 5 to 8 cm, 1.1° at most |
| 4 | fast curves | 24.6 V | 63 s | whole, but **no curve**: both turned on the spot | 6 cm, 2.3° at most |
| 5 | circles, tighter and tighter | 24.6 V | 49 s | the circle of 45 cm whole; **fell in the one of 30 cm**, at 0.6 m/s: the drive was at its limit | 3 cm, 0.0° |
| 6 | fast turns on the spot | 24.5 V | 77 s | whole; six of six full turns within 1°, at up to 273 °/s | 2 cm, 0.5° |
| 7 | the slalom | 24.4 V | 42 s | whole, but only its first two bends: then the reaction wheels were spent | 2 cm, 0.2° |
| 8 | the fast eight | 24.4 V | 22 s | **fell 107° into its first circle**, at 0.4 m/s: the left-hand wall (the owner saw it) | - |
| 9 | ten spins in a tiny circle | 24.4 V | 53 s | whole, but **no circle**: one turn on the spot, then 51 cm straight on | 1 cm, 0.3° |
| 10 | the lab: pushes and random orders | 24.3 V | 116 s | whole | 3 cm, 0.8° |
| - | the lab once more | 24.2 V | 3 s | **dropped by the session**: see "The app" | - |

The owner ended the day after run 10 ("thats enough testing for now", 24.2 V at rest). So the second round of the lab and the wild ones again were not flown.

## The lab: seven sets, two slots each (the less, the better)

| Set | | First slot | Second | **Mean** | Jagged seconds while it stood in its slots |
|---|---|---|---|---|---|
| **1** | quiet stand with the hum | 9.4 | 7.0 | **8.2, kept** | 1 of 16 |
| 0 | quiet stand | 7.5 | 9.4 | 8.4 | 1 of 15 |
| 4 | half as firm as 3.0.0 | 9.5 | 9.9 | 9.7 | 4 of 14 |
| 5 | simple | 8.2 | 11.4 | 9.8 | 1 of 18 |
| 6 | simple with the hum | 10.1 | 11.0 | 10.6 | 2 of 14 |
| 3 | 3.0.0 as flown | 8.5 | 13.8 | 11.2 | **9 of 17** |
| 2 | 2.9.4 throughout | 10.5 | 12.1 | 11.3 | 1 of 19 |

- **The owner's pick**, asked after run 1: "lower sets seemed better, buts lets get it fromt he logs". The logs agree: 1 and 0 lead.
- **One round cannot tell 1 from 0**: 0.2 apart, while the same set differs by up to 5.3 from one slot to the other. Sets 0, 3 and 5 scored better early, set 1 late. **Does the same set win again? Not answered**: there was no second round.
- **Set 3 is flight 7's shake, seen again on the same evening**: it is that hold.
- Run 10 scored its six calms, with set 1, at 2.8, 5.9, 4.7, 1.8, 7.0 and 8.2.

## As smooth as flight 6?

By [jagged.py](../../research/data-pack/scripts/jagged.py) and [flight_report.py](../../../firmware/scripts/flight_report.py). In brackets nine in ten under.

| | Flight 6 (2.9.4) | Flight 7 (3.0.0) | Flight 8 (3.1.1) |
|---|---|---|---|
| Seconds that shake | 2 of 1,547 | 59 of 1,138 | **7 of 802** |
| Jagged seconds while it stands | 51 of 548 (9 %) | 287 of 707 (41 %) | **103 of 420 (25 %)** |
| Flips a second | 0 (3) | 2 (9) | 1 (5) |
| The body's rate front to back, deg/s | 2.0 (3.1) | 3.0 (5.4) | 2.2 (4.0) |

**Between the two, by every count.** Checked a second way, because the owner asked for it:

| | Flight 6 | Flight 7 | Flight 8 |
|---|---|---|---|
| Shaking seconds, counted by a second, stricter program | 5 of 895 (0.6 %) | 69 of 1,148 (6 %) | 20 of 810 (2.5 %) |
| Jagged seconds in which it neither rolls nor turns | 34 of 380 (9 %) | 138 of 365 (38 %) | 85 of 345 (25 %); with set 1 alone 68 of 245 (28 %) |

So it is **not only the turns**: it is still jagged as it simply stands, although the most jagged run is the fast turns on the spot (30 of 60). In the lab's own slots set 1 had 1 jagged second of 16; in the runs after it 28 in 100. Why is not worked out.

## Speed, curves, circles, spins

- **The sprint**: the four legs reached 0.42, 0.51, 0.45 and 0.41 m/s (the mean of half a second); the best before was 0.29. Over a whole second 0.47 m/s at most; by the robot's own place, told once a second, 0.43.
- **What was turned while it rolled** (faster than 0.12 m/s; radius, speed and lean are those of the turning):

| Run | Asked | Turned while it rolled | Radius | Speed | Lean, middle (most) | |
|---|---|---|---|---|---|---|
| 3 | 90° at 45 cm | 100° | 49 cm | 0.29 m/s | 1.0° (1.3) | held |
| 3 | 90° at 30 cm | 121° | 30 cm | 0.28 m/s | 1.8° (2.5) | held, 30° too far |
| 3 | 90° at 15 cm | 106° | 29 cm | 0.31 m/s | 1.8° (3.0) | held, twice as wide as asked |
| 5 | **360° at 45 cm** | **369°** | **43 cm** | 0.45 m/s | 3.2° (3.9) | **held: the tightest full circle** |
| 5 | 360° at 30 cm | 50° | 52 cm | 0.53 m/s | 3.6° (5.6) | fell |
| 7 | 45° left, 90° right at 30 cm | 54°, 101° | 43, 38 cm | 0.30, 0.27 m/s | 1.2°, 1.5° (2.1) | held; the next two not (A and B at 60) |
| 8 | 360° at 30 cm | about 107° | 46 cm | 0.45 m/s | 4.2° | fell |
| 4 | 90° at 30 and at 15 cm | 11°, 8° | - | 0.15 m/s | under 1° | **turned on the spot** |
| 9 | ten times 360° at 15 cm | none | - | - | - | **365° on the spot** |

- **Tightest circle the robot took for the next one** (note 22): 30 cm, asked after the whole one of 45. It never came to 20.
- **Why runs 4 and 9 had no curve**: the drive wheel had not set out yet. The arc was ordered 0.3 to 0.8 s after the drive, the wheel stood on for 3.3, 4.3 and 11.3 s, the robot turned on the spot with its reaction wheels and then drove straight on. In runs 3 and 5 it rolled after 0.7 to 1.3 s, before the turn began.
- **The spin**: one full turn right (276 °/s at most) and 365° left, no circle.
- **Two of the sprint's four legs** waited too: 6.3 and 3.9 s.
- **The lean is what physics asks for**, which checks radius and speed: v²/(g r) gives 1.0, 1.5, 1.9 and 2.7° for the first four rows, flown 1.0, 1.8, 1.8 and 3.2°.
- **It turns too far in a curve**: 97, 120 and 106° for 90.

## The three falls (each a run of its own; none was flown again)

1. **Run 2, the sprint, in two parts. The third leg, at 0.42 to 0.48 m/s: it swerved by itself**, with no order and no jolt: from 52.4 s on the heading ran away to the left, faster and faster, 126° in a second, as it leaned 3.5° into it and its wheels went to 90 and -92.
   It caught itself, 0.9 m ahead. Before it the two wheels together stood at 100. Its course was now askew, so the half turn sent the fourth leg to the right front, and there, at 0.45 m/s, about 1.3 m ahead and half a metre to the right, it was knocked 4.7° sideways and 16° round in 0.08 s:
   **most likely the right-hand wall** (begun in the middle of the landing it has 56 cm there). **The swerve is the thing to mend.** Legs 1 and 2 went straight, to 0.51 m/s.
2. **Run 5, the second circle, at 0.53 to 0.63 m/s**: the drive's command stood at its limit (6,048 PWM) while the body leaned forward from 3 to 13° in 0.4 s. **Nothing left to catch it with**: it went faster than the 0.5 m/s it plans.
3. **Run 8, 110° into the circle at 0.4 m/s**: a jolt of 5° front to back, then 10° sideways and 20° of heading back in 0.15 s, about 1.0 m ahead and more than half a metre to the left; note 2. The circle came out at 46 cm where 30 was asked, begun 31 cm to the left. **The wall**: "the one left turn crashed into the wall because there was not enough space" (the owner).

## Where to start (the owner's rule from now on)

He normally starts it in the middle of the landing; **a run that needs more room on the left begins at the back right, against the right-hand wall, and he wants to be told so before that run.** The plan said it once, at the start; that was not enough. The room each run took, from its start, in cm (the
robot's own count; its body is 9 cm more to each side, and the middle of the landing has 65 cm to each wall):

| Run | Ahead | Left | Right | Begin |
|---|---|---|---|---|
| 1, 10: the labs | 4, 12 | 28, 2 | 15, 27 | middle |
| 2: the sprint | 157 | 15 | 49 (askew) | middle |
| 3: curves | 91 | **81** | 7 | **back right** |
| 4: fast curves | 2 | 48 (would be more with a curve) | 13 | **back right** |
| 5: circles | 160 | **74** | 8 | **back right** |
| 6, 9: fast turns, spins | 15, 67 | 6 | 6 | middle; spins as a circle: back right |
| 7: the slalom | 165 | 44 | 0 | **back right** |
| 8: the fast eight | 91 | **72**, and it needed more | 2 | **back right** |

The app does not say it yet: "Next: ..." needs the place behind it, for the runs of flight 9.

## The app

- **"End the flight" did not take the session's click**, the app armed for the lab once more, and the owner stood the robot up. The session's emergency stop then came 3.3 s into that run and **dropped the robot**. Not the firmware's fall. Next time: the emergency stop first.
- The owner's additions of the day were built in before the sentence ([decision 69](../../development/decisions.md)); the lab once more began by itself above 23.6 V.
- The rehearsal on the screen ended in run 7 by a Space at the PC, as on flight 7. The day passes in the tests.

## The owner's words

- After run 1, which set looked best: "lower sets seemed better, buts lets get it fromt he logs"
- After run 10: "thats enough testing for now"
- What was exciting, what was boring, what looked bad: "it seemed awesome, but double and tripple check witht he data. the one left turn crashed intot he wall because there was not enough space. going forwards, i will can put it against the right hand side wall, so the long wide
  turn has space. i normally put it in the center of the landing, but for certaint hings, you can tell me that the robot must have more space on the left side, so start it back right. somethign like this, figure it out. the speed runs were
  awesome also. the spins were inpressive."

The recording and black boxes: [2026-12-28-c](../../research/data-pack/incoming/2026-12-28-c/README.txt). The recording of the write holds no run and is not in it.
