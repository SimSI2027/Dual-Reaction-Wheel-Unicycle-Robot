# 3. Control

What the robot must do, and how well. How the control law is built (structure, gains, filters) is the implementer's choice, designed
against the plant model in the data pack ([MODEL.md](../research/data-pack/model/MODEL.md)) and checked against the recordings. Signs
and units are the data pack's; the plant's signs are in its `dyn.py`.

## What the plant teaches

From the data pack and its model; each point shapes a requirement below.

| Fact | Evidence | Consequence |
|---|---|---|
| Sideways the robot falls with a time constant of about 0.12 s (68 1/s²); front to back about 0.14 s (49 1/s²) | plant model | both loops need a crossover well above 8 rad/s |
| Flywheel response lags about 2.5 ticks; drive about 4.5 ticks plus a 15 ms motor lag | plant model | the loops' delay budget is tight: keep sensor-to-output latency under one tick |
| The body sits at its own balance point whatever the zero says; a wrong zero shows up as a steady opposed flywheel speed (about 30 for 0.5°) | data pack, runs s4-03 and s4-04 | estimate the balance point from the flywheels, not from a stored number |
| The balance point moves by about 0.5° between runs and places | data pack, figure 1 | the zero must be estimated while running, and kept |
| The floor holds the body against turning (stick-slip); turning it needs the flywheels to accelerate together, about 45 to 60 units more each second for as long as a spin lasts | data pack, U10 runaway; plant model | a long turn cannot be one spin: it must be bursts |
| After a burst the flywheels can slow down while the floor holds the body (common speed 22 to 5 in 1.5 s, body stayed) | [findings](../devices/unicycle/findings.md), stage 4 | between bursts, bleed the common speed slowly |
| A turn cut by an absolute flywheel limit and a heading held from before it turns the body back at 22 to 28 °/s | data pack, `turns.md`, figure 3 | turn limits must be relative to the turn's start; the held heading must follow the turn |
| A start while the robot is held winds the flywheels up to about 95 in 0.3 to 0.6 s | data pack, `starts.md`, figure 4 | soft start, and a held-start check |

## Modes

