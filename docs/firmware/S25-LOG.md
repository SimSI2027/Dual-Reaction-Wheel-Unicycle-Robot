# S25 log: the model after bench day 6, firmware 2.0.3, bench day 7 ready

Running log of session S25 (2026-12-21), newest entry last. Clean-room mode. No robot, no flashing, no release. The order: close Q57 and bring the project's
rules up to date; fit the model again from the 200 Hz runs of bench day 6 until it shows what the robot did; retune on it and build 2.0.3; write BENCH-DAY-7.
Decisions numbered CD-30 on (CD-29 was S23's last).

## Step 1: housekeeping

- Q57 closed in `firmware/QUESTIONS.md`: calibration within 0.15° is accepted (CoS decision, S24).
- `.claude/CLAUDE.md`, on the owner's order: 2.0.2 is on the robot and stays; its link-loss stop was seen on 21 December (3.0 s); the wheels lean like a roof, A in front, B behind.

## Step 2: the model, findings so far (analysis of the 200 Hz runs, before any firmware change)

1. **The gyro and the accelerometer disagree about the vertical.** While the robot turns, the pitch reading drifts, up in left turns and down in right turns, and the accelerometer
   takes back 0.03 to 0.04 degrees per degree turned. The turn axis stands within about 1 degree of the gyro's vertical; the accelerometer puts it 2.6 to 2.9 degrees to the left. So either
   the accelerometer's sideways zero is about 2 to 2.8 degrees off (its data sheet allows 50 mg, 2.9 degrees) or the gyro has as much cross-axis error; the correction is the same.
   What follows: a false pitch in every turn, the position hold rolls the wheel by thousands of counts, a rolling wheel grips less, and the wrong bias learned lasts 10 to 20 s.
2. **Rolling turns the body**: forward to the right, backward to the left, about -18 deg/s2 for each count a tick. It is the largest single gain of the heading fit (cost -15 %).
   Older runs show the same sign, weaker. Run 3's forward drive is the exception: it turned left.
3. **A twist wanders**: some 15 deg/s2 standing, more when rolling, over 3 to 4 s, on top of a constant one that differs from run to run. In run 3 the last ten seconds had +60 to +90: its creep.
4. **The cable**: the fits do not show a wound-up cable (the twist does not grow against the winding). One that drags irregularly stays possible as a part of 3. The run without a cable decides.
5. **The tyre resists less in a drive than assumed** (about 25 to 30 deg/s2 in the fit; the pattern's distance asks for the lower half, so 8 to 40 is played).

**Built in and compared** (`scripts/turning.py`, `results/turning.md`, `results/pattern-bd6-s25.md`; MODEL.md, "What turns the robot"). With the pattern played as the app does
(the next turn when the last is over, drives of 1.1 s) the simulated 2.0.2 now shows the drive's swing (up to 70 degrees; the robot 28 and 35), the slow right turn (middle 42 s, left 21; the robot 46 and
17), the creep (up to 55; the robot 49) and the rocking front to back after the moves (0.35 for the last minute; the robot 0.36 and 0.70). Two misses: 31 of 80 simulated robots do not finish the
pattern, and in the drive the body rocks 0.48 instead of 0.80. The model is the harder test in the first and the kinder one in the second. The Python plant and its C twin agree (PORT).

`test_pattern.py` changed with it: turns asked for one after the other, 1.1 s drives, the run's length and the time of each turn judged.
