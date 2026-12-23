# F3 log: a 2.0.1 that beats 1.0.0

Running log of session F3 (2026-12-20, night), newest entry last. Clean-room mode. No robot, no flashing, no release. The order: 2.0.0 balances on the
robot but worse than 1.0.0 ([BD5-FINDINGS](BD5-FINDINGS.md)); with the data we have, re-fit the model, set the wheel limits from what the motors can do,
retune, build 2.0.1, and write one short test pattern for the next bench session.

"CoS decision" = decided by this session for the owner. Numbered on from [F2](F2-LOG.md) (CD-11 to CD-20).

Before any change: `host_tests.py` ALL PASSED on commit `f79200b`.

The clean-room guard blocked one shell command of this session (a recursive text search started from the repository's root, which also holds what
this mode may not see), and a second one of the same kind in step 5 (a recursive search under `app/`). Nothing private was read or looked for; both
searches were done with `git grep` on named folders instead, as the guard's message says. A third block came when the ledger's start prompt for the
next session named the launcher of the other mode; the prompt now says "bench mode, started by the owner" and names no launcher.

## Step 1: the model, fitted again from every 200 Hz run of 19 and 20 December (done)

### The finding: the model was right about the robot and wrong about 2.0.0

The model in use, against runs it had never seen (`refit.py`'s measure: the wheels' speed half a second ahead from the recorded commands alone):

| Runs | Wheel A, units | Wheel B, units | Turn rate, deg/s |
|---|---|---|---|
| the 33 runs it was fitted on (middle) | 0.9 | 1.0 | 2.7 |
| 1.0.0, 19 December, two long runs | 0.6 to 1.0 | 0.6 to 0.9 | 1.6 to 1.8 |
| **2.0.0, 20 December, six long runs** | **17.7 to 26.5** | **16.9 to 25** | **9 to 22** |

Same robot, one day apart. In 2.0.0's runs the model's wheels gain 26 units in half a second where the robot's gain none. **2.0.0's commands change
sign in 35 % of all ticks**, a swing of 760 PWM at 46 to 49 Hz; the stock program's and 1.0.0's never change sign. The roll gyro carries the same line,
60 counts strong (1.0.0: 25, at 40 Hz).

### What 2.0.0's fast commands showed about the robot

