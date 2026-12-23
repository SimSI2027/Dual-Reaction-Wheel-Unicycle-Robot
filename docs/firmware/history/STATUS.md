# Open firmware 2.0.0 for the Dual-Reaction-Wheel Unicycle Robot: status

*As of 2026-12-19, after session S18.*

**In simulation it balances, drives and turns. It has never run on the robot.** Everything below was built and tested on a PC.

![The simulated robot from the side and from behind: started in the hand, let go, pushed twice, driven forward](../figures/simulated-robot.gif)

*Our own plain drawing of one simulated run. The lean is drawn five times larger than it is.*

## New in S18

Details: [S18-LOG](S18-LOG.md).

- **A start must be calmer and more upright**: within 2° sideways (3° front to back), moved by less than 0.4° in the last half second. Played through the firmware, the recorded start that failed is refused and the 17 others since 2026-12-14 are taken.
  Of the first day's 15 hand-held starts 14 would be refused.
- **Bench day 2 needs one session only**: the build reads the measured values from a file and writes nothing into the firmware's folder. A delay under 2 ms or a reaction wheel that counts the wrong way stops it.
- **No update can begin while no key is built in**, so it cannot destroy the only program either.
- **A recording shows the soft start** now: the state frame also comes just after every change of mode.
- **Proven in simulation, not in the robot's program**: wheels let down as fast as the floor holds. A full turn then takes 50 to 59 s instead of 62 to 117.
- **Found**: a small rocking and the jolt at the start both come from the angle sensor's delay. Bench day 2 measures it.

## New in S13

Details: [S13-LOG](S13-LOG.md).

