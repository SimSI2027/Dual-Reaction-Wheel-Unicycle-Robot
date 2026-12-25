# Plant model of the flywheel unicycle

Our own model, written and fitted in this project to our own recordings (the runs of 2026-12-13 in this pack). It contains no code,
constants or text of the robot's vendor. Equations: [`dyn.py`](dyn.py). Parameters: [`params.json`](params.json). A plant you can
step: [`plant.py`](plant.py). Python 3.10 or newer with numpy.

## What it models

The robot stands on one drive wheel. Two flywheels, mounted about 30 degrees from vertical, push it sideways (the difference of their
accelerations) and turn it (their sum); the drive wheel balances it front to back.

| Part | Model | Numbers (`params.json`, nominal) |
|---|---|---|
| Each flywheel | a motor that pushes but does not hold back: forward push once the command exceeds what the present speed needs (`b·|s| + c`), braking when the command is reversed, friction with the driver on and off, a delay of about 2.5 ticks | `side.fa`, `side.fb` = (push gain, speed term, dead band, brake gain, brake dead band, friction on, friction off); `side.lagf` |
| Sideways (roll) | inverted pendulum, `w2r` = 68 1/s², pushed by `kr` × the difference of the flywheel accelerations | `side.w2r`, `side.kr`, `side.dr` |
| Heading (yaw) | reaction of both flywheels together (`kz`), floor friction: Coulomb (`cz`, less while the drive wheel rolls: `czv`) plus viscous (`dz`) | `side.kz`, `side.cz`, `side.czv`, `side.dz`, `side.kyv` |
| Front to back (pitch) and the drive wheel | inverted pendulum, motor lag and delay, Stribeck friction (the dead zone of the drive motor), play between motor and wheel | `pitch.*` (13 numbers) |
| Balance point | moves with the place on the floor (a slow pattern of 0.7 deg) and a little with the driving speed | `place.*` |
| Sensors | rounding, noise, the cut of the flywheel reading towards 0, small random jolts | `sense.*` |

`params.json` holds the nominal plant and 14 variants (`spread`) that together span what the recordings allow. Variants 9 to 14 carry
pitch fits that fell over in at least one training condition (entries 9 to 14 of `plant.load("spread")`, where 0 is the nominal plant): they are the hard end of the spread, not typical robots.

## How it was fitted

- Flywheels: on 0.5 s windows of recorded motor command and speed.
- Sideways: from the free fall after each stop (gravity term and reaction).
- Heading: from recorded spins and the turn rate.
- Front to back: on the closed-loop behaviour of ten training runs. This step used a mirror of the robot's control law to recover the
  motor commands' effect; that mirror is not part of this pack (it is derived from the robot's own program).
- Four runs were held out of every fit: `2026-12-13-u10-2-00`, `u10-4-00` (a runaway during a held spin), `u10-5-01` and `u10-11-00`.

## How well it fits

Reproducible from this pack: `scripts/model_check.py` (open loop, 0.5 s ahead, recorded commands in). Flywheel speeds: r² 0.96 to 1.00
on every run, held-out runs included, against 0.45 to 0.95 for the baseline "the speed stays as it was". Heading change: r² 0.73 to
0.89 on runs with turns. See [`results/model_check.md`](../results/model_check.md) and [figure 6](../figures/fig6_model.png).

Measured earlier in this project, with the control-law mirror in a closed loop (not reproducible from this pack alone), model divided by
recorded, held-out runs:

| Measure | Ratio, median (range) | Usable for |
|---|---|---|
| Fastest flywheel in a run | 0.99 (0.79 to 1.21) | yes |
| Flywheels turning together, maximum | 0.94 (0.75 to 1.10) | yes |
| Speed gained per second in a held spin | 0.80 (45 against 56 per second) | yes, as a lower bound |
| Front-to-back sway while standing | 1.20 (1.13 to 1.21) | roughly |
| Sideways sway while standing | 0.34 (0.15 to 0.67) | **no**: the model is 3 to 5 times too quiet |
| Drive dead zone, rocking at rest | wheel breaks away at 710 to 780 PWM in the model, 450 to 520 on the robot | **no** |
| The 14 Hz shake of the drive loop | about 10 Hz and a third as strong | only that it exists |

So: runaway yes or no, flywheel speeds, wind-up and stop times may be claimed from the model within about 25 %. Sideways sway, the drive
dead zone and the size of the shake may not.

## The slack belt (added 2026-12-15)

