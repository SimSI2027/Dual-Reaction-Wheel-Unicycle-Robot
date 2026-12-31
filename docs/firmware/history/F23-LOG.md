# F23: the algorithm

Clean-room mode, unattended, the night of 2026-12-28; no robot, nothing flashed; one agent. The owner's order: one algorithm from physics and mathematics in place of
hand-set rules; every claim with a proof others can run. The algorithm itself is in [ALGORITHM.md](../../ALGORITHM.md); the proof is `python scripts/verify_algorithm.py`.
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
- 22:35 **Committed and pushed** (`62212d2`): the step within 2.5 ms, ALGORITHM.md, the planner's arithmetic, flight 9 in the app.
- 22:40 **The algorithm as the set after switch-on, under faults** (`fault_campaign.py`, the model before, built with `HOLD_FIRST=3u` for the test only): every stop came, in time. But 10 of 1,200
  robots ended **before** their fault, at the wheel-speed or the tilt stop (none under set 1): **a sideways swing that grew within a second and a half**, on robots whose drive belt the old law
  judged slack, so that only A - B was under the algorithm. Two faults of mine: the guard judged the sideways rate only while the drive too was under the algorithm, and its limit of 12 deg/s
  saw the swing when the wheels were at their stop. **Mended**: the sway is judged where A - B is commanded; its limit is **7 deg/s while no curve asks for a lean** and 14 while one does and
  for a second after (FLOWN, flights 6 to 8, `scratch` study of the fast rows: the real robot sways at 0.4 deg/s, 9 times in 10 below 1.3; in rolling curves below 5.2. Simulated on the new
  model: standing up to 3, arcs up to 11). After it: **0 of 1,200 end before their fault**, none falls "without the fault too".
- 22:48 **Lifted, under the algorithm** (240 robots lifted while standing, in a drive and after a turn, on each model; set 3 from switch-on): the motors go off in every case, none stays on.
  But later than under set 1: median 0.9 to 1.6 s for 0.6 to 0.8 s, and **12 of 480 after more than the specification's 3.0 s (longest 4.9 s; set 1: longest 2.7 s)**. Why: the old law's
  command runs away in the air within half a second and the wheel's stop sees it; the algorithm's does not (its observer takes the angle it is held at for the balance point), and the
  reaction wheels' stop is what ends it. Not mended tonight: the motors do go off, SF-21 is not among the sacred five, and a fix needs a new rule ("the body does not answer") that I would not
  fly untested. Written into ALGORITHM.md (limits) and the ledger's gaps.
- 22:50 **The observer on FLOWN data** (`algorithm/observe.py`, in the proof): the law's two observers run over the 200-a-second black boxes no fit saw. Next tick's angle: off by 0.012 deg
  against 0.040 for "as the tick before" front to back (28 boxes), 0.012 against 0.016 sideways (7 boxes, standing). Balance points at a box's end: -0.05 and +0.03 deg beside the session's
  middle angle. Friction: the right sign in every box in which the wheel rolls (2 of 2 held out, 5 of 5 in all), **but 18 to 21 counts a tick per second where the fit has 62**: friction is
  less once the wheel rolls. The law feeds forward what the observer finds in the drive, so it follows; the model's one number does not.
- 22:52 **The planner's forecast of flight 9's arcs** (`planner.py`, by the flown price): every arc of the day but two of the slalom's and the eight's second goes LEFT, where the pull pays. A left
  circle takes 111 (45 cm) to 164 (12 cm) units of A + B: whole if the drive sets out with A + B at 0 or above, cut at 200 to 290 deg if it sets out at -70. 3.1.2 sets a drive out at about
  -25 (and anywhere down to -70): the wrong side for a left arc.
- 22:58 **The planner's one rule aboard** (`control.c`, `go_winds`): a drive in which an arc is expected sets out wound for it: A + B up for a left arc (45, the most a drive may set out with on
  the side rolling winds it to), down for a right one (70). Expected is the side of the drive before's first arc, until a drive goes by without an arc or the run ends. Simulated, new
  model, 32 robots: **circles turned 350 of 360 deg (set 1) and 358 (set 2), where they were 286 and 313**; on the model before 360 for 286 and 292. Falls in 512 runs of the day: 2 with the rule
  and 2 without (new model), 9 and 8 (model before). Curves 91 deg for 89; runs of one drive (slalom, eight, spins, sprint) are the same to the digit, as they must be.
