# How the open firmware balances, drives and turns

Design of `core/attitude.c`, `core/control.c`, `core/control_zero.c` and `core/control_turn.c`: where the numbers come from, how much
they may be wrong, and what is not proven. Everything here is simulation and replay of recordings; **nothing has run on the robot.**

| Question | Answer (simulated) |
|---|---|
| Does it stand? | Yes: all 15 plants of the data pack, 31 s each. Sway (standard deviation): about 0.1° sideways, 0.3° front to back |
| How robust? | 1000 robots with every plant number changed by up to 20 %, noise × 0.5 to 2, balance point 2.5 to 3.6°, pushed both ways, driven, turned: **none of the 652 that started with a sensor at most 5 ms later than identified fell; 298 of 347 stood with one 10 ms later** |
| How hard may it be pushed? | Caught: a 0.1 s push of 370 °/s² sideways and 740 °/s² to the front (test M2) |
| A 360° turn? | Within 10° and 120 s, no reaction wheel above 60, on the nominal floor and on one that holds twice as much (test M9) |
| What is not met? | The specification's "at rest within 3 s after driving", read strictly (below, and QUESTIONS Q22) |

Numbers: `python firmware/scripts/design_control.py` (derivation and margins) and `python firmware/scripts/monte_carlo.py`
([figures/monte-carlo.json](figures/monte-carlo.json)). The plant is the data pack's
([MODEL.md](../research/data-pack/model/MODEL.md)).

## Attitude

One state: the direction "up" seen from the body. The gyro turns it, the accelerometer pulls it back slowly (time constant 5 s while
running). Roll and pitch are read off that direction, so no pose is singular. Before the accelerometer is used, the drive wheel's own
acceleration, known from its encoder, is taken out of it: that is what brings the error while driving from 2.2° to 0.2°.

The gyro's bias is learned in any second in which nothing moves. While running, the heading's bias is learned only in seconds in which
the control law knows that the floor holds the body (`attitude_heading_held`), at most 0.03 °/s away from the one found at rest.

## The three loops

| Axis | Moved by | Law |
|---|---|---|
| Sideways (roll) | the reaction wheels' accelerations apart, A − B | state feedback on lean, rate and A − B |
| Front to back (pitch) | the drive wheel | state feedback on lean, rate, wheel speed, position and the motor torque under way |
| Heading (yaw) | the reaction wheels' accelerations together, A + B | bursts; the floor holds the heading in between |

Both balance loops are linear-quadratic regulators for the nominal plant at 200 Hz. The plant answers about 3 ticks late, so the gains act
on the state *predicted* past that delay. Written out, the prediction is feedback on what is measured now plus feedback on the last five
commands (`ROLL_PAST`, `PITCH_PAST`). The reaction wheels' motor curves (dead band, back-EMF, braking) are inverted, so the loop asks
for an acceleration and the PWM follows.

Then the built-in gains were tuned on the real C code against the spread plants and the Monte Carlo robots, because static friction and
encoder steps are not in a linear design. Sideways it moved the gains up by a third (better with noise and the moving balance point); front
to back it changed them by a few percent, except the position hold, which had to be far stronger than the linear optimum.

### The balance point

It is not a constant: in the recordings it moves by half a degree from place to place. Two estimates deal with it.

- **Fast, inside the balance loops**: the body's acceleration that the motors do not explain must come from gravity, which gives the
  lean's distance from the true balance point. Limited to ±1.5° and forgotten at every stop.
- **Slow, CT-14**: the mean lean over some seconds, corrected for momentum. This is what page 4 and F2 report; the roll *target* follows it
  by at most 0.03 °/s. Kept from run to run until power-off.

### The drive wheel sticks

Below about 500 PWM the wheel does not move. A linear law waits for that, leans further, and then rolls back and forth. So while the wheel
stands and the law asks for something, it gets a kick of 3 ticks aimed at the motor torque that just moves it. The size is learned: 4 %
more after a kick that did nothing, 1 % less after one that did too much, between 0.5 and 1.6 of its gain.

### Reaction-wheel speeds

A − B is part of the roll state, so the loop itself brings it to zero by leaning a little. A + B is let down by at most 10 units a second
while the floor holds the heading, slower if the body starts to slip. Above 58 a wheel is asked for less and less acceleration, above 70
for none, and what one wheel may not give the other one gives: **balance goes before heading.** That rule, and leaving the balance some
room in every burst, took the stops among the Monte Carlo robots with at most 5 ms more delay from 22 of 653 to 5; higher roll gains
took care of the rest.

### Turns

A burst speeds both wheels up together until the body has turned 15°, the common speed has changed by 37.5 each, or one wheel reaches 54.
The floor then stops the body, the wheels are let down, and the next burst starts once they are slow and the balance is quiet. How far
the body coasts after a burst is learned. A turn ends within 1° by the gyro; what is left of the error is the gyro's own drift.