The drive part of `params.json` has the motor turn the wheel directly (play: 0.2 counts) and explains the late answer by a long delay
(4.5 ticks). The recordings say otherwise: **8 to 10 counts of slack, 10 ms of dead time and a slower motor**
([belt.md](../results/belt.md), [figure 7](../figures/fig7_belt.png)). So there is a second drive: `plant.load(belt=True)`, equations in
`dyn.belt_step`, numbers in `belt.json`, made by `scripts/belt.py --fit` from the recorded commands alone, with the same four runs held out.

- `load()` without `belt` is unchanged, so everything measured with it before can still be reproduced.
- The fall (`w2`) and the gyro noise (`ng`) of each variant are kept; motor, belt and the wheel's push on the body are new.
- The wheel breaks away near 370 PWM with a loose belt. In the table above the older drive needed 710 to 780, the robot 450 to 520.
- Not fitted in a closed loop, unlike the older drive: only 0.15 s ahead.

## The body without small-angle shortcuts (added 2026-12-15)

`dyn.side_step` and `belt_step` take sin x = x and cos x = 1 and keep leaning, pitching and turning apart. `plant.load(belt=True, full=True)` has
the same motors and the same fitted numbers, but one rigid body with two spinning wheels in it ([`body.py`](body.py)). For small motions it is the
old model.

- **What is new**: gravity with the sine, the wheel's push with the cosine; the gyroscopic torques of the reaction wheels; the push to the outside in a curve; the rest of rigid-body
  mechanics. And a blocked reaction wheel no longer pushes the body.
- **Checked against the laws it must obey**: energy and turning momentum are kept, Newton's law holds while it rolls and turns (`BODY` in `firmware/tests/model/acceptance.py`).
- **Seen in the recordings**: pitching with both wheels spinning the same way pushes the body sideways, with the sign body.py gives it, 4 to 5 times its uncertainty (25 runs, [coupling.md](../results/coupling.md)).
  The size asks for a ratio of the inertias of about 0.3, where the mounting angle says 0.6. The push to the outside in a curve shows as well, with 77 to 96 % of the computed size.
- **Three ratios of inertia are reasoned, not fitted**: near upright they cancel out of everything the recordings show. The Monte Carlo varies them.

`load()` without `full` is unchanged.

## Carpet and slope (added 2026-12-16)

`dyn.ground()` puts a floor under the drive wheel that resists rolling, rises or falls. **Not fitted: no recording has it.** It is statics on the numbers above:

- `resist`: rolling resistance, given as the lean it can hold, in degrees; that is also the lean it takes to roll on. The one hint from the robot: on the owner's carpet it stood still
  2.9° off its balance point with almost nothing commanded ([findings](../../../devices/unicycle/findings.md), U7). `slope`: degrees, positive uphill.
- The motor has to carry the load while the belt is tight. While it is loose, the load slows or rolls the wheel alone. The motor's torque on the wheel also acts on the body; its share follows from `lever` in `body.py`.
- At 3000 PWM the wheel then does 25 instead of 31 counts a tick on a carpet of 3° (older drive model: 15.2 instead of 16.3).
- Left out: a body that leans with the wheel stuck is not held by the motor's own friction, as the real one was. Both at 0, which is the default, changes nothing.

Test: `FLOOR` in `firmware/tests/model/acceptance.py`, against statics; the C port is compared with it in `PORT`.

## Hands that give way, and the air (added 2026-12-16)

`held` alone is a clamp. With `hands = (Hz, damping ratio, play in deg)` the body is held by a spring with a damper and some play, on all three angles, from where it was taken (`dyn.hand`). **Not fitted: nobody
measured hands.** In the air (`held = 'air'`) the drive wheel then neither pushes nor turns the body; the small reaction of its own inertia is left out, and the floor's friction is gone. On the floor the wheel stays blocked, as with the clamp.

For the clamp, too, the simulated accelerometer (`firmware/tests/model/world.py`) no longer feels the drive wheel in the air. Until then it did, and M14, M16 and M19 were easier than they should have been.

Tests: `HANDS` against statics, `PORT` for the C port.

## Fitted again from new recordings (added 2026-12-16)

`scripts/refit.py` does it, and `firmware/scripts/new_recording.py` calls it after an import. The numbers go to a folder of their own; `UNICYCLE_MODEL=<folder>` makes `plant.load()` read them
from there, and `model/` changes only by decision.

- **Fitted**: both reaction wheels with their motors, the heading, the drive with its belt, the balance point. The spread moves along with the nominal numbers; the belt's is fitted anew unless `--quick` is given.
- **Not fitted**: how fast the body falls (`w2r`, `w2`) and what a reaction wheel's push does sideways (`kr`). While the robot stands, the balance law hides them: a fit to the 25 long runs gives
  4 1/s² instead of 68. They belong to the body and change only with it. The noise and the older drive stay as well.
