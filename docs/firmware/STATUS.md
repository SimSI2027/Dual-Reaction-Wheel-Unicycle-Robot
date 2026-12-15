# Open firmware 2.0.0 for the reaction-wheel unicycle: status

*As of 2026-12-15.*

**In simulation it balances, drives and turns. It has never run on the robot.** Everything below was built and tested on a PC.

![The simulated robot from the side and from behind: started in the hand, let go, pushed twice, driven forward](figures/simulated-robot.gif)

*Our own plain drawing of one simulated run. The lean is drawn five times larger than it is.*

## What it is

A new firmware, and an update bootloader, for a robot that stands on one drive wheel and keeps itself upright with two reaction
wheels (A and B). It is MIT-licensed and written under [clean-room rules](../firmware-spec/CLEANROOM.md): from this project's
own [specification](../firmware-spec/README.md) and [recordings](../research/data-pack/README.md), without the vendor's
program, source or libraries.

It is meant to keep what the [app](../../README.md) already does with the robot, and to add what the original lacks: it stops
by itself when the link is lost, when a wheel runs away, when the sensor freezes or when the robot tips over, and it can be
updated over Bluetooth with signed images.

## What it does in simulation

### Balance, started in the hand

![Started one degree off balance and let go: within about two seconds it stands, and the reaction wheels are nearly at rest](figures/start-in-hand.svg)

From three seconds after it is let go, it stays within 0.3° sideways and 0.8° front to back, and the reaction wheels stay below 5.
If the hands never let go, it gives up after 2.0 s and says why ("held start"), instead of winding up the wheels.

### Pushes

![A push from the side and one from behind: the lean stays below 2.5 degrees and the wheels come back to rest](figures/push-recovery.svg)

These pushes lean it by 1.4° and 2.2°. It is back within 1° in under a second, and four seconds later the wheels are at rest.

### A turn of 360°

![Heading over time during a turn of 360 degrees: steps of about 15 degrees; after 63 seconds it stands at the new heading](figures/turn-360.svg)

A turn is made of short bursts. Between two bursts the reaction wheels slow down again. 360° takes about a minute, and the robot then
keeps the new heading. Faster would need more wheel speed than the safety rules allow.

### A thousand different robots

No two robots are alike, and the model is only a fit. So 1000 made-up robots were each simulated for 74 seconds with every number of
the model changed by up to 20 %, more or less sensor noise, a balance point anywhere from 2.5° to 3.6°, pushes, a drive and a turn.
None of them had been used to choose the settings:

| Sensor delay | Robots | Stood to the end |
|---|---|---|
| as identified from the recordings | 340 | 338 (one refused to start; one rocked front to back and was stopped when its drive wheel ran away) |
| 5 ms more | 322 | 321 (one refused to start) |
| 10 ms more | 338 | 294 (40 fell, 4 refused to start) |

Of the 953 that stood, the middle one swayed by 0.1° sideways and 0.3° front to back, and the fastest reaction wheel of all reached 65 (the
rules stop at 85). 935 finished a 90° turn in the time given. In figures: [CONTROL.md](CONTROL.md).

**What this says:** the design has room for a robot that differs from the model. **The weak point is delay**: if the sensor's signal
is 10 ms later than the recordings suggest, some robots fall. So that is the first thing to measure on the real one.

## How sure is this?

- **The program for the chip was tested, not only its source.** The finished binary runs on an emulated processor with our own model
  of the chip around it. There it balances the simulated robot and gives exactly the same motor commands as the PC build, in all 6,100
  control steps compared.
- **The tests**: 19 test programs with about 24 million checks (nearly all of them damaged and random bytes for the frame parser),
  16 of 17 simulation tests, 30 recorded runs replayed through the safety rules, 45 checks on the binaries. Test by test:
  [ACCEPTANCE-S4.md](ACCEPTANCE-S4.md).
- **One test is not met**: the drive wheel should be at rest three seconds after a drive. As the specification words it, not even the
  recorded robot manages that, because the same wheel keeps it upright. A wording that can be measured waits for the owner
  ([Q22](../../firmware/QUESTIONS.md)).
- **What the simulation cannot say**: how much the real robot sways, how its drive motor sticks at low speed, what carpet, slack belts
  and a weak battery do. Standing in simulation does not mean it will stand well.

## What works and is tested

| Part | What it does |
|---|---|
| Safety rules | tilt, battery, wheel speeds, motor commands, dead-man (3.0 s), sensor faults, late control steps, held start, watchdog lockout; start checks with a reason for every refusal; one gate between the control law and the motors |
| Attitude filter | roll, pitch and heading from the raw sensor, freed of the drive wheel's acceleration: 0.2° off while driving (the first stand-in: 2.2°) |
| Control law | balance, drive, turns in bursts, heading hold, soft start, balance-point estimate, calibration that waits for calm ([design and margins](CONTROL.md)) |
| Commands and status | the app's frames, the new commands, the status line, the USB telemetry |
| Settings | 15 gains with limits, the zeros, save to EEPROM that survives a power cut at any byte |
| Hardware layer | clocks, motor outputs, encoders, sensor, serial links, watchdog, written from the chip's public manuals |
| Update bootloader | signed images (Ed25519) over Bluetooth, a trial start, return to the old firmware if the new one does not confirm itself |

### The safety rules on real recordings

![Thirty recorded runs; the rules would stop five of them: one tilt, one reaction-wheel runaway, three held starts](figures/replay-stop-rules.svg)

The rules only watch here; they did not drive these runs.

### Time for one control step

![The longest control step takes about 1.6 ms, the limit is 2 ms](figures/time-budget.svg)

An estimate from the emulated processor, deliberately on the high side. Sizes and method: [BUDGET.md](BUDGET.md). The real time is
measured on the bench.

### Power cut while the bootloader writes

![The power is cut after every flash operation; the old or the new state is always readable](figures/bootloader-power-cut.svg)

The bootloader keeps track of which firmware to start in a small journal. The test cuts the power after every step of a write,
with a torn half-word, and reads it back. On the emulated chip the power was also cut during whole updates: the old firmware always
started again.

## What is missing

| Missing | Without it |
|---|---|
| 14 values of this board, such as motor directions and encoder signs | a build for the robot refuses to compile; all tests use invented values |
| Every test on the real chip and the real robot | nothing here is proven outside the PC |
| The owner's signing key | the bootloader accepts no update |
| Small changes in the app | [APP-CHANGES.md](APP-CHANGES.md) |

## Road to the first standing test

1. **Independent review** of the control law, the bootloader and the hardware layer against the specification.
2. **Bench tests**, robot lying down, each step approved by the owner: motors stay off through resets, sensor and encoder
   directions, the one short powered motor test, sensor delay, step time, save, update and fall-back. The open board values are filled
   in here.
3. **Writing it to the robot**, only with the owner's approval. The original program is backed up first, and writing it back
   has been proven.
4. **First standing test**, through the app's normal arming flow, with the owner beside the robot.

## Figures

Made by `python firmware/scripts/figures.py` (needs `firmware/requirements-tools.txt`); the thousand robots by
`python firmware/scripts/monte_carlo.py --first 1000`.
