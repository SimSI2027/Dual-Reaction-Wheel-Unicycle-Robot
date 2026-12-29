# F23: the algorithm

Clean-room mode, unattended, the night of 2026-12-28; no robot, nothing flashed; one agent. The owner's order: one algorithm from physics and mathematics in place of
hand-set rules; every claim with a proof others can run. The algorithm itself is in [ALGORITHM.md](../ALGORITHM.md); the proof is `python scripts/verify_algorithm.py`.
**Simulated and flown are kept apart in every line below.**

## The owner's approvals of this order (word for word)

> I APPROVE, write it down as such: the robot may change its own numbers in flight, RAM only, each within 30 % of the computed value, in lab runs, and keeps what won
> until power-off. One new frame may send such numbers, bounded, in lab patterns only. In lab runs falls may be 10 in 100 in simulation. Sacred stay: Space stops it,
> fallen means motors off, the wheel-speed and battery stops exist.

## What counts as good, written down before any fit was looked at (20:55)

1. **Prediction.** On runs the model was not fitted to (every third run of each session of the tight belt is held out, by the run's number: run % 3 == 0), started from
   the same measured state and driven by the recorded commands, its error after 0.2 s and after 0.5 s is smaller than today's model's (the data pack's plant as
   `f20.py` flies it: tight belt, cone tyre) on every axis: roll, pitch, heading, drive wheel, A - B, A + B.
2. **Jagged seconds.** Flown: 2.9.4 9 %, 3.0.0 41 %, 3.1.1 25 % of the standing seconds. The three firmwares, played on the new model, come out in that order
   and near that size.
3. If it cannot by the end of part 1 (3 hours): say so, go on with the best model, and let the robot's lab correct it.

## Log

- 20:48 begun. Read the order, CLAUDE.md, the ledger, ALGORITHM-START, F20, F22, flight 8's log, the clean-room rules, the data pack's model.
- 21:05 **Part 1, the fit** (`python algorithm/fit.py`, 2 minutes; flown data only, every third run held out). Each stage uses what is not the law's own answer:
  - A, free falls after a stop (motors off, half a second in every end box): **pitch 44.0 ± 0.6 /s²** (6 clean falls), **roll 60.4 ± 1.9 /s²** (5). The lead said 49.4 and 68: both are lower.
  - B, run-downs with the driver off: wheel A loses 44 units/s², wheel B 9; the drive wheel coasts down by 80 counts a tick a second (60 to 95).
  - D, the drive from its command: **time constant 80 ms, not 15** (error 1.87 → 0.92 counts a tick), friction 62 counts a tick a second = 489 PWM, the same number as the
    coast-down in B. It predicts 745 PWM to keep rolling at 2.5 counts a tick (flown: 726 to 775). A dead zone and a load by the lean were tried and are out.
  - E, pitch from the recorded drive wheel: c = -4.91 ± 0.35 °/s² per count a tick a second (the 4 known pushes alone: -5.33); the tyre's rolling resistance 45 ± 9 °/s².
  - F, roll from the recorded wheels: 0.737 ± 0.019 °/s² per unit/s² of A - B (the lab's pushes), 0.738 (boxes), 0.63 (falls).
  - G, heading with the tyre as a patch that twists, slides and lets go as it rolls: 0.6 to 0.8 s ahead 3.92 → 2.43°; kz 2.72; the patch slides at 179 °/s² = **66 units of A + B a second**
    (the lead said 100; flown turns cost 94 to 114: the model is 35 % low here, open); camber 2.0°, pull 10 units/s² (flown 8).
  - H, an asked acceleration of the reaction wheels arrives to 0.83 after 15 ms.
- 21:06 **Criterion 1, prediction on runs no fit saw: PASS** (`python algorithm/predict.py`, 170 stretches). Median error after 0.2 s / 0.5 s, today's model → new:
  roll 0.70 / 6.9 → 0.40 / 6.1°; pitch 3.4 / 94 → 1.0 / 8.2°; heading 0.65 / 1.32 → 0.30 / 0.60°; drive 2.0 / 1.7 → 0.66 / 0.69 counts a tick; A - B 4.3 / 6.8 → 0.84 / 1.03; A + B 3.0 / 4.1 → 0.90 / 1.02 units.
  Better on every axis at both times, and in each flight alone (6, 7, 8) except roll after 0.5 s in flight 8 (5.8 for 4.8). **What it does not show**: roll and pitch are
  falling axes (an error grows 28 times in 0.5 s), and "it goes on as it was" beats both models there (0.08 / 0.17° and 0.46 / 1.11°), because a balanced robot stays near
  upright whatever the model. On heading, drive and both wheel sums the new model also beats that.
- 21:12 **Criterion 2, jagged seconds: the order yes, the size NO** (`python algorithm/fly.py jagged --runs 16`; counted alike for flown and simulated by `algorithm/standing.py`).
  Flown 10 / 35 / 20 % (2.9.4 / 3.0.0 / 3.1.1 by this count; 9 / 41 / 25 by jagged.py's); the new model 0 / 4 / 2 %; today's model 37 / 52 / 40 %. Flips a second: flown 1.2 / 3.1 / 1.8,
  new 1.6 / 2.1 / 2.0, today's 2.7 / 4.3 / 3.2. The wheel's rocking (6 to 7 mm a second) and the pitch rate (3 to 6 °/s) fit. Tried: more sticking (no), half the friction
  (1 / 36 / 40 %), a slower driver (0 / 19 / 5 %, but the 200 Hz data fit worse with it: 1.01 for 0.92). The new model is too calm in standing by a factor of about 8 and
  today's too rough by 2 to 4; neither is tuned to this number. **Said as ordered: it cannot; going on with it, both models judge the law, and the lab corrects on the floor.**
- 21:40 **Part 3, the law, and part 5 begun** (`algorithm/law.py`, `algorithm/generate.py`, `firmware/core/control_alg.c`, sets 2 and 3 of the hold; all simulated).
  - Two parts, each an observer with steady gains (Kalman) and optimal feedback (LQR) at 5 ms with the delay inside: front to back (pitch, rate, wheel speed, driver; the observer adds the
    drive's friction and the balance point) and sideways (roll, rate, A - B, its acceleration, with the four ticks of the frame's filter inside; the observer adds the balance point).
    Heading stays with `control_turn.c` in this layer. Fixed point (Q16 states, 64-bit products), every number from `control_alg_gains.h`, which `generate.py` writes.
  - **Tolerances (Bryson's rule), chosen by one criterion: every robot whose numbers are up to 20 % off stays stable with 10 ms more delay than measured.** Pitch 0.5°, rate 6 °/s, speed 4 counts
    a tick, place 150 counts, drive 500 PWM: K = 1563 PWM/°, 208 per °/s, 601 per count a tick, 2.9 per count (3.1.2 has 620, 56, 200, 0.25). Roll 0.5°, 40 °/s, A - B 25, acceleration 300:
    K = 925, 96, -11 (3.1.2: 720, 90, -6). 2,016 robots (2,000 random, the 16 corners): none unstable at +0, +5, +10 ms front to back; sideways likewise. The nominal loop holds 30 ms more.
  - **What had to be learned on the way** (each a test anyone can run with law.py): softer feedback (drive 100 to 300 PWM) loses the weakest corner robot; a fast friction estimate fed forward loses the
    delay margin (the chief of staff's "fast speed loop": confirmed, in the model: jagged 0 % -> 30 to 88 %); so the friction is estimated fast, but fed forward only while a drive is planned, and slowly.
  - **Simulated, 16 robots, new model** (`python algorithm/fly.py sets`): stand and eight quarter turns: pitch rate 4.9 (set 0), 4.2 (set 1), **3.7 (set 2), 3.1 (set 3)** °/s; the wheel rocks 7.4, 6.7,
    **4.0, 3.4** mm a second; the wheel's way in a turn 1.3, 1.1, **0.6, 0.6** cm; no falls. Short drives: all whole but one of set 1.
  - **Simulated on today's model (the data pack's plant), the new sets shake**: its drive answers in 15 ms, the new model's in 80, and feedback computed for 80 is three times too firm for 15.
    Which is right? The 4 known drive pushes of flight 8 (law-free): error of the flown wheel speed over 220 ms 1.49 counts a tick (new), 1.37 (59 ms with a load by the lean), **2.09 (today's)**; the
    200 Hz boxes 0.92 for 1.87; unseen runs 0.66 for 1.97. The data pack's drive was fitted behind the slack belt (the motor alone in its slack); on the tight belt the motor carries the robot.
    **This is the night's gamble, and the firmware does not bet the robot on it**: while the algorithm commands, the old law runs beside it and takes the robot back for a second when the body's rate
    (a quarter second's mean) passes 12 °/s or the lean 6°, three times in a run and it keeps it (note 25). On today's model that guard trips within 2 s and none of 32 robots falls; on the new
    model it does not trip in standing, drives, the sprint or fast curves.