### Limits that do not depend on any gain

Command ±3500 and ±6000 and their change per tick (CT-8), opposed wheel speed in the soft start (±20 asked for, CT-13 allows 25), target
shift ±1.5°, kick size, burst change. Every integrator is limited and starts from zero. The stop rules are in the safety core, which reads
no gain. `test_control` feeds the law noise and extreme gains and checks the limits.

## Margins

Linear model, one loop at a time, all 15 plants (`design_control.py --check` runs in CI).

| | Sideways | Front to back |
|---|---|---|
| Peak sensitivity, identified delay (2 is good, smaller is better) | 1.3 to 1.5 | 1.7 to 3.3 |
| … 5 ms more delay | 1.5 to 1.9 | 2.1 to 3.2 |
| … 10 ms more delay | 1.9 to 2.6 | 3.8 to 5.2 |
| Motor effect may fall to / rise to | 0.45 / 3.0 | 0.70 / 3.5 |

**Front to back is the weak axis**, and 10 ms more delay is close to its limit. So the delay is the first thing to measure on the robot,
before the first start.

## Monte Carlo

1000 robots, 74 s each, with the firmware's own safety rules watching: a run counts only if nothing stops it.

| Sensor delay beyond the identified one | Robots | Stood to the end |
|---|---|---|
| none | 329 | 328 (one never started: reason 24, its sensor too noisy to settle in the 6 s before the start) |
| 5 ms | 324 | 324 |
| 10 ms | 347 | 298 (47 fell, most in the first 5 s; 2 never started) |

| Of those that stood | Median | 95 % | Worst |
|---|---|---|---|
| Sway sideways, standard deviation | 0.09° | 0.17° | 0.64° |
| Sway front to back | 0.29° | 0.51° | 2.16° |
| Largest lean after the two pushes | 1.7° | 3.4° | 6.5° |
| Fastest reaction wheel (the rules stop at 72 and 85) | 56 | 60 | 65 |
| 90° turn, error in truth | 0.4° | 1.4° | not finished |
| Balance-point estimate, error | 0.07° | 0.25° | 0.57° |

922 of 950 finished the 90° turn; the others ran into the time limit, mostly on floors that hold nearly twice as much.

**A second thousand.** The gains were chosen with the help of the robots above, so those figures could flatter them. Robots 1000 to 1999 were
simulated once, after the gains were fixed (`monte_carlo.py --first 1000`):

| | Robots 0 to 999 | 1000 to 1999, never used |
|---|---|---|
| Stood, no extra delay / 5 ms / 10 ms | 328 of 329 / 324 of 324 / 298 of 347 | 338 of 340 / 321 of 322 / 294 of 338 |
| Finished the 90° turn | 922 of 950 | 935 of 953 |
| Fastest reaction wheel, worst | 65 | 65 |

The second thousand does no worse. New in it: **robot 1862 fails without any extra delay**. It rocks up to 8° front to back while standing, and when
it is then told to drive, the drive wheel runs away (28, for 100 ticks above 25) until the rule stops it (reason 5). Front to back is the weak
axis here too. That is one of the 662 robots with at most 5 ms of extra delay; it is not fixed.

**Read both with care.** All of these robots come from one family of models, fitted to recordings of the original program. What no model here contains: a soft or uneven floor,
play in the gears, a flexing frame, a weak battery.

## Values changed from the specification's starting values

The specification marks them *(default)*: to be tuned in S2 and S3.

| What | Starting value | Built in | Why |
|---|---|---|---|
| Common speed change per burst | 35 | 37.5 for each wheel | 35 turned the body too little on the heavier floor to finish 360° in 120 s |
| Turn rate in a burst | 40 °/s | 45 °/s | the same |
| Drive ramp | at most 24 units a second | 10 | keeps the lean while driving off under 5° (4.5° at most on the nominal plant) |

## Known weaknesses

- **At rest after driving** (CT-9, test M6: reported "not met"): the drive wheel also balances the body, so single ticks above 1 never stop.
  Simulated: about 10 % of the ticks while standing (nominal plant). The recorded robot: 22 %, and never more than 1.3 s in a row within ±1. The test
  asks for every tick. QUESTIONS Q22 proposes a reading that can be measured.
- **A blocked reaction wheel** (M4): in the model a blocked wheel still pushes the body, which a real one cannot. The run still stops in
  time, but the model's stop reason (3) may differ from the robot's (4).
- **Direction of the drive command**: the recordings say a positive command counts the encoder *down*, the hardware chapter says up (HW-5).
  The control law keeps the recordings' sign; the hardware layer turns it with one board value, found by bench test B3 (QUESTIONS Q21).