- **Eleven values of the real board are in** (bench day 1). On a simulated robot wired like the real one, the finished program stands, takes a push and drives forward. With one direction wrong it falls at once.
- **Five things are still open**, and a build for the robot refuses until all are in: the drive direction seen right, wheel size (two values), sensor height, sensor delay. [BENCH-DAY-2](BENCH-DAY-2.md) measures them; one script checks them, builds and prints the checksum. *(S21: four of the five are in and good enough. F2: the fifth, the delay, is computed from the sensor's settings and proven in simulation, no longer measured: [F2-LOG](F2-LOG.md), [BENCH-DAY-4](BENCH-DAY-4.md).)*
- **The plant model describes the robot of bench day 1** as well as the older recordings, or better. Fitted again with the new runs it is the same.
- **That fitted model just missed two tests**: a 360° turn on a floor with much grip (123 s, limit 118) and the margin front to back (3.57, limit 3.5). It is not in use; the one in use passes. Turning is the weak spot, not standing.
  *(S17: the full turn is repaired, at most 117 s in 19 of 20 runs, and tested for good. A single burst there still turns 11.7° instead of 12: [Q37](../../../firmware/QUESTIONS.md), for the owner.)*
- **The bench program's own delay test could call a late sensor good.** Replaced by a better one on the PC before it was relied on.
- **The angle sensor's clock** keeps its 400 kHz limit now (Q35). A control step takes 1.41 ms of 2.0.

## New in S12

Details: [S12-LOG](S12-LOG.md).

- **On a slippery floor it keeps its heading** (Q34). Before, 27 of 1000 simulated robots slowly turned away while they stood, the worst five times round in 5 minutes. Now 7 end up more than 20° off, the worst 36°.
- **New recordings become part of the project with one command**: checked, put into the [data pack](../../research/data-pack/README.md#new-recordings), the plant model fitted again and the acceptance tests run on it. Proven on a made-up robot whose numbers
  the fit found again. The app's own export (0.6.2) goes through it too. A recording of the real robot has not; there is none yet.
- **All simulations again**, on the same robots as in S11. The belt model: no set worse. The older drive model: 2 to 7 more falls in 10,000.
- **Decided by the owner:** a robot held loosely may go on balancing (Q32). Stop it with Space or by saying "stop", never by grabbing.

## New in S11

Details: [S11-LOG](S11-LOG.md).

- **A lifted robot whose drive wheel works in vain is stopped after 1 s**, also with a weak motor (Q29). As first written the rule stopped 6 healthy robots of 20,000 on a heavy carpet. It now makes one exception: while the joystick drives the robot
  and it leans into the work. Result: **no healthy robot stopped in 160,000** (carpet, slopes, weak motors, pushes, starts).
- **A warm gyro hardly turns the robot any more**: 3° a minute instead of about 50. The firmware uses the sensor's own thermometer. How well the real one follows is for the bench to show.
- **The whole campaign again**, on 90,000 new robots, 20,000 more with a fault each and 600 half hours. All figures here are from it.
- **Found, and still so:**
  - Hands that hold it loosely let it go on balancing between them; it is then often not stopped (Q32, accepted).
  - On a heavy carpet or with weak motors many simulated robots fall on a long drive. So the first long drive: hard floor, full battery.

## New in S9: every simulation harder, and what broke

Details: [S9-LOG](S9-LOG.md), [TRIG-STUDY](../TRIG-STUDY.md).

- **The simulation uses the full motion of the body now**, no small angles, and leaning, pitching and turning act on each other as they do in the recordings.
- **Of eight changes with exact sines only one was worth it**: the heading. It used to count the swaying of the body as turning.
- **90,000 made-up robots, 20,000 more with a fault each, 600 half hours.** What they found and what was fixed:
  - Motors that get warm and weak made one robot in three fall within half an hour. The firmware now learns what each reaction wheel lacks: 296 of 300 stand, before 190.
  - It starts driving more gently, 2 s to full speed instead of 1.2 (older drive model: 4 instead of 26 of 10,000 fall).
  - A blocked reaction wheel is noticed within 0.9 s, whatever the body does. Once it took 1.3 s.
  - The message "run ended" could get lost on the USB port. It is sent again now. The motors were never affected.
- **The longest control step fell from 1.75 to 1.39 ms** (limit 2.0).
- **Grabbed robots, decided in S10** ([FABLE-S10](FABLE-S10.md)): a robot held calmly whose wheels rest is no hazard and is not stopped; once the wheels run, it is stopped within 2 s. The tests say so now.
- **Found in S10:** a warm gyro kept the reaction wheels spinning for no reason (repaired), and a lifted robot with a weak drive motor could run its wheel unseen (closed in S11). All questions: [QUESTIONS](../../../firmware/QUESTIONS.md).

## What changed since the review

An independent review ([REVIEW-S6](REVIEW-S6.md)) found no way to start the motors uninvited, but named weaknesses. They are dealt with ([S7-LOG](S7-LOG.md)):

- **There is a bench program now.** It measures what is still unknown about the board. It cannot start or balance the robot; that code is not in it. [BENCH-GUIDE.md](../BENCH-GUIDE.md) leads through the day.
- **A start with the drive wheel in the air** ends by itself, mostly within half a second, at most after 2.
- **Grabbed or lifted while it balances**, it stops within about 3 seconds. Before, the wheels often ran on.
- **Missing or wrong sensor readings** are noticed. A single one does no harm, many stop the robot.
- **It copes better with a late sensor.** That was the weakest point. 5 ms more are now borne with room, 10 ms without falling over in almost every case.
- **Calibration and turns no longer pass their tests by luck**: both are judged over 20 runs with different noise.

## What it is

A new firmware, and an update bootloader, for a robot that stands on one drive wheel and keeps itself upright with two reaction
wheels (A and B). It is MIT-licensed and written under [clean-room rules](../../firmware-spec/CLEANROOM.md): from this project's
own [specification](../../firmware-spec/README.md) and [recordings](../../research/data-pack/README.md), without the vendor's
program, source or libraries.

It is meant to keep what the [app](../../../README.md) already does with the robot, and to add what the original lacks: it stops
by itself when the link is lost, when a wheel runs away, when the sensor freezes or when the robot tips over, and it can be
updated over Bluetooth with signed images.

## What it does in simulation

### Balance, started in the hand

![Started one degree off balance and let go: within about two seconds it stands, and the reaction wheels are nearly at rest](../figures/start-in-hand.svg)

From three seconds after it is let go, it stays within 0.3° sideways and 0.6° front to back, and the reaction wheels stay at 5 or less.
If the hands never let go, it gives up after 2.0 s and says why ("held start"), instead of winding up the wheels.

### Pushes

![A push from the side and one from behind: the lean stays below 4 degrees and the wheels come back to rest](../figures/push-recovery.svg)

These pushes lean it by 1.5° and 3.2°. It is back within 1° in under a second, and four seconds later the wheels are at rest.

### Belt slack and the smooth push

On the real robot the drive motor's push came too late and too hard. The reason is the drive belt: it has slack. When the motor changes direction, it first
spins freely through the slack and then hits the load all at once. **The recordings show how much: the motor turns 8 to 10 encoder steps before the belt
is tight, and the body feels a change of direction only about 0.1 s after the command.**

The firmware now knows where in the slack the belt is. Before it pushes the other way, it closes the gap with a short, gentle push. Once the belt is
tight, the balance control takes over again. Its command may also change only so fast.

![The same push before and now: before, the belt snaps tight and hits the body with 10 degrees per second at once; now the hit is half of that](../figures/belt-slack.svg)

*Simulated, the same push from behind at second 0. Over 20 such runs the hardest hit falls from 10.5 to 3.8, the lean after the push from 4.5° to 2.8°, and
the swaying while it just stands is more than halved.*

With the measured slack in the simulation, the old control kept only 655 of 1000 robots standing; **now 997 stand, and the other three never started.**
Two settings can be changed on the robot once the app has a page for them: the slack (after the belt is tightened) and how fast the motor command may change.
The limit on that change helps only together with the gentle push; alone it makes a slack belt worse. Details: [CONTROL.md](../CONTROL.md#the-slack-drive-belt).

### A turn of 360°

![Heading over time during a turn of 360 degrees: steps of about 15 degrees; after 62 seconds it stands at the new heading](../figures/turn-360.svg)

A turn is made of short bursts. Between two bursts the reaction wheels slow down again. 360° takes about a minute, and the robot then
keeps the new heading. Faster would need more wheel speed than the safety rules allow.

### A thousand different robots

No two robots are alike, and the model is only a fit. So 1000 made-up robots were each simulated for 74 seconds with every number of
the model changed by up to 20 %, more or less sensor noise, a balance point anywhere from 2.5° to 3.6°, pushes, a drive and a turn.
None of them had been used to choose the settings. There are two models of the drive: one with the slack belt, and an older one without, kept as a
second opinion:

| Sensor delay | Robots | Stood, slack belt | Stood, older model |
|---|---|---|---|
| as identified from the recordings | 340 | 339 | 339 |
| 5 ms more | 322 | 321 | 321 |
| 10 ms more | 338 | 334 | 334 |

Nobody fell; the 6 missing ones refused to start because their sensor was too noisy. Of 10,000 others 5 fell with the belt and 5 with the older model. The middle robot swayed by 0.1° sideways and 0.2° front to
back, and the fastest reaction wheel of all reached 69 (70 with the older model) (the rules stop at 85). 978 finished a 90° turn in the time given. In figures: [CONTROL.md](../CONTROL.md).

**What this says:** the design has room for a robot that differs from the model. **Delay is still the thing to watch**: with a sensor 15 ms later than
the recordings suggest, 53 of 10,000 fall, with the older model 321. So that is the first thing to measure on the real one. And expect a small rocking at rest; the calculation says so.

## How sure is this?

- **The program for the chip was tested, not only its source.** The finished binary runs on an emulated processor with our own model
  of the chip around it. There it balances the simulated robot and gives exactly the same motor commands as the PC build, in all 6,100
  control steps compared.
- **The tests**: 25 test programs with about 26 million checks (nearly all of them damaged and random bytes for the frame parser),
  all 29 simulation tests (most of them on both drive models), 30 recorded runs replayed through the safety rules, 84 checks on the binaries. On the emulated chip also: every
  safety rule with its fault, random bytes, the battery cut during updates, and the whole bench day. The state after S5, test by
  test: [ACCEPTANCE-S5.md](ACCEPTANCE-S5.md); what came since: [S7-LOG.md](S7-LOG.md), [S9-LOG.md](S9-LOG.md), [S11-LOG.md](S11-LOG.md), [S12-LOG.md](S12-LOG.md).
- **Calibration** lands within 0.1° of the balance point and **a full turn** within 2° in at least 19 of 20 simulated runs; the old limits were kept ([Q23](../../../firmware/QUESTIONS.md)).
- **What the simulation cannot say**: how much the real robot sways, how its drive motor sticks at low speed, what a real carpet (it has a simple one now) and a weak battery
  do, and whether its belt behaves like the modelled one. Standing in simulation does not mean it will stand well.

## What works and is tested

| Part | What it does |
|---|---|
| Safety rules | tilt, battery, wheel speeds, motor commands, dead-man (3.0 s), sensor faults, late control steps, held start, drive wheel in the air, wheels held fast for too long, a value that is no number, watchdog lockout; start checks with a reason for every refusal; one gate between the control law and the motors |
| Attitude filter | roll, pitch and heading from the raw sensor, freed of the drive wheel's acceleration: 0.2° off while driving (the first stand-in: 2.2°) |
| Control law | balance, drive, turns in bursts, heading hold, soft start, balance-point estimate, calibration that waits for calm ([design and margins](../CONTROL.md)) |
| Commands and status | the app's frames, the new commands, the status line, the USB telemetry |
| Settings | 15 gains and two belt settings with limits, the zeros, save to EEPROM that survives a power cut at any byte |
| Hardware layer | clocks, motor outputs, encoders, sensor, serial links, watchdog, written from the chip's public manuals |
| Update bootloader | signed images (Ed25519) over Bluetooth, a trial start, return to the old firmware if the new one does not confirm itself |

### The safety rules on real recordings

![Thirty recorded runs; the rules would stop five of them: one tilt, one reaction-wheel runaway, three held starts](../figures/replay-stop-rules.svg)

The rules only watch here; they did not drive these runs.

### Time for one control step

![The longest control step takes about 1.41 ms, the limit is 2 ms](../figures/time-budget.svg)

An estimate from the emulated processor, deliberately on the high side. Sizes and method: [BUDGET.md](../BUDGET.md). The real time is
measured on the bench.

### Power cut while the bootloader writes

![The power is cut after every flash operation; the old or the new state is always readable](../figures/bootloader-power-cut.svg)

The bootloader keeps track of which firmware to start in a small journal. The test cuts the power after every step of a write,
with a torn half-word, and reads it back. On the emulated chip the power was also cut during whole updates: the old firmware always
started again.

## What is missing

| Missing | Without it |
|---|---|
| No value of this board is open any more: four are read and within what simulation allows ([S21](S21-LOG.md)), and the sensor's delay is computed, 8.1 ms at its worst with margin ([F2](F2-LOG.md)). `fill_and_build.py` puts them in on the day | a build for the robot refuses to compile; all tests use invented values |
| Every test on the real chip and the real robot | nothing here is proven outside the PC |
| The owner's signing key | the bootloader accepts no update |
| Small changes in the app | [APP-CHANGES.md](../APP-CHANGES.md) |

## Road to the first standing test

1. **Independent review** and its fixes: done.
2. **Bench tests** with the bench program, robot lying down, each step approved by the owner ([BENCH-GUIDE.md](../BENCH-GUIDE.md)): motors stay off through resets, sensor and encoder
   directions, the one short powered motor test, sensor delay, step time, save, update and fall-back. The open board values are filled
   in here.
3. **Writing it to the robot**, only with the owner's approval. The original program is backed up first, and writing it back
   has been proven.
4. **First standing test**, through the app's normal arming flow, with the owner beside the robot.

## Figures

Made by `python firmware/scripts/figures.py` (needs `firmware/requirements-tools.txt`); the thousand robots by
`python firmware/scripts/monte_carlo.py --first 1000`, with `--older-drive` for the second model; the 90,000 by `campaign.py`, the faults by `fault_campaign.py`, the half hours by `soak.py`.