| Mode | Motors | Entered by | Left by |
|---|---|---|---|
| Off | off | power-on, a stop by the user | a start that passes the checks → Starting |
| Starting | on, limited ([CT-13](#soft-start)) | a start | the body answers → Running; a stop; a fault → Fault hold |
| Running | on | Starting | a stop → Off; a fault → Fault hold |
| Fault hold | off | a stop by a safety rule | robot still for 2 s → Off |
| Hardware fault | off | clock or angle sensor failure at power-on (not missing storage: owner's decision Q5, 2026-12-14) | power-off only |

- **CT-1** Motors are on only in Starting and Running. Every other mode keeps both enables at their off level and all commands at 0.

## Attitude

- **CT-2** The firmware estimates roll, pitch and heading from raw gyro and accelerometer readings, at 200 Hz or faster, with its own
  filter (for example a complementary or Mahony filter). The angles follow the data pack's conventions: pitch over the full circle
  (±180°), roll within ±90°, upright near roll 3 and pitch 1, lying down as it usually lies near pitch −93 to −99, positive pitch
  leaning forward. Bench test B4 checks these against the data pack.
- **CT-3** Horizontal accelerations from the drive wheel must not pull the estimate: while driving at speed 12 on the model, the angle
  error stays within 0.3°. Static error after 2 s at rest: within 0.1° of the accelerometer's tilt.
- **CT-4** Gyro bias: measured while the robot lies still before a start (at least 1 s), and tracked slowly while running. Heading is the
  integral of the bias-corrected turn rate about the vertical. Drift lying still: at most 2° a minute (bench test B5).
  *(S11)* While running, the heading's bias may move by at most 0.03 °/s from the one found at rest, and by 0.3 °/s more for every degree by which the
  sensor's own thermometer has moved since (at most 3 °/s; a warm sensor drifts). Without a believable temperature the first limit stays alone.

## Balance

- **CT-5** On the nominal plant and on spread plants 1 to 8 of `params.json`, with the model's sensor noise, the robot stands 30 s from
  a start within 1° of its balance point, every time. Spread plants 9 to 14 are the hard end: results are reported, not required.
- **CT-6** On the robot, standing without keys, 1.5 to 7.5 s after the start, median of at least three runs: sideways sway (standard
  deviation of roll) at most 0.12°, front-to-back sway at most 0.30°, shake (front-to-back gyro between 7 and 25 Hz, RMS) at most
  3.5 °/s. These are the stock program's medians in the data pack (`standing.md`); 1.0.0 with its extras on missed the last two.
- **CT-7** Flywheel speeds are part of the control: the opposed speed must not drift. From 10 s after the start, the mean opposed speed
  of a run without keys stays within ±10 (stock median 19, 1.0.0 with its trim 6).
- **CT-8** Output limits: flywheel commands ±3500, changing by at most 800 per tick; drive ±6000, changing by at most 1000 per tick
  *(default)*. Derivative action works on measured rates, never on a change of target (no kick). Every integrator is limited, stops
  integrating while its output is at a limit, and starts from zero at each start. *(S7, approval Q24: now checked for every integrator.
  "At a limit" = the command is at its largest value, in the soft start the share allowed then. The change per tick is not meant, Q25.)*
- *(2.1.0, CD-44, [S30-LOG](../firmware/history/S30-LOG.md) C3)* **Standing calmly, the front-to-back law is softer**: gain 5 times 1.2, gain 6 times 0.9, gain 7 times 0.93, and a gentler way through the belt's slack. The full law is
  back in the same tick at 2° of lean or 20 °/s of tipping, in part below that (the squares added), and is let go over 0.2 s. A turn by angle always has the full law. Both laws keep the same margins (`design_control.py --check`).

## Drive

- **CT-9** Forward and back are wheel-speed targets (12, or 10 in the diagonals; *2.0.3, CD-33: held to 8 by the firmware, question Q58*), reached along a ramp of at most 10 drive units per
  second *(default; owner's decision, 2026-12-15: was 24)*; gaining speed, at most 6 a second, so 2 s to full speed *(owner's decision, 2026-12-16)*. While driving at 12 the pitch stays within 5° of its balance point (stock: up to 4.4°, findings U7). After
  release the wheel is at rest within 3 s with at most two swings of the pitch above 2°. At rest means: the average drive speed
  over any 1 s stays within ±1.5 *(owner's decision Q22, 2026-12-15: was |speed| ≤ 1, which the wheel that also balances the body
  cannot keep in every tick)*.
  *(2.1.0, CD-42, [S30-LOG](../firmware/history/S30-LOG.md) C2; the numbers above hold)* The target follows a plan with limited jerk (20 drive units/s³), and the lean for speeding up and for the tyre's
  resistance is asked for ahead of it. While it rolls the firmware learns the drive motor's strength (0.6 to 1.1 of the model's; the command is divided by it, but raised to 4700 at most, so that SF-5's third clause never counts for it), what the tyre resists, and how much
  rolling turns the body (0 to 11 units/s² a count). It keeps all three until power-off. If the heading strays more than 6° while the wheels steer, the speed asked for falls slowly, by 0.2 of itself a second at most.
- **CT-10** Standing, the wheel's position is held: over a 30 s run without keys the wheel ends within 2000 encoder counts of where it
  started *(default; the distance in metres is open point O5)*. A run-off, the wheel turning one way for more than 3 s without a
  command, is impossible by design: the position hold has a limited authority and the drive speed rule [SF-5](04-safety.md) backs it.

## Heading and turns

- **CT-11 Heading hold.** Without a turn in progress the firmware holds a target heading: the heading at the start, then the heading at
  the end of each turn, taken from where the body really is at that moment. *(S12, owner's decision Q34, 2026-12-16; was "each turn or
  burst")* A burst that only puts the heading right does not move the target, or on a slippery floor its errors add up. Two exceptions: such
  a burst that turns the body by less than 30 % of what it was to (hands or the floor hold it) makes the place where it stands the new target
  *(2.0.1, Q54, decision CD-25: only if the body stayed within those 30 % of where the burst began, either way, until it stood again; a body
  thrown round during the burst is not held, and the target stays)*;
  and what has turned the body further than one burst's angle is brought back by that angle only. Standing 28 s without keys, the heading changes by
  at most 3° (1.0.0: 0 to 7.7°). While holding, the common flywheel speed is brought towards 0 at no more than 10 units a second
  *(default; 2.0.3, CD-31: 15 at the default gain)*, slower if the body starts to slip back (turn rate above 5 °/s against the hold, 12 °/s within a turn by angle *(2.0.3; 2.0.2: 2.5 and 5)*; *S10: was 1, which a warm gyro's drift of up to 1.5 °/s
  alone can show, and then the wheels were never let down*).
  *(2.0.3, CD-32)* **While it drives, and until the wheel has come to rest after it (0.3 to 1.5 s), the reaction wheels steer all the time**: a wheel that rolls turns the body
  (data pack, `results/turning.md`), and the rolling tyre holds little against it. They push against that and towards the heading that is held, up to a wheel speed of 62 *(2.1.1, Q63: was 45, which a drive of 2 s used up)*.
  *(2.1.0, CD-43)* What common speed a turn by angle left in the wheels goes by a quarter a second, and at 15 units/s² when a burst needs the room. Standing, a turning faster than 20 °/s is braked, up to a wheel speed of 62 *(2.1.1; was 45)*.
- **CT-11, 2.5.0 (F9, from flight 2): a course.** *This replaces the hold's bursts and its target that moved.* The heading in the tick the hands let go
  is the run's **course**. A turn by angle moves the course by exactly what it asks, wherever the body then stands; a turn by key, and a turn that is ended
  (command `11`), leave it where the body comes to rest; a curve takes it along; nothing else moves it. Flight 2 showed why: every single turn landed within
  a degree, and after 24 turns that cancel out the robot faced 4, 39 and 22° away, because the law took the heading it happened to have for the right one
  after the catch, after every creep and at every turn that ran out of time. **Standing**, the reaction wheels stay as the last move left them and their
  common speed trims the heading (40 units/s² at most); off the course by more than 2.5° for 0.4 s, calmly, **a soft sweep of the law's own** puts it
  right: **at once, from where the wheels are, when they can pay for it**; else after a wind-up as gentle as a let-down (16 units a second). It has
  done its work when the body is back within those 2.5°, which the trim holds; two sweeps at most, then it waits 3 s, and twice as long after each
  further try that did not arrive (up to 48 s). **A sweep that turned the body by less than a fifth of what was asked did nothing** (hands hold it, or
  a floor that does not let go): no second one follows, the wheels are let down, and it waits. **The trim has 50 units of A + B to work with** since the
  last move, 2° on a floor that lets the body creep; on one that holds the tyre fast a trim moves nothing, and unbounded it wound the wheels on to 44
  each for 2° that stayed (host test). Nobody is told of such a sweep: no event, flag 32 stays clear, and a turn that is asked for takes its
  place at once. Wheels that turn fast the same way are let down while it stands, at 16 units a second, but only when A + B is beyond 95 on the side
  the next drive will wind further, or beyond 30 on the other, and only to 8 inside that: a let-down moves the body by a degree or so, not more (with
  15 and 20 a sweep, a let-down and the next sweep followed each other every 4 s for as long as it stood, in half of the simulated robots). Wheels at
  rest are never wound up for a move that may come (2.4.0 did, and the body crept up to 20° meanwhile). Feature bit 1 off: no trim and no sweep.
  **While the zero is calibrated** (CT-15) there is no trim, no sweep and no step back to its place: a calibration wants a body at rest and wheels
  that keep their speed. Model acceptance M20 (jerked 4 to 7° the same way every 5 s, twelve times, on floors that hold little): every robot stands,
  and 15 s after the last jerk 0 and 3 of 360 are still more than 15° off; on the way 22 and 13 of 360 were (2.0.4's bursts: 2 and 0), because wheels
  that are full on one side must be wound up first, and that takes the body further off before the sweep brings it back. That is the price of a
  heading that comes back to where it was.
- **CT-11 and CT-12, 2.6.0 and 2.6.1 (F10, from the model fitted to flights 1 and 2): a turn begins at once.** *Where this differs from what is above and
  below, this holds.* The fitted tyre ([flights-1-2-fit](../research/data-pack/results/flights-1-2-fit.md)) holds 106 units a second of A + B while
  the drive wheel stands, and the body creeps 0.05 to 0.07° for a unit wound, whatever the speed. So, for **a turn that was asked for** (command `10`,
  either turning law; a sweep of the law's own stays as 2.5.0 made it):
  - **Wheels that can pay for the sweep sweep in the tick the order comes.** Nothing is wound "towards what suits the next drive". What a sweep costs
    is the law's own estimate times what this robot's whole sweeps have cost against it (learned by half each time, 0.6 to 1.4, begun at 0.9).
  - **Wheels that are short go faster before they wind**: the soft sweep may be planned at up to 120 °/s (law 0: 84 to 96 until now), with its two
    ramps longer in the same measure, so the body is pushed no harder than in the slowest one; it is over sooner, and that is what it costs less.
  - **What is still missing is wound as fast as the standing tyre holds**: 85 units a second, on and off within 0.06 s, with 5 % to spare and with
    what the body creeps meanwhile (0.07° a unit) added to the sweep. Not while the drive wheel still rolls faster than 3 counts a tick (a rolling
    tyre holds nothing): it waits for that, 1.5 s at most.
  - **The gyro watches every wind-up and let-down.** The body's rate with the push, smoothed, eases the speed: full up to 8 °/s (a tyre that holds
    lets it creep at 6), down to 15 % at 24 °/s and beyond (it slides). What share of the speed a floor allowed is kept for that floor, by half each
    time, and tried 15 % faster the next time, between 16 and 85 units a second. **A floor on which the tyre really slips is wound on more gently
    by itself.**
  - **After its sweep the turn lets its wheels down to 50 of A + B, at once and as fast** (if that is at least 8 to let down). The sweep is planned
    beyond by what the let-down takes the body back (the learned creep, 0.07° a unit at first, 4° at most), and the let-down is aimed while it runs:
    it stops where the body is on its course, or half a degree short. The turn is over when the body is within 0.8° by the gyro; if not, the last
    degrees are trimmed with the wheels' common speed as in 2.5.0. No burst in a turn that was asked for.
  **Standing** (CT-11): the trim speeds the wheels up no further than 30 of A + B, either way (2.5.0: on one side; on the other it took them to where
  the let-down began, the two took turns, and the law's own sweep did not come). Standing wheels are let down only beyond 75 of A + B, either way, to
  67 (2.5.0: towards what suits the next drive, 30 units and 2° after every turn to one side). A trim that begins a degree off the course was tried
  and is not in it.
  **A dash** (drive laws 1 to 3) makes its wheels ready when it is asked for, while the wheel still stands (rocking up to 3 counts a tick counts as
  standing), **at 35 units a second at most, on and off within 0.2 s** (2.6.1; 2.6.0 did it as fast as a turn winds, 85 in 0.06 s, and the body
  twisted at 100 to 120 °/s² for that second: a drive's beginning was rougher than 2.5.0's): from more than 10 of A + B on the side rolling will wind them further down to 10 on the other side, and from
  more than 55 on the other side up to 40. The side is the flights' (forward winds A + B up) until the run has learned its own. Steering holds
  against a rolling wheel up to a wheel speed of **66** (62 until now), so a dash ends for spent wheels 4 units later.
  Simulated on the fitted model, 48 robots, flight 3's four runs in the owner's room, 2.6.1 ([F10-LOG](../firmware/history/F10-LOG.md), part 4): the wait
  before a turn moves is 0.21, 1.10, 0.68 and 1.35 s by run (2.5.0: 1.06, 2.18, 2.32, 2.95); 30 of 432 dashes end early for spent wheels (93); 192 of
  192 runs whole (187); a soft quarter turn goes 4.6° beyond and comes back (1.3°); a dash waits 0.72, 0.55 and 0.75 s before it rolls (0.55, 0.53,
  0.54).
- **CT-11 and CT-12, 2.7.0 (F11, from flight 3): the wheels' room before a turn.** *Where this differs from what is above, this holds.* Flight 3
  ([log](../firmware/history/FLIGHT-3-LOG.md), [F11-LOG](../firmware/history/F11-LOG.md)): a quarter turn was one clean movement in 29 of 31 with the wheels
  fresh and in 4 of 22 after a drive or as the second the same way; a sweep costs 117 units of A + B (brisk) or about 150 (soft), and the turn stopped
  using its wheels at 66 each. **Turning law 0 (soft) turns as 2.6.1 does**: what follows is for the turning laws 1 to 3 and a turn that was asked for.
  *More room*: a wheel is wound up to 70 (A + B 140; 62), a sweep is planned so that no wheel passes 76 (70) and pushes no harder from 80 (76); the
  stops of 04-safety stay where they are (90 for 1 s; from 2.9.2 on all of this is 20 higher, CT-30). *Less left behind*: after the turn the wheels are let down to 20 of A + B (50), for up to 3 s
  (2), and the body may be left 1.5° short of its course for it (0.5); within 2.5° of its course the turn has ended. *Only while the wheel stands*: the
  quick wind-up and let-down go at full rate only while the drive wheel, smoothed over a quarter of a second, rolls slower than 0.4 counts a tick, and
  at a tenth of it from 1.0 on (flight 3: the body crept 0.04° for a unit wound with the wheel below 1 count a tick, 0.09 up to 2.5 and 0.21 up to
  5). *The wait for wheels that are apart*: a turn waits for A and B to come together only if the planned sweep would take one of them past 82, and
  for 1 s at most (2.6.1: whenever they were more than 13 apart, for up to 3 s: the wait of every second turn after a drive). *A turn goes the way
  round it was asked, a half turn too* (F11 tried "the way its wheels can pay for" and took it out: with a gyro whose scale is 1.5 % off, laps that
  then turned the same way round every time stood 21° off after six laps in 1 simulated run in 10; asked left and right in turn, within 4°). **A direction of the joystick ends a turn that was asked for, also while the drive it asks for still waits** (see below).
  **No drive begins until it faces its course** *(the owner's order, 2026-12-25; driving laws 1 to 3)*: a direction that is asked for while the body
  is more than 2° off its course waits, for 2.5 s at most, with the stick taken as released; meanwhile the law's own sweep is made from 1.6° off after
  0.15 s of calm (otherwise from 3° after 0.5 s). In flight 3 the drives that began within 2° with fresh wheels went 2.0° off at most in the middle
  (worst 5.1), those that began further off 7.0° (18.8), those that began with spent wheels 6.7° (20.8).
- **CT-12 Turns.** *(2.1.0, CD-41, [S30-LOG](../firmware/history/S30-LOG.md) C1)* **A turn by angle is one sweep, or the fewest equal ones the wheels can pay for.** First both wheels are run up slowly the other way
  while the tyre holds (at most 124 of common speed, 62 each, less what the balance needs apart, and they make way when it needs more); then one S-shaped sweep takes them through zero to the other side: 0.24 s up to 120 to 132 °/s, 0.36 s down (0.28 until 2.8.0),
  a small one quicker; then they are let down gently, to where the heading comes right; if the body comes back 1° past that and still moves, the let-down ends there. In every phase: near 76 *(2.1.1, [F5-LOG](../firmware/history/F5-LOG.md); was 70)* no wheel is driven further, to
  either side, and beyond it the pair makes way for the balance; and turning faster than 30 °/s that no sweep asked for is braked. No more than 132 °/s is asked for; about 145 is seen, 151 at most in simulation (over 20 ms: 149, 155 at most). Passing 150 is no fault in itself: [SF-8](04-safety.md) looks at the step from one reading to the next, so what counts is a body stopped dead from there (Q64).
  A sweep stops in time for no wheel to pass 70 *(2.1.1; was 64)*, and from 76 on a wheel is not pushed further *(was 70)*. **After a sweep that stopped short, the next wind-up goes the way the turn goes** *(2.1.1: 2.1.0 took the way from where the body stood in that tick, and one wind-up in six went backwards)*. What the floor takes, what the body creeps and what a stop costs are learned while it turns and kept until power-off. The last degrees: a slow change of the common speed
  (at most 30 a wheel), or on a floor where that moves nothing a burst like the hold's. Arrival, time limits, what ends a turn and what is reported are unchanged.
  **The spin keys, the diagonals and the heading hold keep the bursts that follow here.** *(2.0.3, CD-31: a burst is 25° at 90 °/s, or 70 of common speed; between the bursts of a turn by angle the wheels are let down four times as fast as gain 12 says, to a
  common speed of 7 to 8 each on the side the next burst starts from, not to 0; the last burst goes past the target by what the body came back after earlier ones, learned for each direction. Within 1° by the
  gyro's heading (0.3° for a turn of more than 135°, until 2.1.0 0.6°: the gyro's error grows with the angle turned, S25, S30), or within 2° once half of the time limit is over, the turn has arrived. What follows is the rule as it was up to 2.0.2; where the two differ, these numbers hold.)* A burst advances the target heading at up to 45 °/s *(default; was 40)* and ends when the body has turned 15°
  *(default)* or when the common flywheel speed has changed by 50 *(2.0.1, F3-LOG CD-22; was 37.5, before that 35: owner's
  decision, 2026-12-15)* since the burst began, or when a flywheel reaches 76 *(2.1.1; was 70)*, whichever comes first. The limit
  is relative to the burst's own start, never an absolute speed. Then the firmware holds the reached heading and bleeds the common speed
  until it is within ±5, or for 3 s at most, before the next burst. *(2.0.2, Q41, the owner's approval of 2026-12-21, CD-27)* Between the bursts
  of a turn by angle the let-down is 1.8 times CT-11's: 18 units a second at the default. After the last one, and with the keys, CT-11's holds.
  - Spin keys and the turning part of the diagonals: bursts in that direction while the key is held (and the drive target meanwhile).
  - **Turn by angle** (command `10`): bursts until the heading is within 2° of the target, at most ±360° per command; time limit
    10 s + 0.4 s per degree *(2.0.1, F3-LOG CD-24; was 0.3)*. *(2.0.2)* It is counted from the heading that was held, if the body is within 3° of
    it, so four quarter turns are a full one. A direction, a stop, a fault or command `11` ends it where the body is.
  - After a burst ends, the body turns back by at most 2° in the next 2 s (1.0.0: 3 to 10° back, data pack `turns.md`).
  - A 360° turn completes on the robot within its time limit (154 s), ends within 10° of the target by the gyro, and no flywheel goes above 80
    *(2.0.1, F3-LOG CD-22 and CD-24; was 120 s and 60. Simulated: 68 s on the recorded floor, 122 to 129 s on one that holds twice as much; 2.0.2: 60 and 72 to 76 s)*.
  - *(2.0.1)* While the flywheels are let down after a burst both turn the same way, and every correction of the balance then speeds the pair up.
    So there a motor is reversed for as little as 20 units/s² of common speed that would otherwise go missing; standing, for 150.

## Laws to choose from, curves, a wall

*(F7, 2026-12-23; from version 2.3.0. The owner's order: move like it means it, and carry several clearly different laws aboard so that one run compares
them on the real robot. What each is for, and what is predicted of it, is in [CONTROL.md](../firmware/CONTROL.md) and [FLIGHT-1.md](../firmware/history/FLIGHT-1.md).)*

- **CT-22 The laws aboard.** Command `63` chooses one of four turning laws and one of four driving laws (PR-23): in RAM, 0 and 0 after power-on, and only
  while the robot stands between two moves (no turn, no drive plan, not rolling for a turn, not at a wall) or with the motors off. *(Until 2.3.0:)* Law 0 of each is
  2.2.0's, tick for tick: a robot that is never told otherwise moves as 2.2.0 does.
  - **2.4.0 (F8, from flight 1): the kept turn is the standard.** On the robot it landed a quarter turn in 1.2 s, 1.3° beyond, in one movement, 6 times of 6;
    the three that let their wheels down went 6 to 12° beyond. So every turning law keeps its wheels now, and the four differ in two things only: *0, kept*, as flown;
    *1, kept on a rolling tyre* (the drive wheel rolls slowly during the sweep, as the old law 2 did); *2, kept and soft* (the sweep at 84 to 96 °/s in place of the
    fastest the floor gives, its ramps 1.4 times as long); *3, both*. The driving laws: *0, the walk*; *1, the dash* (the run that holds its line, at its top speed in
    1.5 s instead of 2.7 s; it replaces the stride, which was slower and no straighter); *2* and *3*, the two runs as they were. After power-on: the kept turn and the walk.
    What follows describes 2.3.0's four.
  - **2.5.0 (F9, from flight 2): the soft turn is the standard.** *Turning 0, soft*: the wheels are wound up the other way first, slowly enough for the
    floor to hold the body, then one sweep at 84 to 96 °/s with ramps 1.4 times as long; the wheels stay as it left them. *1, brisk*: the fastest sweep the
    floor gives. *2 and 3 are the same as 1*: the turn on a rolling tyre is gone (flight 2: it turned no better and moved the robot off its place). Soft
    takes 1.4 to 3 s longer than 2.4.0's, which wound its wheels up beforehand while it stood, and paid for that with its heading. The driving laws are
    2.4.0's. **A drive steers as its wheel rolls**: a tyre that stands holds the body, and what the reaction wheels are given then only winds them up, so
    the steering has a fifth of its strength at rest and all of it from 3.5 counts a tick. What rolling does to A + B is learned on the side both flights
    showed (forward winds them up) and from no more than 3° of error at a time. A dash or a run **ends by itself when a wheel is at its limit and the
    heading still asks more of it for 0.1 s**, whichever way this robot's rolling winds them (flag 4096, note 5).
  - *Turning 0, wound up*: CT-12 as it is. *1, at once*: no wind-up when the reaction wheels can pay for the sweep from where they are; only what is
    missing is wound up. It begins with what the flight of 2026-12-23 taught about grip and creep, not with the model's. *2, rolling*: as 1, and the
    drive wheel rolls slowly the way that helps during the first sweep (a rolling tyre holds the floor less), then goes back to where it stood; the
    turn is over when it is back. *3, kept*: as 1, but the sweep ends where the body is to stand and **the reaction wheels stay as the sweep left
    them** (up to 116 of A + B): nothing is let down, so nothing takes the body back, and their speed holds the heading by a trim, without bursts,
    until it is off by 4°. The next move uses them: a turn back, or a drive that rolling winds the other way. (Simulation: a let-down takes the body
    back 7 to 10° however slowly it is made; laws 0 to 2 pay that before or after the sweep.) With every law but 0 the wind-up is planned so that
    the sweep's own plan finds one sweep enough.
  - *Driving 0, walk*: CT-9 as it is, 8 counts a tick. *1, stride*: 16, and it slows when the heading strays, as the walk does. *2, run that holds its
    line*: 21.5 planned (0.3 m/s); the reaction wheels are wound the other way while it stands before. **Stride and run end by themselves, smoothly,
    on their line, when the reaction wheels are used up** (flag 4096, note 5): rolling on would wind them further, and a stride that began with
    them used up spun round in the simulation. *3, run that keeps its speed*: the same speed, never slower; it winds its wheels to 50 only, then
    lets the heading go, leans into the curve it then drives, and says so (note 4).
  - With a driving law other than 0: a wheel faster than 22.5 counts a tick takes twice what it is beyond off the plan; **a drive that finds its
    reaction wheels above 40 the way rolling will wind them further lets them down first**, standing, for 3 s at most, and the drive wheel waits;
    and while a wheel is within 6 of the most a drive winds it to, a motor is reversed for 5 units/s² of A + B (else from 30): the balance sideways
    speeds a pair up that turns the same way, by 40 units/s² at 0.3 m/s.
  - With a driving law other than 0: the reaction wheels' share of a rolling wheel's twist may have either sign (the flight showed the other sign
    than the cable-bound bench: A + B rises by about 150 units a metre forward) and is learned slowly, only above 4 counts a tick; and **a diagonal
    of the joystick is a curve**: the heading that is held moves at 20 to 30 °/s while the wheel rolls, in place of CT-12's bursts.
  - The safety rules know nothing of laws: SF-1 to SF-14 judge every law alike. No law plans above 21.5 counts a tick, because SF-5 ends a run at 25 for half a second *(3.0.0: the dash and the runs plan 25, 0.33 m/s, and SF-5 ends a run at 38)*.
- **CT-23 A wall.** *(Driving laws 1 to 3.)* While it drives, the firmware takes one of two signs as a wall: a **jolt** (the wheel slower than asked,
  and for 16 ticks either the drive command above 800 more than rolling needs or the body pitching faster than 25 °/s; until 2.9.4: 8 ticks and
  500, which on the tight belt took a wheel that sticks for a moment as it sets out for a wall: 3.0.0, F19), or a **slowing** (the wheel
  more than 600 counts behind its plan, counted with a leak of 1 s, and for 0.1 s below 0.6 of the speed it had; a wheel that never reached 5
  counts a tick in this drive sticks at its start and is no wall until it is 2000 counts behind). Then the plan lets go at the wheel's
  own speed, the robot rolls back 0.15 m at 6 counts a tick and stands. Flag 4096 and the notes 2 and 3 tell it; the joystick is not obeyed until it
  was released once. Roaming (drive, feel, turn, drive on) is the app's, made of the commands it has.
  *(2.5.0, F9, from flight 2's two walls and its carpet's edge.)* **The touch itself is felt.** At 0.24 and 0.31 m/s the body tipped 1 to 2.6° within
  20 ms, and 30 ms after the touch the motor, stopped by its belt, threw the body back at 150 to 200 °/s; the wheel's speed fell only after that, so the
  two signs above came too late and both runs ended (reason 1 after 0.15 s). A third sign is first now: **what the wheel and gravity do not explain of
  the pitch rate's change over 4 ticks is 45 °/s or more for 2 ticks, while the wheel really rolls** (free driving: 5 to 12, 35 at most in all of flight
  2; its walls 84 to 202; the carpet's edge 52). Then the plan lets go at once and goes with the wheel; the push towards the wall is held to 750 PWM
  until the robot has rolled 2 cm back, unless the body leans more than 3.5° towards the wall (then no wall holds it, and it gets what it needs); the
  catch is held to 2000 PWM (with all the motor has the body swung past upright and the wheel was at the wall again); the belt's slack is not taken up
  gently for 0.3 s. It rolls back 0.15 m, stands, and is not driven that way until the stick was released. **A turn that is asked for meanwhile waits
  until it stands** (it would roll back the way it then faces; simulated: a robot turned at the wall and stood there for the rest of its run); a retreat
  that has not got there after 4 s ends where it is. *The gentle answer is for a wall that was felt as one*: a jolt, the motor's effort, or a wheel that
  stands. A wheel that was merely behind its plan (a rise in the floor, a carpet) gets 2.4.0's answer, the plan going on from the wheel's own speed with
  all the motor has: held back like at a wall, 1 simulated robot of 192 fell forward on the open floor. A dash or a run ends for spent wheels only while
  the stick is held (released, the rule set and cleared itself in every tick of the roll-out, a note each). No wall is felt during a step back to its place: with a sensor 10 ms late the pitch is
  restless, a jolt was taken for a touch there, and the gentle answer to a wall that was not there let 1 simulated robot of 99 fall (`delay_proof.py`).
  **Where a wall is likely it walks**: more
  than 0.7 m from home on the way out the top speed falls, from 1.0 m on it is a walk; and within 0.5 m of a place where it was touched before (it keeps
  the last four), driving towards it, a walk as well. The way back is free.
  *(2.7.0, F11.)* **In a drive by distance, no wall is told by a wheel behind a plan that itself slows down** by more than 2 counts a tick each
  second against the way it rolls: at the end of such a drive a wheel that had run ahead of its plan slowed first, was 677 counts "behind", and the
  gentle answer to a wall that was not there let 1 simulated robot of 12 fall. (Only there: a stick's drive that slows to a walk before a soft wall
  must still feel it by the wheel that stays behind; with the rule in every drive 8 of 24 simulated robots pushed on at a cushion until their
  reaction wheels were spent.) **A touch from the side** *(the owner's order, 2026-12-25: "a touch from the side, or while
  turning, is felt as a wall too: let go, move away, go on")*. *In a drive*: once the heading was within 4° of what the steering asks, a heading more
  than 8° off it for 0.25 s, with no curve asked, the reaction wheels not spent and the fastest under 50, is something that pushes the body round: the
  plan lets go as at a wall, the robot rolls back 0.15 m, and the heading it has is its course. *In a sweep*: the body 15° behind its plan, turning
  at less than 0.3 of what the plan turns at (40 °/s or more), with the fastest wheel under 74, for 40 ms: the sweep lets go, the body turns 4° back,
  and that is its course; the turn is over. Note 10 tells either. On the way home the next try turns the other way round. **Not proven**: there is no
  flown touch from the side that was recorded as one, and in the flown data a heading that jolts (up to 58 °/s in free drives) is no sign of one;
  the model's contact is a guess, and with it a touch ends most runs before either rule can answer ([F11-LOG](../firmware/history/F11-LOG.md)). In the open
  room neither rule was told once in 60 simulated runs.
- **CT-24 Home.** *(2.5.0, F9; the owner's order.)* The tick the hands let go, the robot is at home: that place and that direction are kept for the
  whole run. The direction is the one it had a second before the release was noticed, while the hands held it calm (the release is seen 0.5 to 2.6 s
  after it happened, and the body has turned by up to 5° by then). Its place is counted from the drive wheel and the heading: `x` ahead as home faces,
  `y` to the left. **It cannot step sideways**, so it keeps its place in three ways. *A step back*: standing with nothing asked for half a second, and for half a
  second on end more than 2 cm from where its plan has it along the way it faces (the wheel rocks a centimetre as it balances: a rock past the line is
  no reason), it rolls there at 5 cm/s at most (6 s at most; then something holds it and this is its place). No wall is felt in such a step (CT-23). *Its line*: in a drive the heading aims up to 8° beside the course, back onto the line it left (6° for 5 cm). *Come home* (command `64`,
  PR-24): the shorter turn that points its front **or its back** home (it may back home), a drive there at 0.21 m/s at most that slows towards its end,
  and the turn to home's direction; nearer than 4 cm no drive is made. It lets its reaction wheels down before the drive if they are on the wrong side,
  sets out again up to 5 times when they were spent on the way, and after 60 s, or 5 tries, faces as at home where it is. Note 8 ends it either way and
  says how far it is. A touch at a wall on the way is answered as any touch.
  **How good it is** *(simulated, 24 robots that roam on an open floor, then come home; truth against what the robot says)*: after 50 s it stands 2 cm
  from home (9 in 10 within 4, worst 5) and faces 5° off (9 in 10 within 9, worst 11) while it says 3 at most; after 170 s 3 cm (worst 7) and 3°
  (9 in 10 within 9, worst 18); after 290 s 3 cm (9 in 10 within 4, worst 5) and 6° (9 in 10 within 12, worst 19). After 3 minutes and more about 1
  robot in 7 says it gave up on the way; nearly all of those stand within 12 cm of home, 1 in 72 far out (1.5 m). The direction's error is the gyro's, which the firmware cannot see (0.02 to 0.03 °/s of bias unseen is 6 to 9° in five
  minutes); its place's error is mostly that direction times the way driven. Only the floor says how it is: the tape it started on, and one word
  from the owner at each run's end, "on" or "off".
  *(2.7.0, F11, from flight 3's run that began "come home" 11 cm from home and drove to 1.37 m.)* **Come home stops at home.** That run stood leaning
  +0.3° before the order and −2.2° after it: the balance point had moved, the pitch trim (limit 1.5°, 0.045 a second) was 2° behind when the drive
  began, the wheel ran at 14 counts a tick for a plan of 8 and went past home, and the way home gave up after one touch. Now, **on the way home and in
  a drive by distance**: the trim may be 3.5° (afterwards the limit comes back to 1.5° at the trim's own rate); while the plan stands, a hold on its
  place that stays used the same way by more than 90 counts (smoothed over a second) lets the trim learn faster, by 1/15 more for each count, up to
  1.2 a second; a plan that has come down stands after 0.5 s at the latest, though the wheel still rolls. Home that is **passed** (the place abeam
  or behind, more than 10 cm away) or **missed** (1500 counts beyond where it set out for) is one more try, not the end; so is **a touch on the way**
  (wall or side): it sets out again from where it stands, **twice at most after touches** and up to 5 tries in all, after a touch from the side
  with the turn the other way round. (Twice: what stood in the way twice stands there a third time; simulated, five tries of 15 s each at a carpet's
  ridge outlasted the app's 75 s for a pattern's step, and the run was given up.)
  Acceptance test M22: 18 robots whose balance point moves by ±1.5 and ±2.5° as they set out: 17 stay within 0.5 m all the way and say "home" within
  0.15 m (2.6.1: none; 0.4 to 5.6 m). *(F14: judged as a rate over three sets of noise, 54 runs, and passed if not worse than 2.9.0, which misses 5 and is
  once further than 1 m, by more than two standard deviations: one set of 18 was chance, and 2.9.0 itself failed it on three of four other sets.)*
- **CT-25 A drive by distance.** *(2.7.0, F11; the owner's order: "if a run needs a new order (drive by distance), add it"; command `65`, PR-25.)*
  The firmware holds the stick forward or back itself, along its course, **steering back onto its line as in any drive** (CT-24: 6° for 5 cm
  beside it, 8° at most; simulated, flight 4's laps: 0.9 cm from its line after six laps, worst 2, where a drive that only held its heading was
  1.6 cm off, worst 11), at the chosen driving law's speed, until the
  wheel has rolled the ordered way less what the stop needs (the plan's speed falls with the way that is left: at most what 13 counts a tick each
  second brakes in it), then releases and stands; a rest of less than 100 counts is left to the step back to its place. **The way that is left is
  counted less what the wheel rolls in 0.8 s at the speed it has**: the wheel follows a plan that slows down that much late (simulated without it:
  every drive ended 13 cm beyond, 1 in 10 more than 22; with it 1.3 cm, 1 in 10 more than 3). At its end the plan's place is where the order said,
  so that what the wheel is beyond or short is taken out by the step back or by the next leg. It first faces its course within 2° (above). **It sets out
  with wheels that have room**: with more than 55 of A + B either way it first lets them down to 30, standing, for 4 s at most (a half turn leaves
  60 to 90 in them, and a drive that began so was cut short within two seconds; simulated, flight 4's two lap runs and its wall run with and without
  a gyro 1.5 % off: 143 of 144 runs whole with the let-down and 139 without, the worst last lap 0.4 m from its start and 1.6 m). When its
  reaction wheels are spent on the way it stands, lets them down to 30 likewise and goes on, up to 4 times; after that, or after 30 s in all, it ends where it is,
  without a note. A wall ends it (CT-23). Note 9 tells how far the wheel rolled and how far beside its line it stands.
- **CT-26 The sensor's misfit is learnt.** *(2.8.0, F12; both parts and the form from 2.9.0, F13; from flights 1 to 3, data pack `results/restless.md`
  and `results/upright.md`.)* The accelerometer's upright and the gyro's axes do not fit as `board_config.h` says (2.0.3 corrects the misfit that bench
  day 6 measured). The filter (CT-2) keeps a direction in the room, so the error **goes round in the body with every turn**: with e the small fixed
  angle by which the two uprights differ, a turn by ψ changes what is believed by (R(ψ) − 1) e, fading with the accelerometer's pull. After a quarter
  turn the pitch's part is in the roll and the roll's part in the pitch, with the turn's sign, and each angle has lost its own part whichever way the
  turn went; after a half turn each is off by twice its own part. On the three flight days this was one error (0.7° front to back; sideways 0 to
  0.4°); the reaction wheels ran apart on it and the drive wheel left its place by 3 to 5 cm. The filter therefore **learns both parts while it
  runs, from the roll alone** (the drive wheel does not push that way). It keeps, by its own equation (the turn rate about z, the two pulls), what the
  turns so far leave in the roll and in the pitch for a unit of each part that is still missing. While a unit would leave more than 0.3 of itself in
  the roll, the turn rate is under 15°/s, the accelerometer is believed and the drive wheel is slower than 12 counts a tick, the roll that the
  accelerometer says is wrong is summed against those two; after 0.8 s of such calm, or when the next sweep begins after at least 0.4 s of it (less
  is kept), one least-squares step is taken: eight tenths of what the calm says is missing, weighed against all that was heard before (each calm
  counts nine tenths at the next), at most 0.8 % of a turn (0.46°) a step and 3 % in all on top of the board file. **A turn tells one mix of the
  two parts and a turn the other way, or of another size, another: after two turns both are known.** What is still in the angles of a part that was
  learnt since is counted as mended. As in 2.0.3 the gyro is turned to fit: the angles stay the accelerometer's, so the stored balance point holds
  and a learnt step moves no angle and no balance point; only the next turn leaves less. Learnt from nothing at each power-on, kept from run to run.
  Note 11 tells both parts. Acceptance M23.
- **CT-27 A sweep costs what it cost on the robot.** *(2.9.0, F13; data pack `results/sweep-cost.md`.)* On flight 3 a brisk quarter sweep cost the wheels
  77 of A + B (65 to 87), where the law's own tyre says 117. So, under the turning laws 1 to 3: the cost a sweep is planned with begins at 0.7 of the
  tyre's (0.9 until 2.8.0; every whole sweep still corrects it, CT-21) and is taken as it is, without the 1.05 for safety; a wind-up begins at 50 units/s
  (85 until 2.8.0), because the body goes the wrong way with a faster one; after the turn the wheels are let down to 10 of A + B (20); and the sweep
  stops in 0.36 s (0.28), which ends it 5° beyond its aim less often. **A to and fro of the drive wheel under the sweep was built and taken out**: the
  body cannot get the wheel up to the speed at which the tyre lets go more easily (2.5 to 5 counts a tick) and back within a sweep's 0.8 s.
- **CT-28 The pitch trim begins where the robot is held still, not where it passes.** *(2.9.0, F13; data pack `results/hands.md`.)* Since 2.4.0 a
  start is taken while the hands still raise the robot: in flights 1 to 3 at 25 °/s, 1.1° before upright. That angle is no balance point. So the trim a
  run begins with (the angle from the zero, at most 1°) is taken in full only from a body that is held still (tipping front to back no faster than 5 °/s), less the faster it tips, and
  none of it from 15 °/s on. A trim that began with the passing angle sent the drive wheel 7 cm to and fro after the hands.

- **CT-29 A crossing of the belt's slack that goes to and fro comes on gently.** *(2.9.1, F14; `docs/firmware/history/F14-LOG.md`, part 2.)* The crossing of
  the slack (CT-13) is commanded with 528 PWM and more whatever the law asked for, and that command comes on at the belt setting's pace (H, 380 PWM a
  tick): at once. The body feels the motor start, tips the other way, the law asks the other way 6 to 10 ticks later, and the motor is sent back as
  hard: the to and fro at 11 to 16 Hz of flights 1 to 4 (16 % of flight 4's seconds). The law counts its crossings to and fro, each forgotten with a
  time constant of 0.5 s; above six, and for 3 s after, the crossing's command rises by 120 PWM a tick, never faster than H. Not within 20 s of a
  wall that was felt (flag 4096): there the hard crossing catches the body. Simulated on robots no choice was made on (4,320 flights): 11.0 % of
  the seconds shook, now 2.2 %; 82 quarter turns in a hundred are clean where 85 were.
- **CT-30 Turns and drives use the wheels' higher stops.** *(2.9.2, F16; `docs/firmware/history/F16-LOG.md`; data pack `results/wheels-high.md`.)* The
  reaction wheels' stops are 20 higher (SF-3: 110 for 1 s, 120 for 0.5 s, 130 at once). *Where this differs from CT-11, CT-12 and CT-27, this
  holds*, under the turning laws 1 to 3: a wheel is wound up to 90 (A + B 180; 70), a sweep is planned so that no wheel passes 96 (76) and pushes no
  harder from 100 (80), a turn that keeps its wheels may leave 78 in each (58), and standing wheels are let down beyond 115 of A + B (75). Under the
  driving laws 1 to 3: a drive steers with a wheel up to 76 (66) and lets it down to 60 (50); a drive by distance sets out, and goes on after spent
  wheels, with up to 75 of A + B (55), and is ready again at 50 (30): half of the room, because with all of it the laps were a tenth faster and
  twice as many ended in a fall at the wall at their far end. The marks from which a dash makes its wheels ready are **not** higher: with
  them the way home missed home more often when the balance point moved as it set out (test M22). **The balance keeps its reserve**: it asks a
  wheel for less from 100 on and for nothing more at 115 (80 and 95), so between where a sweep stops (96) and the first stop (110 for 1 s) the
  balance has what it had. **A standing quarter turn costs 96** of A + B (flight 4), not the 77 of flight 3: the cost a sweep is planned with
  begins at 0.87 of the tyre's (0.7), and is learnt for each direction by itself; a sweep of 20° or less leaves what the law knows of the floor's
  grip as it was. A let-down after a sweep slows for a rolling drive wheel over 2.0 counts a tick (0.6, which let it crawl at 15 units/s while the
  wheel rocked after the sweep); a wind-up before one as it did. What the motors still give between 80 and 130 is not flown (78 ticks above 80,
  none above 113): the campaign is run once with motors 15 % weaker there, and once 40 %. Simulated on robots no choice was made on (2,640
  flights a version): 89 quarter turns in a hundred are clean where 77 were, and both wheels are full at some moment in 7 % of the runs where 46 were.
- **CT-31 A half turn goes round the way its wheels can pay for.** *(2.9.2, F16.)* A half turn costs 175 to 190 of A + B, and the wheels hold
  about 190 either way: asked the way they are already wound, it first wound them over, for 1 to 3 s, with the body going 4° and more the wrong
  way. Under the turning laws 1 to 3 a turn by 180° (either sign) may be made the other way round. The law counts what the turns it was asked for
  have added up to since the run began: when that is beyond a quarter turn, the half turn goes the way that brings it back; when it is not, it
  goes the other way round if A + B is more than 10 on that way's side and the sum grows no larger for it. So the body is never further than half a turn from where the asked turns
  would have it, and a gyro's scale error cannot add up over the laps (2.7.0 had the free choice and lost it for that: 21° after six laps).
  After such a half turn the wheels keep 80 of A + B on the side the next one pays from. The flag "turning" (2048) is up as for any turn, and the
  heading ends at the same place either way; "come home" turns the short way as before. Turns by 15, 45, 90 and 360° go the way they were asked.
  Simulated: 92 half turns in a hundred are done within 3 s, to either side, where 56 and 38 were; 42 in a hundred go the other way round.
- **CT-32 The pitch trim begins behind after a raise, and learns from the wheel at first.** *(2.9.2, F16; data pack `results/catch-apart.md`.)*
  In the 23 starts of flights 2 to 4 the robot balances, 2 to 3.5 s after the motors came on, with its pitch reading 0.7 to 0.9° behind where it
  reads a minute later (21 of 23), the more the faster it was raised (0.027° for every °/s), and from 7 s on as later; why is not known. The
  trim began at the hand's angle or at none (CT-28) and learnt the rest with the wheel: 5.5 cm forward in 2 s, and back. So the trim a run
  begins with is CT-28's **less 0.027° for every °/s at which the body comes up** as the run begins (1.2° at most, either way), and for the first
  3 s of the run, while it stands and does not turn, the trim takes a rolling wheel as 0.27° of lean per count a tick (0.09 later): it learns
  three times as fast from the way the wheel rolls. Fitted to those 23 starts and not flown. Simulated, with a start like the flown ones: the
  wheel rolls 3.4 cm where it rolled 5.2.
- **CT-33 The gyro's scale is told, to the left and to the right apart.** *(2.9.3, F17; command `66`, PR-26.)* The datasheet allows the gyro's
  scale 3 %, and nothing aboard can see it: a half turn then ends up to 5° off by the truth and on course by the robot's own count, and a lap out
  and back whose half turns go the same way round each time ends 4 to 8 cm beside its line, lap after lap to the same side (flight 5; simulated with
  the scale off by up to 3 %: 22 cm beside the line after six laps, 40 in one run in ten). The rate about the vertical is multiplied by 1 + the
  scale told for its sign before it is added to the heading and given to the turning law. Nothing else uses it. Not told, it is 1.
- **CT-34 The way round by the wheels only with a calibrated gyro.** *(2.9.3, F17; changes CT-31.)* When the asked turns have added up to no more
  than a quarter turn, a half turn goes the other way round for its wheels' sake only if the gyro's scale was told since power-on. Without it, it
  goes the way it was asked: an app that asks left and right in turn then lays the legs back askew to either side in turn, and the error cancels
  (flight 4 flew so). From half a turn on it goes back, as in CT-31, either way.
- **CT-35 Every move leaves the wheels ready for the next.** *(2.9.3, F17.)* What a sweep costs the wheels must come off them again on a standing
  tyre, and the body creeps for every unit of it (0.035° a unit on a still wheel, 0.09 on one that rocks): that is where a turn's wait, a drive's
  wait and the degrees off course all come from. Under the laws 1 to 3: (a) **a half turn** lets its wheels down, inside the turn, to 10 of A + B on
  the side a drive forward winds them further and to 50 on the other; (b) **what the let-down after a sweep cannot take** while the body comes back
  from at most 8° beyond (4.5 until 2.9.2) is wound up before the turn's first sweep, so that no turn ends with it still in the wheels: before a
  half turn all of it, because a drive follows and would wait for the rest; before any other turn only as much as turns the body 1° the wrong way
  first, because a body that swings back 2 to 4° before it turns is a second movement to the eye (simulated, 2,560 quarter turns: one movement in
  66 of 100 without that limit, in 94 with it, as exact and with as little left in the wheels); (c) **a drive by
  distance** sets out with up to 25 on the winding side and 70 on the other, lets more than that down at 50 units a second (16 until 2.9.2) while
  the drive wheel stands, and then sets out without waiting to face its course if it is less than 8° off: it steers there as it rolls; the rule by
  which a held stick makes the wheels ready (2.6.0) is not asked for it.
  **Changed in 2.9.4 (F18)**: with a gyro that is right, (a) and (b) made turns rougher and hardly more exact. (a) A half turn lets its wheels down
  only to what the drive after it sets out with: 55 of A + B on the winding side, 75 on the other; and further, down to 10, only while the body still
  stands beyond its course. It is planned at most 3° beyond and may be left 0.8° short. (b) is gone: nothing is wound up before a sweep that the
  wheels can pay for as they stand, and a sweep is planned at most 4.5° beyond, as in 2.9.2. (c) A drive by distance sets out with up to 60 and 85,
  and lets more than that down to 45 and 70; the rest of (c) is as it was.
- **CT-36 The wheels come down before a turn is over, and one small sweep makes the last degrees.** *(2.9.3, F17.)* Until 2.9.2 the let-down
  stopped where the body reached its course, and the turn was over with wheels still wound (flight 5: eight quarter turns the same way began with
  21, 39, 80, 116, 143, 138, 129 and 164 of A + B) or up to 2.5° off. Now the let-down goes on until the wheels are down, as long as that leaves
  the body no more than 4° short; if the body then stands more than 1° off, one sweep of at least 1° takes it there, planned exact, with nothing
  let down after it, and the turn is over where that leaves it (within 2.5°, else as before). One such sweep a turn.
  **From 2.9.4 on (F18) only after a turn of more than 270°**, which is several sweeps anyway. After every other turn the let-down leaves the body no
  more than 1.5° short (a half turn 0.8°), and the turn is over within 2.5°, as in 2.9.2.
- **CT-37 A fast swing front to back is answered with less.** *(2.9.3, F17.)* Front to back the body can swing 9 times a second, half a degree
  each way, with the drive command going from 800 PWM one way to 2300 the other. The black boxes of flights 4 and 5 have it in 18 to 26 % of the
  seconds in which the drive wheel rolls at 3 to 8 counts a tick, after three of four hard catches (where it keeps the wheel rolling for a
  second and 8 cm more), in under 3 % above 8 counts a tick, and in none while the wheel stands: it is what the eye sees as the shake. Why the
  robot does it and the fitted model does not is not known; a model whose drive holds the body 1.7 times harder shows it. So the law does what
  needs no cause: it follows the pitch rate with a slow part (10 ticks), counts how often the rest changes its side beyond 8 °/s (remembered for
  60 ticks: a push or a catch changes it once or twice, the swing 18 times a second), and from 3 remembered changes on answers leaning and
  tipping with less, 40 % less from 5 on. Simulated on 1,280 flights of every class (turns, a stand,
  a square), with the rule and without: 0.9 % of the seconds shake for 1.2, 17 falls for 22; at a wall it changes nothing (269 and 266 whole runs
  of 320). **Not flown, and the model does not have the swing it is made for.**
- **CT-38 It learns its belt, and a push at a wheel that stands grows at once.** *(3.0.0, F19.)* Since flight 6 the belt has a tension wheel:
  next to no slack, and a drive that needs 912 to 984 PWM to start (576 before). With the built-in slack of 8.5 counts the gentle push of CT-18,
  which never exceeds 900 PWM, waited for a motor that could not turn, and the robot fell in 2 runs of 2. So nothing is told by hand any more.
  **The slack is believed, not set**: page 6's value is built in at 1.0 count and is only where the belief begins after switch-on (told over page
  6 it begins there). A motor in a gap turns at once under the gap's push; one that stands for 7 ticks while that push is at 750 PWM or more has
  the belt against it: the gap counts as closed on that side, and the belief comes half the way down to what was crossed; under 2 counts it is
  1.0, which is none (no gap is crossed below 1.18). The belief only comes down: a belt that gets looser in a run is not learnt.
  **A push at a wheel that stands grows at once**: by 30 PWM in every tick the motor stands (6000 a second), up to 1800 more, gone by half in
  every tick it turns; a kick may be up to 2.0 times gain 9 (1.6), and one that started nothing ends at
  once. (110 PWM a tick, and a kick 1.25 times larger each time and up to 3.0, were built first and taken back: flight 6's fast data shows the wheel standing
  for 0.4 to 1.0 s at a time under 360 to 540 PWM while the body is balanced against it, and on a model that does so they were blows: 2.5 % of
  the seconds shook.) **On a taut belt** (belief under 2 counts) the place is held 5 times as firmly while the plan stands, beyond 30 counts
  (2 mm) of it, the speed 1.2 times, and the push grows as said whenever the body leans by 1° or tips at 12 °/s or a drive is on; on a slack
  belt none of these (a push that grows fast there is a blow: M9). While the wheel rolls evenly at 1 to 5 counts a tick
  the drive's friction is read (0.7 to 3.2 of the belt model's); it is told, not yet used. **Note 14** tells what is believed, in a run, when
  the slack has moved by 1 count or the friction by 0.15. Simulated on the model's tight belt (CONTROL.md, 3.0.0): told 8.5 there, 44 of 48
  runs whole where 2.9.2 has 9 of 32. On a slack belt told 8.5 the law is 2.9.4's. **Not flown.**
- **CT-39 A plan does not run away from its wheel.** *(3.0.0, F19.)* On the tight belt the wheel gets up to speed half as fast as the dash's
  plan (6.7 counts a tick in a second for 14). A plan far ahead of a wheel that loses a little speed where the belt rubs more was taken for a
  wall (CT-23: the wheel lacks 40 % of its plan's speed while the motor works), the answer to a wall is gentle, and the robot fell forward on
  the open floor. While a plan is ahead of the wheel by 30 % of its own speed, and by 6 counts a tick at least, it gets no faster (what it
  gains a tick is halved in every tick). A wheel at a real wall stops, the plan keeps what it has, and the wall is felt as before. (3 counts
  were built first: a wheel the floor holds glides at 1 count a tick under 500 PWM, the plan stood 3 ahead of it and the push never grew, so
  drives crept for seconds. Simulated, 512 runs each: with 6, six laps take 249 s for 275 and 15 drives in 100 wait over a second for 23.)

- **CT-40 The standing wheel's hold has sets, and the firm one is for turns.** *(3.1.0, F20.)* Flight 7 shook front to back in 41 of 100 standing
  seconds (flight 6: 9). The recording shows a limit cycle 3.5 times a second: the wheel hops 2 mm to and fro across the firm hold's window
  (CT-38: five times the hold beyond 2 mm, a kick that grows at once), the drive's command swings ±770 to ±1,540 PWM and the body 0.6°; in a
  sweep the command stays on one side. So the firm hold, the firmer hold on the speed and the kick that grows at once are what a turn has (46 of
  47 quarter turns were clean with them), and a wheel that stands outside a turn has 2.9.4's quiet hold. Seven sets (3.1.1; the owner's order F21; **3.2.0 has four: 0 and 1 of these, and the algorithm without and with the hum, CT-47**), chosen by `67 01 SS` or by the
  lab (CT-41), 1 after switch-on (3.1.2; the lab's choice on flight 8; until then 0). **3.1.2: "firm in a turn" is firm while the body sweeps**, no longer from the order to the end:
  winding up, letting down and trimming are quiet (flight 8 shook there in 41 of 70 standing seconds). Set 3 is firm throughout as before. The sets: **0** quiet stand, firm in a turn; **1** the same with the hum; **2** quiet throughout (2.9.4);
  **3** firm throughout (3.0.0 as flown); **4** half as firm, from 4 mm; **5** simple; **6** simple with the hum; 1, 5 and 6 have set 0's holds. (3.1.0
  had two others as 1 and 5: firm only while the body sweeps, and a quiet hold on the place with 3.0.0's on the speed.)
  **The hum**: +400 and -400 PWM in turn, tick by tick, are added to the drive's command while the wheel is slower than 3 counts a tick, and the
  command's change per tick has no limit there; the law's own prediction does not count them. **Simple**: u = p + 300 × clamp(p / 300, 1), p = the law's
  push with rolling friction and motor strength as ever; no kick, no push that grows, no belt take-up. **Both only where the plan's speed is zero, the
  belt is taut, nobody holds it and no wall is touched**: a drive keeps the law above (simple in drives halted more often on the way, 62 against 30 in
  100). The hold's size changes over 0.4 s. A drive has 3.0.0's hold on its speed under every set (no driving second of flight 7 shook).
- **CT-41 The lab: it tries its settings in flight, keeps the best, and pushes itself.** *(3.1.0, F20; PR-27.)* The simulation said 1.1 seconds
  in 100 would shake where 5 flew, so the robot decides. **The sets** (`67 00 03`, and first in `67 00 01`): fourteen slots, each set twice in an
  order that is its own mirror; a slot is a second to settle, 4 s of standing, a quarter turn and 21 cm of driving (to the left and then forward
  in one slot, back and then to the right in the next: every second slot ends where the lab began). Its score, the less the better: 1.0 for each flip a second of the drive's command while it stands (a flip as
  `jagged.py` counts it: the 40 ms mean changes by more than 300 PWM the other way than last time), 0.5 for each °/s of the body's rate front to
  back, 0.3 for each °/s sideways, 0.2 for each mm a second the standing wheel rolls, 0.1 for each mm the wheel goes in the turn, 0.4 for each
  second the two moves take. Notes 15 to 18 tell each slot, note 19 the set with the least mean score, and that set stays until power-off.
  Note 21 tells each slot's set as it begins (3.1.1). After 300 s it chooses among what it has, if it has each set once; ended before that, it has the set it had. **The pushes** (after the sets
  in `67 00 01`, first in `67 00 02`): twelve, 1.2 s apart, two sizes each way on each axis, beside what the law asks in those ticks: ±700 and
  ±1,200 PWM on the drive for 80 ms, ±500 and ±900 units/s² of A − B for 60 ms, ±400 and ±800 units/s² of A + B for 100 ms; note 20 each.
  **The random orders** (`67 00 04`, and after the pushes in `67 00 02`): six rounds of 5 s of orders and 5 s of calm; an order is a target
  of the law itself, held 0.2 to 2 s: up to ±0.5° of lean sideways, ±5 counts a tick of speed, ±25 °/s of turn; the first three rounds have
  one kind each, the last three all; note 23 each, and each calm is scored as a stand (notes 15 to 17, slots 20 to 25). The generator begins
  the same in every lab. Every stop holds throughout; a direction, "come home", a lost link and `67 00 00` end it.
- **CT-42 An arc: it leans and turns while it drives.** *(3.1.0, F20; the owner: "like a motorcycle: no stop before a turn; letting itself tip
  and catching the lean in the curve; the reaction wheels only begin and end it".)* A turn asked for while a drive by distance rolls forward,
  under a turning and a driving law other than 0, turns nothing on the spot: the course goes round at the rate at which the wheel rolls round
  a circle of 60, 30 or 15 cm (turning law 1, 2, 3), or of the radius `67 02 RR` asked for, 12 to 60 cm, and the drive's distance waits while
  the arc goes round. **A tighter radius is taken only after an arc of the one it has went round whole** (half a turn or more, not ended early); 45 cm and wider
  is always taken, so a ladder of circles may begin there (3.1.1: the owner's landing leaves 1.0 m to the left).
  It goes round once the wheel has 85 % of its law's top speed; **what it rolls while it waits for that is of the drive's distance, and once
  that is used up the arc goes round at the speed it has (above 8 counts a tick) or is given up, and the drive ends after it**: a wheel that
  never comes to its speed rolls no further than its order said. The lean the circle asks for is atan(v ω / g), 11° at most (the owner allows
  12; SF-1's 15° stand); the law sideways aims at it, the trim may follow by 4°. **The body is steered by its lean**: at the rate at which the
  curve holds the lean it has, g tan(lean) / v, more while it leans too much and less while it leans too little (0.6 of the difference), so
  that the lean falls in and is caught by the curve; at the end the rate comes off with the angle that is left (the angle / 0.6 s), and the
  curve stands the body up. **An arc whose wheels are spent ends there** (a wheel within 12 of 96 that the arc still winds), within the angle
  its rate needs, and the drive goes straight on to its end: ten full circles are asked as one arc and it makes as many as its wheels pay
  for. `11` ends an arc; a wall, a stop, his stick and a lost link end it as they end the drive. In an arc a wall is felt by its jolt and by
  the motor's effort, not by a wheel that is slow against its plan. *Why a tight circle can be cheap:* a wheel that leans rolls round by
  itself, as a cone does about its tip, by (v / its radius) × the sine of its lean, and the lean a circle needs is v ω / g; the two agree at
  v² = g × the wheel's radius, 0.57 m/s for this wheel of 3.3 cm, whatever the circle. There the tyre scrubs nothing; at 0.35 m/s it gives 38
  parts in 100 of the turn and the reaction wheels turn the rest against the rubber.
  *(3.1.2, F22, from flight 8.)* **The course ends at the angle asked for** (the rate that was left took it 7 to 30° further). **The speed is kept**: in
  an arc the plan is no faster than when it began, and never above 31 counts a tick (0.41 m/s); while the drive's command stays above 4,700 PWM the
  plan comes down, to 12 at least, so that the balance keeps a reserve. **An arc asked for before the drive has set out waits for it** and is not
  turned on the spot.
- **CT-43 The sprint, and the fastest turn on the spot.** *(3.1.0, F20; SF-5 as the owner allows it.)* Driving law 3 plans 38 counts a tick
  (0.5 m/s), gets there at 20 counts a tick a second and stops at 16, with three times the dash's change of pull, and slows for the end of a
  drive by distance 8.5 counts before it for each (count a tick)²; no leash slows such a drive. Turning law 3 sweeps at up to 260 °/s (the
  others 140). The governor counts from one count a tick above the chosen law's top speed.
- **CT-44 The tilt in a curve.** *(3.1.0, F20; the chief of staff's advice.)* A wheel that rolls round a curve pushes the body towards the
  middle with v ω; the accelerometer's "up" then lies along the leaning body, and the filter (CT-3) learnt it as upright. In a steady circle
  the turn itself carries that error from the roll into the pitch: simulated in circles of 30 and 15 cm at 0.4 m/s, the filter's pitch was
  0.8° off and its roll 0.2°. v ω / g, from the drive encoder and the gyro about the body's own vertical, is taken out of the sideways force
  while a drive is planned (not for a wheel that spins in the air while it stands: M19): the pitch is then 0.1 to 0.3° off, and with the sign
  reversed 1.5 to 2.6°. The misfit (CT-26) is learnt only while the wheel stands, as before.

- **CT-45 The pull, and wheels wound for it.** *(3.1.2, F22.)* The wheel rolls round to the left as a cone does: to go straight, A + B rises by a steady
  8 units/s² rolling forward and falls by as much rolling back, at any speed from 4 to 40 counts a tick (eight recordings). It is fed forward from 4 counts a tick on, learned in
  each drive that rolls long enough (half of what the drive showed, 25 at most), kept until power-off, and told after the drive (note 24); 8 to the
  left is where it begins. **A drive by distance sets out with A + B on the side it will unwind**: at half of what the pull will take in the time the
  drive needs, 25 at most, if it is more than 15 off; for 4 s at most. Up to 5° off its course it sets out and steers there; from further off
  the law's own sweep comes first. **A drive stops while its wheels still have room to stop with** under every driving law, and no heading is let go in a
  straight one: the sprint's law did, above 60 a wheel, and swerved by 126° on flight 8.
- **CT-46 A balance point up to 4.5° from the stored zero sideways.** *(3.1.2, F22; the owner puts a weight on one side: "the firmware must take a balance
  point up to 4 degrees from the stored one sideways, at the start as well, by itself".)* A body that is let go falls away from where it balances, by
  68°/s² for each degree, less what the reaction wheels pushed meanwhile (0.75°/s² for a unit/s² of A − B). As the catch begins the start reads the point
  from that; more than 1.5° from where it was believed, it is taken. A body that stands quietly elsewhere for 1.5 s after the law gave way stands at its point too.
  Felt hands undo it. The start's window, SF-1 and CT-14's estimate go by the point found, 4.5° from the stored zero at most; it is kept until power-off.

- **CT-47 The algorithm: one law computed from the model, as sets 2 and 3.** *(3.2.0, F23; the owner's order: "ONE algorithm from physics and
  mathematics, computed from a model and not guessed".)* The whole of it, with its derivation and proofs: [ALGORITHM.md](../ALGORITHM.md). In the
  firmware it is `core/control_alg.c` with the generated `core/control_alg_gains.h`: for each of two parts (front to back: the drive; sideways: A − B)
  an observer with steady gains (it estimates angle, rate, speeds, and what no sensor shows: the drive's friction and both balance points) and
  optimal state feedback at 5 ms with the delay inside, in 32-bit fixed point. Front to back it is computed for a drive whose time constant is the
  geometric middle of the two that were identified (80 and 15 ms: 34 ms), and it answers the wheel's distance from its place up to a computed limit
  (811 counts: where that answer alone breaks a standing wheel away). **It runs beside the old law, which keeps running** (its learning, its
  handling of a wall, of the hand and of the catch stay): with set 2 or 3 chosen, on a taut belt, out of the hand, with no wall and no rocking, the
  algorithm's commands go to the drive and to A − B; the heading (A + B) stays with the turning rules. The plan's speed and acceleration and the lean
  of a curve are what it follows; the drive's friction is fed forward only while a drive is planned. **The guard**: if the body's rate, smoothed over
  a quarter of a second, passes 12 °/s front to back, or 7 °/s sideways (14 while a curve or the lab asks for a lean or pushes sideways, and for 1 s
  after), or the lean 6° from the balance point the algorithm believes in, the old law has the robot for 1 s (note 25); the third time in a run it
  keeps it. The sideways rate is judged wherever A − B is under the algorithm, also on a slack belt, where the drive is not. **The four numbers that may change** (each 70 to 130 per cent of the computed one, RAM
  only): the answer to lean and tipping front to back, to the wheel's speed and place, to lean and tipping sideways, and the hum's size (computed:
  from what holds a standing wheel to what a rolling one takes). The sets are now four: **0** the old law, quiet stand, firm in a turn; **1** the same
  with the hum (after switch-on); **2** the algorithm; **3** the algorithm with the hum. Tests: `test_control.c` (the sets, the bound),
  `scripts/verify_algorithm.py` (the C code against the mathematics, tick by tick).
- **CT-48 The lab compares in pairs and tunes the winner.** *(3.2.0, F23; the owner: "new, old, old, new, at least eight pairs, bad ones dropped
  early, then it tunes the winner's three or four numbers ... say how sure the winner is".)* `67 00 03`, the duel: eight pairs of slots (a slot as in
  CT-41: 4 s of standing, a quarter turn, 21 cm of driving; the pair's second slot undoes the first), each one slot under set 1 and one under set 2
  or 3 in turn, the new set first in pairs 1, 4, 5 and 8. A new set is dropped at once when the guard of CT-47 struck in its slot, and after two
  pairs or more when it is worse by 3 points in the mean; its pairs go to the other; with both dropped, or the old law keeping the robot, the duel
  ends. The new set with the larger mean lead wins if that lead is positive, else set 1 stays (note 19); note 27 says how sure: the mean lead and
  that lead over its scatter, for which the pairs' own spread counts and never less than 1.35 points (one slot scatters by 1.9). `67 00 01`, the
  tuning, with set 2 or 3 in force: for each number two pairs of short slots (standing and a quarter turn; as it is, changed, changed, as it is)
  with the number 15 % larger; kept if better by 1 point in the mean; if not, the same 15 % smaller; a trial in which the guard struck is not kept.
  At most 340 s. Ended early (a direction, "come home", a lost link, `67 00 00`), the set and the number under trial are as before the trial.
- **CT-73 The ring.** *(3.9.1, F32, set 11; the owner's order: "one path without a stop: rounds on a large circle, then a change of direction through its
  middle (an S of two half circles), rounds the other way, and so on. ... The purse decides how many rounds each way ... It learns the real price round by
  round and keeps the circle round and in its place".)* No new frame: under set 11 the third full circle asked the same way while a drive by distance rolls
  ([PR-39](02-protocol.md)) means the ring, beginning that way round. **Its place**: from where the third circle is asked the wheel rolls 30 cm straight on;
  the circle touches the drive's line there, its centre one radius to the side it turns to, and stays there in the counts of the way home. It begins to
  lean 0.35 s before that place, by the wheel's speed as it is and as it is smoothed, whichever is more (by the smoothed speed alone a drive that still
  sped up came 5 cm late to its circle at 0.47 m/s, turned in hard and spiralled to the centre). **Round**: every
  tick the wheel's place is held against the circle; the course points along it and inwards by 0.005° for each count the wheel is outside (35° at most), and
  what the course is off that is turned out at 1 a second, 70 °/s at most, beside the rate the circle asks for at the wheel's speed. **The purse**: the robot
  keeps what a degree costs of A + B each way round (read over each stretch from 180° on; 0.15 units a degree until a way has a reading, never more than
  0.6), and changes direction as soon as A + B, on the side this way takes it to, is within what the change takes of 135 units; after 12 rounds one way it
  changes too. **The faster wheel counts**: the law cuts an arc when the faster wheel is at 84, and that wheel is half of A + B and half of A − B; what
  A − B has beyond the 33 units that 135 leave it is counted into the purse (holding its lean wound A − B to 100 and more in some simulated robots, and
  the law then cut the ring in the middle of a round, ten times in a run of 40 minutes). **The S**: half a circle of half the radius the same way round to the centre, half a circle the other way out to the far side, then round the
  other way; what an S takes is learnt as well. **An S begins only within 10 cm of the rim** (begun 20 cm inside the circle, after a bad entry, it came out
  30 cm beside the ring, at the cardboard: 3 rings of about 330 in whole simulated runs). A ring below 30 cm has no room for the S's half circles (their rate would pass 110 °/s): it goes round one
  way and **leaves by itself, only where it faces along the line it came on**: facing home if a whole round more would take its purse
  (155 units, the faster wheel counted, and what must still stand its lean up) to where the law cuts an arc; facing away from home if half a round
  would; after 12 rounds at a round's end. Its first round is flown whole if half a round more fits. Which of the two places faces home is by how it
  came on: towards home or away from it. (**The app begins such a ring facing home**, after half a turn on the spot against its way, 104 cm ahead: that
  winds the reaction wheels for it, as flights 12 and 13 began their full circles. Simulated: 3, 2 and 2 rounds in the middle at 25, 20 and 15 cm,
  for 1 each.) Where it faces is read from where the wheel is round the centre; the turn out of the circle is begun 0.45 of its own angle
  early (an arc that is cut still turns that much before the drive has braked), and the drive brakes at once, not after that turn. (Cut wherever it was,
  it braked straight on as it faced, 40 to 70 cm, and stood up to 16 cm beyond the landing's side: 5 of 32 simulated robots in 40 minutes.)
  **"Come home" asked while a ring goes round** does not end it where it is: the ring goes on to where it next faces home (by how it came on), leaves there as above, and
  the way home begins once the robot stands (15 s at most, then the ring is ended where it is). **Its speed**: 38 counts a tick (0.5 m/s) or what the dial of the sprint tells, but no faster than a lean of
  11° and a rate of 110 °/s allow on the circle under way, and never more than 3 counts below what the wheel can still catch the body from (CT-56's room).
  **The fence** judges the ring as a whole disc (its centre, its radius and 3 cm) with the doubt the heading had as it was placed, also while it turns
  out of its circle and brakes: what the gyro is off by while it goes round turns the figure about its own centre and moves it nowhere. A direction,
  command `11`, every stop, the link's hold, the fence and an arc its wheels cut short end it where it is; 250 rounds end it; the drive it is part of ends with it. **Once it stands the ring is no figure any more**: its disc is not
  held against the fence again, and a ring the fence refuses as it is placed (while the wheel still rolls straight on to its circle) is dropped at once
  (as first built a disc stayed until the next ring, and the fence, its doubt grown since, spoke at home once a second). Notes 40 and 41 tell each round. *(Simulated,
  `algorithm/live/ring.py`, two worlds, 16 robots each: section 3 of [F32-LOG](../firmware/history/F32-LOG.md) has the rounds on end and the roundness by
  radius. The speed the simulated wheel reaches on the ring is 0.37 m/s, not the 0.5 told: the plan's own room (CT-56) holds it.)*
- **CT-72 The true place, from the owner's keys.** *(3.9.1, F32, set 11; the owner's approval: "command 6A again (true place and heading, bounded,
  blended in, RAM only), now also from the arrow keys".)* A whole fix ([PR-39](02-protocol.md)) says where the robot truly is, seen from home. What it
  differs by from what the robot counted goes in over half a second, 20 cm and 15° a fix at most and 3 m and 3,600° a run (as first built 90 cm and 120°: a run
  of 45 minutes with a fix after every block used them up, simulated, and the fixes after that took nothing): **home itself moves**, with what
  is kept from it (the plan, a drive's line, the fence's landing), and home's direction turns; the robot stands as it stood (3.7.0 turned the body after
  it: here the owner has just set it straight with his keys). **A whole fix is the owner's word that he looked**: the fence's doubt of the heading begins
  again at the 4° his hands are trusted with (what the run had added for the gyro's zero and for its turns is taken back), and a knock is forgiven (CT-71).
  **Only a fix taken whole does that**: one that a bound cut by more than 1 cm or 0.5° leaves the robot off what he said, so the doubt stays, note 31 says so
  (a negative), and the fix is told again.
  Refused under every other set, before the hands let go, on the way home, in a drive by distance and while the fence acts. *(Simulated,
  `algorithm/live/truth.py`.)*
- **CT-71 A knock, a thermometer that stands, and a drive's own end.** *(3.9.1, F32, set 11; the owner's order: "Build NEXT-FIRMWARE's two readings and
  its rule for a knock and a stuck thermometer, with the attacker's faults mended: until a flown peak is known, a felt knock makes it come home and ask,
  not end the day".)* **Two readings** say what the real chip feels (note 38): the most the accelerometer felt, and how long the thermometer's raw reading
  stood still. **A knock**: in free flight (from a second after the hands let go) three samples of the last four beyond 1.73 g: the gyro's zero may have
  moved by nobody knows what, so the fence's doubt goes to its far end at once (only some 10 cm about home are inside), the robot comes home by the fence's
  own rule and stays, and note 39 says so once (owed until a tick has no other note: the start's own notes come first). It is forgiven by a still block taken with the motors off (which finds the zero again) or by a whole fix at
  home (CT-72), never by a new start alone; a lower set is refused while it stands. **A thermometer that stands** (the same raw reading for 2,000 samples,
  10 s; a live one flickers): the zero is as unsure as a cold sensor's (0.25 °/s into the doubt's sum), note 39 with 2; it bites slowly and a fix takes it
  back. Nothing is counted in the hands. **A drive by distance** is judged no further on than its own end and 10 cm (it ends by itself, and where is
  known), so the fence no longer ends a drive that would have stopped inside. No stop of 04-safety is changed. *(Simulated: F32-LOG, section 2.)*
- **CT-70 An arc's end by the lean it has; the room in a limit run's arc.** *(3.9.0, F30, set 10; the owner's order: "the plan holds the command at 6,050
  where a limit run allows 7,200 ... Use the room. Circles from 12 degrees on turn 20 to 50 too far: end them on target".)* An arc's rate of turning comes off
  over the time its lean needs to come up at 12 °/s, and never in less than the 0.6 s it had: a body at 15° goes on turning while it stands up, and the end
  is begun that much earlier. In the arc of a limit run the plan keeps 6 counts a tick below the true top (12 elsewhere in a limit run). *(Simulated, one
  told circle in a limit run, 32 robots: it ends 3° too far at most for 15 and 18° told and 19° for 12°, where set 9 ends 35 to 65° too far; the command
  reaches 7,000 to 7,200; the lean is 0.1 to 0.7° deeper and stays 11 to 12°, because one circle is over before its lean is in.)*
- **CT-69 The endless eight.** *(3.9.0, F30, set 10; the owner's order: "circles in turn, along the landing, keep the purse balanced: lean without a stop
  for minutes. Plan it as one path, correct left against right from lap to lap by the purse really spent, and raise the lean by half a degree a lap until
  told to stop or the body says no".)* **Told by frames that exist**: a third full circle asked while the first of two opposite full circles goes round means
  "on and on"; the firmware then asks itself for the other circle each time one ends, forty laps at most. **One path**: each circle, once it has turned
  170°, ends by homing on the crossing (the place the first began) instead of by its angle, and the next begins 2 cm past it; so the figure holds its place.
  **The lean** is told, from 4.5°, half a degree more each lap, up to 12°; the speed is what the asked radius leans so, and the radius is not tightened
  below it. **The purse**: at each crossing the middle of A + B over the lap is read; the circle that winds it up begins further past the crossing (a PI
  law on that tail, 4 cm at most). **The body says no** when a wheel passed 66 in the lap or the lean stayed 2.5° short: the lean goes a degree back and
  stays. **It ends by itself**, upright at a crossing, when the circle to come would take A + B beyond 160 by what the last of its kind took; and when a
  circle is cut by its wheels, when it has turned 430° without finding the crossing, or after forty laps. The drive it is part of ends with it. "Come
  home", a direction, a lost link and every stop end it as they end any arc. **The fence** judges the figure as one disc about its crossing (2.1 radii and
  the tail and 3 cm, at eight points of its rim), until the robot stands after its end. Not flown in a limit run. Note 36 says each lap (100 times the laps
  plus twice the lean told for the next; negative: the body said no, or the figure ends here), note 37 the purse's middle at each lap. *(Simulated,
  `algorithm/live/eight.py`, 32 robots, 15 cm: 9 fly no whole lap, 9 one, 12 two, 2 three or four; no fall, none outside. The order's 20 laps are not
  reached: a degree costs 0.7 units of A + B at 0.33 m/s in the model, a circle more than the wheels have.)*
- **CT-68 Silk: no push out of the calm.** *(3.9.0, F30, set 10; the owner's order: "If it stands calmly within 6 cm, it stays there and moves the mark, or
  creeps. Let the belt go softly, not all at once".)* When a drive by distance is over and the robot stands calmly within 6 cm of the order's mark, it
  stays: the mark it holds moves to where it stands, and the next drive still counts from the order's own mark, so nothing adds up. Beyond 6 cm it goes back
  at a creep (5 to 14 counts a tick by how far), not as a drive of its own. *(FLOWN, flight 13: 33 pushes past 2,500 in 838 s of calm, 23 after a drive that
  stood 4 cm past its mark. Simulated, `algorithm/live/calm.py`, 32 robots: set 9 26 in 800 s, set 10 0.8; it stands 2.3 cm from the order's mark in the
  middle, within 5.6 cm nine times in ten.)* It holds for the end of a drive by distance, not for the place an arc or an eight ended.
- **CT-67 The gyro's zero by the thermometer, and how unsure it is.** *(3.9.0, F30, set 10; the owner's order: "Make the doubt large while the gyro's zero
  still moves, small afterwards".)* The zero about the vertical follows the sensor's own temperature from the first run on: a slope of 0.035 °/s a degree
  until two rests have shown the robot's own. A rest that lies 0.15 °/s off that line is a zero that was knocked: the line begins again there, with the first
  slope. How unsure the zero is, in °/s, is said to the fence: 0.013 for every degree the temperature is from the last rest while the slope is the first
  one, 0.006 once it is the robot's own. Sets 0 to 9 have 3.8.0's zero.
- **CT-66 Rounds: full turns on end, in a drive.** *(3.8.0, F29, set 9; the owner's order: "find more: a PERIODIC circle that ends each round with the
  wheels as it began ... If physics allows ten, build it. If not, prove the largest number and say what would change it".)* An arc of two full turns or more
  (turn orders wait under set 9, up to eight of them: CT-65) is flown as **half rounds at speed with a straight after each**: a circle at speed costs the
  reaction wheels 0.3 units of A + B a degree whatever its speed, and only a wheel that rolls straight at a crawl gives it back (the tyre's pull, 3 units a
  second and more). 45° before a half round's end the straight is decided from what the half cost and what the pull gives, 0.8 to 10 s at 0.08 m/s, then 0.8 s
  getting fast again; it is told early by 0.1 s of the body's turning rate, so that it lies on the line the rounds began on. Such a drive may last 300 s (any
  other 30); a direction, "come home", the fence, a wall and every stop end it. *(Simulated: ten rounds to the left in 24 of 48 robots and to the right in
  18, the track 1.4 to 1.9 m long; on the owner's landing the fence ends it after 1.6 rounds: F29-LOG sections 5 and 8.)*
- **CT-65 Lean sideways: one law, and a path.** *(3.8.0, F29, set 9; the owner's order: "steering under the fall as ONE coupled law, A - B and the curve
  together, speeding up into the lean. Goals: 12 degrees and more held through whole circles, both ways; the slalom as one flowing path".)* (a) In a limit
  run's arc (`69 02 VV`) **the lean told is what the circle makes**: the radius told is the widest; while the speed is short of that lean the circle is
  tighter, down to 8 cm, and the plan gets faster (the arc's dial, CT-63) until its own radius leans so. The reserve of speed for standing up is not kept
  there. (b) **Turn orders in a drive wait**: up to eight, each begun as the one before ends, so a slalom's turns may be sent at once; a ninth is refused;
  his direction, "come home", a stop and a new start drop them, and nothing is owed after his direction. *(Simulated with the landing told: 12.3° of 12 to
  the left in 26 of 32 robots, 12.0° to the right in 19; the slalom's four arcs in 17 of 32.)*
- **CT-64 The fence.** *(3.8.0, F29; the owner's order: "A FENCE, FIRST, IN THE FIRMWARE. It went down the stairs although it knew it was outside. The
  landing is told once a flight; before the edge the robot brakes, stands and comes home; if it is outside it moves only inwards. Count in how unsure its
  place and heading are, and make the fence tighter after a hit or a fall. It holds without the PC and in limit runs too".)* (a) **The landing** is a box
  round the place where the hands let go, told by four dials ([PR-37](02-protocol.md)) in steps of 5 cm: ahead, behind, to the left, to the right. There is
  a fence once all four were told; a side is never told 0 again, and "every rule as built" keeps it. It holds under every set. (b) **How unsure**: 5 cm
  everywhere; the heading as a slope of the way from home, 4° as the hands set the robot down, 1.5° more a minute up to 12°, and 0.45 % of all it turned up
  to 20°; 3 % of the way along it; 8 cm tighter after every hit and 5 after every fall, 25 at most, until power-off or another landing. (c) **Every tick**
  the firmware asks where the wheel would stand if it braked now: by the ride's own stopping way and half as much again, what the wheel is ahead of its
  plan, and more near the motor's top; under set 9 in an arc, and between two arcs of a path, by its speed alone (20 cm at 0.22 m/s, 69 cm at 0.5), at the
  end of the chord it turns through meanwhile; under set 8 twice the ride's way there. Beyond the box and further out than now: **it ends what is under
  way** (a drive, an arc, a turn order, the lab, a limit run's plan), brakes, stands and comes home by itself; note 34 says where. (d) Until it is home the
  stick is not heard before it was let go once, no drive by distance is taken, and a lost link stops as an ended drive does (the gentle stop of the link's
  hold is for a robot without a landing). (e) **Outside**, standing, it comes home, three times at most; the way home itself is not judged. (f) *(set 9)*
  **An arc that goes round is a circle whose place is known**: its radius by the speed it rolls at and the rate it turns at, no more than its plan's and a
  fifth, its centre beside the wheel. Judged is where it will be every 60° of what it has left, and for less than a full circle where it would stand once
  the arc is over. Reaching beyond for 0.1 s: a full circle gets slow where it is, in its own circle, and is ended at a crawl; a shorter arc is ended at
  once. A round's straight (CT-66) and an arc that does not turn are judged as a drive. *(Simulated, `algorithm/live/fence.py`: 18 ways to leave, 32 robots
  each on two floors, sets 8 and 9: none outside; set down askew by 4°, 2 of 32 at most by 2.4 cm; by 8°, up to 18 of 32 by 17 cm. With the gyro's scale
  0.45 % off and ten spins: none. F29-LOG sections 1, 7 and 8.)*
  **Under set 10** *(3.9.0, F30; the owner's order: "The fence spoke 31 times and never rightly: its doubt grows with the turning, but the real drift was 15.9
  degrees in the first run and 3.7 in the second, which turned 7,900".)* the doubt of the heading is made of what causes it: 4° as the hands set it down; what
  the gyro's zero may have been off by so far (the sum over the run of CT-67's unsureness: large while the sensor warms, small once its slope is known);
  0.45 % of the net turn; 0.03 % of all that was turned; 36° at most. These parts are counted under every set, so that a change of set forgets nothing; sets
  8 and 9 use 3.8.0's own doubt. It does not shrink while the robot stands: nothing it has sees the heading then. A circle that was slowed for the fence
  goes on at its speed once it is inside again; the stopping way counts the speed it has. Where an arc would roll on to is judged also while another arc
  waits. *(Simulated, whole runs of twelve minutes one after the other, a sensor that warms, set down up to 4° askew, 32 robots, `algorithm/live/whole.py`:
  flight 13's blocks, first run: set 9 leaves the true landing in 31 of 32 by up to 61 cm, set 10 in 9 of 32 by up to 6 cm; flight 14's day, set 10: none in
  96 runs, and the fence speaks about once a run without need.)*
- **CT-63 Set 9, and rules as dials.** *(3.8.0, F29; the owner: "Only forward: sets 5 and 7 may go, for room. Set 8 stays tick for tick as the way back. New
  behaviour is set 9"; "RULES AS DIALS, the first ten: one frame, RAM only, bounded as in F28-LOG section 18, back to normal at power-off".)* The hold's sets
  are 0, 1, 8 and 9; **9 is the set after switch-on**, and `67 01 08` is 3.7.0's behaviour tick for tick (`algorithm/live/same.py`: 108 runs, every value).
  Set 9 is set 8 with: **no gentle minute** (CT-51 (g); the owner: "a strike is forgiven after a few seconds, a start's first 2 seconds count for nothing":
  a strike is forgiven after 4 s, dial 0), **the lean by the speed that is left** (CT-54 (c); the owner: "deep where it is slow, less where it is fast, never
  asked for what the motor cannot catch": the plan leans by what the motor's top at today's voltage leaves above the speed it rolls at, with a command of
  7,000, and 7,200 in a limit run), CT-65 and CT-66. **The dials** ([PR-37](02-protocol.md)), each within its bounds, 0 for "as built", RAM only:
  0 the seconds after which a strike is forgiven (2 to 60), 1 how far a body strays before it counts (4 to 40), 2 the ticks a drive may be at its limit
  (tens, 10 to 20), 3 the command a plan may count on (hundreds, 60 to 70), 4 the wheels' stops 10 or 20 higher, 5 a burst's command (90 to 115), 6 the room
  kept (1 to 7), 7 the sprint's speed (8 to 50 counts a tick), 8 the speed an arc may plan (46 to 60), 9 how quickly an arc gets fast (12 to 30), 10 the
  wall's rule (20 to 40), 11 the planned lean (8 to 16°; the lean stop front to back follows 4° behind it from 15 up to 20°). A dial is taken with the motors
  off or standing between two moves, not in a drive by distance and not on the way home.
- **CT-62 What a cut arc leaves goes into the next one.** *(3.7.0, F28, set 8; the owner's order: "a cut arc is carried into the next one, or the figure ends".)* An
  arc that its wheels cut short owes the rest (CT-50). Until 3.6.0 the next order dropped it, and the rest of a slalom ran 30 to 90° beside its line (flight 11: one
  hit came of it). Under set 8 the next turn order keeps it: if that order becomes an arc **the other way round**, the arc is shorter by what is owed (at most 120°,
  and never turned round by it), so that the course ends where the orders add up to. An arc the same way round is not made longer; a turn on the spot is made from
  where the body is, as before; his stick, a wall and the end of the run drop what is owed, as before. *(Simulated, 192 slaloms: after a drive's last arc the heading
  was more than 20° beside the sum of its orders in 10 of 553 drives without this and in 3 with it; 5 falls and 8, which proves nothing either way. Making an arc
  longer by what is owed, and a price of a degree learnt from each arc, were tried and left out: more falls and no arc nearer its order.)*
- **CT-61 The truth, blended in.** *(3.7.0, F28; the owner's approval: "One new frame that tells the robot its true place and heading: RAM only, bounded, blended in
  smoothly.")* Command `6A` ([PR-34](02-protocol.md)) gives where the robot truly is, seen from the place and the direction in which the hands let go: centimetres
  ahead, centimetres to the left, the heading in tenths of a degree. The three parts of one fix must come within 200 ticks, the place within 10 m of home. The firmware
  takes the difference to what it believes, bounds it at 20 cm and 15° a fix and at 40 cm and 45° for all fixes of a run *(60 cm and 30° a fix and no bound on their sum until the gate after part 4: three lying fixes put "come home" 174 cm behind the start, one put it at the wall behind)*, and moves **home** (the place and the direction "come home" drives to, CT-24) by 1/100 of
  what is left in every tick: half of it in a third of a second, all but a hundredth in 2.3 s. The order under way, its plan and the heading the law holds are not
  touched: nothing jumps. RAM only; over at the end of the run. Without the frame everything is as before. *(Why home and not the order: the body must never be
  steered by a number that arrives five ticks late over a radio; home is only read when the robot is sent there.)*
- **CT-60 The limit run.** *(3.7.0, F28; the owner's approval: "LIMIT RUNS only, told by one new frame, RAM only, over at the end of the run: the robot's lean stop at
  30 degrees front to back and 25 sideways, the app's stop behind it, planned drive command up to 7,000. Falls are the purpose there.")* Command `69` ([PR-33](02-protocol.md)),
  under set 8, while the robot stands between moves. `01 VV`: the plan of CT-57 leans up to VV degrees front to back (8 to 26) where it otherwise has 10.5. `02 VV`:
  an arc of CT-59 leans up to VV degrees into its circle (8 to 22) and speeds up at its full 12 counts a tick per second whatever its wheels pay. `03 VV`: on the
  spot, the lean sideways that the law holds goes to VV tenths of a degree (5 to 100) at 60 °/s, to the other side each time, for 50 ticks, and back: a known tip to
  catch. While any of them holds, a plan may count on a command of 7,000 ([HW-5](01-hardware.md)) and [SF-1](04-safety.md) is at 30° front to back and 25° sideways.
  `00 00`, "come home", the link's hold, a direction of the stick, a new run and the motors going off end its plan; the wide SF-1 goes within 3 s of that, once the body
  is back within 10° for half a second; another set ends both at once ([PR-33](02-protocol.md)). A limit is refused while a drive by distance rolls or the robot is on
  its way home. Every other stop is as it is in every run. *(What ends a hard stop in a limit run, simulated: the wheel-speed
  stop SF-5, not the fall. To lean q degrees the wheel must run ahead of the body by about 2 to 2.5 counts a tick for each degree; from 0.5 m/s a stop of 14° stands
  and one of 16° to 18° meets SF-5's 70 counts. `docs/firmware/history/FLIGHT-12.md`.)*
- **CT-59 An arc leans into its circle, and its speed is what holds the lean.** *(3.7.0, F28, set 8.)* The lean an arc may have is 12° (11 in sets 5 to 7; the
  limit run's VV). An arc under set 8 begins at the speed it has, at least 0.29 m/s (22 counts a tick) and at most 0.61 (46), and then **speeds up while it turns**:
  by 0.3 counts a tick per second for each unit/s² that A − B pays to hold the body (calmed at 4 /s), at most 12, and no more once the lean is within 1° of its
  limit. A faster circle of the same radius leans more by itself (v²/r), so what the reaction wheels had to pay is taken over by the curve. For each degree it leans
  the arc leaves 11 units of A − B free (15 in set 7). *(The owner's order: "a lean is held by the curve and its speed, not by the wheels." What is built is the
  speed's half of it; steering under the fall as one coupled law is studied in [ALGORITHM.md](../ALGORITHM.md), chapter 9 ("Set 8"), and not in the chip. Simulated, 48 robots: the eight
  leans 11.6° in the middle of its curves, circles 10.1 to 10.6°; set 7: 7.3 and 6.6 to 6.8.)*
- **CT-58 The guard judges the body against the plan.** *(3.7.0, F28, set 8; the owner's order: "the guard judges the body against what the plan asks (its planned
  lean and rate), not against zero".)* Under sets 5 and 7 the guard that gives the robot back to the old law (CT-47, CT-50) counts how the body's rates swing about zero;
  a planned lean of 10° that comes on in 0.3 s looks like a swing to it. Under **set 8** it reads the observer's rate **less the rate the plan asks** (front to back
  the plan's own tipping rate, CT-51; sideways the change of the lean it is steered by, taken as at most 40 °/s), and counts half swings of that difference: beyond
  20 °/s front to back or 12 °/s sideways, each begun within 0.6 s of the one before and at least 0.8 of its size. **Twelve** in a row give the robot to the old law (note
  25): two seconds and more of a swing that does not die away *(six until F28's part B: simulated, the old law then took the robot back 58 times in 128 runs of flight 12,
  nearly always in an arc at speed, and the same runs without the guard ended no worse; with twelve, 6 times)*. A swing that dies away is not counted, however large. The closer guard of sets 5 and 7 holds only while the law proves itself, in the first
  1.5 s of standing after a start. *(Simulated, 192 runs a set: the old law took the robot back 51 times under set 7 and 10 under set 8; it fell 4 times and once.)*
  **A jolt just after the motor's pull changed its side is no wall** (set 8): a plan that leans throws the motor through the belt's play, its speed jumps with no
  pull on the body, and the rule for a touch (CT-23: a change of the pitch rate that wheel and gravity do not explain) took that for a wall; the answer to a wall,
  little push towards it, then let the body fall. For 12 ticks after the drive's command changed its sign the jolt does not count; a wall met then is felt by the
  wheel behind its plan (CT-56). *(Simulated on the model before, short drives, 32 runs: "a wall" with none there 28 times and 12 falls without this, 10 times, all
  under the old law, and no fall with it; into real walls, 192 runs: felt in 66 for 68, 64 falls both times.)*
- **CT-57 Lean as the way to move.** *(3.7.0, F28, the hold's **set 8**, the set after switch-on; the owner: "lean, lean, and more leaning", "lean hard and counter
  with acceleration".)* Set 8 is set 7 (CT-54, CT-55, CT-56) with another plan for the drive. **Every start, stop and reversal leans to the plan's limit**: 10.5°
  (set 7: what the robot learnt it can brake with, about 8; in a limit run the VV of CT-60), and at most 12° in every run that is no limit run. The plan's
  acceleration is the lean's by the model (CT-47), bounded by what fits before the goal and by the room the command has: of 0.8 of the command a plan may count
  on, less what the speed already takes, over the drive's 0.148 s. A drive of less than 40 cm takes a share of the lean by its length, at least 0.3. The lean
  comes on at 150 counts a tick per s², and the plan comes up to its speed over the last 17 counts a tick (4.5 /s) so that the body is upright as it arrives.
  **A reversal is one lean**: rolling one way and ordered the other, the plan does not stop in between; the lean holds from the old speed through zero to the new.
  The room to catch (CT-54), the wall rules and every stop are set 7's. Sets 5 and 7 are 3.6.0's, tick for tick (`algorithm/live/same.py`: 24 runs, 143,222 ticks).
  **What left with 3.7.0** ([PR-36](02-protocol.md); the owner: "Sets 5 and 7 stay tick for tick; every other set may go, but keep the old law the guard needs"): sets 2, 3, 4
  and 6, the lab's programs 1, 3 and 4 and command `68`. CT-41's sets, CT-47's sets 2 and 3, CT-48, CT-50's set 4 and CT-52's set 6 describe the versions up to 3.6.0;
  sets 0 and 1 (the old law, which the guard gives the robot to) and the lab's pushes and random orders (`67 00 02`) stay.
  *(Simulated, 48 robots, flight 10's and flight 11's drive: the hard stop from 0.5 m/s stands in 0.73 and 0.69 s leaning 9.9 and 9.8°, set 7 in 0.77 and 0.74 s at
  8.1 and 8.0°; from 0.6 m/s back to 0.45 forward in 1.26 and 1.21 s, set 7 in 1.85 and 1.79. Not flown.)*
- **CT-56 A wheel that stands in a swing is no wall.** *(3.6.0, F27.)* Under the hold's **set 7** the rule that takes a wheel behind its plan for a wall by the body's
  jolt (the pitch rate above 25 °/s for 0.15 s while the wheel stands) counts the jolt only while the motor's effort is towards what would hold the wheel: its calmed
  torque the way it drives, less friction and less what its speed takes, is not below zero. The effort's own clause (800 PWM above), the touch by its jolt while the
  wheel rolls, the touch from the side and the wheel far behind its plan are as they were, and so is every set from 0 to 6. *(Why: a brisk start and a catch throw the
  body into the drive; it swings back, the wheel stands at the swing's turn while the body tips at 30 °/s, and the motor pulls the other way. That was taken for a
  wall, the answer to a wall is gentle, and the body fell: all three falls of set 7 in 192 simulated long runs of flight 11. Into real walls, 192 simulated runs
  under driving laws 1 and 3, soft walls and hard edges (`algorithm/live/walls.py`): felt as before, row for row.)*
- **CT-55 The law in every arc.** *(3.6.0, F27; the owner's order of 2026-12-30: "Slalom arcs asked below 0.2 m/s are steered by the rules. Let the arc wait for its
  speed or start the law lower. An arc cut by the next order is made up.")* Under the hold's **set 7**, which has set 6's plan and law for an arc (CT-52):
  **An arc waits.** A turn asked while a drive by distance speeds up, with the wheel still below the law's 15 counts a tick, is held back until the wheel has that
  speed, for at most 300 ticks; then the plan begins. A drive that is not speeding up towards it (it brakes, it rolls back, it is nearly there) does not wait.
  **An arc that is cut is made up.** When a new turn is ordered before the one under way is done, what that one had left is added to the new order (set 6 and before
  dropped it, CT-41). What is still owed when the drive ends is turned on the spot, as before.
  **A full circle is the rules'.** A turn of 180 deg or more is not given to the plan (under the law its wheels paid for about 147 of 360 deg, under the rules for
  about 275). **Not built**: a circle that begins wound to the far side.
- **CT-54 Room to catch itself.** *(3.6.0, F27; the owner's approval of 2026-12-30: "the drive's command may go up to 7,000 of 7,200, ONLY to catch a fall, never for
  a planned speed. All stops keep their meaning and their times; the stop for a drive at its limit follows the new limit." And: "planned speed <= top speed - dv ...
  put it into the planner as a law: the planned speed follows the room there is, battery included.")* Under the hold's set 7 only.
  **The law.** Front to back the body obeys `q'' = w2 q - c v'` (q the lean in deg, v the wheel's speed in counts a tick, [ALGORITHM.md](../ALGORITHM.md), chapter 2)
  and the wheel follows its command with the time constant tau. A body that leans q and tips at r is caught only if the wheel can still gain
  `dv = (w q + r)(1 + w tau) / c`, with `w = sqrt(w2)` (the derivation is in ALGORITHM.md, chapter 9; `algorithm/room.py` integrates the equations and finds the
  same dv within 0.3 %). With flight 10's numbers (w 6.6 /s, c 5.24 deg/s2 per count a tick per second, tau 0.146 s): 0.375 counts a tick for each deg/s of
  `w q + r`; the fall that must always be caught, 4 deg and 15 deg/s (`ROOM_LEAN`, `ROOM_TIPS`), takes 15.5 counts a tick, 0.21 m/s.
  **The plan's top speed** is what the wheel reaches at 7,000 PWM, by the strength the firmware has learnt of this drive (a low battery is a weak drive), less
  that dv; never above the 42 counts a tick that SF-5 leaves. **A plan gains speed** by at most `(top - speed) x w / (1 + w tau)` a second (3.36 /s): the lean that
  goes with a gain of speed needs room too. **A brake begins** only as hard as the wheel can run ahead for below 6,000 PWM (at least 10 counts a tick per second).
  **The command** is bounded at 6,000 PWM as ever, and at up to 7,000 (`DRIVE_CMD_CATCH`) only while the body falls: the bound opens by 250 PWM for each count a
  tick that `|w q + r| x 0.375` is beyond 2. No plan can ask for it. **SF-5's clause** "the drive command at its limit for 100 ticks" counts the limit of the tick
  it is in ([04-safety](04-safety.md)); every other stop is unchanged.
- **CT-53 Which way is forward.** *(3.6.0, F27; the owner's order of 2026-12-30: "Mend what is proven, make the rest harmless. Goal: within 5 degrees after 12 minutes
  in simulation, with a warming gyro and knocks.")* Under the hold's set 7 only; with another set every line of the attitude filter is as it was.
  **While it runs** nothing is learnt about the gyro's bias about the vertical from a body that balances (until 3.5.0 a line followed it by up to 0.03 deg/s, and
  what it followed was the body's own small turns), and the accelerometer no longer moves that bias. The bias is what the rest before the run found, and it goes with
  the sensor's own temperature along a slope: every rest (lying still, the motors off) is a point of the line bias against temperature; from two rests 0.5 deg apart
  on, the slope is their least-squares line, at most 2 counts a degree, kept until power-off. **Before the first run there is one rest and no slope.**
  **One scale.** The gyro's scale told by command 66 for the left and for the right (CT-33) becomes one for both ways: their mean, or the one that was told where
  the other is nothing. What one scale has wrong cancels in a run that turns as far left as right; two that differ do not.
  **With the motors off** the heading is no longer a sum that leaves out the turn about the axle: a direction fixed in the room is turned with the body as "up" is,
  and the heading is the angle from it to where the wheel points, read while the axle is within 60 deg of level. A robot rolled onto its side, turned there and stood
  up again knows how far it was turned.
- **CT-52 Arcs under the law.** *(3.5.0, F26; the owner's order of 2026-12-30: "TURNING UNDER THE LAW: firmware 3.5.0, a new set 6 ... a feedback works on what the
  motors can reach. Check it, then build it ... Sets 1, 4 and 5 stay tick for tick ... No stop changes.")* The hold's **set 6**: set 5 (CT-51) with one difference: an arc
  (a turn asked for while a drive rolls at 15 counts a tick, 0.20 m/s, or more) is steered by a plan and a law, not by the rules of CT-41. Sets 0 to 5 are 3.4.0's, tick for
  tick (`algorithm/live/same.py`). **Set 5 stays the set after switch-on**: set 6 is a choice (`67 01 06`, PR-31), because simulated it falls more often than set 5 in
  the fast eight on one of the two judges ([F26's log](../firmware/history/F26-LOG.md)). The design is `algorithm/turn.py` and [ALGORITHM.md, chapter 6](../ALGORITHM.md).
  **The law.** Sideways the model has nine states (roll, its rate, A − B, its acceleration, heading, its rate, A + B, its acceleration, the tyre's twist) and two
  inputs (the two accelerations asked of the reaction wheels, felt 4 ticks late). At a fixed speed one combination of them, the tie `l`, cannot be moved by any
  command. The feedback is the regulator of everything that is not the tie: with `Z` a basis of the states in which the tie is nothing, the gains are those of the
  linear-quadratic regulator of `(Z'AZ, Z'B)`, and `K = K_z Z' (I − e_c l'/l_c)` books an error in the tie on A + B, so that A + B's column of `K` is zero: the law
  never works against the one sum it cannot change. Tolerances: roll 0.5°, its rate 40 °/s, A − B 25, heading 1°, turn rate 40 °/s, A + B 80, both commands 300.
  Gains for 0.20, 0.30, 0.40 and 0.50 m/s (`ALG_T_K`), the nearest taken. The twist is not measured: the plan's own is used.
  **The plan.** A turn rate that comes on and goes off as `10x³ − 15x⁴ + 6x⁵` (flat in rate and in its change at both ends; 0.25 s, longer where the lean
  would change faster than 25 °/s), cruises at the rate of the asked circle at the speed the wheel has (never beyond `ARC_RATE_MOST`, never a lean beyond 11°), and
  goes off when what is left is what going off takes. It runs four ticks ahead of the course, as the commands are felt four ticks late. From the rate and its first
  two derivatives follow the lean `atan(v ω / g)` and its rate, A − B (`lean' / kr`), A + B's acceleration (the heading's equation, with the pull) and both
  commands; the law steers the error against them.
  **The observer round.** Heading, turn rate, A + B, its acceleration and the pull (the floor's constant ask of A + B, at most ±40 units/s²) are estimated by a
  steady Kalman filter from the gyro's heading, its rate and the encoders, with the tyre's damping and the lean's push as known inputs; it rests on the sensors
  while the wheel does not roll.
  **The planner's purse.** Before an arc begins its price is reckoned: 1.3 times `alg_turn_price(speed)` units of A + B a degree (1.1 at 0.27 m/s, 0.7 at 0.41),
  less what the pull pays in its time. The room is what the fuller wheel has left below 84 units (a wheel carries half of A + B and half of A − B), less 8. An
  arc that does not fit is flown slower if the pull then pays for it (at most twice the time), else **cut before it begins** (note 5); what was cut is owed and
  made on the spot once the drive is over, as under set 4. Less than 4° left is left to the rules.
  **The hand-over.** The plan begins only at 15 counts a tick or more; below 9, or once a wheel is beyond 84 units on the side the arc winds it to, the rules of
  CT-41 have the arc back from where it is. Turns on the spot, sweeps, "come home" and the heading's hold while it rolls straight are the rules', as before.
  **Not built**: a figure does not start wound to the far side (the firmware learns of an arc when it is asked, and by then the drive rolls), so a full circle of
  15 cm from wheels at rest is cut to about 150° of its 360°. No stop is changed.
- **CT-51 The set that rides.** *(3.4.0, F25; the owner's order of 2026-12-29: "a 1.46 m leg speeds up in 1.3 s, then brakes for 3.2 s with about 1 degree of lean; only a
  reversal brakes hard. Find why and mend it for every drive ... The new behaviour is a set of its own, on after switch-on; sets 0 to 4 stay tick for tick".)* The hold's
  set 5: set 4 (CT-50) with another plan for the speed. It is the set after switch-on; sets 0 to 4 are 3.3.0's, tick for tick (`algorithm/live/same.py` compares every
  value of every tick with 3.3.0's own source). **Why 3.3.0 braked for 3 s**: a drive by distance ended by letting its own stick go 0.2 s early, a released stick's plan
  came down at 16 counts a tick a second (1.8° of lean) and crept in at 8 /s, and a square-root leash held the speed down for the last 60 cm; only a plan that had to turn
  round slowed at 45. **Under set 5**: (a) *every plan that gets slower or turns round brakes at 80 counts a tick a second* (8.9° of lean planned; jerk 600; eased below 8
  counts a tick), whatever ended it: a goal reached, a stick let go, a new order, "come home"; not at a wall, in a step back to its place, with a lost link's stop, in a
  drive with an arc or beyond 3° of lean sideways (there as set 4). (b) *A drive by distance ends by its stopping distance*: it brakes when what is left is what the brake
  takes from this speed, and no leash slows it before. (c) *The law is told the lean as it is to come on*: the plan's change of speed without its corners (a lag of 6
  ticks), the rate at which that lean changes, the wheel's speed that goes with that rate (rate / c beside the plan: the wheel runs ahead to lean the body back) and the
  place that goes with that speed; and the command's reference holds what the lean's own acceleration and the drive's slowness above 0.2 m/s (125 ms for the 34 the law
  is designed with) take. Without them the wheel ran against its limit and 7 of 16 simulated robots fell in the start. (d) *It speeds up at 45 counts a tick a second up
  to 24 counts a tick*, tapering to the top, and waits for a wheel that is behind by more than 10 counts a tick or a command near its end, smoothly (the halving of sets
  0 to 4 made the guard strike). (e) *Top speed*: with driving law 3 the goal is 42 counts a tick (0.56 m/s), 10 below the fastest the motor turns the wheel and below
  SF-5; A + B beyond 70 takes 0.5 counts a tick for each unit. 45 was tried: the guard struck and legs ended 50 cm long. (f) *Its own lean for an acceleration*: the
  model says lean = −c / w² × acceleration; a robot whose numbers are 15 to 20 % off gains speed up to 1.4 times as fast as its plan for that lean, and plan and wheel
  fought until it fell (2 robots of 48, in every run). The pitch's equation gives the ratio whatever the motor does: over a change of speed from one quiet lean to the
  next, the sum of the lean is that ratio times the speed the wheel gained. Each change of 12 counts a tick or more gives a reading; 0.4 of it is taken, within 70 to
  130 per cent of the computed lean (the bound of F23's approval); RAM only, kept until power-off, told in note 29. **Until the first reading (the first change of speed
  after switch-on) set 5 drives as set 4.** A robot that needs more lean than computed brakes that much less hard, at the same lean. (g) *After a guard's strike* the
  robot is ridden again as soon as the algorithm has it back, and a strike is forgiven after a minute without one (under set 4 one strike made the rest of a run
  gentle); a brake under way when the old law takes over goes on at 45. (h) *A drive without an arc that stands more than 3 cm from its goal drives on to it*, at most
  twice. (i) A command at its end for 0.1 s eases the brake, down to a quarter, before SF-5 ends the run. (j) **Turning is not under the law yet; three of its rules are mended in this set** (the owner, F25: "if it does not beat the old rules by the numbers, leave it off";
  these do, simulated). *An arc ends by where the heading will be*: its course is at its end 0.08 s of its rate early (at most 12°), and the rate that is left carries the body there (the sets before: the
  course ended while the body still turned at 30 °/s, and 0.1 s later every arc of the slalom was 4 to 8° too far; flight 9: 8 to 15°). *The asked radius at once* (`67 02 RR`: no arc of the radius before
  it is needed). *Once its arc is over a drive brakes as every drive of this set* (as set 4 it crept on for 4 s and 32 cm after a quarter circle); while the arc goes round the drive plans and brakes as
  set 4 does. **SF-1 is 20° front to back while it brakes** (04-safety).
  SIMULATED on both judges (play with `params.json` and with `params-flight9.json`), 100 robots each: the leg of 1.46 m in 3.9 and 4.2 s (set 4: 6.4 and 6.1), braking
  0.55 and 0.63 s at 8.5 and 9.2° (3.2 s at 1.2°); from 0.50 m/s it stands after 0.60 s (0.86 and 0.91), 20 cm on; furthest past its goal 2.4 cm, standing 1.0 cm from
  it; fell 0 and 1 of 200. Flight 9's six fast patterns, 48 robots: score 86 and 86 (set 4: 80 and 82), hard stops 94 and 93 (67 and 62); runs not whole 1 and 11 of 288
  (set 4: 2 and 4), six of them falls, nine of the eleven on two robots that are 13 to 19 % off in four numbers at once. Arcs of the slalom within 4°: 97 and 92 in 100 (set 4: 47 and 41). Tests: `test_control.c` (f25_rides), `test_sf_run.c`,
  `test_commands.c`, `algorithm/live/brake.py`, `algorithm/live/same.py`.
- **CT-50 The set that always answers.** *(3.3.0, F24; the owner: "The robot must never ignore a command because it is busy balancing. Balance and motion
  are one job ... A limit stays only if it is a proven physical maximum.")* The hold's set 4: the algorithm of CT-47 without the hum, with other rules
  around it. Sets 0 to 3 are 3.2.0's, tick for tick. **Under set 4**: (a) *no wait before a move*: a drive does not wait until it faces its course, nor until its wheels are let
  down or calm (CT-35, DRIVE_WAITS, READY_*, GO_LETS, GO_FACES, HOME_WAITS); a turn is made with what the wheels have now, up to 45° of it, and the rest as they allow; the newest order
  wins (PR-29). (b) *How it sets out*: the plan gains 45 counts a tick a second below 12 (jerk 200), so the lean comes first and carries the start; a
  reversal takes the same. (c) *How fast it may go is what the motors have left, not a fixed number*: 14 counts a tick below the fastest the motor can
  turn the wheel as learned while it rolls, and below SF-5 (what a catch of 3° takes on the weakest of 12 robots: `algorithm/live/edge.py`); less as A + B passes 110 units
  (0.35 counts a tick for each more, down to 14); a turn while it rolls no faster than 1500 °/s · counts a tick; an arc ends while A − B still has 15 units for each degree it
  leans. (d) *No leash*: a held drive keeps its speed however far it goes. (e) *A wall* is felt when the wheel stands (under 1.5 counts a tick, or a quarter of the plan) for 0.15 s, not when it lags. (f) *The rest of an arc* that its
  wheels could not pay for is owed, and made on the spot once the drive is over; a newer order, the stick, a wall or a stop ends the debt.
  (g) *Standing with nothing asked*, A + B beyond 60 is let down at 45 units/s (beyond 115 at 16 in the other sets). (h) *The guard* no longer goes by lean or by one hard shove: the old law gets the robot when the body swings to and fro, five times past
  15 °/s front to back or 8 °/s sideways, each within half a second; the third time in a run it keeps it, and at once if it swings while it stands with nothing asked for 0.5 s. For the first 1.5 s of standing in a run
  CT-47's closer guard watches. While the old law has the robot, or on a slack belt, it still answers, but sets out at 20 counts a tick a second. All stops of
  04-safety hold as they are. Tests: `test_control.c`, `test_commands.c`, the model tests, `algorithm/live/response.py` and `day.py`.
- **CT-49 A drive in which an arc is expected sets out wound for it.** *(3.2.0, F23; the owner: "begin wound to the right side". [ALGORITHM.md](../ALGORITHM.md),
  chapters 6 and 8.)* A turn to the left takes A + B down and one to the right takes it up, a degree for a price that no command can change; so an
  arc's purse is what lies between where A + B sets out and its far end. A drive by distance forward, under a turning law 1 to 3, sets out with A + B
  at +45 (rolling winds it that way: CT-35's most) if the drive by distance before it began with an arc to the left, at −70 if with one to the right
  (with a pull that winds A + B down instead: +70 and −45), within 15 at once and otherwise let there standing, as CT-35 lets it down. A drive by distance
  without an arc ends the expectation, and so does the run's end; a drive that goes on after spent wheels is made ready as before (CT-35, CT-46).
  Test: simulated (`algorithm/fly.py day --only circles`).

## Soft start

- **CT-13** *(2.2.0, F6: rewritten; the stop rule is [SF-14](04-safety.md).)* A start enters Starting, stage *in the hand*. The motor commands ramp
  from 0 to full authority over 0.25 s *(default)*. **In the hand the law is gentle**: it aims at the zeros as ever, but keeps the opposed flywheel speed
  (A − B) within 24 and the drive wheel within 8, and once a wheel has gone half of its bound the law's target gives way to where the hands hold the
  body (it follows the lean at 20 a second). A wheel at a steady speed pushes nobody. **Free** (the body fell, or it is tried): the whole law, and the
  target returns to the zero at 20 °/s; that is the catch. Felt hands make the law gentle again. Then Running (SF-14 says when).
  *(2.4.0, F8: **the catch has the wheels' full strength.** For the first 0.5 s out of the hand the opposed acceleration may be 3000 units/s² in place of 1500, and the target
  returns at 60 °/s. On flight 1's black boxes the wheels sat at their bound in the hand for 0.2 s while the body fell from 3.9° to 5.3°, and the catch then asked for a third
  of what the motors have. A start that is taken while the body already falls (SF-13) begins free.)*
- What that gives on the model (`easy_start.py`; F6-LOG, part B): let go within 2° sideways or 3° front to back of its balance point every robot is
  caught and stands, at 3° sideways or 4° front to back 39 of 40; the reaction wheels are back under 20 within about 3 s in the middle and 8 s at most. With hands like the owner's,
  about three starts of four end standing.
- *(Until 2.1.1: the opposed speed was held within ±25 until the body answered, and a start held for 2.0 s, or run up to 60 against hands, ended
  with reason 11.)*
- *(2.0.1, BD5 finding 3)* A run begins where the hands hold the body: the roll target starts at the held angle, at most 1° from the estimate of CT-14
  (with feature bit 0 off: at the zero, as before), and the pitch trim at the held angle, at most 1° from the zero.
- A start let go at its balance point at once or half a second later goes on to balance with no flywheel above 40 (model test M3). In the
  recordings, every held start of 1.0.0 ran the flywheels to 92 to 101.

## Balance point

- **CT-14** While running and calm, the firmware estimates the roll balance point: it moves its roll target slowly, at most 0.03 °/s
  *(default)* and at most 1.5° from the zeros *(3.0.0: 2.2°; a floor that moves the balance point by 2° within a wheel's turn or two left the estimate at its limit)*, so that the mean opposed flywheel speed goes to its idle value: 0 until 2.0.0; *(2.0.1)* ±10 a wheel,
  opposite ways, the way they turn, so that no flywheel stands still (a motor near standstill must be reversed for every small correction). The estimate is kept from one run to
  the next until power-off (1.0.0 forgot it at each stop), is the start target of the next run, and is reported in F2. Command `24` makes
  it the zeros. A pitch estimate from the drive wheel's mean command is *should*.
- Replayed on the recordings (test R5), the estimate after 10 s of calm standing lies within 0.1° of the run's mean lean: s4-03 3.48,
  s4-09 3.58, s5-00 3.11, u10-7 3.05.

## Zero calibration

- **CT-15 By command, waiting for calm** (`C1` or command `20`). The firmware waits up to 10 s for a calm stretch and then averages
  roll and pitch over 5 s. Calm: over the 5 s each flywheel's speed changes by at most 10 net, roll varies with a standard deviation of
  at most 0.5°, no direction and no turn. If calm breaks, the 5 s start again; if no full window fits in 15 s, the calibration is refused
  (flag 16, event outcome 3). A result more than 2° from the factory zeros is refused. A taken result goes into RAM (flag 4) and becomes
  the start target and the estimate of CT-14. A direction, a stop or a fault cancels it (flag 16, outcome 2).
  *(S24: how exact: within 0.15° of the true balance point in 95 % of the runs, accepted by CoS decision 2026-12-21, Q57; test M10.)*
  - Replay test R6: `C1` at 1.7 s in run s5-00 (where 1.0.0 refused it because the flywheels were still settling) is taken by 8.0 s with
    roll 3.07 ± 0.05; in run s4-03 it is taken with roll 3.49 ± 0.05.
- **By value**: commands `22` and `23` with the motors off. **Factory zeros**: `C2`. **Saved**: only by command `30`
  ([06-storage.md](06-storage.md)).

## Gains

- **CT-16** The firmware has exactly 15 gains, shown on settings pages 1 to 3 in a fixed order. The firmware's documentation gives
  each slot's meaning, unit, built-in value and bounds. Values are non-negative integers below 100000 (the settings frame carries digits
  only); signs live in the control law. No gain value within its bounds may weaken a safety rule.

## The drive belt

*(Added in S5, 2026-12-15, on the owner's work order: the drive belt has slack, and the motor's push came too late and too hard.)*

- **CT-18** The encoder sits on the motor, in front of a belt with slack ([belt.md](../research/data-pack/results/belt.md): 8 to 10
  counts). The firmware follows the motor through that slack. When the law asks for a push towards the loose side, it first closes the
  gap with a **gentle push**: never more than 900 PWM, aimed at a small motor speed. The moment the belt is tight, the law has the motor
  again. Commands given while the gap is open do not count as under way to the body. While the belt is tight nothing is different.
- Two settings, on page 6 ([PR-18](02-protocol.md#page-6-the-drive-belt)), non-negative integers, RAM until saved:

| Slot | Setting | Unit | Built-in | Bounds |
|---|---|---|---|---|
| G | slack of the belt; 0 = no gentle push | 0.1 counts | 85 *(3.0.0: 10, the belt with its tension wheel; it is where the belief of CT-38 begins)* | 0 to 200 |
| H | largest change of the drive command | PWM per tick | 380 | 250 to 1000 |

- H never allows more than CT-8 does (1000). Neither setting can weaken a safety rule: the drive wheel's rules ([SF-5](04-safety.md)) read
  the encoder and the command, not these. A slack or a limit set anywhere within the bounds must not make the
  nominal robot fall (test M13).

## Features

- **CT-17** Command `40` switches control features off for comparison runs, RAM only, motors off: bit 0 balance-point estimate, bit 1
  heading hold, bit 2 common-speed bleed. All on after power-on. Safety rules, soft start and the held-start check cannot be switched off.