- **Near a standstill nothing is fitted**: a speed that reads 0 is anything between -1 and 1, and friction then decides differently in the model than it did on the robot.
- **On the 30 runs of this pack** it finds the belt's numbers again in every digit and the reaction wheels' within 3 % (braking 18 %), and says "the same". It would have the floor hold the robot a
  little more against turning (`cz` 75 instead of 60, `kz` 2.3 instead of 2.1). That helps two of the four runs that judge it, so the numbers in use stay.
- **On a made-up robot** with other numbers, recorded in the simulation, it finds them: `firmware/scripts/test_refit.py`.

## The drivers' rise, the motors' delay and the ringing frame (added 2026-12-20)

The open firmware 2.0.0 balanced on the robot on 2026-12-20, worse than 1.0.0, and the model above told its wheels' speed half a second ahead to
17 units where it tells the older programs' to 1. 2.0.0's commands change sign almost every tick, at 40 to 50 Hz; no older program's ever did.
Its runs showed three things no smooth command can show ([results/motors.md](../results/motors.md), `scripts/motors.py`):

| What | In the model | Numbers |
|---|---|---|
| **The reaction wheels' drivers let the size of a command rise only so fast**, drop it at once, and begin at nothing after a reversal | `dyn.driver()`, before the delay | `side.rise`: 81 (A) and 106 (B) PWM a tick |
| **The motors answer sooner than fitted before**: the half-second windows hardly see the delay, the phase of the wheels' answer at 40 to 50 Hz does | `side.lagf` | 0.80 ticks (was 2.47) |
| **The frame rings near 48 Hz under the reaction wheels' torque, and the angle sensor sits on it**: the roll gyro reads up to 20 times the rigid body's answer there | `dyn.ring()`: one mode, added to what the sensor reads sideways; the body does not feel it | `side.vib`: 48.1 Hz, damping 0.077, 3.3 deg/s2 per unit/s2 of A - B |

The motor behind the driver is the one the model had; its seven numbers per wheel moved little. With them the older runs are told as before (0.97 and 0.98 units,
held out 0.97 and 1.10) and 2.0.0's to 3.6 to 4.2 instead of 17. Without `rise` (0 or absent) and `vib` (absent) the code is the model as it was.

**How far it is right.** Simulated, firmware 2.0.0 now does what it did on the robot: its commands change sign in 34 % of the ticks (robot 35 %) with a line at 45 Hz (48),
and on the spread plant with the sharpest frame it falls after 5.8 s and runs a wheel to 70 in a held start. It still swings less than the robot did
(command 570 against 760 PWM, wheel peak 17 against 44 on the nominal plant): the model is not the careful side there, and a control law must not
lean on the difference. Which of the three numbers is short is not known; the gain of the frame is already the upper end of what its measurement allows.
The fifteen plants of `params.json` carry the six runs' own frames, one after the other.

## The tyre (S23, 2026-12-21)

Fitted by `scripts/tyre.py` to the standing runs at 200 a second, [results/tyre.md](../results/tyre.md):

| What | In the model | Numbers |
|---|---|---|
| **Rolling resistance**: a push against every rolling, built up over some counts after each reversal | `dyn.py`, `pitch.tyre` | 36 deg/s2, 25 counts |
| **The contact patch** holds the heading as a spring that gives way and lets go a little with every count rolled; and a steady twist | `side.patch` | 202 deg/s2, 1.36 deg, 170 counts, 2.6, -25 deg/s2 |
| **Slow pushes** for what is still unexplained, below about 1 Hz | `sense.unrest` | 14 deg/s2 front to back, 16 sideways; set, not fitted |

The third row is there so that a simulated 2.0.0 rocks as the robot did; it is not an explanation. The patch comes from runs in which nobody turned. The recorded spins and
turns are told as well or better by the friction before it (`world.SPINS` in `firmware/tests/model/`). The simulated heading creeps at up to about 0.1 deg/s, the robot's did at
0.13 to 0.35: **the drift is still told too small.** What twists the robot is open (QUESTIONS.md, Q56).

## Where it disagrees with the robot (found later)

| Quantity | Model | Robot |
|---|---|---|
| Heading kept from a short turn of the reworked firmware 1.0.0 | about 8 deg | about 2 deg: the body turns back after the turn is cut ([figure 3](../figures/fig3_turn.png)) |
| Balance point | fixed (2.9) plus a slow place pattern | 2.5 to 3.6 deg, changing between runs and sessions ([figure 1](../figures/fig1_balance_point.png)) |
| Held start | flywheels at about 100, stopped in 0.33 s | 92 to 101, stopped in 0.30 to 0.61 s: agrees |

## Using it

