# The algorithm

How the unicycle robot balances, drives and leans into curves by **one law computed from a model of the robot**, written for a student who knows
Newton's laws and a little linear algebra. Built in session F23 (2026-12-28; [the log](firmware/history/F23-LOG.md)); in the firmware from 3.2.0 on. **3.3.0 (F24, [log](firmware/history/F24-LOG.md)) keeps the law and
changes the rules around it, as a set of its own: every order is taken at once** (chapters 6 and 9).

**[Push the simulated robot and look inside the law, in your browser](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/algorithm/).** For outside testers: [check it yourself](VERIFY.md).

**Every claim here has a check that anyone can run:**

```
python scripts/verify_algorithm.py          # about ten minutes (a slow computer: half an hour): PASS or FAIL for each claim, with the numbers
python scripts/verify_algorithm.py --quick  # 20 seconds: without the fit and the simulated flights
python scripts/verify_algorithm.py --full   # some minutes more: also the simulated lab and three old versions
```

It needs Python with the packages of `firmware/requirements-tools.txt` (numpy, scipy, a C compiler) and nothing else: the recordings are in this
repository. **The project's CI runs it on a fresh Linux machine at every push** (the job "The algorithm's proof", in four parts side by side: `--part 1` the model, the law and the C code, `2` the fence, `3` set 9's lean and circles, `4` set 10: silk, the endless eight, flight 14 whole), so "anyone" has been tried.

**Flown and simulated are never mixed.** FLOWN means read from recordings of the real robot (flights 6 to 8, in
`docs/research/data-pack/incoming`). SIMULATED means the firmware's own C code run against the model on a PC. **The algorithm flew for
the first time on 2026-12-29** ([flight 9](firmware/history/FLIGHT-9-LOG.md)): better than the old law in seven of the lab's eight pairs, no fall in eight runs. **On 2026-12-30 its later sets flew** ([flight 10](firmware/history/FLIGHT-10-LOG.md)): 26 minutes, two falls and two hits at the wall. **3.6.0 (F27, [chapter 9](#360-room-to-catch-itself-which-way-is-forward-the-law-in-every-arc-set-7-f27-flown-on-flight-11)) answers both: the planned speed follows the room the wheel needs to catch the body, and the robot keeps its direction. It flew the same evening ([flight 11](firmware/history/FLIGHT-11-LOG.md)): 43 minutes, no fall; its direction still moves.** **3.7.0 leans to move ([its chapter](#370-lean-as-the-way-to-move-set-8-f28-flown-on-flight-12)) and flew on 2026-12-31 ([flight 12](firmware/history/FLIGHT-12-LOG.md)): it came back from 15° front to back and 13.9° sideways; its motor, not its law, ends the lean.** The figures below are from before both unless a line says FLOWN. What is a gamble is said in [chapter 11](#11-limits-and-what-is-a-gamble).

| | |
|---|---|
| The model, its equations | [`algorithm/model.py`](../algorithm/model.py) |
| Its numbers, each with its source | [`algorithm/params.json`](../algorithm/params.json), written by [`algorithm/fit.py`](../algorithm/fit.py) |
| The test on flights no fit saw | [`algorithm/predict.py`](../algorithm/predict.py) |
| The drive's play against the flown recordings | [`algorithm/play.py`](../algorithm/play.py) |
| The law: gains, margins, rank | [`algorithm/law.py`](../algorithm/law.py) |
| The planner's arithmetic | [`algorithm/planner.py`](../algorithm/planner.py) |
| Arcs under the law: the feedback without the tie, its plan, its check (F26) | [`algorithm/turn.py`](../algorithm/turn.py); set 5 against set 6 on the firmware: [`algorithm/live/turns.py`](../algorithm/live/turns.py) |
| The fastest leg and stop the model allows, the sensitivity peaks (F26) | [`algorithm/limit.py`](../algorithm/limit.py) |
| Room to catch itself: the law against the model's own equations; which way is forward, flown and simulated; real walls under set 7, simulated (F27) | [`algorithm/room.py`](../algorithm/room.py), [`algorithm/forward.py`](../algorithm/forward.py), [`algorithm/live/walls.py`](../algorithm/live/walls.py) |
| The firmware's numbers, generated | [`firmware/core/control_alg_gains.h`](../firmware/core/control_alg_gains.h), by [`algorithm/generate.py`](../algorithm/generate.py) |
| The firmware's code | [`firmware/core/control_alg.c`](../firmware/core/control_alg.c); the lab: [`firmware/core/control_lab.c`](../firmware/core/control_lab.c) |
| Random orders, shoves, every rule on trial, the edge of falling, flight 9's day with its score (F24) | [`algorithm/live`](../algorithm/live) |
| The pictures of this page, from the model and the recordings | [`algorithm/pictures.py`](../algorithm/pictures.py) |
| Simulated flights | [`algorithm/fly.py`](../algorithm/fly.py), on [`algorithm/robot_world.py`](../algorithm/robot_world.py) |

## 1. The robot, its axes, signs and units

One drive wheel on the floor (33 mm radius, a belt from its motor). Two reaction wheels, A in front and B behind, leaning together like a roof.
Spun **against** each other they tip the body sideways; spun **together** they turn it about the vertical. The drive wheel holds it up front to
back, as a broom is balanced on a hand.

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/algorithm/axes-dark.svg"><img src="assets/algorithm/axes-light.svg" width="830" alt="Three views of the robot: from its right side with the pitch forward, from behind with the roll to the left, from above with the heading to the left; the forces and the three equations"></picture>

| Quantity | Symbol | Positive | Unit in the firmware | One unit is |
|---|---|---|---|---|
| Roll (sideways lean) | φ | to the left | degree | |
| Pitch (lean front to back) | θ | forward | degree | |
| Heading | ψ | to the left (counter-clockwise from above) | degree | |
| Drive wheel's speed | v | forward | counts a tick | 0.0133 m/s (3,117 counts a turn, 5 ms a tick) |
| Drive's command | u | forward | PWM, ±6,048 | (the recordings' `pwm_c` has the other sign) |
| A − B, "opposed" | d | tips the body to the left when it grows | units | 1 unit = 20 encoder counts a tick of a wheel |
| A + B, "common" | c | turns the body to the right when it grows | units | |
| Time | | | tick | 5 ms |

## 2. The model

One set of equations for the whole robot ([`model.py`](../algorithm/model.py), function `step`). Angles in degrees, so g appears inside the
constants.

**Front to back** (an inverted pendulum on a wheel):

```
θ'' = w2 sin θ + c v' − rr z_r          the body falls with w2; a wheel that accelerates forward tips it back (c < 0)
v'  = (kv u_a − v)/τ − fc sign(v)        the motor: speed follows the command with the time constant τ; friction fc
u_a' = (u − u_a)/ta                      the driver's own short lag
```

A wheel that stands sticks: it starts only when the command exceeds the static friction fs.

**Play between motor and wheel** ([`model.with_play`](../algorithm/model.py), [`play.py`](../algorithm/play.py); chapter 3 says why). The encoder
sits on the motor, and between motor and wheel are the belt and the gears. Inside their play g the motor turns alone, with its own small share s
of the inertia, and the wheel coasts; at either end of the play both move as the one mass above:

```
inside the play, |g| < play/2:   v_m' = (kv u_a − v_m)/(s τ)      v_w' = −fc sign(v_w)/(1 − s)      g' = v_m − v_w
at an end, pushing on it:        v_m = v_w = v, the equation above; meeting it, both take the speed s v_m + (1 − s) v_w
```

