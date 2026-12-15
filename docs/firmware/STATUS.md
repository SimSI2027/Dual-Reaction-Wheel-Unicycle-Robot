# Open firmware 2.0.0 for the reaction-wheel unicycle: status

*As of 2026-12-14.*

**It does not balance yet, and nothing described here has run on the robot.** Everything below was built and tested on a PC.

## What it is

A new firmware, and an update bootloader, for a robot that stands on one drive wheel and keeps itself upright with two reaction
wheels (A and B). It is MIT-licensed and written under [clean-room rules](../firmware-spec/CLEANROOM.md): from this project's
own [specification](../firmware-spec/README.md) and [recordings](../research/data-pack/README.md), without the vendor's
program, source or libraries.

It is meant to keep what the [app](../../README.md) already does with the robot, and to add what the original lacks: it stops
by itself when the link is lost, when a wheel runs away, when the sensor freezes or when the robot tips over, and it can be
updated over Bluetooth with signed images.

## What works and is tested

| Part | What it does |
|---|---|
| Safety rules | tilt, battery, wheel speeds, motor commands, dead-man (3.0 s), sensor faults, late control steps, held start, watchdog lockout; start checks with a reason for every refusal; one gate between the control law and the motors |
| Commands and status | the app's frames, the new commands, the status line, the USB telemetry |
| Settings | 15 gains with limits, the zeros, save to EEPROM that survives a power cut at any byte |
| Updates | image format and signature check (Ed25519), boot-state journal, trial start with fall-back, the firmware's confirmation, a PC tool that packs and signs |
| Drivers | angle sensor and EEPROM, against a simulated chip |
| Simulation | the firmware in a closed loop with a fitted model of the robot, driven by [scenario files](../../firmware/tests/model/README.md) |

On the PC, `python firmware/scripts/host_tests.py`:

- **15 test programs, all passing.** About 22 million checks, nearly all of them in the frame parser's test, which feeds it
  damaged and random bytes.
- **The safety rules replayed over 30 recorded runs** of the robot: they stop the five runs that should be stopped, at the
  recorded moment, and none of the others.
- **Model tests: 4 pass, 11 are waiting** for the control law or the attitude filter.
- The data pack's own table script runs unchanged on recordings made in the simulation.

Test by test: [ACCEPTANCE-S3.md](ACCEPTANCE-S3.md).

### The safety rules on real recordings

![Thirty recorded runs; the rules would stop five of them: one tilt, one reaction-wheel runaway, three held starts](figures/replay-stop-rules.svg)

The rules only watch here; they did not drive these runs.

### Time for one control step

![A control step takes about 0.3 ms of a 2 ms budget, without the control law](figures/time-budget.svg)

An estimate from an emulated processor, without the control law and with a stand-in filter. Sizes and method:
[BUDGET.md](BUDGET.md). The real time is measured on the bench.

### Power cut while the bootloader writes

![The power is cut after every flash operation; the old or the new state is always readable](figures/bootloader-power-cut.svg)

The bootloader keeps track of which firmware to start in a small journal. The test cuts the power after every step of a write,
with a torn half-word, and reads it back. This is a simulated flash, not the chip.

## What is missing

| Missing | Without it |
|---|---|
| The attitude filter (angles from the raw sensor) | a plain stand-in is used; it is 2° off while the robot accelerates, the limit is 0.3° |
| The control law (balance, drive, turns, balance point, calibration) | the robot cannot stand |
| The hardware layer (clocks, pins, timers, serial links, watchdog) | it cannot run on the chip |
| The bootloader's hardware part and update protocol | no updates |
| 14 values of this board, such as motor directions and encoder signs | a build for the robot refuses to compile |

## Road to the first standing test

1. **Attitude filter and control law**, until the model tests pass, including the spread of plant variants and extra sensor delay.
2. **Hardware layer and bootloader**, cross-compiled in CI.
3. **Bench tests**, robot lying down, each step approved by the owner: motors stay off through resets, sensor and encoder
   directions, the one short powered motor test, save, update and fall-back. The open board values are filled in here.
4. **Writing it to the robot**, only with the owner's approval. The original program is backed up first, and writing it back
   has been proven.
5. **First standing test**, through the app's normal arming flow, with the owner beside the robot.

The model is good for wheel speeds, wind-up and stop times, within about 25 %. It is not good for how much the robot sways
sideways or for the drive motor's dead zone, so passing in simulation does not mean it will stand well. That is found out on
the robot.

## Figures

Made by `python firmware/scripts/figures.py` (needs `firmware/requirements-tools.txt`).