```python
import sys; sys.path.insert(0, "model")
import plant
p = plant.Plant(plant.load())          # nominal; plant.load("spread")[i] for a variant
p.reset(roll=3.0, pitch=1.0)           # standing at these readings
s = p.step(pwm_a, pwm_b, pwm_c)        # one 5 ms tick; s["roll"], s["gyro_yaw"], s["enc_a"], ...
```

Faults can be switched on at any time: `p.held = True` (hands hold it), `p.block_a = True` (a flywheel cannot turn), `p.floor = 2.0`
(more floor friction against turning), `p.push(roll=..., seconds=...)`. Units and signs are those of the data pack's CSV columns.

## What turns the robot, and the sensor's misfit (S25, 2026-12-21)

Bench day 6 did what the model of S23 did not: the heading swung 28 to 35 degrees in the first forward drive, right turns took up to 46 s, the heading crept, and after moves the
body rocked two to four times as much front to back. Fitted again from those runs (`scripts/turning.py`, `results/turning.md`); what is new:

- `side.kyv` -18: a wheel that rolls turns the body, forward to the right, by 18 deg/s2 for each count a tick. It was -2.4.
- `side.kyv_most` (optional; flight 1, 2026-12-24): the twist grows with the wheel's speed only up to this many counts a tick. On the robot rolling wound the reaction
  wheels by 7.4 units a second at 0.10, 0.20 and 0.26 m/s alike, where a twist by speed alone gave six times that at 0.3 m/s. The fitted model has no such entry (it was
  fitted at 0.09 m/s, under the bound); `motion.py` and the demo page set 5 counts a tick.
- `side.patch_rocks` (optional; flights 1 and 2, 2026-12-24, `results/flights-1-2-fit.md`): fresh rubber comes under the wheel only as it rolls on one way. A wheel that
  only rocks to and fro within this many counts keeps most of its patch's twist: what rolling lets go is multiplied by (u / patch_rocks)^2, u being the counts rolled one way,
  up to patch_rocks. The model as fitted on the bench has no such entry (every count let go, as before); `motion.py`'s flight robots and the demo page set 35 counts, with a
  patch of 334 deg/s2, 1.0 deg, 16 counts, 0.71 a second and kz 3.15.
- `side.patch` 405, 3.3, 64, 2.2, +20: the tyre holds twice as much as thought while the wheel stands, and lets go nearly three times as fast while it rolls.
- `sense.wander` [5, 15, 0.04]: a twist about the vertical that wanders (deg/s2; more for each count a tick; Hz). What it is, is open: the USB cable is possible.
- `sense.tilt` [2.2, -0.5]: how far the accelerometer's upright is from the gyro's, deg. In a turn the gyro then shows a pitch that is not there.
- `sense.unrest` [5, 8, 2.5]: the slow pushes above are weaker and quicker than S23 had them (14, 16, 1), chosen on 16 calm stretches of the real runs.
- `tyre` [60, 30, 4] (was [36, 25]): it resists more than thought while the wheel stands, and only half as much at 4 counts a tick. So a lean that suits 12 counts a tick drives it to 20.
- The simulated sensor sits 165 mm above the floor and an encoder count is 0.067 mm, as measured on bench day 2; until S25 the tests had 150 mm and 0.2 mm.

With this the simulated 2.0.2 plays the pattern as the robot did: `results/pattern-bd6-s25.md`, 80 robots beside the three real runs.

**Where it falls short**: in the middle robot the drive's swing (2° against the robot's 28 to 35) and the creep while standing (2° in a minute against 7 and 49) are too small; only a robot in twenty shows them as large. A twist the model does not know, the USB cable perhaps, may be the rest.

**F4, the twist with cable and robot apart** (`scripts/twist.py`, `results/twist.md`; bench day 7 had one run without the USB cable): the steady twist and the
wandering one were the cable's. What the runs with the cable share is +7 ± 10 deg/s2, no steady twist; the rest is 45 deg/s2 large (sd), changes sign within a run
and lasts about 18 s. Without the cable both reaction wheels together stayed within 1 of zero for the last minute. So `firmware/scripts/test_pattern.py`'s bench
robot has, without a cable, a steady twist of 0 (spread 10, a guess) and no wander; with one, the wander and the slow twist as pushes about the vertical, one a
second. On the two runs no number came from, the model's error fell to 0.71 of what it was (five measures, one score, QUESTIONS.md Q59). `monte_carlo.py`'s robots
keep the wider twist and the wander: the acceptance campaign stays as hard as a robot with a cable. Open: the twist without a cable while the wheel rolls or the
robot turns (no heading was recorded without the cable; bench day 8's fast data will have it).

**Where it is a guess**: no recording has a drive of more than 1.1 s. What it says of the wheel above some 10 counts a tick (the floor lets go, the body spins) is the fit carried on beyond the data.