- 23:10 **A mistake of mine found by a number that should not have moved**: the eight and the spins changed with the rule although they are one drive. The expectation was kept in a static
  that a run's start did not clear, and the simulation flies many robots in one process: one robot's last arc wound the next robot's first drive. (On the real robot: the sprint after the
  spins would have set out at +45 and rolled A + B further up, F22's swerve again.) **Mended: a run's start ends the expectation**; all numbers above are from after it. What the leak showed
  by accident: ten spins that set out wound turn 340 deg for 270. Telling the firmware an arc before its drive would need a frame (Q80).
- 23:12 **Every host test passes with it; the longest step is 89,781 instructions (2.494 ms)**, the turning tick, as before.
- 23:20 **The final code, simulated once more** (32 robots a model, `fly.py sets|day|lab`; the table is ALGORITHM.md's chapter 10). New model: jagged standing seconds 4 to 7 % under the old law,
  under 1 % under the algorithm; sprint 0.43 and 0.48 m/s; falls in 256 runs of the day 2 and 0. Model before: jagged 27 to 34 % and 35 to 51 %, falls 4 and 5. **The lab**: on the new model it
  keeps the algorithm in 29 of 32 robots (set 3 in 25), lead 2.0 points in the middle, 2.8 scatters; on the model before the guard strikes 88 times and all 32 keep set 1. No lab run fell.
- 23:22 **The proof on the final code**: `verify_algorithm.py`, 39 s: **17 PASS, 0 FAIL** (three more than at 22:22: the observers on flown data).
- 23:23 **CI was red for `62212d2`** for two reasons that belong to the wrap-up: the delay proof is of the firmware before, and the pages do not name 3.2.0's sum yet. Privacy green.
- 23:28 **3.2.0 for the whole chip: 137,988 bytes, SHA-256 `045402d2c93f345019707e2ffe8051dfd82e53be8000e14cd895a4da1f4192ce`**, sources of commit `02628ca` (`fill_and_build.py`). The delay proof is made
  again for these sources (no fall, no stop, up to 10 ms). Both pages name it and their checks pass here (`web/build.py`, `check.mjs`, `check.py`, `look.mjs` for both pages).
- 23:30 FLIGHT-9.md rewritten (nine runs, the lab in pairs first, each with its place; the circles, the eight and the spins "back right, a foot from the wall": simulated they pass the start by
  25 to 40 cm on the right). The ledger: 3.2.0's row, OPUS NEXT: THE SHOWCASE in section 3, the approval, the gaps; what it held before F23 is in `history/LEDGER-2026-12-28.md`.
- 23:32 **The one quick suite: PASS in 9.0 minutes** (host tests, the chip's build, motion, toolkit, the app's 1,431 tests).

## After the first whole state (pushed as `4f44740`): the law made to bear both drives

- 23:40 **The gamble, taken on by mathematics instead of by hope** (`law.robust`). The law of `4f44740` was computed for the fitted drive of 80 ms. Held against thirteen drives from 12 to 96 ms
  (20 % below the model before's 15 ms to 20 % above the fit) it bears **5 ms** of extra delay at the fast end and a command 1.58 times as strong: thin. A law computed for 15 ms is unstable at
  96. Computed for the **geometric middle, 34 ms**, it bears **15 ms** on every one of them and a command 0.41 to 1.98 times as strong; any design from 25 to 45 ms does the same. The middle is the
  rule (equally far from both in ratio), not a tuned number. `law.design_model`: the feedback and the observer front to back are computed for it, with the friction the same in PWM; the model
  that predicts and simulates stays the fitted one. Gains front to back: 930 PWM a degree, 124 per deg/s, 429 per count a tick (for 80 ms: 1,071, 146, 434).
- 23:45 **A scan of the tolerances on both models** (16 robots; jagged seconds, pitch rate, guard strikes), to learn whether one of them cures the model before: none does. The strikes there are
  front to back above 12 deg/s (126 of 177), spread through plain standing: that model's standing wheel sticks and slips under every law tried. **Nothing was tuned** (the owner, F20: do not polish
  numbers in the simulation).
- 23:55 **The proof failed, rightly**: "the C code computes what the mathematics says" found the drive's command 2.6 PWM off (limit 2.0) and the balance point 0.002 deg. Traced to the tables at 28
  fractional bits: the learned friction off by 0.02. **Mended**: the generated tables carry up to 30 bits. Now 1.2 PWM of 6,048 and 0.0005 deg.
- 00:00 **A number that looked wrong: four runs of "fast turns on the spot" did not end under the algorithm** (new model, 32 robots; none under the old law). Traced: the robot stood upright and
  rolled backwards at 2 cm a second, 1.5 m in a minute, its turns waiting for a wheel that never came back. The law answered the wheel's distance from its place only up to **300 counts (2 cm), a
  number I had typed by hand**; beyond it the balance-point estimate took the steady lean for the robot's own and the command settled at 352 PWM, under the friction of 489. A scan of the limit
  (300, 450, 800, 1,600 counts; 32 robots a model): on the new model no run sticks at 450 and above. **Mended by computing it** (`law.place_most`): the limit is where the place's answer alone is what breaks a
  standing wheel away, 811 counts (5.4 cm); the command then settles at 951 PWM. The proof has the check ("a wheel beyond the place's limit is brought back, also with 20 % more friction") and the
  simulated one now also asks that standing and turning ends within 30 cm of its place (12 cm at most).
- 00:04 **The proof on the final law**: `verify_algorithm.py`, 39 s: **19 PASS, 0 FAIL** (two more: the drive from 12 to 96 ms, the place's limit).
- 00:08 **The final law, simulated** (32 robots a model, `fly.py sets|day|lab`; ALGORITHM.md, chapter 10). New model: jagged standing seconds 4 to 7 % under the old law, 1 % or less under the
  algorithm; sprint 0.43 and 0.48 m/s; circles 350 and 356 deg; the eight 268 and 333; whole runs of the day 253 and 255 of 256, falls 2 and 1; every run of fast turns ends. Model before: jagged
  27 to 34 % and 27 to 35 % (the 80 ms law: 35 to 51 %), whole 246 and 238, **falls 4 and 8** (the eight and the spins: 3 of 32 each under the algorithm, 1 under the old law).
- 00:10 **The lab with it**: new model, the algorithm kept in 29 of 32 (set 3 in 22, set 2 in 7), lead 2.2 points in the middle, 3.0 scatters, 3 guard strikes. Model before: 73 strikes in the
  pairs, **27 of 32 keep set 1**, 4 keep set 2 and 1 set 3 (lead at most 2.8). In standing and short drives under sets 2 and 3 the guard strikes 5 times in 128 runs on the new model and 190 times
  (in 70 runs) on the model before. No lab run fell (128 runs with the tuning).
- 00:11 **Faults under the algorithm as the set after switch-on** (`fault_campaign.py`, test build, 1,200 robots on each of its two drives): every stop comes; none ends before its fault. **Two
  grabbed robots of 1,200 switch off late** (3.7 and 4.5 s for the 3.5 allowed). Counted on 778 grabbed or lifted robots: the motors go off in every one; in 15 after more than 3.0 s, 4.5 s at
  the longest (old law: none, 2.9 s). The gap of 22:48, with the final law's figures (Q78): not mended.
- 00:17 **Every host test passes; the longest step is 89,783 instructions (2.494 ms)**.
- 00:23 **3.2.0 for the whole chip, with the final law: 137,984 bytes, SHA-256 `5cb6d128593ec4c0a123f0489417f0c265f5bf69b022ca974dbe085acbe1e0de`**, sources of commit `b0a0c6a` (`fill_and_build.py`). **This is
  3.2.0's sum; the one of 23:28 is void** (nothing was written to a robot with it, and no version number was spent: 3.2.0 has not left this PC). The delay proof is made again for these sources (no fall, no
  stop, up to 10 ms).
- 00:53 **The quick suite on the final state: PASS in 9.0 minutes** (the second of the night: the first judged a law that was then changed). Both pages are built with the final 3.2.0 and their checks
  pass here (`web/build.py`, `check.mjs`, `check.py`, `look.mjs` for both pages: every point ok). The ledger, the versions table and the app's page name the final sum.
- 00:55 **Pushed (`36cbd5c`); CI and Privacy green.** The whole proof once (`verify_algorithm.py --full`, 69 s): **22 PASS, 0 FAIL, 1 KNOWN FAIL** (the jagged seconds' size: new model 0, 4, 2 % for
  flown 9, 41, 25 %; the order is right).
- 01:03 **The app's half of frame `68`** (the one thing 22:30 left open; no firmware change). Without it flight 9's four minutes of tuning served one run: the robot is switched off for the weight after
  run 3 and has the computed numbers again. Now the app keeps what the robot itself said a tuning kept (note 28; only numbers 0 to 3 at 70 to 130 per cent are kept) and tells it again where it tells
  the set: at the beginning of every run after it, one frame `79 78 68 NN VV` each, in a supervised run, the stick released, only to a 3.2.0 or later. The codec builds those 244 frames and refuses
  every other argument of `68`; the shared test vectors have five of them and five that are refused. The simulator takes the frame and forgets the numbers at power-off. **1,433 tests pass** (two new:
  the 244 frames and their bound; the tuning, the switch-off for the weight, the number told again). CLAUDE.md's paragraph, APP-CHANGES row 27, decision 71, FLIGHT-9 and the ledger say so.
- 01:05 **CI and Privacy green for `36cbd5c` and for the app's commit `26a4d2d` (pushed).**
- 01:06 **Why is the fitted model so calm? One number answers it.** The three old firmwares flown on the new model with only the drive's time constant changed (friction the same in PWM; 16 to 48
  robots each): jagged standing seconds 0, 4, 2 % at 80 ms; 0, 6, 3 at 34; 2, 9, 4 at 20; **14, 28, 22 at 15**; 29, 48, 34 at 12 (flown: 9, 41, 25). A scan from 14 to 16.5 ms matches the three
  flown shares best at 15.0 ms, which is the model before's figure (14.6). With 15 ms the model **passes both criteria written down at 21:05**: right order and each share within half to twice, and
  unseen runs still better than the model before on every axis (the drive's error after 0.2 s: 0.66 at 80 ms, 0.44 at 20, 0.53 at 15; the model before 1.97). **Against 15**: the 200-a-second
  recordings of the wheel following its command (held out: 0.96 counts a tick at 80 ms, 1.11 at 34, 1.41 at 15; flat from 55 to 110) and the lab's pushes (50 to 60 ms). **So the drive has no one
  time constant**: quick in the small movements of standing, slow in a drive. My sentence of 21:05, "80 ms, not 15", was too strong: its three comparisons were between two whole models.
- 01:12 **`model.quick()` and the world `quick`** (`fly.py --world quick`): the fitted model with the drive at 15 ms. **The final law on it** (32 robots): standing and turning 18 % jagged seconds
  under the old law (flight 8 flew 25 %), **3 % under the algorithm, 1 % with the hum**; the day's patterns 12 to 25 % and 2 to 4 %; whole runs 250 and 255 of 256, falls 4 and 1; no guard strike
  in 128 runs; the lab keeps the algorithm in 29 of 32 (lead 1.6 points in the middle, 1.6 scatters; 1 lab run of 64 fell).
- 01:20 **And the law as it was at 23:28, computed for 80 ms alone, on the same quick drive** (a test build; the gains file restored and checked): 23 % (set 2) and 10 % (set 3) jagged seconds for
  the old law's 18, 104 guard strikes in 128 runs. **The change of 23:40 is what makes the algorithm work on the face of the model that stands as the robot did.**
- 01:27 **The proof has it**: default 20 PASS, 0 FAIL (48 s; one more: the algorithm on the quick drive); `--full` 24 PASS, 0 FAIL, 1 KNOWN FAIL (110 s; one more: the quick drive gives the three
  jagged shares in order and size and still predicts the unseen runs). ALGORITHM.md: chapter 3 ("the drive has no one time constant", with the table of what wants what), chapter 10 (the third
  table), chapter 11 and objections 1, 3 and 10. No firmware change: 3.2.0's sum is as it was.
- 01:31 **Pushed (`1a4387e`); CI and Privacy green.**
- 01:34 **Q78 looked at once more, nothing changed.** Traced the grabbed and lifted robots that the algorithm lets run for more than 3 s (14 of 599): each is held still **at its balance point**,
  the drive wheel stands, A and B wind slowly against the hand that holds the heading (about 40 units a second, the turning rules' doing under either law) and the reaction wheels' stop ends
  it. Under the old law A - B runs away sooner. The safety rules already say that a robot held calmly at its balance point cannot be told from one that stands (04-safety, S10 and S12); what is
  new is only that the algorithm's wheels stay calm for longer there. Left as it is, with the question open for the owner.
- 01:38 **The proof runs in CI** (`75708c4`, the job "The algorithm's proof"): from a clean checkout on Linux, with another compiler, **20 PASS, 0 FAIL in 107 s**, the gains file byte for
  byte the same as the one generated here. An outside tester's first run has thus been made.
- 01:42 **One model for both: play between motor and wheel.** Tried on the flown recordings first, the drive alone (`algorithm/play.py`): the encoder is on the motor; inside the play the motor
  turns alone with its small share of the inertia, at an end it carries the robot. **No number fitted**: one count of play is the firmware's own belief of the tight belt, 14.6 ms the model
  before's motor. FLOWN, windows no fit saw: the wheel's speed follows its command to **0.925 for 0.956 counts a tick**, better in each of the four sessions, the gain 0.023 to 0.040 in 19 of 20
  redrawings; on the fit's own windows 0.893 for 0.924, all five sessions. Any play of 0.5 to 4 counts with a motor of 8 to 28 ms: 0.91 to 0.94.
- 01:45 **The same play inside the simulated robot** (`model.with_play`, `step1`, `fly.py --world play`; `play.same()` holds the two against each other, 0 difference). The three old firmwares
  on it, 48 robots: **2, 19, 17 % jagged seconds** (flown 9, 41, 25; without play 0, 4, 2): closer on each, half of the roughness. Other plays and motors: 2.9.4 stays at 1 to 3 %, 3.0.0 at 11
  to 21, 3.1.1 at 10 to 30. Not polished: the two numbers stay as they came.
- 01:50 **The final law on the play** (32 robots): standing and turning **20 % jagged under the old law (flight 8 flew 25), 0 % under the algorithm**; flips 2.5 and 0.1 a second; the body's
  rate standing 2.4 and **3.4 °/s** (set 3: 2.8): the algorithm tips a little faster there; short drives 2.9 and 2.1. The day: 20 to 25 % and 0 %; whole 255 and 254 of 256; falls 1 and 2
  (the eight, the spins); sprint 0.44 and 0.47 m/s; the eight 258 and 318°. The guard twice in 128 runs. The lab keeps the algorithm in 30 of 32 (set 3 in 26), lead 2.4 points, 3.2
  scatters, no lab run fell.
- 01:56 **The proof**: default 22 PASS (two more: the play on flown recordings, the play in the robot is that play; the quick drive's flights moved to `--full`); `--full` 28 PASS, 0 FAIL, 1
  KNOWN FAIL. ALGORITHM.md: chapter 2 (the play's equations and its two numbers), chapter 3 rewritten ("the drive has no one time constant, because it has play"), chapter 10 (play and quick side
  by side), chapter 11, objections 1 and 3, new objection 12. No firmware change: 3.2.0's sum is as it was.
- 01:58 **Pushed (`6cecb3b`); CI (with the proof on Linux) and Privacy green.**
- 02:00 **The play in every form of the model** (`model.step` too; `play.same()` holds `play.sim`, `step1` and `step` against each other: no difference). With it the test on unseen flights
  (criterion 1) comes out as without: better than the model before on every axis; at 50 rows a second one count does not show (the drive after 0.5 s 0.66 for 0.69, pitch 8.39 for 8.22°). The
  proof: default 23 PASS, `--full` 29 PASS and the KNOWN FAIL.
- 02:08 **What the firmware itself measured of its play, FLOWN**: note 14 (CT-38: what it has learnt of its drive) says a slack of 1.0 count in all 215 of its tellings on flights 7 and 8
  (30, 97 and 88), which is the least its learning can say: one count or less. (The same notes say the drive's friction is 1.04 to 2.11 times the old model's, 1.35 to 1.66 in the middle.)
- 02:10 **Pushed (`f52b9b9`); CI (with the proof on Linux: 23 PASS) and Privacy green.**
- 02:15 **The quick suite on the last state: PASS in 9.0 minutes** (the third of the night; since the second only the app's frame 68, the model's play and the proof changed, no firmware
  source: `git diff b0a0c6a -- firmware` shows the questions and the table of versions alone). 3.2.0 is as it was: 137,984 bytes, SHA-256 `5cb6d128593ec4c0a123f0489417f0c265f5bf69b022ca974dbe085acbe1e0de`.

## Where the night ended

- **The model**: fitted on what is not the law's own answer; predicts unseen flights better than the model before on every axis. Its drive has play (one count, 15 ms inside it, 80 beyond),
  which the flown recordings confirm and which gives half of the flown roughness without a fitted number. The other half is unexplained.
- **The law**: one computed state feedback with steady observers for each part, delay inside, computed for a drive between the play's two speeds, stable from 12 to 96 ms.
- **Simulated**, the old law against the algorithm: jagged standing seconds 6 and 1 % without the play, **20 and 0 % with it**, 18 and 3 % with a drive quick throughout, 31 and 31 % on the
  model before; the lab keeps the algorithm in 29, 30 and 29 of 32 on the first three and the old law in 27 of 32 on the fourth.
- **Nothing of it has flown.** Set 1 is what 3.2.0 starts with; flight 9's first run, the lab in pairs, decides.
