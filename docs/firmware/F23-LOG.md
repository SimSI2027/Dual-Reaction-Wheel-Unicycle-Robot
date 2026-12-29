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
    a tick, place 150 counts, drive 300 PWM: K = 1071 PWM/°, 146 per °/s, 434 per count a tick, 1.8 per count (3.1.2 has 620, 56, 200, 0.25). Roll 0.5°, 40 °/s, A - B 25, acceleration 300:
    K = 925, 96, -11 (3.1.2: 720, 90, -6). 2,016 robots (2,000 random, the 16 corners): none unstable at +0, +5, +10 ms standing and sideways; driving (friction fed forward in full) none at
    +0 and +5 ms, 1 at +10 ms. The nominal loop bears 35 ms more standing, 20 ms driving, 25 ms sideways. Gain margins 0.18 to 3.9 (front to back), 0.27 to 2.6 (sideways).
    (First 500 PWM was tried: firmer, K = 1563; it shook more on the model before. 150 and 100 PWM wander in turns: 6.5 and 13 cm. 300 is the centre.)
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
- 21:42 **The lab in pairs** (`control_lab.c`; simulated). `67 00 03`: eight pairs, each one slot of set 1 (the old law, what 3.1.2 stands with) and one of the algorithm (sets 2 and 3 in turn), the
  new one first in pairs 1, 4, 5, 8. A new set is dropped when the old law had to take the robot back from it, or after two pairs if worse by 3 points in the mean; its pairs go to the other. Note 26
  tells each pair's lead, note 19 the winner, **note 27 how sure: the mean lead and the lead over its own scatter** (the pairs' own, at least 1.35 points: half of 1.9 x root 2, so 8 pairs cannot claim
  more than the slot's known scatter allows). `67 00 01`: the tuning: each of the winner's numbers 15 % larger against as it is (as it is, larger, larger, as it is), kept if better by 1 point, else
  15 % smaller the same way; all within 30 % (note 28). **Frame `79 78 68 NN VV`** sets one such number (0 firm, 1 hold, 2 side, 3 hum; 70 to 130 per cent), RAM only, standing or motors off.
  - New model, 16 robots: the duel kept set 3 in 14, set 2 in 1, set 1 in 1; the lead 0.5 to 3.4 points, 0.7 to 5.0 times its scatter; runs of 217 to 273 s; no fall. The tuning kept a change in
    7 of 16 (firm 115 % four times, hold or side 85 %); no fall.
  - Model before, 16 robots: the algorithm is dropped in the first pair in 13 (the guard), after two or three pairs in 3; set 1 stays in all 16; runs of 38 to 107 s; no fall.