The body feels the wheel, not the motor (c v_w'). The simulated robot has the play; the law and the observer are computed without it, for a
drive between the two (chapter 5).

**Sideways** (an inverted pendulum pushed by the reaction wheels, and by the curve):

```
φ'' = w2r ( sin φ − (v ψ'/g) cos φ ) + kr d'
```

The middle term is the coupling through speed: a body that rolls round a curve at speed v and turn rate ψ' is pushed outwards, and stands only if
it leans in by **tan φ = v ψ'/g**.

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/algorithm/lean-dark.svg"><img src="assets/algorithm/lean-light.svg" width="830" alt="Left: the weight and the push of the curve add up along the leaning body. Right: ten steady curves flown by the real robot; half of them within 0.3 degrees of the equation, the farthest 0.6"></picture>

FLOWN: ten steady seconds of curves (flights 6 to 8, the versions before the algorithm, which asked for this lean too). It tests the equation, not the law.

**Round** (the heading), with the tyre's contact patch as a small spring that twists, slides and lets go as it rolls:

```
ψ'' = −kz c' − kp z − dz ψ'
z'  = ψ' − v (φ + camber)/r − |v| z / lr ,   |z| ≤ zmax
```

z is the twist of the patch. Standing (v = 0), the patch winds up until it slides at zmax: turning on the spot is **Coulomb friction**. Rolling,
a leaning wheel steers itself like a cone: **ψ' = v φ / r**. The lean a curve needs and the lean that rolls the wheel round the same curve agree
at one speed, **v\* = √(g r) = 0.57 m/s**. A wheel that leans a little to one side while the robot balances (`camber`, 2.0°) rolls round by
itself: that is the **pull**.

**The reaction wheels**: each a motor with dead band, back-EMF and friction (the data pack's form, numbers fitted again), and an asked
acceleration arrives to 83 % after 15 ms.

**Delay**: the sensors' reading is 4.3 ms old (computed, [`delay_budget.py`](../firmware/scripts/delay_budget.py)); a command computed in a tick
acts in the next.

### Where w2 and c come from (two bodies)

Body (angle θ) and wheel (angle φ_w), with the motor's torque T between them: `a φ_w'' + b θ'' = T` and `b φ_w'' + d θ'' − G θ = −T`. The encoder
measures β = φ_w − θ. Eliminating T gives, exactly, **θ'' = w2 θ + c β''** with **w2 = G/(a + 2b + d)** and **c = −(a + b)/(a + 2b + d)**: the fall
rate w2 is that of the robot with its wheel locked, and that is why the free falls after a stop (motors off, the wheel held by its own friction)
measure it directly. The same algebra says a leaning body loads the motor (`kq`). The recordings do not show that load (chapter 12, objection 4).

### The numbers and their sources

All of them, each with unit, source (measured, fitted, assumed) and spread: [`params.json`](../algorithm/params.json). The ones that carry the law:

| Number | Value | Source |
|---|---|---|
| w2, pitch's fall | 44.0 ± 0.6 /s² | FLOWN: 6 free falls after a stop, motors off |
| w2r, roll's fall | 60.4 ± 1.9 /s² | FLOWN: 5 free falls sideways |
| c, the wheel on the pitch | −4.91 ± 0.35 °/s² per count a tick a second | FLOWN: fitted with the recorded wheel as input; the lab's 4 known pushes alone give −5.33 |
| kv, τ, the drive | 0.0101 counts a tick per PWM; **80 ms** | FLOWN: fitted on the 200-a-second black boxes. **Not the whole truth**: inside the play the motor answers in 15 ms (chapter 3) |
| fc, fs, friction | 62 and 120 counts a tick a second (489 and 950 PWM) | FLOWN: fitted; the unpowered wheel coasts down by 80; 950 PWM start it |
| play; the motor's share s | 1.0 count at the encoder; 14.6 ms / 80 ms = 0.18 | **not fitted**: what the firmware itself believes of the tight belt (FLOWN: 1.0 count in all 215 of its belt notes on flights 7 and 8; that is the least it can believe, so "one count or less"); the motor alone as the model before had it (bench, belt slack). FLOWN recordings fit better with them (chapter 3) |
| kr, A − B on the roll | 0.733 ± 0.019 °/s² per unit/s² | FLOWN: the lab's known pushes 0.737, the recorded wheels 0.738, the falls 0.63 |
| kz, A + B on the heading | 2.72 °/s² per unit/s² | FLOWN: fitted |
| the patch: kp, zmax, lr, dz | 237, 0.76°, 1.9 mm, 1.0 /s | FLOWN: fitted on heading |
| camber | 2.0° | FLOWN: fitted (the pull) |
| delay | 4.3 ms | computed from the sensor's settings |

## 3. How the model was fitted, and how good it is

**A plain regression of the 50-a-second data fails** (it explains 5 to 40 % and gets gravity's sign wrong), because the control law hides the
physics: whenever the body tips, the law has already answered. So each number is fitted on what is **not the law's own answer**
([`fit.py`](../algorithm/fit.py), stages A to H): free falls and run-downs after every stop (motors off), the lab's 12 known pushes and its random
orders (flight 8), and the 200-a-second black boxes with the recorded commands as the input. Every third run of each session is **held out**: no
fit sees it.

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/algorithm/predicted-dark.svg"><img src="assets/algorithm/predicted-light.svg" width="830" alt="Median error of the forecast up to half a second ahead for six quantities: this model, the model before it, and no model at all"></picture>

**What counted as good was written down before any fit was looked at** ([F23-LOG](firmware/history/F23-LOG.md)):

1. *It predicts runs it was not fitted to better than the model the project had, on every axis, 0.2 s and 0.5 s ahead.* **PASS (FLOWN data).**
   170 held-out stretches, median error, model before → new:

   | | roll | pitch | heading | drive | A − B | A + B |
   |---|---|---|---|---|---|---|
   | after 0.2 s | 0.70 → 0.40° | 3.4 → 1.0° | 0.65 → 0.30° | 2.0 → 0.66 | 4.3 → 0.84 | 3.0 → 0.90 |
   | after 0.5 s | 6.9 → 6.1° | 94 → 8.2° | 1.32 → 0.60° | 1.7 → 0.69 | 6.8 → 1.03 | 4.1 → 1.02 |

   Better in each flight alone too, except roll after 0.5 s in flight 8 (5.8° for 4.8°). What this does **not** show: roll and pitch are falling
   axes, on which any error grows 28-fold in half a second, and the lazy guess "it stays as it was" beats both models there (a balanced robot
   stays near upright whatever the model). On heading, drive and both wheel sums the new model beats that guess as well.
2. *Three old firmwares, flown on the model, shake in the right order and size* (flown: 2.9.4 9 %, 3.0.0 41 %, 3.1.1 25 % of the standing
   seconds were jagged). **The order: yes. The size: NO.** The new model gives 0, 4 and 2 %; the model before 37, 52 and 40 %. The new model is too
   calm in standing by a factor of about eight, the old one too rough by two to four. This is `verify_algorithm.py --full`'s KNOWN FAIL, and
   objection 3 below. **With play in the drive it comes half-way, without a number fitted to it**: see next.

**The largest single finding: the drive has no one time constant, because it has play.** The fit says 80 ms; the model before said 15 ms. Each
is right about something flown, and no single value is right about both:

| What was flown | wants | how strongly |
|---|---|---|
| The 200-a-second recordings of the wheel following its command (held out) | 55 to 110 ms | error 0.96 counts a tick at 80 ms, 1.11 at 34, 1.41 at 15 |
| The lab's four known pushes on the drive | 50 to 60 ms | they arrive one row (20 ms) earlier and 1.4 times larger than 80 ms says |
| The jagged seconds of three firmwares while standing (9, 41, 25 %) | **15 ms** | the model gives 0, 4, 2 % at 80 ms; 0, 6, 3 at 34; 2, 9, 4 at 20; **14, 28, 22 at 15**; 29, 48, 34 at 12 (16 to 48 robots each) |
| The model before (identified on the bench, belt slack) | 15 ms | its own fit |
| Unseen runs, 0.2 and 0.5 s ahead (criterion 1) | nothing | after 0.2 s the drive's error is 0.66 at 80 ms, 0.44 at 20, 0.53 at 15: all far below the model before's 2.0 |

**One piece of physics gives both: play between motor and wheel** (chapter 2). In the small, quick movements of standing the motor turns alone
inside the play, and answers in 15 ms; in a drive it carries the robot, and answers in 80. Its two numbers were **not fitted tonight**: one count
of play is what the firmware itself believes of the belt with the tension wheel on, and 14.6 ms is the model before's motor. What they give
(`python algorithm/play.py`, `python algorithm/fly.py jagged --world play`; both in the proof):

- **FLOWN**: in recordings no fit saw, the wheel's recorded speed follows its recorded command better with the play than without: the error is
  0.925 for 0.956 counts a tick (standing 0.64 for 0.69, rolling 1.12 for 1.15), better in each of the four sessions, and with the windows drawn
  again 1,000 times the gain is 0.023 to 0.040 in 19 of 20. Small and sure. (Any play from 0.5 to 4 counts with a motor of 8 to 28 ms is better
  than none: 0.91 to 0.94.) In the test of criterion 1, at 50 rows a second, one count of play does not show: with it the model predicts the
  unseen runs as it does without (the drive after 0.5 s 0.66 for 0.69, pitch 8.4 for 8.2°), better than the model before on every axis.
- **SIMULATED against FLOWN**: the three old firmwares stand with 2, 19 and 17 % jagged seconds on it (flown 9, 41, 25; without play 0, 4, 2):
  closer on each, about half of the roughness, the two rough ones in the right order by two points only.

So the play is real and explains half; what the other half is, the recordings do not say (the belt's stretch, the tyre's stick and slip, the
frame's ringing are not in the model). The drive made quick **throughout** (15 ms, [`model.quick`](../algorithm/model.py)) gives the roughness in
full, right in order and size, and still predicts the unseen runs better than the model before on every axis; but it contradicts the recordings
of drives (1.41 for 0.96), so it is a bracket, not a belief. **The model therefore has three faces, and every simulated claim below is made on
each**: *fitted* (no play: too calm), *with play* (the one to believe: half of the roughness), *quick* (as rough as the robot). The law is
computed for none of them alone (chapter 5).

## 4. The observer

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/algorithm/blocks-dark.svg"><img src="assets/algorithm/blocks-light.svg" width="830" alt="One tick: the sensors feed the observer, the observer the law, the law the motors; the guard and the old law beside them, the stops above"></picture>

A controller needs the whole state; the sensors show part of it, late and noisy. The observer is the model run alongside the robot and corrected
each tick by what the sensors say (a Kalman filter with steady gains M):

```
x_c = x_p + M (y − C x_p)        correct the prediction by the measurement y
x_p = A x_c + B u                predict the next tick from the model and the command actually given
```

Front to back, y = (pitch, pitch rate, wheel speed) and the state is (θ, θ', v, u_a, **f**, **b**): the last two are what **no sensor shows**:
**f, the drive's friction** as it acts now, and **b, the balance point** (the angle at which the robot truly balances: the floor's slope, a weight,
the tyre's rolling resistance). Sideways, y = (roll, roll rate, A − B) and the state is (φ, φ', d, d', **b**), with the curve's push v ψ'/g as a
known input. M is computed from how unsure the model and the sensors are (`law.NOISE`), by the same Riccati equation as the feedback.

**What it replaces, and what it does not** (only where it is better, and only in sets 2 and 3):

| Old rule (3.1.2, still what sets 0 and 1 use) | In the algorithm |
|---|---|
| The pitch trim that creeps towards where the wheel stands still, the hold's lead | b, the estimated balance point front to back |
| The sideways trim learned from A − B's drift | b, the estimated balance point sideways (it follows a weight of up to 4.5°) |
| The kick that grows, the belt take-up, the push "past friction", the firm and quiet holds, the window of 2 mm | f, the estimated friction, fed forward while a drive is planned; one feedback for all |
| The speed loop's separate gains for standing, driving and turning | one feedback, the plan's speed as its reference |

**Not replaced, because nothing showed the observer to be better there**: the angle filter that blends gyro and accelerometer
([`attitude.c`](../firmware/core/attitude.c)), which already corrects the accelerometer for the drive wheel's push and for the sideways push of a
curve and tracks the gyro's bias (the heading's by a two-state Kalman filter of its own, since 2.x); the gyro's scale; the pull's estimate (3.1.2's
mean over straight rolling, note 24: for a constant in noise a mean is the best estimate there is); and everything about the heading. The order
named the pull and the gyro's bias as observer states: they stay where they are, and the two balance-point states absorb what a slow accelerometer
error leaves.

**The observer on FLOWN data** (`python algorithm/observe.py`; in the proof). The two observers were run over the 200-a-second black boxes of
flights 6 to 8 that no fit saw, fed with what the sensors read and what the motors were told:

- **They follow the real robot.** What they expect of the next tick's angle is off by 0.012° front to back (28 boxes), where the guess "as the tick
  before" is off by 0.040°; sideways 0.012° against 0.016° (7 boxes in which it stood).
- **The balance points** they have at a box's end lie −0.05° and +0.03° beside the middle angle of the whole session's standing, which they never saw.
  (A box is 3 s: by the design the estimate has then found a third of an error front to back, two thirds sideways.)
- **Friction** has the sign of the motion in every box in which the wheel rolls (2 of 2 held out, 5 of 5 in all), **but not the fitted size**: about
  190 PWM where the fit, made mostly of standing and starting, has 489. Friction is less once the wheel rolls. This is why the
  law feeds forward what the observer finds during the drive and not the model's one number.
- The boxes hold angles, not rates (the rate fed in is the angle's change from tick to tick, rougher than the gyro) and too few rolling seconds to
  say more.

## 5. The law

Optimal state feedback (LQR), discrete, at 5 ms: among all linear feedbacks it is the one that minimises the sum over time of
`(θ/0.5°)² + (θ'/6 °/s)² + (v/4)² + (x/150)² + (u/300)²` (front to back; sideways likewise with 0.5°, 40 °/s, 25 units and 300 units/s²). **These
tolerances (Bryson's rule), with the observer's noise levels of chapter 4, are the only numbers of the law chosen by hand**: they say what is
equally bad. Everything else follows from the model through one Riccati equation (`law.dlqr`).

**Which drive the law is computed for.** The drive answers in 80 ms while it carries the robot and in 15 ms inside its play (chapter 3): a
factor of five. A law is not a prediction; it has to work on the robot that exists. So the feedback and the observer front to back are
computed for a drive whose time constant is the **geometric middle of the two, √(80 × 15) = 34 ms** (`law.design_model`; the friction is scaled so
that it is the same in PWM), and then held against the fitted model and against every drive from 12 to 96 ms (chapter 7). Computed for 80 ms alone
the law bears 5 ms of extra delay at the worst of those drives; computed for 15 ms alone it is unstable at 96; computed for the middle it bears 15 ms
on all of them. The model that is fitted and predicts stays the fitted one; the simulated robot is flown with and without its play.

**The delay is inside the model**: the state is extended by the commands still on their way (one tick front to back; four sideways, where the
firmware's filter against the frame's ringing adds three). The law therefore knows that what it orders now acts later, and it uses the commands
it has already given.

```
u = u_ref − K ( x_c − x_ref )
```

**The reference comes from the plan** and from physics, not from gains: a planned speed v needs the command `v/kv`; a planned acceleration a needs
`a τ/kv` more and the lean `θ = −(c/w2) a` (the body must lean into its acceleration, as a runner does); a curve needs the lean
`tan φ = v ψ'/g`. **Friction is fed forward** from the observer's estimate while a drive is planned, and **not** while the robot stands: fed
forward at standstill it makes the command flip (SIMULATED: 0 % jagged seconds without, 30 to 88 % with).

The gains (computed; the old law's hand-set ones beside them):

| | per ° of lean | per °/s | per count a tick (per unit of A − B) | per count of place |
|---|---|---|---|---|
| Front to back, PWM | 930 (620) | 124 (56) | 429 (200) | 1.7 (0.25) |
| Sideways, units/s² | 925 (720) | 96 (90) | −11 (−6) | |

**Over the grid of speeds** from −0.6 to 0.6 m/s the gains come out the same at every speed, to the last digit (`law.speed_grid`, checked by the
proof): in this model the speed does not change the two parts' own dynamics; it enters as a known push (the curve), which is fed forward. So the
table to interpolate in has one row. This is a property of the model as built, not a law of nature: a model with a tyre whose grip changes with
speed would give a real table.

**The place's limit, computed too.** The law answers the wheel's distance from its place only up to a limit, so that a plan that ran ahead cannot
wind the command up. Beyond the limit nothing in the law brings the wheel back but that capped answer: the balance-point estimate takes the steady
lean for the robot's own, and the command settles at `K_x · limit / (1 + K_ua + K_u1)`. If that is less than the wheel's friction, the robot rolls
on slowly for ever. The limit is therefore where the place's answer alone is what breaks a standing wheel away, `fs τ/kv`: **811 counts, 5.4 cm**
(`law.place_most`; the command settles at 951 PWM where a rolling wheel takes 489). This number was first typed by hand (300 counts), and a
simulated robot stood 1.5 m from its place: objection 11.

**The hum** (set 3): +h and −h PWM in turn, tick by tick, on a standing wheel, so that it never quite sticks; h = (fs − fc) τ/kv = 461 PWM is
computed from the two frictions, not guessed (the old law has 400).

## 6. What the robot can and cannot do (rank)

*Can the motors take the state anywhere?* Hautus's test (`law.steerable`): a linear system is controllable if and only if `[A − sI, B]` has full
rank at every eigenvalue s of A.

- Front to back alone: **yes**. Sideways alone: **yes**.
- **Sideways and round together, with a linear tyre at a constant speed: no. Rank 5 of 6** (8 of 9 with the wheels' own lag counted). One
  combination can never be changed by any command:

  ```
  ψ' + kz c + [ k (1 − v²/(g r)) + dz ] ψ − (k v/(r w2r)) (φ' − kr d)  =  constant,        k = kp lr / |v|
  ```

  By hand: add the heading's equation and kz times the wheels', use the patch at rest in itself (z' = 0) and the roll's equation to remove φ. The
  test finds the same combination numerically, to 13 digits.

Read it standing upright before and after a move (ψ' = φ' = 0): **`kz Δc + [k(1 − v²/v*²) + dz] Δψ + (k v kr/(r w2r)) Δd = 0`**. In words:

- **Every degree of heading is paid for in A + B** (or, far dearer, in A − B). The price by the model: 1.96 units a degree at 0.1 m/s, 0.76 at 0.3,
  0.50 at 0.45, 0.37 at 0.57 m/s. The robot **cannot** turn at a constant speed and come back to the same wheel speeds.
- What it **can** do, because the real tyre is not linear and the speed is not constant: turn where it is cheap and return where it is dear
  (the price depends on the speed); let the pull pay (it gives 9 units a second while rolling forward); slide the patch on the spot (there the price
  is time, not angle); and begin a move with the wheels wound to the far side, so that the whole range is its purse.

### How far may it lean? The real edge (F24)

Both parts have one unstable direction, `q = lean + rate/w` (w = 6.63 /s front to back, 7.77 sideways): it grows as e^(wt), and only a change of wheel speed brings
it back. So whether the robot can still be caught depends on one number, q, and on **the wheel speed that is still free**. By hand, with a motor of no lag, q may be
0.094° for each free unit of A − B and 0.74° for each free count a tick of the drive. The motor's lag and its strength cost a good part of that. `algorithm/live/edge.py` gives the
model full power towards the fall from the first tick, with no law at all, and halves the lean until the edge is known: **no law can do better.** SIMULATED, with play:

| Sideways, A − B free | 200 | 150 | 100 | 50 units | Front to back, rolling at | 0 | 0.20 | 0.33 | 0.51 m/s |
|---|---|---|---|---|---|---|---|---|---|
| by hand | 18.9° | 14.2° | 9.4° | 4.7° | | 38.5° | 27.4° | 20.0° | 10.4° |
| **full power, the fitted robot** | **10.6°** | 8.2° | 6.1° | 3.3° | | **25.2°** | 18.8° | 14.2° | **7.9°** |
| the weakest of 12, 20 % off | 8.8° | 6.9° | 4.9° | 2.8° | | 15.9° | 10.9° | 7.4° | 2.9° |

What follows from it, and is in the firmware's set 4 in place of fixed limits: the drive keeps 14 counts a tick below what its motor can do (3° of catch on the weakest robot); its top speed goes down as A + B fills the wheels;
an arc ends while A − B still has 15 units for each degree it leans. And **turning round costs lean**: from 0.4 m/s one way to 0.08 the other in 0.6 s needs |c|/w² × 60 counts a tick a second = 6.7° on the mean, over 8° with the time to
lean over and up again. Under the app's stop at 8° about 1.0 s is the best there is.

**Braking has far more room than that table shows** (after flight 9; SIMULATED, the refitted robot with play, full power): it is for a robot that rolls the way it leans. One that leans back to stop from 0.5 m/s has the wheel's whole way down and up again to spend: it can be caught from **36°**, the weakest of 24
from 29°; at 0.27 m/s from 31° and 24°. So a limit for the lean should depend on the way the wheel rolls. Since flight 9 the app allows 14° with this set; the firmware's plan still brakes with 5°.

### A feedback for the heading, with the tie taken out (3.5.0, F26)

Until F26 this page said that a full law for the heading needs a planner, not a feedback. **That was half wrong**, and the owner's chief of staff showed it with a
prototype. What is true: at a fixed speed one combination of the sideways states, the tie, is moved by no command, so a regulator that is asked to hold the heading
and A + B at once has an unsolvable task (its Riccati equation has no stabilising solution, and what one gets by force works against itself). What does not follow:
that nothing can be regulated. Everything except the tie can.

Sideways the delayed model has the states `x` = (roll, its rate, A − B, its acceleration, heading, its rate, A + B, its acceleration, the tyre's twist) and the commands
on their way, `x⁺ = A x + B u`, with both accelerations as inputs, 4 ticks late. The tie is the left vector `l` with `l'(A − I) = 0` and `l'B = 0`: `l'x` stays what
it is whatever is commanded. Let `Z` be an orthonormal basis of `{e : l'e = 0}`. On that subspace the pair `(Z'AZ, Z'B)` can be stabilised, and the linear-quadratic
regulator `K_z` exists (tolerances: roll 0.5°, its rate 40 °/s, A − B 25, heading 1°, turn rate 40 °/s, A + B 80, both commands 300). The feedback is

    K  =  K_z Z' (I − e_c l' / l_c)

where `e_c` is the unit vector of A + B and `l_c` the tie's entry there: **an error in the tie is booked on A + B, never on the heading.** `K`'s column for A + B comes
out as zero, the closed loop has one pole at 1 (the tie) and every other inside 0.993, at 0.20, 0.30, 0.40 and 0.50 m/s (`python algorithm/turn.py`; the proof checks
it). The error is taken against a reference that the model itself can follow: a smooth heading, the lean `atan(v ω / g)` with its rate, the twist
`(ω − v (lean + camber) / r) lr / v`, and A + B from the tie plus the pull. The twist is not measured; the plan's own is used.

SIMULATED on `model.py`'s equations with the sliding tyre, 60 robots a case, every number up to 20 % off: the slalom at 0.30 to 0.50 m/s with and without a push of
30 °/s, quarter curves of 20 and 15 cm: every arc within 4°, no fall. Without the factor `(I − e_c l'/l_c)` about 70 arcs in 100 are (the chief of staff's figure).
That check has no play, no observer, none of the firmware's filters and no limit on the wheels; chapter 9 has the firmware's own flights.

**What the planner is still for: the purse.** The feedback steers; it cannot make A + B that is not there. A degree of heading still has its price (above), so an arc
is priced before it begins and slowed or cut. That part is arithmetic and rules, not a law.

## 7. Stability, proved with the delay, for robots 20 % off

(`law.margins`, `law.gain_margin`; all mathematics on the model, nothing flown.)

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/algorithm/stability-dark.svg"><img src="assets/algorithm/stability-light.svg" width="830" alt="The poles of the closed loop in the complex plane, front to back and sideways, all inside the unit circle, with those of 400 robots up to 20 percent off"></picture>

- **Poles**: every eigenvalue of the closed loop (model, delay, observer, feedback) is inside the unit circle: largest 0.9987 front to back, 0.9961
  sideways. (The slow ones are the observer learning a balance point.)
- **Robots 20 % off**: 2,016 robots (2,000 drawn at random with every number up to 20 % off, each its own way, and the 16 corners of the box):
  **none unstable** standing and sideways, also with 5 and 10 ms more delay than measured. Driving, with the friction fed forward in full: none at
  +0 and +5 ms, 1 of 2,016 at +10 ms.
- **Delay margin** of the nominal loop: 40 ms more standing, 20 ms driving, 25 ms sideways.
- **Gain margin**: the command may be 0.20 to 6.9 times as strong as the model says front to back, 0.27 to 2.6 sideways.
- **Any drive from 12 to 96 ms** (`law.robust`: thirteen time constants from 20 % below the model before's 15 ms to 20 % above the fitted 80 ms,
  the law unchanged): at the worst of them the loop still bears **15 ms more delay** and a command **0.41 to 1.98 times** as strong.

- **The sensitivity peaks** (`python algorithm/limit.py`): the largest factor by which the closed loop makes a disturbance larger, at any frequency; under 2 is the usual
  bound. The disturbance enters **at the motor, and the observer is not told of it**; the friction it finds is fed forward through the firmware's own half second.

  | | at the motor | the angle | the gyro | the encoder |
  |---|---|---|---|---|
  | Driving, a drive of 15 ms (14.6) | **1.97** | 1.19 | 2.94 | 2.41 |
  | Driving, 34 ms (the law is computed for it) | **1.49** | 1.19 | 2.18 | 2.59 |
  | Driving, 80 ms (fitted to flights 6 to 8) | **1.44** | 1.31 | 2.54 | 3.08 |
  | Driving, 125 ms (with flight 9) | **1.55** | 1.52 | 3.04 | 3.78 |
  | Standing, the same four | 1.97, 1.49, 1.43, 1.49 | up to 1.47 | up to 2.94 | up to 3.52 |
  | Sideways | **1.80** | 1.80 | 2.46 | 2.26 |

  The motor's and the angle's are within 2 for every drive. **The gyro's and the encoder's are not** (each sensor's loop broken alone; a KNOWN FAIL in the proof): a wrong
  reading is made up to 3.8 times larger, most with the slowest drive. With flight 10 the drive is fitted at 146 ms: 1.85, 1.66, 3.61 and 4.26 while driving.
  **Corrected on 2026-12-30.** F26 had 1.31 front to back and 1.08 sideways at the motors' command: there the disturbance entered with the command, which the observer is
  told, so it knew the disturbance; and the friction was fed forward at once. The owner's own calculation found it; the two agree to 0.02.

The first two margins hold **if the model's form is right**. A drive that answers in 15 ms instead of 80 is not "20 % off"; the last line is there
for that, and chapter 11 says what it does not cover.

## 8. The planner's arithmetic

`python algorithm/planner.py` prints all of this, flown and model side by side.

**What a turn costs, FLOWN** (1 s windows of flights 6 to 8 in which speed and turn rate are steady):

| | Cost in A + B | Windows |
|---|---|---|
| On the spot | **102 units a second**, whatever the turn rate (94 at 80 to 110 °/s, 102 at 110 to 140, 106 above); left and right alike | 148 |
| Rolling round a curve | **0.51 units a degree**, whatever the time | only 10 (0.28 to 0.48 m/s, 37 to 88 °/s) |
| Rolling straight (the pull) | +9.1 units a second forward, with the speed's sign | 112 |

So **on the spot a turn costs time, not angle; rolling, it costs angle, not time**. The model agrees rolling (0.55 a degree at 0.42 m/s) and is
35 % low on the spot (66 a second): not mended.

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/algorithm/cost-dark.svg"><img src="assets/algorithm/cost-light.svg" width="830" alt="Every flown second of steady turning: on the spot about 102 units of A + B a second at any turn rate, rolling 0.51 units a degree"></picture>

**The purse**: with each wheel let go to 80 units either side (the firmware stops at 110), A + B has 160 units from rest and 320 if the move begins
wound to the far side. A quarter turn on the spot at 120 °/s: 76 units. A full circle rolling at 63 °/s: 131 units to the left, 235 to the right.

**Ten fast spins in a circle: no.** At 63 °/s the wheels lose about 20 units a second net; 320 units carry 16 s, **2.8 turns** begun wound to the
far side, 1.4 from rest. SIMULATED flights of 3.1.2 and 3.2.0 agree: the arc ends after 260 to 310 of 3,600°.

**Ten slow spins to the left: perhaps.** To the left the pull pays 9.1 units a second against 0.51 a degree: at **17.9 °/s or slower** a left
circle costs nothing. Ten spins at 20 °/s (45 cm radius at 0.16 m/s) would take 3 minutes and about 190 units. To the right the pull is added and
it is impossible. **This rests on 10 flown windows, all above 0.28 m/s**; below that speed the price was never measured, and the model says it
rises (1.1 a degree at 0.2 m/s), which would make it impossible too. It is a question for a flight, not a promise.

**Lean**: 0.36 m/s round 30 cm needs 2.5°; 0.4 m/s round 15 cm needs 6.2°.
**Sprint**: full command 6,048 PWM, friction 489, and a reserve for 1.5° of pitch error (1,606 PWM) leave **0.53 m/s** as the fastest plan; 3.1.2's
sprint of 0.5 m/s takes 4,225 PWM.

**Flight 9's arcs by the flown price** (the planner prints the table). Every arc of the day but two of the slalom's and the eight's second goes
to the LEFT, where the pull pays. A left quarter curve takes 24 to 39 units; a left circle 111 units (45 cm) to 164 (12 cm): **whole if the drive
sets out with A + B at 0 or above, cut at 200 to 290° if it sets out at −70**. The eight (left circle, then right) is whole only begun near 0: its
second circle brings A + B back. 3.1.2 set a drive out at about −25 and anywhere down to −70: the wrong end for a left arc.

**What is in the firmware of this**: one rule, and it follows from the conserved sum of chapter 6. **A drive in which an arc is expected sets out
wound for it**: A + B up before a left arc, down before a right one, as far as a drive may set out at all. Expected is the side of the first arc of
the drive before, until a drive goes by without an arc or the run ends (the firmware is not told an arc before the drive rolls: that would
need a new frame). SIMULATED (new model, 32 robots): circles turned 350° of 360 under the old law and 358° under the algorithm, where they were 286°
and 313° (on the model before: 360° for 286 and 292; all measured with the law as first computed, for 80 ms: chapter 10 has the final law's); falls as without it; quarter curves, and every run of one drive, as before. **The rest of the planner of curves, circles and spins is 3.1.2's** (it leans into the curve and ends
an arc whose wheels are spent); it was not rebuilt. Ten spins stay out of reach, as calculated: 270° of 3,600 simulated (340° when the drive sets out wound for them, which the firmware cannot know in a run's first drive).

## 9. In the firmware (3.2.0 to 3.6.0)

**3.3.0 adds set 4, the algorithm that always answers** ([CT-50](firmware-spec/03-control.md)). The law, its observer and its numbers are those of set 2; what is different is what stands between an order and the law: nothing waits, the newest order wins, the
plan starts hard so that the lean comes first and gravity does the pushing, limits come from what the motors have left (chapter 6), and the guard goes by swinging to and fro instead of by one hard shove. SIMULATED (play, 100 robots, ten
random orders each): 96 of 100 orders done right where set 2 has 60, the motors act within 0.1 s in 98 % (81), 0.08 m/s within 1.0 s in 96 % (52), no fall (1). **Not met**: the motors act within 0.1 s not always, and a robot that rolls the other way needs 0.8 s in the middle, up to 2.1 (the proof's second KNOWN FAIL; the third is the day on the model before, chapter 11). It drives rougher: 11.8 °/s of tipping for 5.0. The table of every rule, with what it protects
against and what happens without it, is in [the log](firmware/history/F24-LOG.md). The lab's duel compares sets 2 and 4 with set 1.

**Who answers a shove** (SIMULATED, play, 100 robots shoved to both sides over 0.1 s; `python algorithm/live/shoves.py 100 --worlds play --sets 1,7,8`; of 100: fell / the guard gave the robot to the old law for a second):

| Sideways, °/s | 30 | 50 | 80 | 100 |
|---|---|---|---|---|
| Old law, set 1 (3.7.0) | 0 | 0 | 0 | 18 |
| 3.6.0, set 7 (3.7.0) | 0 / 0 | 0 / 0 | 4 / 0 | 22 / 0 |
| 3.7.0, set 8 | 0 / 1 | 0 / 1 | 4 / 1 | 17 / 1 |
| 3.8.0, set 9, and the old law beside it (3.9.0; `--sets 1,9,10`) | 0 / 0 (0) | 0 / 0 (0) | 4 / 0 (0) | 20 / 0 (17) |
| 3.9.0, set 10 | 0 / 0 | 0 / 0 | 5 / 0 | 19 / 0 |
| 3.2.0, set 2 (as measured with 3.3.0; no longer in 3.7.0) | 0 / 100 | 0 / 100 | 8 / 100 | 44 / 100 |
| 3.3.0, set 4 (as measured with 3.3.0; no longer in 3.7.0) | 0 / 3 | 0 / 3 | 4 / 3 | 20 / 4 |

So set 2 was a law for standing and driving, and left shoves to the old law; from set 4 on the algorithm answers them itself, and bears hard ones no better than the old law does. Front to back none of them falls up to 100 °/s.

The rest of this chapter is 3.2.0's:


- [`control_alg.c`](../firmware/core/control_alg.c): both observers and both feedbacks in 32-bit fixed point (states in 1/65,536 of their unit,
  products 64 bits wide, every shift rounded to the nearest, every narrowing saturated). No number in it is typed by hand: all 130 come from
  [`control_alg_gains.h`](../firmware/core/control_alg_gains.h), which `generate.py` writes from the model. The proof compares the file byte for byte
  with a fresh generation, and the C code with the mathematics tick by tick (they agree to 1.2 PWM of 6,048; the observer's tables carry up to
  30 fractional bits).
- **Four sets** of the standing wheel's hold: **0** the old law, **1** the old law with the hum (the one after switch-on, as in 3.1.2), **2 the
  algorithm**, **3 the algorithm with the hum**. The other five sets of 3.1.1 are gone.
- **The old law keeps running beside the algorithm** (its learning, the wall, the hand, the catch), and the algorithm's observer runs whoever
  commands, so either can take over in any tick. **The guard**: if the body's rate, smoothed over a quarter of a second, passes 12 °/s front to
  back, or 7 °/s sideways (14 while a curve asks for a lean and for a second after), or the lean passes 6°, the old law has the robot for a second
  (note 25); the third time in a run it keeps it. The sideways limit comes from FLOWN data: the real robot sways at 0.4 °/s, nine times in ten
  below 1.3, in rolling curves below 5.2. It was tightened tonight after 10 of 1,200 simulated robots on the model before swung up sideways under
  the algorithm faster than a limit of 12 saw; with it, none.
- **The lab compares in pairs** (`67 00 03`): eight pairs, each one slot under set 1 and one under set 2 or 3, in the order new old, old new, old
  new, new old, so that a sinking battery and warming wheels count against neither. A new set is dropped at once when the guard struck, and after
  two pairs when worse by 3 points; its pairs go to the other. **It says how sure the winner is** (note 27): the mean lead, and the lead divided
  by its scatter, where the scatter is the pairs' own and never taken as less than 1.35 points, because one slot is known to scatter by 1.9.
  Eight pairs can therefore show a lead of 1 point as about 2 scatters and no more.
- **Then it tunes the winner** (`67 00 01`): each of its three or four numbers 15 % larger against as it is, in pairs (as it is, larger, larger,
  as it is); kept if better by a point, else tried 15 % smaller. **Every number stays within 30 % of the computed value**: the firmware holds
  that bound itself, also against the new frame `79 78 68 NN VV`. All RAM only: gone at power-off (the owner's approval, F23).
- **Time**: *(3.3.0: 2.47 ms at most, every set measured; 3.2.0 had 2.56 in set 2, which nobody had measured)* the longest control step is **2.49 ms** of the 2.5 allowed, on the emulated chip ([BUDGET](firmware/BUDGET.md)). 3.1.2 as flown took
  2.68 ms in its longest tick (found tonight; the 2.13 ms in the books was an older version's). The algorithm adds 0.08 ms; a word-wise memory
  copy and a search that no longer repeats its square roots took off more.

### 3.4.0: the set that rides (F25; flown inside 3.5.0 on flight 10)

**Set 5, on after switch-on** ([CT-51](firmware-spec/03-control.md), [the log](firmware/history/F25-LOG.md)). The law, its observer and its gains are those of 3.2.0, untouched; sets 0 to 4 are 3.3.0's tick for tick
(`python algorithm/live/same.py`). New is what the law is given, front to back:

- **The plan brakes as hard as a robot that rolls one way and leans the other can be caught**: 80 counts a tick a second, 8.9° of lean, from the distance that brake needs. Until 3.3.0 a drive by distance
  ended on a released stick's plan (16 counts a tick a second, 1.8°) and crept in: flight 9's leg of 1.46 m braked for 3.2 s at 1°.
- **The lean is led.** The pitch's own equation, th'' = w² th + c v', says that the wheel must first roll the other way under the body before the body leans. The reference therefore carries the lean
  that is to come and its rate (`Reference.pitch_jerk` in `algorithm/law.py`, `alg_pitch_jerk` in the C file; compared tick by tick by `verify_algorithm.py`), and the command holds what the motor needs for it.
- **The robot reads its own lean for an acceleration**: over each change of the plan's speed, from one quiet lean to the next, the lean it held over the speed its wheel gained, against the computed
  lean per acceleration; it keeps a share of each reading, within 30 % of the computed value (the owner's bound of F23), tells it (note 29) and plans its brake by it. Flight 9's reversals planned 5° and
  reached 6 to 9°: that overshoot is now counted in.
- **SF-1 is 20° front to back only while it brakes** (the owner's approval; 15° otherwise and always sideways).

Simulated, 100 robots on each judge (the model with play, with the numbers of flights 6 to 8 and with flight 9's): the leg of 1.46 m in 3.9 and 4.2 s (set 4: 6.4 and 6.1), from 0.5 m/s to standing in
0.60 and 0.61 s (0.86 and 0.91), 2.4 cm past its place in the middle robot (9 in 10 within 4.5 and 10.5), 0 and 1 falls in 200 runs. The owner's goals of 3.5 s and 0.5 s are not met: the wheel's roll under the body costs 0.3 s at each end.

**Turning is not under this law yet.** Heading, arcs and turns on the spot are steered by rules, as in 3.3.0; set 5 mends three of them (an arc ends by where the heading will be, the asked radius at
once, a drive brakes hard once its arc is over), which beat the old ones in simulation: arcs of the slalom within 4° in 97 and 92 of 100 for 47 and 41, the slalom's score 94 and 89 for 78 and 78. The
eight is worse (70 and 69 for 77 and 80). An observer for the heading with the lean tied to it by tan(phi) = v omega / g is the next step, not this one.

### 3.5.0: arcs under the law (set 6, F26; flown on flight 10)

**FLOWN** ([the log](firmware/history/FLIGHT-10-LOG.md)), run B, set 5 against set 6: the slalom's arcs within 4° 6 of 11 against 8 of 15 (simulated 94 and 100 in 100: **not as simulated**); quarter curves 2 of 4 against **4 of 4, all within 0.7°**;
full circles whole 2 of 4 against none of 4. All arcs but the circles 8 of 15 against 12 of 19: 6 in 10 sure, so **the law does not yet beat the rules in turning; in quarter curves it does**. Most slalom arcs were asked below 0.2 m/s, where both sets are
the same rules. The eight did not fall under either set. One circle that began with its wheels wound to the far side (A + B at −124) was whole.

**Set 6 is set 5 with its arcs under chapter 6's feedback.** An arc is a turn asked for while a drive rolls at 0.2 m/s or more. ([CT-52](firmware-spec/03-control.md),
[F26's log](firmware/history/F26-LOG.md).) **Set 5 is still the set after switch-on; set 6 is a choice** (`67 01 06`).

- **The plan**: a turn rate that comes on and goes off as a quintic, cruises at the rate of the asked circle at the speed the wheel has, four ticks ahead of the course
  (the commands are felt four ticks late); from it the lean, its rate, A − B, A + B's acceleration with the pull, and both commands fed forward.
- **The law**: `K` for four speeds, the nearest row, on the error against the plan. **The observer round**: heading, turn rate, A + B, its acceleration and the pull.
- **The purse** (rules): the arc's price against the fuller wheel's room, before it begins; too dear, it is flown slower if the pull then pays, else cut, and what was cut
  is turned on the spot afterwards. **The hand-over** (rules): below 0.2 m/s, and with a wheel beyond 84 units, the old rules have the arc.

SIMULATED on the firmware, 32 robots on each of the two judges, set 5 against set 6, arcs that end within 4° in 100: the slalom 94 and 95 against **100 and 96**; with a
push in every lap 72 and 70 against **99 and 94**; quarter curves of 20 cm 96 and 94 against 100 and 99, of 15 cm 94 and 89 against 97 and 100. Flight 9's slalom at
speed scores 79 and 78 against 97 and 96. **Not better: full circles.** A circle of 15 cm costs 260 to 400 units of A + B and the wheels have 110 to 160 from rest: set 6
cuts it to about 150° before it begins, set 5 runs into its wheels after about 275°; the eight scores 72 and 70 against 74 and 76, where the owner asked for 85 or what
the wheels allow. Starting wound to the far side would pay for more, and is not built: the firmware learns of an arc when its drive already rolls. **Worse: in flight 9's
fast eight set 6 fell 5 times in 48 on one judge, set 5 once**; why is not found, and it is the reason set 6 is not the set after switch-on.

| | law (computed from the model) | rule (written by hand) | flown |
|---|---|---|---|
| Standing, front to back and sideways | the regulator and the observer | the guard that falls back to the old law | 3.3.0, flight 9 |
| A drive's speed and its lean | the lean for an acceleration, read by the robot itself | the plan's shape, its stopping distance | 3.5.0, flight 10: the stop as simulated (0.6 to 0.8 s), the leg slower (3.5 to 5.1 s); two falls with the drive at its limit |
| An arc at 0.2 m/s or more | set 6: the plan's references, the feedback without the tie | sets 0 to 5; under set 6 the purse and the hand-over | flight 10: quarter curves within 0.7°, the slalom no better than the rules |
| A full circle, ten spins | | what the wheels cannot pay is cut and owed | 15 cm: six whole on flight 9; on flight 10 two of four under set 5, none under set 6 |
| Turns on the spot, sweeps, the heading's hold on a straight line, "come home" | | all of it | 3.3.0 |
| Every stop | | all of it | 3.3.0 |

### How good is it, by physics (F26)

Front to back the model is `pitch'' = w2 pitch + c v'` (chapter 2, small angles): the body must lean before the wheel may speed up, and to lean it the wheel first rolls
the other way. So "is there a leg of N ticks within a lean, a top speed and the motor's push?" is a linear program in the wheel's acceleration, and the smallest N with a
solution is a limit that no law, plan or tuning on this model can beat (`python algorithm/limit.py`; the reaction wheels, the play and the noise are left out, and each
only costs time). One degree of lean is 0.119 m/s². Within 9° and 0.56 m/s:

| | the limit | set 5, SIMULATED |
|---|---|---|
| A leg of 1.46 m, from standing to standing | **3.27 s** (the owner's own program: 3.35) | 3.9 and 4.2 s (100 robots on each judge): 19 and 28 % more |
| From 0.5 m/s to standing upright | **0.68 s** (0.73) | the whole stop at a leg's end, until it stands within 1.5°: 0.83 to 0.98 s, 23 to 46 % more |

These are the goals now; the 3.5 s and 0.5 s of F25 are gone (0.5 s was below what the model allows at 9°). With 15° of lean the limits are 3.12 and 0.56 s: more
lean buys little on the leg and much on the stop. F25's "0.60 s" was the time until the wheel first stands after an order to go back, with the body still leaning.

### 3.6.0: room to catch itself, which way is forward, the law in every arc (set 7, F27; flown on flight 11)

**Set 7 is set 6 with three differences, and it is the set after switch-on** ([CT-53, CT-54, CT-55, and CT-56 for a wall that is not there](firmware-spec/03-control.md), [F27's log](firmware/history/F27-LOG.md), `python algorithm/room.py`,
`python algorithm/forward.py`). Sets 0 to 6 are 3.5.0's tick for tick. SIMULATED throughout; flight 11 is its first flight.

**Flight 10's true numbers** (FLOWN, `algorithm/params-flight10.json`): a fall grows at `w = 6.6 /s` (`w2 = 44.5`); one count a tick per second of wheel acceleration tips the body at `c = 5.24 °/s²`
(394 °/s² per m/s²); at speed the drive follows its command with `τ = 146 ms` (80 was fitted before); at 6,000 PWM the wheel reached 0.64 m/s. Both speed falls: at the end of a slalom arc the plan sped up
at 0.42 m/s, the body tipped 4 to 4.5° forward, the command stood at 6,000 and the body went on over.

**The law, derived.** Chapter 2's equation front to back, in the firmware's units (q the lean in degrees, v the wheel's speed):

```
q'' = w² q − c v'          the body falls by gravity, and a wheel that speeds up pushes it back
v'  = (u − v) / τ          the wheel follows what its command asks for, u
```

Take the one combination that grows, `ξ = w q + q'` (how fast the body is falling over, in °/s). Then `ξ' = w q' + q'' = w ξ − c v'`: a first-order equation, unstable, with the wheel's acceleration as its
only brake. Its solution is `ξ(t) e^(−wt) = ξ(0) − c ∫ e^(−ws) v'(s) ds`, so ξ stays bounded exactly if `ξ(0) = c ∫₀^∞ e^(−ws) v'(s) ds`. The most the wheel can do is a step of its command by all
the speed it has left, Δ: then `v' = (Δ/τ) e^(−t/τ)`, the integral is `Δ / (1 + w τ)`, and

```
Δ = dv = (w q + r) (1 + w τ) / c          r = q', the rate of tipping
```

**A body that leans q and tips at r is caught only if the wheel can still gain dv.** A slow drive pays twice: `1 + w τ` is 1.96 at 146 ms and 1.53 at 80. For 4° and 15 °/s: `(6.6 × 4 + 15) × 1.96 / 394 =
0.21 m/s` (the owner's own sum, with the older c of 370: 0.22). `algorithm/room.py` integrates the two equations with a step of 0.5 ms and finds the least Δ by bisection for eight falls: the formula
within 0.3 %. So:

- **The planned top speed is the top speed less dv**, with the top taken at 7,000 PWM, which only a catch may use (the owner's approval): `top(7,000) − 0.21 m/s`, by the drive's strength as the firmware
  has learnt it rolling, so a low battery lowers the plan by itself. A robot whose wheel reaches 0.64 m/s at 6,000: 3.5.0 planned 0.51 and kept 0.13 of room; set 7 plans **0.55 m/s** and keeps 0.21.
- **A plan gains speed only as the room allows.** A gain of speed `a` goes with a lean `c a / w²` (set `q'' = 0`), and standing up from that lean again takes `a (1 + w τ) / w` of wheel speed. So
  `a ≤ (top − v) × w / (1 + w τ)`: 3.4 counts a tick per second for each count a tick of room. Flight 10's falls began with a gain of 30 a second where the wheel had 10 counts a tick left: the gain alone
  needed 9 of them, and the catch another 16.
- **A brake begins only as hard as the wheel can run ahead for** below 6,000: the hard brake first runs the wheel forward to tip the body back, and at full speed there was no room for that.
- **The command goes beyond 6,000 only to catch**: the bound opens towards 7,000 as `|ξ| × (1 + w τ)/c` passes 2 counts a tick, and SF-5's clause for a command at its limit counts the limit of that tick.

SIMULATED with flight 10's numbers, 24 robots, 120 slaloms and curves a set: **set 5 falls 5 times, as on flight 10; set 7 not once.** Flight 11's three long runs, 32 robots on each of two judges:
no fall under set 7 in 192 runs of seven to nine minutes (three before CT-56: a wheel that stood in the swing after a brisk start was taken for a wall, and the answer to a wall is gentle).

**Which way is forward.** The yardstick is the owner's: he stands the robot up facing the same way at every start, and the heading runs on between the runs. FLOWN, flight 10: −19°, −4°, +41° and +6°
from start to start; over flights 6 to 10, 31 gentle starts are 5° off in the middle and 11 after the robot lay on a side or hit something 76°. What the recording cannot say is where in the minute between
two runs the error came in. Three causes were each made in simulation, alone: (a) the line that let the bias about the vertical follow by 0.03 °/s while the robot balanced: with a gyro that warms it is
worse than no line (104° for 62° after twelve minutes), because what it follows is the body's own small turns; (b) two scales for one sensor, +15 and 0 steps of 1/4000: 11° in flight 10's second long run by
arithmetic, and 19° for 5° simulated; (c) the heading's sum with the motors off, which leaves out the turn about the axle: a robot rolled onto its side, turned by 50° and stood up again says 1.5°. Knocks
alone do nothing. Set 7: the bias is taken from the rests and goes with the sensor's temperature along a line fitted through the rests; one scale both ways; with the motors off a direction of the room is
turned with the body. SIMULATED, 32 robots, the second run of the day, a gyro that warms by 4° in the run, six knocks, flight 10's two scales, believed against true heading at the end: flight 10's run A
(nine and a half minutes) 69° under set 5 and **6°** under set 7; flight 11's run A (seven and a half minutes, as far left as right) 35° and **3.5°** (nine in ten within 8°). **Not mended: the first run
after switch-on** (43°): one rest gives no line. The warming of 4° is an assumption; flight 11's yardstick measures the real one.

**The law in every arc.** Flight 10's slalom arcs were asked at 0.1 to 0.15 m/s, below the law's 0.2, so both sets flew them by the rules. Under set 7 an arc asked while the drive still speeds up waits
for that speed, and an arc that the next order cuts has its rest added to that order. SIMULATED, arcs within 4° in 100, set 5 against set 7, with flight 10's numbers and on the model before: the slalom 92
and 94 against **96 and 99**, with a push 70 and 72 against **94 and 98**, quarter curves 89 to 97 against 94 to 100. The slalom asked early with every arc cut: the four arcs' sum is 57° off under set 5,
1.3° under set 7 in the middle, but only 55 in 100 within 4° (the proof's known fail). A full circle stays with the rules: under the law its wheels paid for 147° of 360°. **Circles do not start wound to
the far side** (flown price: 0.55 units of A + B a degree at 0.3 m/s, 0.38 at 0.45): not built.

**Jagged standing** (flight 10: 9 % of the standing seconds, the old law took the robot back 27 times; flight 9: 3 % and 3). SIMULATED on flight 10's run A with flight 10's numbers: set 4 1 % and 0.9
times a run, set 5 3 % and 4.6, set 7 2 % and 4.9. So it is set 5's ride that does it: its hard brake plans 9° of lean and its start is brisk, and the guard takes that tipping for a swing and hands the
robot to the old law for a second. Not mended.

| Still a rule under set 7 (written by hand) | |
|---|---|
| The fall that must always be caught | 4° and 15 °/s: flight 10's falls, not a computed bound |
| How the command's bound opens towards 7,000 | 250 PWM for each count a tick of need beyond 2 |
| An arc's wait, and making up a cut arc | up to 1.5 s; the rest is added to the next order |
| Full circles, turns on the spot, the hold on a straight line, "come home", the purse and the hand-over, the guard | as in the table above |
| Every stop | all of it; only SF-5's command clause follows the limit |

### 3.7.0: lean as the way to move (set 8, F28; flown on flight 12)

**Set 8 is set 7 with another plan, another guard and three small things in its arcs, and it is the set after switch-on** ([CT-57 to CT-62](firmware-spec/03-control.md),
[F28's log](firmware/history/F28-LOG.md), `python algorithm/lean_lp.py`, `python algorithm/live/lean.py`). Sets 5 and 7 are 3.6.0's tick for tick; sets 2, 3, 4 and 6 left the
firmware to make room. SIMULATED unless a line says FLOWN.

**FLOWN, [flight 12](firmware/history/FLIGHT-12-LOG.md), 2026-12-31, 17 minutes:**
- A hard stop from 0.53 to 0.60 m/s stood after 0.76 s in the middle at 9.7° (foretold 0.9 s at 9°); the long lean after 1.18 s at 10.4° (1.5 s, 8°).
- **The breaking point front to back is the motor.** At its full command the wheel runs 0.73 to 0.79 m/s; the model says 0.90. So a hard stop held at 12° and fell at 14 (foretold 16), a slow stop held at 17 and fell at 20.
- Sideways it leant 13.9° in a circle and came back; the circle of 12 cm was cut at 236° because the reaction wheels were spent.
- Ten of twelve arcs within 4° of their order (55 to 95 %).
- **After a strike of the guard every drive is gentle for a minute**: none of 8 legs reached 0.5 m/s, 32 of 40 outside such minutes. On flight 11 that was 73 % of the time.

**Flight 11's numbers** (FLOWN, `algorithm/params-flight11.json`): a fall grows at `w = 6.72 /s` (`w² = 45.2`); a count a tick per second of wheel acceleration tips the
body at `c = 5.34 °/s²`; beyond the belt's play the drive follows its command with `τ = 148 ms`, inside the play (one count wide) with 15 ms.

**A lean is an acceleration.** Front to back the body obeys `q'' = w² q − c v'` (chapter 2). Hold a lean `q₀` still (`q'' = 0`) and

```
v' = (w² / c) q₀ = 8.47 counts a tick per second for each degree = 0.113 m/s² a degree
```

So "lean hard and counter with acceleration" is one line of the model, read from right to left: the only way to hold a lean is to speed up under it, and the only
way to speed up is to lean. Set 7 planned its speed and let the lean follow, about 8° at most and seldom more than 1° on the day. Set 8 plans the lean: every start, stop
and reversal goes to **10.5°** (1.19 m/s²), bounded only by what fits before the goal, by the room the command has (0.8 of it, less what the speed already takes,
over the drive's 148 ms) and by the room to catch (CT-54).

**Getting into a lean costs wheel speed the other way.** With `ξ = w q + q'` (how fast it falls over) the body obeys `ξ' = w ξ − c v'`. To come from upright to a
steady lean `q₀` the wheel has to push the body over first, by speeding up the wrong way; by the integral of the chapter on 3.6.0 the least such step of the command
is `Δ = w q₀ (1 + w τ) / c`: **2.5 counts a tick (3.3 cm/s) for each degree**, and the same again to stand up at the end. That is the whole reason a hard stop from
full speed breaks at the wheel-speed stop and not by falling: stopping from 38 counts a tick (0.5 m/s) with 16° of lean first runs the wheel ahead by 40 more, and
SF-5 stops the robot at 70 for ten ticks. Simulated in a limit run the hard stop held 14° and broke at 16 to 18°, 55 of 70 break-offs by SF-5: the rule was measured,
not the robot. **So in a limit run SF-5 is at 95 for ten ticks and at 70 for a hundred** (the owner's decision, 2026-12-31), as long as the lean stop is wide there.
Simulated with that, the hard stop holds 14° in all, breaks in a quarter at 16° and in three of four at 20°; the lean planned tops out near 21°, where the motor
has nothing left to run ahead with (0.95 to 0.99 m/s at 7,000). Of 162 break-offs 85 are the lean stop (the body fell), 48 the stop for a drive at its limit
(7,000 for half a second: the motor's end), 20 the reaction wheels' stop (the catch on the spot) and 9 SF-5 ([flight 12's plan](firmware/history/FLIGHT-12.md)).

**Lean times time is bounded by the wheel's range.** Holding `q₀` for `T` seconds changes the wheel's speed by `(w²/c) q₀ T`, and tipping in and out costs `2Δ`; all
of it must fit between the top speed backward and the top speed forward. For a wheel within 0.64 m/s the one line of algebra gives 0.72 s at 8.6°, 0.33 s at 12.3°
and nothing beyond 19°. A linear program on the same model finds the best command (`algorithm/lean_lp.py`: the wheel within 0.64 m/s, the command within 7,000 PWM,
upright and still before and after; it tips in while it already speeds up, which the algebra does not): **0.96 s at 8.6°, 0.57 s at 12.3°, 0.29 s at 17.6°, 0.12 s
at 23.8°.** The Chief of Staff's figures on `params-flight10.json` were 1.0, 0.6 and 0.3 s and "a moment": confirmed within 0.05 s. With the command held to what
the wheel's top speed asks for (the algebra's assumption) the program gives 0.82, 0.43 and 0.18 s. Set 8's plan at 10.5° has 0.72 s by the program; **the long
lean**, from 0.6 m/s backward to 0.45 forward, needs 1.05 m/s at 1.19 m/s²: 0.88 s of lean if the wheel had the range, and simulated it is there after 1.2 s at 8.9°
(set 7: 2.2 to 2.5 s at 7.2°, in two leans).

**The guard judges the body against the plan** (CT-58). A planned lean of 10° that comes on in 0.3 s tips the body at 30 °/s, and to a guard that counts swings
about zero that is a swing: on flight 11 the old law took the robot back in 11 of 11 fast legs. Under set 8 the guard reads the observer's rate less the rate the
plan asks, and counts half swings of that difference that do not die away (each at least 0.8 of the one before, within 0.6 s). SIMULATED, 192 runs a set: taken
back 51 times under set 7 and 10 under set 8; 4 falls and 1.
**How many half swings make a fault** (part B). Six, at first: in 128 simulated runs of flight 12 the old law then took the robot back 58 times, 36 of them in an
arc at speed, and the same runs flown with no guard at all ended no worse (123 whole for 122; on robots 35 % off 93 for 90). Three of the six runs that ended in a
fall did so within three seconds of a take-back, and did not fall without one: the old law in the middle of a curve at 0.5 m/s is no rescue. So it is **twelve**: a
swing that has not died away after two seconds. 6 take-backs in the same 128 runs, 123 whole; 35 % off, 92 whole. Each of the six left is in the slalom or a
tight curve at 0.4 to 0.6 m/s with the drive's command at its limit, the body swinging about its plan by 28 to 48 °/s: the law asks for more than the motor
has there, and that is a fault. The proof of the first seconds of standing (the closer guard) is as it was.
**On the model before, the pessimist's, the count makes no difference, and set 8 is not safe there**: of 64 robots' short drives 6 fall with six half swings and 7
with twelve (8, 9 and 10 half swings: 7, 9 and 8), where the old law falls in none. Until this was flown with 64 robots the proof said "nothing falls" there, of
16: luck. It is a known fail now. **Set 7 falls there in 11 of 64**, and set 7 flew flight 11's 43 minutes without a fall: that model is too hard on these laws
to foretell a flight, and set 8 is no worse on it than what flew. Its drive answers in 15 ms; the flights say 150 (chapter 3), and one law for both is F29's.

**Sideways: what holds a lean in a curve.** Rolling at `v` and turning at `ψ'` the body is pushed outward by `v ψ'`, so sideways

```
φ'' = w_r² (φ − v ψ' / g) − k_r (A − B)'          w_r² = 61.7 /s², k_r = 0.75 °/s² per unit/s²
```

with φ in radians inside the bracket. In a steady circle of radius `R`, `ψ' = v / R` and the bracket is zero at `tan φ = v² / (g R)`: **7.3° at 0.5 m/s on 20 cm,
9.6° on 15 cm, 12° at 0.56 m/s on 15 cm and at 0.65 m/s on 20 cm.** There the lean costs the reaction wheels nothing. One degree beside it costs them `w_r² / k_r =
82 units/s²` of A − B for as long as it lasts: a second of 4° too much or too little lean is a whole wheel's range. The same degree can be bought by steering:
1 °/s more turn rate at 0.5 m/s is worth 0.05° of lean, so a degree is 20 °/s, which the body gets from 8 units of A + B, once. And a leaning tyre steers into its
lean by itself (the fitted cone: 23 °/s for each count a tick at a sine of 1): at 0.5 m/s that alone takes 77 % of gravity's pull away, and from 0.57 m/s on a
rolling robot would hold its lean with no wheels at all, as a coin does. This is the owner's "roll is caught by A − B and by steering under the fall; a lean is
held by the curve and its speed, not by the wheels".

**What set 8 has of it is the speed** (CT-59). An arc may lean 12° (11 before), and while it turns it speeds up in proportion to what A − B is paying to hold the
body, up to 0.61 m/s, and no further once the lean is within 1° of its limit: the faster circle of the same radius leans more by itself, and the wheels are let
off. SIMULATED, 48 robots: the eight leans 11.6° in the middle of its curves (set 7: 7.3), circles 10.1 to 10.6° (6.6 to 6.8). In a limit run the circle of 20 cm
leans 7.4 to 7.8° at 0.51 to 0.53 m/s, which is the v²/(gR) of that speed: the wheel-speed stop's reserve bounds the speed, and so the lean. **Steering under the
fall as one law (the turn rate's reference moved by the roll's error, in the plan of an arc) is not in the chip**: full circles are still the rules', which let the
lean steer; the planned arcs still hold their turn rate and pay the roll with A − B. It is the next step for circles, with the numbers above.

**What a cut arc leaves** (CT-62) shortens the next arc the other way round, so that a slalom ends where its orders add up to. **The limit run** (CT-60) and **the
truth, blended in** (CT-61) are in the specification; **the drive at 20 kHz** and what was tried against the command's jumps are in F28's log.

| Still a rule under set 8 (written by hand) | |
|---|---|
| The plan's lean | 10.5° front to back, 12° into an arc: the owner's bound for runs that are no limit run is 12 and 12 |
| A start's share by its length | 0.3 to 1 of the lean, full from 40 cm on |
| The guard's sizes | 20 °/s front to back, 12 sideways, twelve half swings that keep 0.8 of their size (six until part B, below) |
| An arc's gain of speed | 0.3 counts a tick per second for each unit/s² of A − B, at most 12 |
| The carry of a cut arc | only into an arc the other way round, at most 120° |
| Everything in set 7's table, and every stop | as there |

**A circle's purse** (part D). Turning the body against the floor is paid by the common speed of the two reaction wheels: A + B follows the net angle turned
(left takes it down, right up), rolling ahead pulls it up and rolling back down, and it comes back to zero only when a turn on the spot lets it down while the tyre
stands, at about 30 units a second. SIMULATED under set 8: a full circle to the left of 15 to 45 cm costs 60 to 95 units at 0.4 m/s and 90 to 145 at 0.3; to the
right, against the pull, 130 to 140 and 150 to 200. The wheels have 160 to 170 either way before the arc is cut. So whether a circle comes round is decided before
it begins, by where the move before left the wheels: of 64 circles of flight 12's plan as it first was, 15 came round within 10° (14 with flight 10's drive); with
left and right in turns 33. **Wound to the far side first** by a half turn on the spot the other way (about 100 units): 48 and 41 of 64; a full turn the other way
gives 49 and 45, a quarter turn 31 and 26. The spiral, two circles as one arc: 613° of 720 to the left and 219 to the right in the middle as it was, 719 and 561
wound. Flight 12's circles, its spiral and two of its ladders therefore begin 83 cm ahead with a half turn the other way, and the ride's full turn on the spot is
followed by a circle the other way. A turn on the spot pays in sweeps with let-downs between and always arrives: 224 turns of 90, 180 and 360°, all within 7°;
a full turn takes 7 to 9.5 s. **Not in the firmware**: winding at the order, without turning the body (it has the means: the let-down runs either way), is F29's.

### 3.8.0: the fence, lean by the speed that is left, circles that lean, rounds (set 9, F29; flown on flight 13)

**Set 9 is set 8 with four things changed, and it is the set after switch-on** ([CT-63 to CT-66](firmware-spec/03-control.md), [F29's log](firmware/history/F29-LOG.md),
[flight 13's plan](firmware/history/FLIGHT-13.md)). Set 8 is 3.7.0's tick for tick (`python algorithm/live/same.py`: 108 runs, every value); sets 5 and 7 left the
firmware to make room. Everything here is SIMULATED unless a line says FLOWN; the simulated world has a battery now (`LIVE_BATTERY=1`) and the motor's flown top.

**FLOWN, [flight 13](firmware/history/FLIGHT-13-LOG.md), 2027-01-01, 34 minutes:** eight circles of 15 cm of eight came round at the 8 to 14° told, both ways, up to 15.4°. Front to back all ten
rungs were whole and leant less than simulated (12.1° from 0.25 m/s for 13.5; 14.9° at most), with the command at 6,050 of 7,200: the plan holds back, not the body. Circles on end: one, ended by the fence, which
spoke 31 times and never with an edge nearer than 38 cm: its doubt of the heading grows to 20° in a long run that in truth drifted 4°, and was too small in the first run after switch-on (16°). 20 kHz stood 22 %
rougher than 10. A degree of turn costs 0.20 (left) and 0.28 (right) in a circle at 0.4 m/s, 0.6 to 0.8 on the spot; a second of spinning about 80, at 135 and at 190 °/s alike. **After a fast stop the robot stands
calm 4 cm past its mark, tips 4° and shoves itself back in one step** (23 times; `docs/research/data-pack/scripts/shoves.py`): sets 8 and 9 do it, set 7 hardly.

**FLOWN first: flight 12's true map of the breaking point** ([its log](firmware/history/FLIGHT-12-LOG.md#the-map-of-the-breaking-point)). The lean is counted
from the balance point; "fell" is the lean planned and reached before the motor ran out.

| Ladder | Whole | Broke | What ended it |
|---|---|---|---|
| The hard stop (from 0.77 to 0.80 m/s) | 12° told, 12.1° leant | 14° (12.4°, fell), 16° (14.2°, fell) | **the motor**: 7,000 of 7,200 for 1.0 to 1.3 s, then the body |
| The slow stop | 17° told, **15.0° leant** | 20° (16.4°, fell); 14° and 23° were not flown (3.5° leant: the gentle minute) | **the motor**: 0.9 s at 7,000 |
| The long lean (from 0.6 m/s) | 12° told, 11.3° leant | 14° (13.6°, fell), 16° (15.6°, fell) | **the motor**: 0.7 to 0.8 s at 7,000 |
| The circle at speed (20 cm) | 8°, 10°, 11° told; 5.8°, 9.7°, 11.6° leant at 0.47 to 0.62 m/s | none | - |
| The tightest circle | 15 cm: 377° round, 13.7° leant | 12 cm: 236° of 360° | the plan cut it: the reaction wheels were spent |
| The catch on the spot | 3°, 4°, 5° told; 3.5°, 5.0°, 6.6° leant | 6° and 7° | **a rule**: a reaction wheel at 133 and 142 (the stop was 130) |

Simulated before that flight, the hard stop held 14 to 18° and the long lean 16°; flown, both held 12°. **The simulation's motor was a quarter too fast at its
top** (64 and 75 counts a tick at 6,000 and 7,000; flown: 51 to 53.5 and 55 to 59, 0.73 to 0.79 m/s), and the top is where a lean ends: to come back from a
lean the wheel must run ahead of the body, and there is only the speed that is left. From 0.6 m/s one way to 0.79 the other there is enough for 12° and not
for 14°; from 0.25 m/s for 15° and not for 17°. **No ladder was ended by the body alone**: three by the motor, one by the reaction wheels' purse, one by a rule.

**What 3.8.0 does about each:**

- **The lean by the speed that is left** (CT-54 (c)). The plan counts with the top the wheel really has: the least of what the law's own measure of the
  drive promises, 2.64 counts a tick for each volt under load, and what the wheel has shown at the command's end. The deepest lean it plans is what that top
  leaves above the speed it rolls at: deep where it is slow, less where it is fast. The command has 7,000 while the plan leans (6,000 otherwise), 7,200 in a
  limit run. With the landing told as flight 13 tells it: told 14° from 0.25 m/s the middle robot leans 13.5° (25 of 32 count), told 18° 15.5° (15 count);
  from 0.5 m/s 15.5° of 16° and 17.0° of 20°. From standing 7 to 8° whatever is told: the wheel has nothing to brake.
- **The gentle minute goes** (CT-51 (g)): a strike of the guard is forgiven after 4 s, and a start's first 2 s count for nothing. On flight 12 the minute
  held 24 % of the flight at 0.17 m/s.
- **The lean sideways as one law** (CT-65). A circle leans by v² / (g r). In a limit run's arc the lean told is what the circle makes: the radius told is the
  widest, and while the speed is short of that lean the circle is tighter and the plan gets faster until its own radius leans so: the curve, the speed and
  A − B answer the same lean. Told 12°: 12.3° to the left (26 of 32 count) and 12.0° to the right (19 of 32), where set 8 leant 7.5° and 6.7°. Turn orders in
  a drive wait, so a slalom's four turns are one path: its heading at the end is within 3.4° for 9 robots in 10 (one by one: 11.7°).
- **The periodic round** (CT-66; `python algorithm/spins.py`). A degree of a circle at speed costs the reaction wheels 0.18 to 0.27 units of A + B (a third
  more to the right) and the purse is 168 either way: **on end, without a straight, physics allows 3 to 4 rounds** (2 to 3 to the right), and no firmware can
  make it more. But the tyre's camber pulls 8.6 units a second while the wheel rolls straight, as much at a crawl as at speed: a round is paid for by two
  straights of 5 s at 0.08 m/s, 40 cm each. Set 9 flies an arc of two rounds or more so, half rounds at speed and a straight after each: ten rounds to the
  left in 24 of 48 robots (set 8: 1), each round beginning with A + B where the first began. To the right nothing pays: half a round. What would change the
  number on end: reaction wheels with half as much inertia again (5.4 rounds for 3.6), a harder or narrower tyre (its loss in turning is nearly all the
  cost); a weight on the right makes the straights 3 s.
- **The reaction wheels' stop in a limit run** is 150 at once and 135 for half a second (130 and 120): the catch's rungs of 6° and 7° were ended by the rule.

**The fence** (CT-64) is not the algorithm's but stands before all of it: on flight 12 the robot counted itself 68 cm to the right, where the landing ends at
65, drove on and went down the stairs. Told the landing's four sides, the firmware asks in every tick where the wheel would stand if it braked now, with what
it does not know counted in (5 cm; the heading, 4° as set down and more with time and with every degree turned; 8 cm after a hit, 5 after a fall), ends what
is under way before that point is outside, stands and comes home. An arc that goes round is judged as the circle it is. It needs no link and holds in a limit
run. 18 ways to leave the landing, 32 robots each on two floors, sets 8 and 9: none outside.

**Known fails, written down** (`python scripts/verify_algorithm.py --part 2` and `3`):

- **Set down askew by 8° the robot is outside in about half the runs**, by up to 17 cm (by 4°: 2 of 32 at most, by 2.4 cm): the fence counts on 4°.
- **Ten circles on end do not fit the owner's landing**: the rounds' track is 1.4 m long, the doubt of the heading grows by 0.45 % of all that was turned,
  and the fence ends the figure after 1.6 rounds in every simulated robot. Flown on flight 13: one round, ended by the fence.
- **Standing** (FLOWN, flight 12): a reaction wheel was above 50 for 9.7 % of the standing time (the goal: 2 %), and A − B swayed for 12.7 %. Traced to the
  wind-up inside a turn and the belt's stick-slip; nothing in 3.8.0 mends it. 20 kHz stood rougher because a small command moves the motor less there (the
  current has not risen when the period ends): 3.8.0 counts a small command half as much again at 20 kHz, in the hardware layer.
- A third of the robots fall in the deepest rungs (told 18 to 20° front to back, 14° sideways to the right): that is what a limit run is for.

### 3.9.0: the doubt by its cause, silk, circles on target, the endless eight (set 10, F30; not flown)

Built in F30 ([log](firmware/history/F30-LOG.md), [F30's plan for flight 14](firmware/history/FLIGHT-14-F30.md); the rules: [CT-64 under set 10, CT-67 to CT-70](firmware-spec/03-control.md)). **Set 10 is
the set after switch-on; set 9 is 3.8.0's tick for tick** (`python algorithm/live/same.py`). No stop differs. Everything below is **SIMULATED** with the
firmware's own C code; "whole runs" are twelve minutes on end, one run after the other from lying cold, with a sensor that warms, a scale up to 0.3 % off
and the robot set down up to 4° askew (`algorithm/live/whole.py`), because F29's blocks from a fresh start had missed what flight 13 then showed.

**1. Which way is forward, and how sure.** The heading is the gyro's rate summed up, so its error is the sum of what the gyro's zero was off by, and of the
scale's error times what was turned. 3.8.0 doubted by the clock (1.5° a minute) and by all the turning (0.45 %): wrong both ways, since the zero moves with the
sensor's warmth (15.9° in the first run of flight 13, 3.7° in the next) and a scale's error cancels in turns that go back. Under set 10:

- the zero follows the thermometer from the first run on: `zero = zero at the last rest + slope x (T - T at that rest)`, slope 0.035 °/s a degree until two
  rests show the robot's own; a rest more than 0.15 °/s off the line is a knock, and the line begins again there;
- the doubt, as a slope of the heading: `tan(4°) + sum over the run of u dt + 0.0045 |net turn| + 0.0003 (all turned)`, with `u` how unsure the zero is
  (0.013 °/s for each degree of warmth since the last rest, 0.006 once the robot's own slope is known); 36° at most;
- nothing the robot has sees its heading while it stands, so the doubt does not shrink there. It stops growing once the zero is known.

In whole runs of flight 13's blocks, 32 robots, first run after switch-on: set 9 leaves the true landing in 31 of 32 (by up to 61 cm), set 10 in 9 of 32 (up
to 6 cm); the fence speaks 679 and 583 times, 209 and 300 of them with the edge far away. On flight 14's day (set 10): no robot outside in 96 runs, the
fence speaks 36 to 88 times in 32 runs, 13 to 33 of them without need. **The order's "no false fence in a 12 minute run" is not met.**

**2. Silk.** The push out of the calm (flown: 33 in 838 s) was the law's own: a drive of its own to put the wheel back on the order's mark from 3 cm off, and
a step back at a crawl in which the belt sticks and slips. Under set 10 a robot that stands calmly within 6 cm of its mark stays, and the mark moves to
where it stands; the next order still counts from the order's own mark. Beyond 6 cm it creeps. `python algorithm/live/calm.py`: 26 pushes in 800 s of calm
under set 9, 0.8 under set 10; in flight 14's whole runs 0.4 to 1.7 against 23 to 24 on the same drives.

**3. A circle's end, and the room.** An arc's rate came off in 0.6 s whatever its lean. A body that leans q stands up at about 12 °/s, and turns on while it
does: the end must begin `q / 12` s before the target. With that, a told circle in a limit run ends within 3° (15 and 18° told) and 19° (12°) where it
ended 35 to 65° too far. A limit run's arc keeps 6 counts a tick of speed below the true top where it kept 12; the command then reaches 7,000 to 7,200,
but the lean stays 11 to 12°: one circle is over before its lean is in, and two as one are cut by their wheels.

**4. The endless eight.** A circle to the left winds A + B one way and one to the right the other, so circles in turn keep the purse between two ends.
The figure is one path: each circle ends by homing on the crossing (after 170° it steers by the bearing to the crossing, not by its angle), so that the figure
does not walk; the lean is told and grows by half a degree a lap; the middle of A + B over a lap is read at the crossing, and a PI law moves where the circle
that winds it up begins (up to 4 cm past the crossing); at each crossing it ends itself, upright, when the circle to come has no room below 160.
**It flies none to two laps, four at most, not twenty** (`python algorithm/live/eight.py 16 --radius 15 --ahead 6`). The price of a degree of circle in the
model is `(33.73/v + 0.9975 - 0.01844 v)/2.721` units of A + B with v in counts a tick: 0.7 at 0.33 m/s, where a circle of 15 cm leans 4.5°; a circle costs
about 250 and the wheels have 160 each way, so only a figure whose two circles cost the same to within a few units flies on, and the tyre's pull (18 a lap)
and the circles' own scatter are larger than what the tail can mend within the 60 cm the fence has to the side. Flown at 0.4 m/s the owner counted 0.20 and
0.28 a degree: if the floor is that cheap the figure flies on, and flight 14 measures it.

**Known fails, written down** (`python scripts/verify_algorithm.py --part 4`): the eight does not fly 20 laps on end in 9 of 10 robots (none to two, four at
most); the fence still speaks without need in a twelve minute run (under one time a run). **And a price of silk**, measured on the linked program on an
emulated chip (`firmware/tests/target/test_rules.py`): lifted, with a drive that can just not reach SF-5's speed, the motors go off after 0.9 to 3.6 s where
set 9 needs 0.9 to 2.6 (a wheel that no longer drives back to its mark runs in vain less hard); with a whole drive after 0.1 to 2.5 s under either set.

### 3.9.1: its own safe zone, the owner's word, a knock, the ring (set 11, F32; not flown)

Built in F32 on 3.9.0, which never flew alone ([log](firmware/history/F32-LOG.md), [flight 14's plan](firmware/FLIGHT-14.md); the rules:
[CT-71 to CT-73](firmware-spec/03-control.md)). **Set 11 is the set after switch-on; set 10 is 3.9.0's tick for tick** (`python algorithm/live/same.py`). No
stop differs. Nothing in it changes how the robot balances: the law of chapters 4 to 8 is 3.9.0's. What is new is where it dares to go. All of it is
**SIMULATED**, in whole days of forty minutes on end.

**1. Only its owner knows where it is.** The heading is a sum of the gyro's rate, and nothing on the robot sees a wall: the fence's doubt of the heading
can only grow (chapter 3.9.0, point 1). Under set 11 the owner's word takes it back: at home the app asks "Am I home and straight?", and his Enter tells
the robot its true place and heading (command `6A`, three frames of zeros; at most 20 cm and 15° a fix). Home moves, the body stands as it stood, and the
doubt is again the 4° of his hands. The same forty minutes with and without that word, 32 robots: the fence speaks 73 times or 1,914 times; a ring of 40 cm
flies 5 rounds on end in 62 of 80 or in none.

**2. The safe zone.** Before it flies, the robot walks the edge of the space the day needs (2.45 m ahead of the start, by the landing's width), slowly, by
its own count, the far side last. Its owner watches: a key, the word "close" or a touch pull that side in by 10 cm, for good. Set down 8° askew it finds the
cardboard beside it on the way out and is never nearer than 96 cm to the far side.

**3. A knock.** Three samples of four beyond 1.73 g in free flight: the gyro's zero may have jumped, so the doubt goes to its far end, the robot comes home
and asks. The threshold is a guess until flight 14 brings the first flown peak (two new readings say what the chip feels). A knock below it is not seen by
anything on the robot: 30 of 32 simulated robots are then outside by up to 24 cm until his next word.

**4. The ring.** Rounds on one circle: each tick the wheel's place is held against the circle and the course steered along it (the textbook's pursuit of a
path). A round to the left and one to the right cost the reaction wheels differently (flown on flight 13: about a third more to the right), so no fixed
figure stays in balance: the ring watches its purse of A + B, learns what a round costs each way, and changes direction through its middle, by an S of two
half circles, when the next half round would overdraw it. Simulated at 40 cm from a fresh start: 5 rounds on end within 3 cm in 27 of 32 robots (in 19 of 32 others, which the numbers were not chosen on), a round
within 1.5 cm, at 0.38 m/s (told 0.5: the law slows an arc to what its lean and its wheels allow). Below 30 cm there is no room for the S; such a ring is
begun with the wheels wound the other way by half a turn on the spot, and flies 3, 2 and 2 rounds at 25, 20 and 15 cm before it leaves by itself, upright.

### The catch map

**The question** (the owner, F28): from which lean and tipping rate, at which speed, can *any* law still catch the robot, and how much of that does set 8 reach?
`python algorithm/catch.py --check` answers the first half, `python algorithm/live/catch.py` the second; the proof makes both again in spots. SIMULATED throughout.

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/algorithm/catch-dark.svg"><img src="assets/algorithm/catch-light.svg" width="830" alt="Two charts: the largest shove that any law can catch, by speed, front to back and sideways, and what set 8 of firmware 3.7.0 catches of it"></picture>

**A shove, in one number.** A fall is `q = lean + rate / w` (above). A shove that leaves the body tipping at `r` is as a lean of `r / w` held still and let go: front to
back 67 °/s is as 10°. The map shoves the body for 0.1 s and counts the tipping rate that leaves behind.

**Any law, as a linear program.** Take 3 s in steps of 10 ms. The unknowns are the states `x₁ … x_N` and the commands `u₀ … u_N₋₁`. Everything that binds them is linear:

- the model itself, `x_k₊₁ = A x_k + B u_k + G d_k`: front to back the lean, its rate and the wheel's speed with its lag (τ = 148 ms), with friction and rolling
  resistance by the way it rolls; sideways the roll, its rate, the rate of turning, both wheels and their accelerations, with the curve's term `−w_r² v ψ′ / g` and
  the tyre's patch, so that steering under the fall is in it;
- what the firmware would stop: the lean within 15° (SF-1), the drive wheel within 70 counts a tick for less than half a second and within 52 otherwise (SF-5),
  each reaction wheel within 130 units, within 120 from half a second on and 110 from a second on (SF-3);
- what the motors can: the drive's command within 7,000 PWM; a reaction wheel's acceleration below its motor's line, which falls with its speed, and no faster
  than its driver lets the command rise;
- the end: not tipping, the same as a tenth of a second before, the drive within 0.6 m/s.

If numbers exist that meet all of it, that sequence of commands catches the robot, so a law that catches it exists. If none exist, no law does, on this model.
Halving on the size of the shove gives the limit. Nothing here is a gain or a design: it is the edge of what the model, the motors and the stops allow.

| The largest shove any law can catch, °/s | rolling back at 0.6 | 0.4 | 0.2 | standing | forward at 0.2 | 0.4 | 0.6 m/s |
|---|---|---|---|---|---|---|---|
| front to back, a shove forward (the drive beyond its play, 148 ms) | 400 or more | 392 | 336 | **260** | 191 | 135 | 80 |
| ... if the belt had no play (15 ms) | 400 or more | 400 or more | 400 or more | 400 or more | 349 | 248 | 148 |
| sideways, the two wheels alone | 147 | 147 | 147 | **147** | 147 | 147 | 147 |
| sideways, steering under the fall as well | 197 | 151 | 149 | 147 | 149 | 151 | 197 |

A shove against the roll is the easy one: the wheel has its whole way down to zero and up the other side to spend. A shove the way it already rolls costs wheel
speed that is nearly used up: at 0.6 m/s only 80 °/s are left, a lean of 12°. Sideways the wheels' speed is the purse (130 units), and steering only helps from
about 0.5 m/s on, where a turn of the heading throws the body back up. Let go still and leaning, the same programs give **28° front to back** (with the stop
at 30°, as in a limit run), **13° sideways** on the spot and **16.5°** rolling at 0.5 m/s.

**Is that bound real, or an artefact of the linear model?** A law that solves the program again every 10 ms, from wherever the whole model is (the belt's play,
friction, the firmware's stops with their clocks), catches 258 °/s standing where the program says 260, and 109, 174, 341 and 400 at +0.5, +0.25, −0.25 and
−0.5 m/s (the program: 107, 177, 351, 400). So front to back the bound can be reached. Sideways, standing, a law with two numbers (everything against the fall,
and a little more, so that the body comes to lean the other way and its weight slows the wheels down) catches 132 of the program's 147: the truth is between.
The older table in chapter 6 (full power towards the fall, no law) gave 25° and 10.6°; it could not plan the way back, and it had the model of flight 9.

**What the firmware's sets catch**, the same shoves on the firmware's own code (the fitted robot; in brackets the middle of 16 robots each up to 20 % off, and
what nine in ten of them catch):

| | set 7 (3.6.0) | **set 8 (3.7.0)** | any law | set 8's share |
|---|---|---|---|---|
| standing, front to back | 113 (99; 76) | **202** (167; 118) | 260 | **78 %** |
| rolling at 0.32 m/s, shoved the way it rolls | 94 (86; 69) | 118 (99; 74) | 157 | 75 % |
| ... shoved against its roll | 113 (86; 67) | 241 (212; 121) | 370 | 65 % |
| at 0.40 m/s (the sprint), the way it rolls | 84 (79; 62) | 89 (81; 62) | 135 | 66 % |
| ... against its roll | 103 (94; 49) | 241 (217; 116) | 392 | 61 % |
| standing, sideways | 99 (103; 79) | 99 (103; 79) | 147 | 67 % |
| at 0.40 m/s, sideways, to the left and to the right | 123 and 74 | 123 and 74 | 151 | 81 % and 49 % |

**The owner's goal, 80 % of what physics allows, is not met**; the proof says so as a known fail. Front to back it is close while standing, and it was 45 %
until the map showed why:

- **A shove is no wheel in the air.** From 120 °/s on, every catch ended after 0.13 s with the motors switched off at 2 to 6° of lean: SF-21, the rule for a
  drive wheel without hold. It expects the body to answer the wheel; in the first tenths of a second after a shove the pitch rate shows the shove and not the
  wheel's answer. Under set 8 the rule now waits while the body falls off its plan (`w` times the lean plus the rate, both against the plan, 40 °/s or more),
  for half a second of falling in all: the wait is a purse that a falling tick takes two from and every second other tick gives one back, so that a body swung to and fro in the hands has spent it after about a second ([SF-21](firmware-spec/04-safety.md)). 200 lifted and 200 clamped simulated robots, which hands hold still, are stopped to the tick as before.
  **One that is swung to and fro in the hands is stopped later**, and then by the wheel-speed stops or the lean stop: while the rule waits, a wheel in the air
  reaches its top speed, and after that the rule, which sees only a change of the wheel's speed, has nothing left to see. Lifted and swung, the motors are
  off after 0.8 to 1.3 s in the middle and 3.6 at most, where set 7 needs 0.2 and 0.8 (of 1,200 such runs every one was stopped, the last after 5.4 s); held
  softly on the floor and swung, after 1.9 to 2.6 s, where set 7 needs 1 to 1.6. That is the price of the catch, found by the second attack
  ([F28's log, section 16](firmware/history/F28-LOG.md#16-the-second-attack-e-and-what-was-mended)); set 7 has the rule as it was.
  That alone took the standing catch from 113 to 202 °/s. Flight 12's simulated runs are the same with and without it: no robot is shoved in them.
- **What ends a catch now, front to back**: SF-5's hundred ticks for a wheel above 52 counts a tick. The program brakes the wheel in time by leaning the body
  back hard as soon as the fall is over; the law comes back gently, and the clock runs out with the robot upright. A hard shove against the roll is taken for
  a wall, and the wall's answer holds the command at 2,000 to 2,500 PWM where 7,000 are needed.
- **Sideways**: the wheels are asked for no more from 115 units on (a fall that is lost must not race them, CD-22), 15 below the stop, and the law does not
  lean the body the other way to slow them down. To the right at speed it catches less than to the left: A + B is then already spent one way by the pull.

All three are F29's, with their numbers: a catch that ends in a planned hard stop, a wall told from a shove by the wheel's own speed, and the wheels' purse
planned through a catch.

## 10. Simulated: new beside 3.1.2

SIMULATED, 32 robots each with every number up to 20 % off, the firmware's C code in the loop
(`python algorithm/fly.py sets|day|lab --world new|play|quick|old`). "Old law" is 3.2.0 with set 1, which is 3.1.2's law. Four worlds: the new
model as fitted, with play, with a quick drive (chapter 3), and the model before. On the **new model as fitted** (too calm):

| | Old law, set 1 | Algorithm, set 2 |
|---|---|---|
| Standing: jagged seconds | 4 to 7 % | 1 % or less |
| Standing: the body's rate front to back | 4.0 to 4.1 °/s | 2.4 to 3.7 °/s |
| Standing: the drive's command flips | 1.3 to 1.6 a second | 0.1 to 0.4 a second |
| Quarter turns on the spot: the wheel's way | 1.1 cm | 0.9 cm |
| Sprint: top speed; whole runs; falls | 0.43 m/s; 30 of 32; 1 | 0.48 m/s; 32 of 32; 0 |
| Curves (90°): turned, radius, lean | 91°, 37 cm, 1.4° | 91°, 30 cm, 1.9° |
| Circles: turned of 360° | 350° | 356° |
| Fast eight: turned of 360° | 268° | 333° |
| Ten spins | 270 of 3,600° | 266 of 3,600° |
| The day's eight patterns, 256 runs each: whole; falls | 253; 2 | 255; 1 |

On the **new model with play** (the one to believe) and **with the quick drive** (as rough as the robot), the old law stands about as the
robot did on flight 8 (25 % jagged seconds flown), and the algorithm does not:

| Old law, set 1 → algorithm, set 2 (set 3) | With play | Quick drive |
|---|---|---|
| Standing and turning: jagged seconds | 20 % → 0 % (0 %) | 18 % → 3 % (1 %) |
| Standing: the drive's command flips | 2.5 → 0.1 a second | 1.6 → 0.1 a second |
| Standing: the body's rate front to back | **2.4 → 3.4 °/s (2.8)** | 4.3 → 3.3 °/s (2.6) |
| Short drives: the body's rate | 2.9 → 2.1 °/s | 4.8 → 2.7 °/s |
| The day's patterns: jagged seconds | 20 to 25 % → 0 % | 12 to 25 % → 2 to 4 % |
| Sprint: top speed | 0.44 → 0.47 m/s | 0.44 → 0.48 m/s |
| Circles; fast eight: turned of 360° | 351 → 358°; 258 → 318° | 338 → 358°; 276 → 326° |
| The day's eight patterns, 256 runs each: whole; falls | 255 → 254; 1 → 2 | 250 → 255; 4 → 1 |
| The guard takes the robot back, in 128 runs of standing and short drives | twice | never |

With play the algorithm's command no longer flips, but **the body tips a little faster while it stands** (3.4 for 2.4 °/s; with the hum 2.8):
perhaps because the old law's flipping command keeps the motor moving from end to end of the play, where the algorithm lets it rest inside (a
guess: not shown). Its two falls there are one in the fast eight and one in the spins.

**What made that possible is the design for the middle.** The law as first computed, for 80 ms alone, flown on the quick drive: 23 % jagged
seconds (set 2) and 10 % (set 3) for the old law's 18, and the guard struck 104 times in 128 runs.

On the **model before** (the pessimist's: the data pack's plant, whose standing wheel sticks and slips under every law tried, and which is itself
too rough: 37, 52, 40 % for the flown 9, 41, 25) the algorithm stands about as roughly as the old law, and is the worse of the two in the hard
patterns:

| Model before | Old law, set 1 | Algorithm, set 2 (set 3) |
|---|---|---|
| Standing: jagged seconds | 31 % | 31 % (29 %) |
| Standing: the body's rate front to back | 3.5 °/s | 6.4 °/s (4.1) |
| Standing: the drive's command flips | 2.7 a second | 2.7 a second (2.2) |
| The day's patterns: jagged seconds | 27 to 34 % | 27 to 35 % |
| The day's eight patterns, 256 runs each: whole; falls | 246; 4 | 238; 8 |
| The guard takes the robot back | | 190 times in 128 runs of standing and short drives (in 70 of them) |

The falls there are in the eight and the spins (3 and 3 of 32 for the old law's 1 and 1). In the other patterns neither falls
more than twice.

**The lab** (the duel in pairs, 32 robots on each model): on the new model it keeps the algorithm in 29 of 32 (the hum's set 3 in 22, set 2 in 7)
and the old law in 3, with a lead of 2.2 points in the middle (from −0.5 to 4.5), 3.0 scatters; it takes about 4 minutes. **With play it keeps
the algorithm in 30 of 32** (set 3 in 26, set 2 in 4), with a lead of 2.4 points in the middle (from −0.8 to 5.2), 3.2 scatters. With the quick
drive it keeps the algorithm in 29 of 32 (set 3 in 19, set 2 in 10), with a lead of 1.6 points, 1.6 scatters, and one lab run of 64 fell. On the
model before
the guard strikes 73 times in the pairs, the algorithm is mostly dropped in the first pairs and **27 of 32 keep set 1** (4 keep set 2, 1 set 3, with
a lead of at most 2.8 points), in a minute and a half. No lab run fell on the other three worlds (192 runs with the tuning).

## 11. Limits, and what is a gamble

- **Every figure of chapters 7 and 10 is mathematics or simulation.** What flew since, on 2026-12-29 with 3.3.0 ([the log](firmware/history/FLIGHT-9-LOG.md); `python algorithm/flight9.py`), FLOWN:
  - **The lab's pairs**: set 2 better than the old law by 5.1 points (96 in 100 sure), set 4 by 3.4 (84 in 100), seven of eight pairs together (98 in 100). Between 2 and 4 it cannot tell.
  - **The same fourteen orders, done right**: set 2 ten (score 71, simulated 73), set 4 all (100, simulated 95). The slalom at speed only 39 (70): its arcs end 8 to 15° too far.
  - **Standing**: jagged in 3 % of the seconds (flight 8: 25), none of 895 seconds shakes. No fall; one run was switched off by the app at 8.7° of lean, already on its way back.
  - **The model**: this flight, which no number had seen, is F23's model and not the one before (the wheel's speed a quarter of a second ahead: 1.80 counts a tick for 3.12). With or without play it cannot tell. Above 0.2 m/s the drive answers slower than fitted: 125 ms for 80.
    Those numbers are in [`params-flight9.json`](../algorithm/params-flight9.json) and no law uses them: the gains would move by 1 to 3 % and bear robots 20 % off worse.
  - **A degree of turn at speed costs less than the model says**: 0.46 units of A + B for 0.76 at 0.3 m/s, 0.37 for 0.50 above it (few turns).
- **FLOWN on 2026-12-30 with 3.5.0** ([the log](firmware/history/FLIGHT-10-LOG.md); `python algorithm/flight10.py`), 26 minutes:
  - **The drive has too little left at speed.** About 30 times its command was at the limit, mostly at 0.5 to 0.65 m/s, as the body tipped forward by 4° at the end of an arc; twice that ended in a fall backwards, with the command still pushing forward at 8° back. Not simulated so.
  - **It does not know where the wall is, and its own count of its place or direction was wrong**: twice it hit its right side while it believed itself on its line. No law here corrects that.
  - **Rougher than flight 9**: jagged in 9 % of the standing seconds (3), and the old law took it back 27 times (3).
  - **The model**: its drive is slower still at speed (146 ms for 80; the wheel's speed a quarter of a second ahead 1.85 counts a tick for 2.71), a degree of turn at speed costs 0.55 and 0.38 units at 0.3 and 0.45 m/s (0.76, 0.50). In
    [`params-flight10.json`](../algorithm/params-flight10.json); no law uses them.
- **FLOWN on the evening of 2026-12-30 with 3.6.0** ([the log](firmware/history/FLIGHT-11-LOG.md); `python algorithm/flight11.py`), 43 minutes, no fall:
  - **Set 7's slalom arcs end within 4° of their order in 14 of 16, set 5's in 4 of 16**: a difference of 29 to 80 points. Held against the sum of the figure's orders it is not proven (12 against 8).
  - **An arc that the plan cuts turns the rest of the figure**: what was cut is made up only when the drive is over. One hit at the wall came of that.
  - **The guard takes a sprint for shaking**: in 11 of 11 fast legs forward the old law took the robot back, and the hard stops leant 3° for the 9 that were planned.
  - **A degree of turn costs more to the right than to the left when it rolls** (0.70 for 0.42 units at 0.2 to 0.3 m/s): the pull. No plan uses that yet.
  - **The numbers fitted to flights 9 and 10 predicted this flight** (1.66 counts a tick a quarter of a second ahead) and hardly moved in a new fit ([`params-flight11.json`](../algorithm/params-flight11.json)); no law uses them.
- **Set 4 (3.3.0) bets more on the model than set 2**: it starts hard, runs its wheels closer to what they can do, and its guard is wider. On the three faces of the new model it falls less often than set 2; on the model before F23 it falls as often in flight 9's day
  (53 for 50 of 576 runs) and less often in random orders (4 for 14 of 100). Its margins are the weakest robot's of a map that is itself simulated: how fast the drive answers at 0.5 m/s had never been measured with a known push until flight 9 (above: slower than fitted).
- **The gamble is what the model leaves out.** The drive's play is in it now and explains half of the robot's roughness (chapter 3); the other
  half is unexplained. The law is computed for a drive between the play's two speeds and is **stable** for every drive from 12 to 96 ms with 15 ms
  of delay to spare (chapter 7), and SIMULATED it stands far more quietly than the old law on all three faces of the new model: fitted, with play,
  and with the quick drive that is as rough as the robot. On the fourth world, the model before, it is no better than the old law and falls more
  often in the eight and the spins (chapter 10). That world is too rough for the robot (37, 52, 40 % for 9, 41, 25), but it has what the new model
  has not: a floor that holds the standing wheel. If the missing half of the roughness comes from that, the algorithm's gain is smaller than
  simulated. The firmware does not bet the robot on any of it: set 1 is what it starts with, the lab holds the algorithm against it in pairs, and
  the guard takes the robot back within a quarter of a second of shaking.
- **No face of the model is the robot's roughness from first principles.** Fitted: too calm (0, 4, 2 % for 9, 41, 25). With play, nothing
  fitted to it: half (2, 19, 17). Quick throughout: all of it (14, 28, 22), with one number chosen for that purpose and against the recordings
  of drives. Three flown shares are thin evidence for any of it. The prediction for the floor is therefore a range: under the algorithm 0 to 4 %
  of the standing seconds are jagged where the old law has 4 to 25 %, if any face of the new model is the robot; and with play the body tips
  somewhat faster while it stands (3.4 for 2.4 °/s), which the owner may see as a slow rocking where the old law buzzed.
- **The heading is under the law only in arcs, and only in set 6.** Turns on the spot, sweeps, the hold on a straight line, "come home" and
  everything below 0.2 m/s are held by rules; so are all arcs under the set after switch-on, set 5. This line used to end: "The rank result (chapter 6) says why a
  full law for the heading needs a planner, not a feedback." Corrected in F26: the rank result says that one sum cannot be regulated; a feedback over everything
  else works (chapter 6), and the planner is needed for the purse, not for the steering.
- **A grabbed or lifted robot is seen later under the algorithm.** SIMULATED (`fault_campaign.py`, a test build with the algorithm as the set
  after switch-on, both of the campaign's drives): of 778 robots grabbed or lifted, the motors went off in every case; grabbed after 1.2 to 1.7 s
  in the middle where the old law takes 1.0 to 1.1 s, lifted after 0.6 to 0.9 s as under the old law; but **in 15 of 778 after more than 3.0 s
  (longest 4.5 s; old law: none, longest 2.9 s)**, 6 of them later than the campaign allows. Held still, the old law's command runs away and a
  wheel's stop sees it; the algorithm's does not (its observer takes the angle it is held at for the balance point, and the law calms its wheels),
  and the reaction wheels' stop ends it later. Not mended: a rule for "the body does not answer" would be new and unflown
  ([Q78](../firmware/QUESTIONS.md)). Every other fault of the campaign is stopped in time under the algorithm too (2,400 robots).
- **The fitted robot stands rougher than the real one under sets 8 to 10** (F31, after the owner saw it on the page): it tips front to back at 3.7 °/s in the middle second where flight 13's recordings have 2.3, in a hunt that never rests. Two numbers
  do it, which the fit sees while the robot drives and hardly while it stands. **Setting off**: the model needs 1,000 PWM, the flown wheel broke away at 576 to 672, no more than keeps it rolling. **The tyre's answer to a lean** (`rr`): 45.3 fitted, 36.0 ± 2.1 and
  37.9 ± 2.3 from the standing seconds alone. With both ([`algorithm/page.py`](../algorithm/page.py), `stands`) the page's robot tips at 2.1 °/s. What stays: the real robot rests and then steps (its command varies by 89 PWM in the middle second, its wheel rocks 7.5 mm), the
  simulated one corrects all the time (413 PWM, 2.7 mm). The fitted parameters, the gains and every other figure here are as they were: whether a new fit should take these two over is open.
- **The observer does not estimate the pull or the gyro's bias**: the old filter and 3.1.2's rule keep them (chapter 4).
- **Friction is one number in the model and is not one number on the robot** (489 PWM fitted, about 190 while rolling: chapter 4). The planner's sprint
  reserve is computed with the larger one and is therefore on the safe side.
- **The planner's prices** rest on few rolling windows (chapter 8) and the model is 35 % low on the spot.
- **Margins are for robots 20 % off in their numbers**, not for a robot of another form.

## 12. The strongest objections, and how each was answered

1. **"Your 80 ms contradicts the data pack, which was identified carefully: the drive answers in 15 ms."** It does, and the data pack is right
   about more than this document first allowed. The first answer here was that three FLOWN comparisons favour 80 ms (black boxes 0.92 against
   1.87 counts a tick; unseen runs 0.66 against 1.97; the lab's pushes 1.49 against 2.09). Those compared two whole models. With the time constant
   alone changed inside the new model, the black boxes still prefer 55 to 110 ms (0.96 against 1.41 at 15 ms), the pushes 50 to 60 ms, the unseen
   runs nothing, and **the jagged seconds of three flown firmwares want 15 ms** (chapter 3). **Answer: both are right, each about its own
   movement: the motor answers in 15 ms inside the play and in 80 ms beyond it. With the data pack's 15 ms and the firmware's one count of play
   the flown recordings fit better than with either number alone, and the law must not depend on which of the two it meets.** The first law of this session was computed for 80 ms and was stable at 15 ms only without any extra delay. It is
   now computed for the geometric middle (34 ms) and bears 15 ms more delay on every drive from 12 to 96 ms (the proof's own check). What
   stability does not give is smoothness on the old model (chapter 10). Hence still the guard, the lab in pairs, and set 1 after switch-on.
2. **"A model that predicts better need not control better: prediction 0.5 s ahead of a falling axis is noise."** True, and said in chapter 3:
   on roll and pitch "it stays as it was" beats both models. The model's claim rests on the axes that do not fall (drive, heading, both wheel
   sums) and on the free falls, which measure w2 and w2r directly.
3. **"It cannot even reproduce the jagged seconds it is meant to cure."** Correct for the fitted model: the order is right, the size is not (0,
   4, 2 % for flown 9, 41, 25 %); that stays the proof script's KNOWN FAIL. Tried first: more sticking (no), half the friction (1, 36, 40 %), a
   slower driver (0, 19, 5 %). Found late in the night: the drive at 15 ms throughout gives 14, 28, 22 %, at the price of the black boxes (1.41
   for 0.96); and **play between motor and wheel**, with two numbers taken from elsewhere, gives 2, 19, 17 % and fits the black boxes better
   (0.925). **Answer: half of the roughness is explained, by physics that the recordings confirm; the algorithm is flown on every face of the
   model** (chapter 10), and the lab on the floor decides.
4. **"The two-body algebra says the lean loads the motor; you left that out."** Fitted, it came out with the wrong sign, and every positive value
   makes the black boxes fit worse (0.92 at zero, 0.98 at 5, 1.04 at 10, 1.26 at 35). Possibly each window's own balance offset hides it. Left at
   zero, marked "assumed" in `params.json`; the law was checked stable with it at 5, 10, 20 and 35.
5. **"LQR with a Kalman filter has no guaranteed margins"** (Doyle's counterexample). Right, so they are computed, not assumed: 2,016 robots, delay
   up to +10 ms, gain from 0.20 to 6.9. The first designs **failed** this test (corner robots unstable sideways; a fast friction estimate lost
   the delay margin front to back) and the tolerances were changed until it passed; that is what the tolerances were chosen by.
6. **"A fast speed loop buzzed in 100 % of the seconds on the floor; yours has a gain of 429 where the old law has 200."** The buzz came from a
   separate loop that answered the wheel's speed with no knowledge of the lag behind it. Here the same feedback knows the motor's lag and the
   delay (they are states), and friction is not fed forward at standstill. SIMULATED on the new model the command flips less often than the old
   law's (0.1 to 0.4 a second for 1.3 to 1.6). On the model before it flips as often as the old law (2.7 a second for 2.7): objection 1 again.
7. **"The gains do not depend on speed, so 'a grid of speeds' is a word."** Yes: in this model the grid has one row (chapter 5), and the proof
   checks that rather than hiding it.
8. **"Rank 5 of 6 is an artefact of linearising."** It is a statement about the linear tyre at a constant speed, as the lead said. The real tyre
   slides and the speed changes, and chapter 6 lists what that allows. FLOWN costs confirm the linear price while rolling (0.51 a degree) and the
   sliding one on the spot (102 a second).
9. **"Fixed point will drift."** It did: the proof's first run found the balance point creeping by 0.002° because every shift rounded down. Now
   every shift rounds to the nearest and the C code tracks the mathematics to 0.0005°. It showed a second time when the law was recomputed for
   the middle drive: tables with 28 fractional bits put the learned friction off by 0.02 and the command by 2.6 PWM, and the proof failed. They
   now carry up to 30 bits, and the command agrees to 1.2 PWM of 6,048.
10. **"You fitted 80 ms and then computed the law for 34: you do not believe your own model."** The fit is the best single estimate, and
   everything that predicts or simulates uses it. But two careful identifications differ by a factor of five, and a law for one of them is
   fragile at the other: for 80 ms alone it bears 5 ms of extra delay at the fast end, for 15 ms alone it is unstable at the slow end. The
   geometric middle was taken as the rule (equally far from both in ratio), not searched for; a scan from 20 to 65 ms afterwards showed that any
   design from 25 to 45 ms bears the same 15 ms. SIMULATED, the middle law flies the new model as well as the 80 ms law did (falls 1 in 256
   for 0) and the old model less roughly (27 to 35 % jagged seconds for 35 to 51 %), though with more falls there (8 for 5). **And on the quick
   drive, the face of the model that is as rough as the robot, it is the difference between an algorithm that works and one that does not**:
   1 to 3 % jagged seconds and no guard strike, where the 80 ms law has 10 to 23 % and 104 strikes in 128 runs (the old law: 18 to 23 %).
11. **"A number typed by hand got in after all."** It did: the place's limit, 300 counts, typed. It was found by a number that looked wrong: one
   simulated run of fast turns did not end, and its robot stood 1.5 m from its place, rolling at 2 cm a second. Past the limit the command had
   settled at 352 PWM, below the wheel's friction of 489, and the balance-point estimate had taken the lean for the robot's own. The limit is now
   computed (chapter 5) and the proof checks that the settled command beats the friction with 20 % to spare; after it no simulated robot ends more
   than 12 cm from its place in standing and turning, and the four runs of fast turns that did not end, end. What is still chosen by hand: the
   tolerances, the observer's noise levels, and the guard's limits (from flown data, chapter 9).

12. **"One count of play and 14.6 ms: convenient numbers."** Neither was chosen tonight: one count is the belief the firmware has flown with
    since flight 6 (page 6 of its settings, told by hand then, its own since 3.0.0: in all 215 belt notes of flights 7 and 8 it says 1.0, the least
    its learning can say, so the robot's play is one count or less by its own measure), 14.6 ms is the data pack's motor. Other values, SIMULATED
    (32 or 48 robots a version, flown 9, 41, 25 %): play of 0.5, 2 and 4 counts gives 2, 17, 21; 1, 12, 21; 1, 21, 30 %; a motor 0.6, 1.6 and 2.4 times
    as heavy 2, 19, 30; 2, 18, 11; 3, 17, 10 %. FLOWN, the recordings' error: 0.91 to 0.94 for all of these, 0.956 without play. **Answer: every
    play tried is better than none on flown data, and none gives more than about half of the roughness; 2.9.4's 9 % stays unexplained (1 to 3 %
    in every variant).** A fit of the play itself is left to the data of flight 9's lab.

## 13. Ideas from other projects

Ideas only; no code was copied. [AlanFord/self-balancing-stick](https://github.com/AlanFord/self-balancing-stick) (MIT): deriving the plant with
the geared motor inside it, as chapter 2 does. [le-nicolas/Self-Balancing-Unicycle-Robot](https://github.com/le-nicolas/Self-Balancing-Unicycle-Robot)
(MIT): a disturbance observer; here the friction and the balance points are observer states. [Team-2411-RL-Unicycle/rl-unicycle](https://github.com/Team-2411-RL-Unicycle/rl-unicycle):
that an LQR beat a learned policy on the real robot, which is why the lab tunes around a computed law instead of learning one. The Mini Wheelbot
(arXiv 2502.04582): a reaction-wheel unicycle that drives and turns by one model-based law. TKJ Electronics' balancing robots are GPL and were not
used. The paper at librarydocs.vre3.upei.ca (csme2021:19) was tried once, as ordered: the address answers with the library's closure notice,
not the paper.