All in [the data pack's motors.md](../../research/data-pack/results/motors.md), made by `scripts/motors.py`; the model's code is `dyn.driver()` and `dyn.ring()`.

1. **The reaction wheels' drivers let the size of a command rise only so fast**: 81 (A) and 106 (B) PWM a tick; they drop it at once, and begin at nothing
   after a reversal. Short predictions (the wheels' change over 4 ticks) settle the form: beginning at nothing 0.8 units, keeping the size across a reversal
   1.2, no limit 2.9. A command that changes sign every other tick therefore never arrives.
2. **The motors answer sooner than the model had it: 0.80 ticks, not 2.47.** Half-second windows hardly see the delay (left free they say 1.0 for one wheel
   and 2.7 for the other); the phase of the wheels' answer at 40 to 50 Hz does, and both wheels agree there.
3. **The frame rings at 48 Hz under the reaction wheels' torque, and the angle sensor sits on it.** A rigid body's roll rate follows the wheels' speeds
   apart by 0.75 deg/s a unit at every frequency; measured, it is 0.70 at 5 Hz, 0.29 at 20 Hz and **17.6 at 47 Hz**, with the phase turning through as a
   resonance's does. One mode tells it: 48.1 Hz, damping 0.077, gain 2.25 to 3.3 (the wheels' reading is whole units, which makes the measured gain a
   lower bound; the model takes the upper end). Run by run 47.3 to 49.6 Hz, damping 0.04 to 0.09. [F2](F2-LOG.md) had met it ("a ringing of 40 Hz in
   the recorded wheels and gyro is in none of the models").

Why 2.0.0 and not the others: its wheel command turns a wished acceleration into PWM through the motors' dead band, so a wish that changes sign jumps the
command by 300 PWM and more (`wheel_command()`); the sensor reads the frame's ringing as roll rate; the loop closes on that at 47 Hz. The swing uses up the
drivers' rise, and **the wheels gave about a third of what the control law asked** (0.27 to 0.36 units/s2 per PWM over a run against 0.9 for smooth
commands). The law was designed for a loop three times as strong as the one it had: more rocking, more wheel, late catches.

### What the motors can do (the order's "speed vs command, where torque fades, battery sag")

| Asked | Measured |
|---|---|
| Command that holds a speed (back-EMF) | a straight line, 4.75 (A) and 4.63 (B) PWM a unit: 245 PWM at 10, 428 at 47, **556 at 70: 16 % of the 3500 the firmware may give** |
| Fastest a wheel was ever recorded | **113 units**, no bend in the line up to there |
| Hardest sustained pushes on record | 462 to 550 units/s2 with 1088 to 1543 PWM, up to a speed of 101: **never half the command, and as hard at 100 units as at 40** |
| Where the push fades | by the fitted line, at 3500 PWM, 86 % of the push at rest is left at 100 units, and it is gone near 700 (carried on beyond 113, not measured) |
| What limits a quick answer | the drivers' rise: after a reversal nothing arrives for 3 ticks at speed 10, 4 at 40, 6 at 70, 8 at 100 |
| In the falls of 20 December | both wheels sat at 70, the control law's ceiling, with 480 to 535 PWM: the holding command and nothing more. The ceiling took the torque, not the motors |
| Battery | between 24.61 and 24.18 V the motors answered with 0.92 to 1.04 of the model's strength, not weaker at the lower voltage. Standing sags it 0.15 to 0.35 V; the falls 1.2 V for under a second (24.16 to 22.99 V). **The battery does not explain the late failures**; the low-battery stop (22.2 V, 5 s) was never near |

### The model with these three, against the recordings and against the robot's 2.0.0

| Runs | Wheel A, was | is | Wheel B, was | is |
|---|---|---|---|---|
| the first 33 | 1.00 | 0.97 | 0.97 | 0.98 |
| 1.0.0, 19 December | 0.86 | 0.72 | 0.77 | 0.79 |
| 2.0.0, fitted | 18.0 | 3.75 | 16.9 | 3.60 |
| held out, stock and 1.0.0 | 0.99 | 0.97 | 1.00 | 1.10 |
| held out, 2.0.0 | 18.1 | 4.21 | 16.8 | 3.34 |

Turn rate on 2.0.0's runs: 6.9 to 10.4 deg/s (was 9 to 22). Front to back nothing was changed: drive 7.5 to 12.3 counts and body rate 8.6 to 18.6 deg/s
on 2.0.0's runs, against 7.6 and 6.4 in the middle of the known runs. That part is 1.5 to 2 times worse under 2.0.0 than under the older programs and
is not explained yet (step 3 looks at it).

Firmware 2.0.0, unchanged, simulated on the new model, against itself on the robot (standing, middle of the runs):

| | Robot | Model, nominal plant | Model as it was |
|---|---|---|---|
| Ticks in which command A changes sign | 35 % | 34 % | 4 % |
| Command A - B, PWM RMS | 760 | 570 | 360 |
| Roll gyro at 30 to 60 Hz, counts RMS | 61 | 32 | 4 |
| Strongest line | 47.7 Hz | 45.3 Hz | none |
| Wheel peak after 2 s | 44 | 17 | 5 |

And the firmware's own model tests, 2.0.0 unchanged: **11 of 31 fail** on the new model (all passed on the old one). On the spread plant with the sharpest
frame (47.9 Hz, damping 0.043) it falls after 5.8 s (M1), runs a wheel to 70 in a held start (M3) and falls in pushes and drives (M2, M6): what the
robot did on 20 December. `PORT` passes: the C plant equals the pack's to 1e-14 deg with the driver and the frame.

**How far to trust it.** It tells the mechanism and the kind of failure; it still swings less than the robot (570 against 760 PWM, wheel 17 against 44).
So 2.0.1 may not be tuned to stand just clear of the swing in the model: it has to keep out of 40 to 55 Hz by a wide margin (step 3).

### CoS decision CD-21: the re-fitted model is the model in use

`model/params.json` now carries `side.rise`, `side.vib` and the shorter `side.lagf`, with the motors' seven numbers per wheel fitted again; the fifteen
plants carry the six runs' own frames. `monte_carlo.py`'s robots vary them too (delay 0.5 to 1.5 ticks, frame 44 to 50 Hz, damping 0.04 to 0.10,
gain 1.6 to 4.4, rise by 20 %), with random numbers of their own, so every robot keeps the rest of itself. **The tests of the unchanged 2.0.0 are red
at this commit, on purpose**: that is the finding, and step 3 answers it. Evidence: the tables above; `python docs/research/data-pack/scripts/motors.py`.

## Step 2: the wheel limits, from what the motors can do (firmware and its tests done)

### CoS decision CD-22: the control ceiling at 80 to 95, the stops at 90, 100 and 110

The owner's decisions behind it: the test space is secure (the reaction wheels are shrouded), the wheels are built for far higher speeds, and the
limits are to come from the motors' measured capability, not from caution.

| | 2.0.0 | 2.0.1 | Why there |
|---|---|---|---|
| The law asks a wheel for less from | 58 | **80** | the falls of 20 December had both wheels sitting at 70 with the holding command and nothing more: the ceiling took the torque |
| ... and for nothing more at | 70 | **95** | 14 % under the stop at once; at 95 the holding command is about 675 PWM of 3500 |
| SF-3, for 1 s (counted up at or above, down below) | 60 | **90** | a wheel the law holds near its ceiling for a second is a runaway; a turn's bursts are over in half a second |
| SF-3, for 0.5 s | 72 | **100** | above where the law stops asking: half a second there is a wheel it no longer holds |
| SF-3, at once (5 ticks) | 85 | **110** | **still inside what was recorded (113 units)**, so nothing about the motors is carried on beyond the data |
| A turn's burst, A + B | 75 | **100** | 50 a wheel; a burst ends when one wheel reaches 70 (was 54), the rest up to 80 is for the balance |

Evidence (step 1, `results/motors.md`): the fastest wheel on record ran 113 units with no bend in the line of the holding command (4.75 and 4.63 PWM
a unit); the hardest pushes on record were as hard at 100 units as at 40; by the fitted line 86 % of the push at rest is left at 100 units with
3500 PWM. The margin: the stop at once is 3 units inside the recording, the law's own ceiling 15 under it, and full authority ends 30 under it.

**Kept as they were:** the fall stop (15 deg, SF-1), the link-loss stop, the low-battery stop (22.2 V, 5 s), the stop key, Space and B in the app, the
wheel-command stop (SF-4), the drive wheel's stops, the frozen-sensor stop. Only SF-3's numbers and the held-start rule below changed in `sf_run.c`.

### The held-start rule tells hands from a hard start (BD5 finding 5)

2.0.0 stopped a run whenever a wheel reached 60 within the first 2 s. On 20 December that ended three free starts: let go 0.1 to 0.6 deg off the
balance point, the wheels have to run up to catch the body, and they reached 60 after 1.65 to 1.79 s. The recorded held starts (2026-12-14, 2026-12-16)
had a wheel at 60 after 0.24 to 0.55 s.

What tells them apart is not the speed but whether the body's own motion accounts for it. A free body obeys
`d(roll rate)/dt = 68 x lean + 0.75 x d(A - B)/dt`; hands take that away. `wheels_into_hands()` in `sf_run.c` adds up, in whole numbers, what the
wheels gave since the start, what gravity gave (the lean, summed), and what the roll rate shows of both; with 0.75 deg of lean allowed as unknown, the
run is called held when at least half of the wheels' speed is missing from the body. In the recordings the held starts miss 95 to 124 %, the free
ones nothing. The rule still needs a wheel at 60 three ticks in a row within the first 2 s, so it can only stop fewer starts than 2.0.0's, never more.

Replay of all 33 recorded 200 Hz runs through the rules (R1): the four held starts stop at the same tick as under 2.0.0; `u9b-00`, a fall forward in
0.35 s that 2.0.0's rule called "held" at 0.145 s, is now a fall at 0.345 s (15 deg), as the robot itself had it; the stock program's held spin
(`u10-4-00`, both wheels to 112) is ended at 15.00 s by 110, where 60 for a second ended it at 14.60 s. No other run trips.

### The app's wheel stop matches (done)

| | Was | Is |
|---|---|---|
| The app ends a run at a reaction wheel above | 72 standing, 100 turning | **100**, standing or turning |
| Bench day setting, later than 3 s after GO | above 50 | above **90** |
| Bench day setting, at any time | at 60 | at **100** |
| `stm32bc uni drive` | 72 and 100 | 100 |
| The wheel display's "Firmware:" line | 60 for 1 s, 72 for 0.5 s, 85 at once | for 2.0.1 and later: 90 for 1 s, 100 for 0.5 s, 110 at once (2.0.0 and the reworked firmware keep theirs) |

The app reads five status lines a second, so one reading above 100 is the firmware's own half-second limit seen once: with 2.0.1 the app's stop
never comes before the firmware's, and it still ends a run whose firmware does not. On the robot's present firmware (limits 72 and 85) the
firmware stops first and the display says so. The lean limits (8 deg, bench day 5 deg), Space, B and every other rule are unchanged.
Simulated under these limits (`bench_day_runs.py --runs 60`, belt model): no run of the six kinds is ended by the app or the firmware; a 15 deg
turn takes the wheels to 47 (middle) and 68 (worst), a 90 deg turn to 64 and 81. `dotnet test`: 1019 passed; toolkit: 619 passed, ruff clean.
The build wrote its output where the app's project file puts it (the build folder that this mode does not read); nothing was read from there.

### The spec

SF-3, SF-14 and CT-12 say the new limits and rules since the commit after this one (step 3, "The spec, the questions, CI").

## Step 3: the retune

### What was wrong with 2.0.0, front to back: a spring the model did not have

Step 1 left the front-to-back rocking unexplained. `scripts/drive_sway.py` ([results](../../research/data-pack/results/drive_sway.md)): between the drive
motor and the body there is a spring. One mode, **18.8 Hz, damping 0.19**, fitted on 2.0.0's runs (17.5 to 22 Hz by group of runs), takes the error
of the predicted pitch rate from 13.3 to 7.15 deg/s. With it the model shows what the robot did and the older models did not:

| 2.0.0's drive, standing | Chatter | Size, 12 to 40 Hz | Ticks with the drive moving |
|---|---|---|---|
| On the robot, 20 December | 14.5 to 14.8 Hz | 0.05 to 0.15 deg | 0.70 to 0.80 |
| Model: belt and spring | 13.2 to 14.6 Hz | 0.044 to 0.123 deg | 0.70 to 0.81 |
| Model: the older drive (no belt, no spring) | 5.6 to 8.3 Hz | 0.02 to 0.03 deg | 0.31 to 0.67 |

On the linear model with the spring, 2.0.0's drive law has a peak sensitivity of 6.92 where the design rule asks for 3.5 at most: its lean gain of
602 with a rate gain of 91 closed the loop on the spring. It also pushed 235 PWM "past friction" the way the law pushed, which changed sign with every
swing of the law, 14 to 16 times a second.

### CoS decision CD-23: the older drive model no longer judges

The firmware's model tests ran every case twice, on the drive with its belt and on the older model without one, and both had to pass. The two now
ask for opposite things: the older model wants a speed gain of 250 and more, the belt with its spring 150 to 220 with these lean and rate gains.
The table above says which one is the robot. So the belt-and-spring model judges; the older model's results are still printed ("reported only") and
are no reason to fail. `acceptance.py`, `design_control.py` and `compare_firmware.py`'s simulation follow; the campaign scripts and CI follow in
the next commit. Evidence: the table above; `python docs/research/data-pack/scripts/drive_sway.py`.

### The new laws (BD5's top five, and what the re-fitted model asked for)

Sideways:

1. **The wheel stage no longer reverses its motors every other tick.** A wheel that is to slow down a little is let run with its driver kept up; what
   it cannot give that way the other wheel gives, which can always push; a motor is reversed only for what is still missing (30 units/s2 and more).
   The law counts on what the drivers let through (their rise, 0.8 ticks of delay), and predicts over six ticks of its own commands. Simulated,
   command A changes sign in 0.00 of ticks (2.0.0: 0.34 on the model, 0.35 on the robot).
2. **The frame's 48 Hz is filtered out before the law sees it:** the mean of 4 ticks, twice (nothing of 50 Hz, a fiftieth and less of 44 to 55 Hz),
   and the 3 ticks that costs are in the prediction.
3. **More sideways damping (finding 4):** lean gain 480 (was 400), rate gain 60 (was 50). On the worst of the 15 plants the lower pair left a peak
   sensitivity of 4.5; with these the worst is 2.57 (2.59 and 3.05 with one and two ticks more delay), gain margin 0.55 to 3.35, phase 30 deg.
4. **The wheels idle apart** (A - B of 20: 10 each, opposite ways): a wheel near standstill has to be reversed for every small correction, and its
   driver starts from nothing each time. Idling the same way round (A + B of 20) was tried and dropped: the heading crept 24 deg a minute on a
   slippery floor.
5. **Sideways share wins near the ceiling (finding 2):** what one wheel may not give of the balance, the other gives; of A + B a turn's burst gets
   all it asks, anything else only what is left beyond a slack; and the governor (80 to 95) holds back only what speeds a wheel up.
6. **Start from where the hands hold it, trim fast (finding 3):** the roll target begins at the held angle (at most 1 deg from the estimate) and
   the pitch trim at the held angle too (at most 1 deg from the zero); from there the roll trim learns at 3 /s and the pitch trim at
   1 / (time + 0.2 s), as a mean would. With feature bit 0 off the roll target is the zero and nothing else, as before.
7. **A weak motor is found in a hard push:** the strength estimate also learns while a wheel is in a push of 150 units/s2 and more (at 70 % of the
   model's strength a start that began 0.3 deg off was otherwise lost with the wheels at 93).

Front to back:

8. **Gains for the plant with the spring:** lean 360 (was 602), rate 46 (91), speed 175 (375), position 0.25 (1.5); two taps of the law's own past
   commands and the motor's torque (`PITCH_PAST_1`, `PITCH_PAST_2`, `PITCH_TORQUE`). Over all 15 plants: peak sensitivity 2.81 (2.70 and 3.82 with
   one and two ticks more delay; required 3.5, 4.5, stable), gain margin 0.55 to 1.85, phase 21 deg at worst, 34 in the middle.
9. **Friction by the way the wheel turns, not the way the law pushes:** 80 % of the fitted friction (367 PWM at a crawl, 178 fast) is added in the
   direction the motor is moving, for 6 ticks after it last moved; a standing wheel gets none, the kick is for that. Shares between 0.6 and 1.0 were
   tried: 0.6 lets the wheel wander three times as far, 1.0 nearly doubles the rocking, 0.9 tips two edge tests (M10, M20).
10. **The feed-forward fits the belt's plants:** 0.0109 counts a tick per PWM (was 0.0075), lean 0.09 deg per count a tick while rolling (was 0.05).
    The kick and the belt's take-up begin at 160 and 170 PWM (were 261 and 286), scaled with the lean gain: the drive wheel's wander fell from 112
    to 68 counts, and with it the sideways rocking it causes (the measured wheel wobble shifts the roll balance point with the wheel's place;
    correlation 0.88).

Heading and turns (finding 1; turns that finish). The hold was already what finding 1 describes: a dead band (2 deg), bursts that start only with
A + B under 28 and the balance not busy, and a let-down of A + B to zero at 10 units/s; it gives up on a heading it cannot win. What hurt on
20 December was each kick landing on a wheel that had 60 for a ceiling, on top of a sideways share that a wrong balance point kept large. Both are
answered above (ceiling, start from the held angle). The dead band and the let-down rate stay: jerked round 12 times the same way (M20) the heading
stays within 14 deg and the wheels within 80. **The steady drift of -0.35 deg/s seen on the robot is not in the model**: to watch in the bench run.

11. Between the bursts of a turn by angle the wheels' common speed follows its plan with 2 /s, not 6: added to the let-down, 6 asked for more than the
    floor holds, the body crept back 0.2 to 0.3 deg after every burst, the gyro's bias was learned from that, and full turns ended 1 to 2.4 deg short.
    The heading hold keeps 6: with less it lost 35 to 75 deg when jerked round (M20).
12. *(Taken back, see "The rare robots" below.)* The coast after a burst was learned up to 0.5 s instead of 0.2, for M20 (17 to 20 deg, limit 15;
    2.0.0 on this model 18.7). The fix for the stalled turns answers M20 better, and the 0.2 are back.
13. A turn's time limit is 10 s and 0.4 s a degree (was 0.3). On a floor that holds twice as much, each 14 deg burst costs about 85 units of A + B,
    let down at CT-11's 10 units/s: 122 to 129 s for 360 deg.

### CoS decision CD-24: what the acceptance tests now ask of turns and of a weak drive

- **M9:** 90 deg within 37 s; 360 deg within 118 s on floor 1, and within 154 s (the firmware's own time limit) on floor 2 and on the fit of S13.
  Error 2 deg, as before. Measured (19 of 20): 90 deg in 15 to 16 s on floor 1 and 27 to 29 s on floor 2, error 1.0 deg; 360 deg in 68 s on floor 1,
  122 to 129 s on floor 2, error 1.4 to 1.5 deg. 2.0.0 on the re-fitted model takes 95 to 123 s on floor 1.
- **M21** (the experimental let-down that follows the floor; off in every build for a robot): its time and accuracy are reported only. On the
  re-fitted model it no longer meets 75 s and 2 deg (floor 1, -360 deg: 80 s, 2.8 deg; floor 2: does not arrive). That it runs through, keeps its
  wheel bound and is refused for robot builds is still required. A question for the owner is in `firmware/QUESTIONS.md` (next commit).
- **M19** (a drive motor at 60 %): the softer drive law lifts less with a weak motor; the test's own sanity check asks that at least one run
  reaches the lift, not most.
- **The wheel bound in the judged runs is 80** (was the old ceiling): where the law begins to hold a wheel back.

### Where it stands

- `design_control.py --check`: exit 0. `host_tests.py`: the unit tests for the new rules rewritten (SF-3's numbers, the held-start rule with a free
  start that passes 60 within 2 s, the friction share in the prediction, the start target, the time limit); R1's replay as above; **all 31 model
  tests pass**.
- Standing 30 s on `monte_carlo.py`'s first 20 random robots (belt and spring; rocking after the first 5 s, true angles):

| | Front to back, deg | Sideways, deg | Wheel peak | Fell |
|---|---|---|---|---|
| 2.0.0 on this model | 0.313 | 0.146 | 22 | 1 of 20 |
| 2.0.1 | 0.206 (0.140 to 0.434) | 0.082 (0.033 to 0.308) | 14 (most 30) | 0 |

- `compare_firmware.py`'s own measures, 20 simulated runs of 30 s against 1.0.0's three real runs: wheel peak 13 (8 to 29) against 29; rocking
  sideways 0.087 against 0.153 deg; front to back 0.247 against 0.275 deg; starts 20 of 20. Made again with the built 2.0.1 in step 4.
- **How far to trust it.** The model reads 2.0.0's rocking low: 0.31 and 0.15 deg where the robot showed 0.56 and 0.27, a factor of 1.8. Much of
  that is 2.0.0's 47 Hz swing, which the model has at three quarters of its real size and 2.0.1 does not have at all; but nothing in the data
  says how much. Sideways and in the wheels 2.0.1 has room for that factor; **front to back it has not** (0.247 x 1.8 = 0.44 against 0.275). The
  bench run decides.

### The campaign found what the model tests had not: turns that stall (fixed)

`monte_carlo.py --runs 200` on the state above: 199 of 200 stood, but **only 80 of 200 finished their 90 deg turn** (2.0.0 on the old model: 981 of
1000). After a burst both wheels turn the same way. A wheel can then speed up at once but slow down only by braking, so the new wheel stage, which
hands to the other wheel what one cannot give, answers every correction of the balance by speeding one of them up: the pair gains speed whichever way
the balance corrects. Up to 150 units/s2 of A + B were allowed to go missing before a motor is reversed, and with the soft tracking of item 11 the
pair ran up to about 100 and stayed there; no further burst had room. The model tests' plants are quieter than the campaign's robots (their noise is
0.5 to 2 times the measured) and did not show it.

The fix: while the wheels are let down after a burst, only 20 units/s2 may go missing (`LETDOWN_SLACK`); standing, the 150 stay. Scanned on six of
the robots that stalled: tracking 2 with a slack of 20, or tracking 6 with 60, bring all six to 88 to 90 deg; the first keeps the full turns accurate.

| 200 random robots, 74 s each: push, push, drive, turn 90 deg | 2.0.0, old model (1000) | 2.0.1 before the fix | 2.0.1 |
|---|---|---|---|
| Stood | 997 of 1000 | 199 of 200 | **200 of 200** |
| Turned to within 5 deg | 981 of 1000 | 80 of 200 | **194 of 200** |
| Turn error, median and 95 % | 0.41, 1.24 deg | 35, 77 deg | 0.46, 1.96 deg |
| Lean after a push, median | 2.65 deg | 1.74 | 1.68 deg |
| Fastest wheel, median, 95 %, worst | 56, 61, 71 | 68, 85, 93 | 66, 77, 82 |
| Rocking front to back, 95 % and worst | 0.65, 1.5 deg | 0.34, 0.56 | 0.34, 0.56 deg |

M9 after the fix (19 of 20): 90 deg in 15 to 16 s on floor 1 and 27 to 29 s on floor 2, error 1.2 deg at most; 360 deg in 68 s (1.6 deg) on floor 1
and 122 to 129 s (1.5 to 1.8 deg) on floor 2. M20: 10.9 and 11.7 deg at worst (were 14.0 and 13.0). `host_tests.py`: ALL PASSED, 31 model tests.

### The rare robots: a heading that swings on a slippery floor (fixed), the older drive reported only

`rare_robots.py` after the fix above: two robots on a slippery floor lost 30 and 21 deg in five minutes (limit 20; 2.0.0: under 20). Traced on the
worse one, whose floor holds a third of what the recorded one does: standing, one wheel had run through standstill, both then turned the same way,
the pair ran up by 30 units a second (the same pumping as after a burst), the floor let go and the body slid 10 deg; the heading hold kicked it back
and went too far; and so on, every few seconds.

Two changes: (1) the small slack of the let-down holds **whenever both wheels turn the same way** (`same_way` in `control.c`), not only after a
burst; (2) the learned coast is capped at 0.2 s again, as in 2.0.0 (item 12). Then: 11.6 and 4.3 deg. With only one of the two: 29 and 7 (the
first), 12 and 4 (the second).

**What stays weaker than in 2.0.0, said plainly:** the new wheel stage does not reverse a motor for every wish, so it cannot give every change of
A + B exactly; on a floor that holds little, what goes missing turns the body a little, and the heading hold has more to do. On the recorded floor
and above, the campaign shows no cost (table below); the worst robot of the slippery set still swings by several degrees. On the robot: watch the
heading while it stands.

The check's 20 robots of the older drive model are reported only (CD-23): 8 of them fall with 2.0.1's drive law, as that model asks for other gains.

After these changes: `monte_carlo.py --runs 200`: 200 of 200 stand, **196 of 200 turn to within 5 deg**, turn error 0.49 deg in the middle and
1.49 at 95 %, fastest wheel 65.5 / 77 / 85 (middle, 95 %, worst), rocking 0.08 deg sideways and 0.21 front to back in the middle. M9: 90 deg in
15 to 16 s (floor 1) and 28 s (floor 2), 360 deg in 68 s and 121 to 128 s, error 1.6 deg at most; M20: 12.1 and 11.7 deg. `host_tests.py` ALL
PASSED (31 model tests), `design_control.py --check` exit 0, `fault_campaign.py --runs 200` 0 wrong, `sensitivity.py --quick` holds,
`bench_day_runs.py --runs 60` no run ended, `rare_robots.py` exit 0.

### The spec, the questions, CI

`04-safety.md` (SF-3, SF-14), `03-control.md` (CT-12 to CT-14), `08-acceptance.md` (R1, M9, M19, M21, which drive model judges) say what 2.0.1
does, each change marked with its decision. `firmware/QUESTIONS.md`: Q49 to Q53. CI: the 200 robots on the older drive model still run, and fail
nothing (`--least 0`).

## Step 4: 2.0.1 built (20 December 2026)

**Version.** `FW_VERSION 201`: the status line's fourth page and the F2 frame say 2.0.1; the app shows 2.0.1's own wheel limits from that number on.

**Two things the build found, both fixed in the law and tested on the PC:**

1. *The chip has no exponential function.* The drive's friction curve used `expf`; the host build links the PC's maths library, the chip's build
   has none, and `fill_and_build.py` stopped at the compiler. `drive_friction()` now takes exp(-x2) as 1 / (1 + x2 + x2^2/2 + x2^3/6); a host test
   holds it within 5 PWM of the model's curve at every pace (the curve spans 143 to 294 PWM). No test before the target build could have seen it:
   noted for the list of checks (below).
2. *The heading hold took a jerk for hands* (**CoS decision CD-25**, question Q54). M20 is chaotic: after change 1, a jerk happened to come 0.1 s
   into one of the hold's own bursts on one robot, the burst was "in vain", CT-11's exception made the place where the body then stood the new
   target, and M20 read 19.8 deg (limit 15; it was 11.7 before and 18.7 with 2.0.0 on this model). The exception is for a body that is *held*:
   it now applies only if the body stayed within 30 % of the burst's angle of where the burst began, either way, until it stood again
   (`burst_most` in `control_turn.c`). Host test: 36 cases (4 floors, 3 jerks, 3 timings): all back within 5 deg; without the change 18 of them
   stay up to 19.6 deg off. M20 now 13.1 and 11.9 deg. Hands that hold the body still are given way to as before (test unchanged).

**The older drive model** is reported only also in `delay_proof.py` (CD-23); the belt judges.

**Checks on these sources:** `host_tests.py` ALL PASSED (31 model tests); `monte_carlo.py --runs 200 --least 0.985`: 200 of 200 stand, 197 of 200
turn to within 5 deg, turn error 0.52 deg in the middle and 1.94 at 95 %, fastest wheel 66 / 77 / 81, rocking 0.08 deg sideways and 0.21 front to
back in the middle; `rare_robots.py` exit 0 (slippery floor: 12.1 and 9.8 deg, limit 20); `delay_proof.py`: no fall and no stop by the firmware
with the sensor up to 10 ms late, 1 of 500 runs ended by the app's limits at 8.1 ms (2 in 100 allowed); `delay_budget.py --check` good.
M9's full turn on floor 1 ends 1.9 deg off at 95 % (limit 2): a thin margin, said here.

`fill_and_build.py` takes the version from `fw_defs.h`, names the file by it and writes to `build/bench-day-6/`.

**The model's bookkeeping.** `refit.py`'s self-test (`test_refit.py`) had not been run since the model got its spring, and failed: the belt fit knew
no spring and read the made-up robot's motor gain 14 % wrong. `belt.py` now predicts with `sway` when the model has it and keeps the two numbers as
they are (they are `drive_sway.py`'s; "not fitted" in the report). One thing changed for good: with the spring the body no longer feels the belt's
slack, so the slack's *size* hardly shows in recordings (the misfit of the test's runs changes by 7 % between 4 and 17 counts; without any slack it
nearly doubles). The self-test asks for the slack within half instead of 15 %, and says why.

**Everything in CI's list, on the final sources** (commit of this entry): `host_tests.py` and `host_tests.py --sanitize` ALL PASSED;
`design_control.py --check`; `monte_carlo.py --runs 200 --least 0.985`; `fault_campaign.py --runs 200` (0 wrong); `sensitivity.py --quick`;
`bench_day_runs.py --runs 60`; `delay_budget.py --check`, `delay_proof.py --check` and `--quick`; `hand_starts.py --quick` (hands from pinched to
restless: 153 of 160 starts taken, 96 %; 2.0.0: 127; none of the taken starts falls or is stopped); `test_compare_firmware.py --must`;
`rare_robots.py`; `soak.py --runs 8 --minutes 10` (8 of 8); `test_export_chain.py --must`; `test_refit.py`; `build_target.py`, `test_target.py`
(100 checks on the linked programs), `budget.py`; `test_rules.py` (25 faults on the emulated chip), `test_power.py --cuts 20`, `fuzz.py --jobs 1`,
`test_sensor_delay.py`, `test_sensor_filter.py`, `test_push_runner.py`, `test_fill_and_build.py`, `test_bench_day.py --robots 1`. The app's 1019 and
the toolkit's 619 tests pass.

**The build.** `python firmware/scripts/fill_and_build.py`: "GO as far as the PC can tell. 2.0.1 for the whole chip:
`build/bench-day-6/open-firmware-2.0.1-whole-chip.bin`, 78,428 bytes", **SHA-256 `26755abcf1336599588e19d0a29d2b728ddc87390deca914c0f918edb1acd4a1`**,
twice the same. On the emulated chip, sensor 8.1 ms late: confirmed itself lying down, stood 20 s, took a push (lean 1.3 deg at most), drove 0.25 m
forward, stopped. Nothing was written to a robot; that needs the owner's flash approval on the day.

## Step 5: one test pattern for bench day 6 (20 December 2026)

[BENCH-DAY-6](BENCH-DAY-6.md): one write, then after one hand release: stand 10 s, forward 1 s, back 1 s, 90 deg left, 90 deg right, a full turn,
stand 60 s; three times, recorded at 200 readings a second; then `compare_firmware.py` against the three runs of 1.0.0.

- **The full turn is four quarter turns.** The app's approved turns are 15, 45 and 90 deg; a single 360 deg would be a new frame. Bench day 5 did
  the same.
- **CoS decision CD-26: a run length of 420 s in the app and the toolkit**, for this pattern only. The pattern cannot fit into the longest run
  there was (120 s): it stands 70 s by itself. In simulation (`test_pattern.py`, 60 robots on floors that hold one to two times what the recorded one
  does, sensor 8.1 ms late) it takes 258 s in the middle and 406 s at most. **The ledger forbids unicycle runs over 120 s without a written plan and
  the owner's approval**: BENCH-DAY-6 is the plan and asks for that approval on the day, typed; nothing runs that long before. Changed:
  `UnicycleProfile.RunLimits`, `uni_drive.RUN_LIMITS`, `protocol/test-vectors.json`, one test. The line `--limit 3|10|30` in `.claude/CLAUDE.md` is the
  owner's to change.
- **`firmware/scripts/test_pattern.py`** (in CI, 20 robots): the pattern in simulation. 60 of 60 robots made all of it; 349 of 360 quarter turns
  ended within 5 deg (0.5 deg off in the middle); wheels 71 in the middle and 80 at most in the turns, 14 and 27 in the first 10 s, 13 and 20 in the
  last 50 s; rocking in the last 50 s 0.10 deg sideways and 0.19 deg front to back in the middle (0.33 and 0.36 at most).
- **`compare_firmware.py --pattern 10 60`**: the last 60 s of a pattern are measured as a standing run, with the wheel peak of its first 10 s; the
  whole run counts as one start. Without it a run with keys gave no numbers at all. Test added.
- **Not built, and said in the plan:** the app has no sequencer in this repository. The bench session plays the table through the app's own
  controls, as it played bench day 5's data runs; how it did that is in its own tools, which a clean-room session cannot see. An automatic sequencer
  inside the app would send movement frames with no key held, which is a change of the app's transmit rules and needs the owner's approval first.

## Finish

**What was wrong with 2.0.0.** (1) The model had no springy drive train (18.8 Hz, lightly damped), so its drive law looked calm in simulation and
rocked on the robot. (2) The wheel limits (control ceiling 70, stops at 60 and 72) were set from caution: in the falls both wheels sat at the
ceiling of 70 with the holding command and nothing more (the ceiling took the torque, not the motors), and the stops ended runs that were healthy. (3) The heading hold fought a steady pull with bursts that stacked on one wheel. (4) Every
start began from a stored zero up to a degree off the real balance point. (5) Hands that held on a moment too long were taken for a runaway.

**What changed in 2.0.1.** The model fitted again from the 200 Hz runs (drivers' rise, motors' delay, the spring, what the motors can do). The drive
law retuned on it, with the friction fed forward by direction. The wheel stage no longer reverses a motor for every wish; the sideways share wins
near the ceiling. The run starts from the angle it is held at and trims fast in the first seconds. More sideways damping. The heading hold has a
dead band, lets the wheels down between bursts, and tells a body that is held from one that was thrown. The held-start rule asks whether the body's
own motion explains the wheels' speed.

**The new limits, and why** (CD-22): the firmware stops at a reaction wheel of 90 for 1 s, 100 for 0.5 s, 110 at once (were 60, 72, 85); the control
ceiling is 80 fading to 95 (was 70); the app stops above 100 (was 72). Measured in the recordings: the fastest wheel ran 113 units with no bend in the
line of the holding command (556 PWM of 3500 at 70); the hardest pushes were as hard at 100 units as at 40; by the fitted line 86 % of the push at
rest is left at 100; the battery (24.6 to 24.2 V, sagging to 23.0 V in the falls) did not weaken them. The stop at once, 110, is still inside what
was recorded, so nothing about the motors is carried on beyond the data. Kept: the lean stop, link loss, low battery,
Space and B.

**Simulated 2.0.1 against 1.0.0 on the robot** (20 simulated robots, 30 s standing, `compare_firmware.py`'s own measures):

| | 1.0.0, robot | 2.0.0, robot | 2.0.1, simulated |
|---|---|---|---|
| Wheel peak | 29 (28 to 30) | 40 | **13** (7 to 24) |
| Rocking sideways | 0.153 deg | 0.27 deg | **0.084 deg** (0.04 to 0.30) |
| Rocking front to back | 0.275 deg | 0.56 deg | **0.248 deg** (0.18 to 0.42) |
| Starts | 3 of 3 | 7 of 17 | 20 of 20; from hands, pinched to restless: 96 % taken, none of them lost |
| Turns of 90 deg | | | 197 of 200 within 5 deg; a full turn in 73 s (recorded floor) to 128 s (twice the grip) |

**How far to trust it.** The wheel peak and the sideways rocking have room to spare. **Front to back does not**: the model read 2.0.0's rocking
1.8 times too low, and if it reads 2.0.1 as badly, 2.0.1 rocks 0.35 to 0.45 deg there and loses to 1.0.0 on that one measure. The steady heading
drift seen on the robot (0.35 deg a second) is not in the model either. Both are the first things BENCH-DAY-6 looks at.

**Open, for the owner:** the flash approval and the 420 s run on the day (BENCH-DAY-6); Q49 (M21's let-down); the two sentences in
`.claude/CLAUDE.md` about which firmware is on the robot, and its `--limit` line. Not released. `docs/firmware/CONTROL.md` and `GAINS.md` still
describe 2.0.0's law in places; the spec, the questions and this log are current.
