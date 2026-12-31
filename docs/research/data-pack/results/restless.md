# Why the standing robot is restless, and what the model was missing

*Session F12 (2026-12-25), flight 4 added on 2026-12-26 (F15). Written by hand from `firmware/scripts/restless.py`, `turn_room.py --against` and `silk.py`; no robot.
The run held out is flight 3's last start (`2026-12-25-b`, third run): named before the model was changed, nothing fitted to it.*

## The idea, and what the data says

The idea was: the real robot never stands still, the model hides it (sway 0.54 flown, 0.20 simulated), and a wheel that rocks loses its hold on the
floor. **Partly right.**

- **Where the 0.54 comes from.** `silk.py` takes as a stand everything 2 s away from a move. Most of that is the two to four seconds after the
  motors came on, with the hands still near the robot. Mid-run stands (from 0.5 s after a move to the next order, not the first 3 s) measured alike
  on both sides: sway 0.37° in flight 3, 0.26° over all flights, **0.17° in the model as it was**. So the model did hide restlessness, about half of it.
- **The slow swing** (the chief of staff's look: 40 to 50 % of the movement under 0.6 Hz). Confirmed in size for flights 2 and 3 (43 and 53 % of the
  pitch's power in 4 s pieces; flight 1: 19 %; the model: 10 %, its movement is the stand's own 2 Hz). **But it is not a swing**: it is a lean and
  a crawl one way. Of the flown later stands 26 % roll one way faster than a count a tick (the model: 3 %). Stands that are calm are as calm
  as the model's (the wheel's speed 0.77 counts a tick flown, 1.16 simulated).