- 21:44 **Rank** (`law.steerable`, Hautus's test; the first try, a plain controllability matrix, was numerically worthless and is gone). Front to back and sideways alone: nothing lost. Sideways and
  round together with a linear tyre at a constant speed: **one direction lost at eigenvalue 0 (8 of 9 with the wheels' lag, 5 of 6 without): the chief of staff's lead is right.** By hand and by
  the test, to 5e-13: `turn rate + kz (A + B) + [k (1 - v2/(g r)) + dz] heading - (k v / (r w2r)) (roll rate - kr (A - B))` never changes, k = kp lr / |v|. So a degree of heading costs
  [k (1 - v2/gr) + dz] / kz units of A + B: 1.96 at 0.1 m/s, 0.76 at 0.3, 0.50 at 0.45, 0.37 at 0.57 (the model's numbers).
- 21:56 **Host tests**: all pass after the tests of the sets, the lab and frame 68 were rewritten for 3.2.0 (test_control 290,071 checks, test_commands 1,310).
- 22:00 **The proof script** (`scripts/verify_algorithm.py --quick`, 17 s): 10 PASS. It found one thing on its first run: the C code's shifts rounded down, tick after tick, and the estimated
  balance point crept (0.002° sideways: 2 units/s2). Now every shift rounds to the nearest; C and mathematics agree to 0.7 PWM and 0.3 units/s2 over 20,000 ticks.
- 22:12 **Time of a step** (emulated chip, `budget.py`). **3.1.2 as it flew was over the limit and nobody knew**: the ledger's 2.13 ms was of an older version; 3.1.2 measured tonight: balancing
  2.16 ms, the longest tick of a turn 2.68 ms, a burst of commands 2.47 ms. With the algorithm beside the old law: +0.11 ms. Then: conversions between float and fixed point by the float's own
  bits (no soft-float multiplication), and **a word-wise memcpy and memset for the firmware** (`hal/stm32f1/mem.c`, host test `test_mem`; the bootloader keeps its own, byte for byte): the black box
  copied 1,600 bytes byte by byte in the tick that keeps a moment (13,700 instructions). Now: balancing 2.18 ms, burst 2.27, fast data 2.43, turn with fast data 2.33, longest tick of a turn
  2.62 ms. Then the search for a sweep's top rate no longer repeats its pace and its whole cost (`control_turn.c`, the same arithmetic, bit for bit): **longest tick of a turn 2.49 ms (89,743
  instructions), every case within 2.5 ms**: idle 1.06, balancing 2.18, burst 2.27, fast data 2.43, turn with fast data 2.31. Firmware 99,664 bytes of 112,128.
- 22:14 **What a turn costs, flown** (1 s windows of the fast rows, flights 6 to 8; a scratch study, to become `algorithm/planner.py`). On the spot (148 windows): 94, 102, 106 units of A + B a second
  at 80 to 110, 110 to 140, above 140 °/s: **time, not angle: the lead is right**; left and right alike (101, 102). The model gives 66: 35 % low, not mended. Straight ahead (112 windows): +8.2 a second
  (the pull; with the sign of the speed). Rolling (only 10 steady windows, 0.29 to 0.48 m/s, 37 to 88 °/s): A + B a second = -0.51 x turn rate + 9.1 x sign(speed), 95 % explained: **in a rolling
  curve it is angle, 0.51 units a degree, not time**; the model gives 0.55 at 0.42 m/s. A left curve at 17.6 °/s costs nothing: the pull pays.
- 22:16 **The paper at UPEI**, tried once as ordered: the address answers with the library's closure notice (a web page of 8.6 kB), not the paper. Not read.
- 22:17 **The grid of speeds** (`law.speed_grid`): the gains at 13 speeds from -0.6 to 0.6 m/s are the same to the last digit. In this model speed enters the two parts only as the curve's known push
  (v x turn rate / g), which is fed forward: the table to interpolate in has one row. The proof checks it.
- 22:18 **`algorithm/planner.py`**: the flown costs above, the purse (A + B from -160 to 160) and the answers. **Ten fast spins: no**: at 63 deg/s the wheels lose 20 units a second net, 320 units
  carry 16 s = 2.8 turns from the far side, 1.4 from rest. Ten slow ones to the LEFT, where the pull pays: at 17.9 deg/s or slower a left circle costs nothing; at 20 deg/s (45 cm at 0.16 m/s)
  ten take 3 minutes and about 190 units. That rests on 10 flown windows above 0.28 m/s; the model says the price rises below (1.1 a degree at 0.2 m/s). A question for a flight. Lean: 0.36 m/s round
  30 cm 2.5 deg, 0.4 round 15 cm 6.2. Sprint: friction 489 PWM and 1,606 PWM of reserve for 1.5 deg of pitch error leave 0.53 m/s as the fastest plan.
- 22:22 **The whole proof** (`scripts/verify_algorithm.py`, 39 s: 14 PASS, 0 FAIL): fit, unseen flights, gains, the grid, eigenvalues, 2,016 robots, delay and gain
  margins, rank, C against mathematics, the sets simulated on both models.
- 22:25 **The day, the sets and the lab once more with the final code** (16 robots; `fly.py sets|day|lab --world new|old`). New model: set 2 (the algorithm) 0 falls in 128 runs of the day's eight
  patterns, set 1 two (sprint, slalom); jagged seconds 0 % against 1 to 4 %; sprint 0.48 against 0.44 m/s; circles turned 313 against 275 of 360 deg, fast eight 320 against 262; ten spins 262
  against 280 of 3,600 (the wheels are spent, as calculated). Lab: pairs 239 s (longest 263), tuning 209 s (229), no fall. Old model: 1 fall in 128 each; jagged 36 to 59 % against 28 to 41 %
  until the guard has taken it back three times; the lab's pairs end after 66 s (83) with set 1 kept. The lab's longest time is now 340 s (the app waits 360 s for a lab).
- 22:30 **`docs/ALGORITHM.md`** written: axes, model, derivation, numbers with sources, fit and both criteria, observer, law, rank, stability, planner's arithmetic, firmware, simulated beside 3.1.2,
  limits, nine objections with their answers, credits.
- 22:32 **The app, for flight 9 as ordered** (public code only; app/src and app/tests): 3.2.0 is read (`FirstWithAlgorithm`); flight 9's day is nine runs: the lab in pairs, the lab's tuning of the
  winner, the sprint without and with the weight, curves, circles, the slalom, the eight, the spins; four sets with 3.2.0 (a kept set the firmware no longer has is told as 1); the notes 25 to 28
  have their words; the simulator plays the pairs. 1,431 tests pass. **Frame 68 is not in the app**: the firmware takes it, the robot tunes itself in the lab, and the app's half waits for a session
  that may add a frame to CLAUDE.md's list with the owner's approval written there (it is approved in this order; the list is changed at the end of this session).
