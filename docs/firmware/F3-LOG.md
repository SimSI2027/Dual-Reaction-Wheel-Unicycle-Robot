# F3 log: a 2.0.1 that beats 1.0.0

Running log of session F3 (2026-12-20, night), newest entry last. Clean-room mode. No robot, no flashing, no release. The order: 2.0.0 balances on the
robot but worse than 1.0.0 ([BD5-FINDINGS](BD5-FINDINGS.md)); with the data we have, re-fit the model, set the wheel limits from what the motors can do,
retune, build 2.0.1, and write one short test pattern for the next bench session.

"CoS decision" = decided by this session for the owner. Numbered on from [F2](F2-LOG.md) (CD-11 to CD-20).

Before any change: `host_tests.py` ALL PASSED on commit `f79200b`.

The clean-room guard blocked one shell command of this session (a recursive text search started from the repository's root, which also holds what
this mode may not see). Nothing private was read or looked for; the search was done with the search tool on named folders instead.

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

All in [the data pack's motors.md](../research/data-pack/results/motors.md), made by `scripts/motors.py`; the model's code is `dyn.driver()` and `dyn.ring()`.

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