- **Ruled out**: a sloping floor (the lean does not go with the heading); the stand's loop itself (the calm stands); the hold on its place against
  the pitch trim as the cause (some crawls are the firmware's own step back to its place: an effect, see below).

## What was missing: after every turn the robot believes a roll that is not there

In the calm half seconds after turns, what is left of the turn (the heading's changes, fading with the accelerometer's pull: 1.25 s for roll, 5 s
for pitch) explains the believed roll, the reaction wheels' difference and where the drive wheel goes:

| | believed roll, % of the turn | A − B, % | pitch, % | a quarter turn moves the wheel, counts | roll shift, ° | A − B shift |
|---|---|---|---|---|---|---|
| flight 1 (2.3.0) | +3.21 ± 0.19 | +150 | +0.09 | 374 | +0.44 ± 0.06 | +38.2 |
| flight 2 (2.4.0) | +0.60 ± 0.16 | +29 | +0.63 | 279 | +0.30 ± 0.06 | +26.2 |
| flight 3 (2.6.1) | +1.69 ± 0.23 | +80 | +0.28 | 212 | +0.17 ± 0.06 | +22.0 |
| the model until F12 (2.6.1) | −0.06 | −7 | +0.01 | 47 | −0.02 | +1.6 |
| **flight 4 (2.9.0)** | **−0.27 ± 0.04** | **−3 ± 2** | **+0.04** | **24** | **+0.01 ± 0.03** | **+3.9** |
| **the better model** (2.6.1) | +1.51 | +77 | +0.47 | 179 to 250 | +0.15 | +23.1 |
| held-out run (15 half seconds) | −0.17 ± 0.97 | +61 ± 22 | +0.11 ± 0.26 | | | |

**On flight 4 it is gone** (442 calm half seconds, 31 quarter turns asked standing): 2.8.0's correction, which 2.9.0 has with the learned upright, works on the
robot. A quarter turn used to move the drive wheel by 212 to 374 counts; now by 24.

The ratio of A − B to the roll is 47 in flights 1 to 3 and 46.5 in the model with the term: the same mechanism. **The sensor's two halves do not
fit as `board_config.h` says** (bench day 6 measured that misfit as 2.2° and −0.5°, [turning.md](turning.md); 2.0.3 corrects it). What is left of it
makes the filter's upright go round with every turn while the accelerometer pulls it back: after a quarter turn the firmware believes about 1° of
roll and 0.6° of pitch that are not there, drives the reaction wheels apart on it, leans, rolls 3 to 5 cm off its place and comes back. The size
is another one on each day (in the model's terms about 1.6, 0.5 and 1.2 % of a turn): the accelerometer's zero moves with its temperature.

In the model it is one term (`world.FLOWN`; `plant_port.c`: `cross_roll`, `cross_pitch`): the gyro's axes are turned a little against the
accelerometer's, so that it reads 1.2 % of a turn about its z axis about x as well, and −0.7 % about y (fitted on a grid to flight 3 without the
held-out run, `restless.py --fit`). Each simulated flight robot (`motion.flight_robot`) has 0.35 to 1.5 times the first and 0.3 to 1.7 times the
second, as the three days differ; the acceptance tests' robots keep a sensor that fits its board file. The held-out run is too short to judge alone:
its wheels ran apart by +61 ± 22 % of the turn; the better model says +77, the old one −7.

## Does the better model foretell what the old one got wrong? (2.6.1, flight 3's runs on the landing)

Every simulated robot here has flight 3's size of the misfit, as the flown column is flight 3.

| | flown | the model until F12 | the better model |
|---|---|---|---|
| stands in mid-run: sway, ° | 0.37 | 0.17 | 0.36 |
| the wheel rocks, counts a tick | 2.1 | 1.2 | 1.4 |
| the wheel's travel in a stand, counts | 516 | 89 | 215 |
| the heading wanders, ° | 2.7 | 1.1 | 1.5 |
| clean turns, all | 41 % | 43 % | 37 % |
| ... right after a drive | 36 % | 30 % | 26 % |
| ... the second of two the same way | 7 % (n = 15) | 25 % | 20 % |
| ... after a turn the other way | 86 % | 92 % | 79 % |
| a turn after a drive takes, s | 3.2 | 2.7 | 2.8 |
| the second the same way takes, s | 4.2 | 2.2 | 2.6 |
| a turn's jolt, °/s² | 424 (388 and 512 on the two days) | 302 | 340 |
| a start's jolt | 440 | 161 | 161 |

**Yes for the stand, a little for the rest.** Sway is foretold; rocking, travel and wander come half of the way. Second turns the same way, the
long bad turns and the jolt move towards the flown figures and stay short of them. What is still missing, by the data:

- **A wheel that rolls loses more of its hold than the model's.** The heading's creep for a unit of A + B, by the drive wheel's speed (0 to 1, 1 to
  2.5, 2.5 to 5 counts a tick): flight 3: 0.039, 0.182, 0.103; the better model: 0.057, 0.083, 0.127. At a slow roll the real tyre lets go about twice
  as much. One flown bad second turn in full (`2026-12-25-b`, run 1, 39 s): the sweep lands, then the firmware steps back 8 cm to its place while the
  wheels are let down, and the heading slips 5.6°. The owner's idea in its right form: **a wheel that rolls (not one that rocks) loses its
  hold while the wheels are let down.** Not refitted: the bins hold 30 s each.
- **The start**: the hands are not in the model (440 against 161).

With the sizes spread as the three days differ (the flight robots as they now are, 24 of them): sway in mid-run stands 0.23° with 2.6.1 and
0.29° with 2.7.0 (flown over all three flights: 0.26°), rocking 1.3 (flown 2.1): **the model's sway is the robot's; its drive wheel still rocks
less than the real one.**

## Flight 4 beside it (2.9.0; nothing fitted to it)

- **What a turn leaves is nothing any more** (the table above).
- **Of its stands little can be said**: the pattern stands for 2 s between its moves, so only one piece of 4 s is left (sway 0.85°, the wheel goes 1,546
  counts: the robot was still creeping after a drive). The mean over flights 1 to 3 above stays without it. That it *shakes* while it stands is
  another measure, in seconds and not in pieces: `scripts/shake.py`, 142 of 863 s ([the flight's report](flight-4-report.md)).
- **The heading's creep** for a unit of A + B: 0.029 at 0 to 1 count a tick (184 s), 0.062 at 1 to 2.5 (32 s), nothing above (−0.011 and −0.004). At a slow
  roll it is a third of flight 3's 0.182: that figure came from 30 s, and part of it was the misfit's own turning.

## What a firmware can do with it

A candidate, 2.8.0, was written and tested; [F12's log](../../../firmware/history/F12-LOG.md) has what it does, the decision by the owner's rule and its figures
beside 2.6.1 and 2.7.0. 2.9.0, which flew on flight 4, contains it.
