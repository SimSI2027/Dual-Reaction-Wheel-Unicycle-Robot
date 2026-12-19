# Open firmware for the flywheel unicycle: specification

What an open, MIT-licensed firmware for the flywheel unicycle robot must do, written so that it can be built from this folder,
the [test-data pack](../research/data-pack/README.md) and public datasheets alone. It describes behaviour and interfaces, never code.

**Status: complete for implementation in software (S2) and verification on the host (S3). Before anything runs on the robot (S4), the
open points in [09-open-points.md](09-open-points.md) must be measured. Nothing here allows anyone to flash, connect to or send
anything to a robot: that stays under the project's [safety rules](../guides/safety.md) and needs the owner's approval each time.**

Implementing session: read [CLEANROOM.md](CLEANROOM.md) first.

## Chapters

| File | What it fixes |
|---|---|
| [01-hardware.md](01-hardware.md) | the board: MCU, clocks, pins, peripherals, sensors, motor drivers, power |
| [02-protocol.md](02-protocol.md) | every byte in and out: Bluetooth commands, status line and settings pages, USB telemetry |
| [03-control.md](03-control.md) | modes, balance, drive, heading, turns to a target angle and 360°, soft start, balance-point estimation and zero calibration |
| [04-safety.md](04-safety.md) | every safety rule, with its acceptance tests |
| [05-timing.md](05-timing.md) | the control tick, the time budget, interrupt priorities, how time is measured |
| [06-storage.md](06-storage.md) | the EEPROM layout (our own) and when it may be written |
| [07-bootloader.md](07-bootloader.md) | a Bluetooth update bootloader: flash layout, update protocol, verification, rollback, recovery by the ROM loader |
| [08-acceptance.md](08-acceptance.md) | all acceptance tests: host, replay of the data pack, plant model, bench and robot |
| [09-open-points.md](09-open-points.md) | what is not known yet, and how to find it out without vendor material |
| [PROPOSALS-F1.md](PROPOSALS-F1.md) | proposals from the robot's recorded runs of 2026-12-16: behaviour only, not requirements until the owner agrees |

## Words

- **must**: required; a firmware that does not do it fails acceptance. **should**: required unless a documented reason says
  otherwise. **may**: allowed.
- Requirement ids (`HW-3`, `SF-6`, ...) are cited by the acceptance tests and should be cited by the code's tests.
- Numbers marked *(default)* are starting values, to be tuned against the plant model and the data pack in S2 and S3. Numbers
  without that mark are fixed by an interface or a safety rule.
- **Tick**: one control step, 5 ms. **Flywheel units**: encoder counts per 5 ms divided by 20, truncated towards zero, as in the
  data pack (about one revolution per second per unit). **Drive units**: drive-wheel encoder counts per 5 ms.
- **Opposed** flywheel speed: (A − B) / 2, it pushes the body sideways. **Common** flywheel speed: (A + B) / 2, it turns the body.
- **Zeros**: the roll and pitch readings at which the robot is meant to balance (factory values roll 3.00°, pitch 1.00°).
  **Balance point**: where it really balances, which moves by about 0.5° between runs and places (data pack, figure 1).
- **Forward**: the way the joystick's forward command drives the robot; it makes the drive-wheel counts positive.
  **Left**: the way the joystick's left spin turns it; it makes the heading increase and both flywheel speeds negative.

## Sources

Only these were used to write this specification:

- this project's public documents: [unicycle hardware](../devices/unicycle/hardware.md), [protocol](../devices/unicycle/protocol.md),
  [findings](../devices/unicycle/findings.md), [safety](../devices/unicycle/safety.md);
- this project's own recordings and plant model: the [test-data pack](../research/data-pack/README.md);
- public datasheets and reference manuals of the parts (listed in [01-hardware.md](01-hardware.md#datasheets));
- for the EEPROM's pins and address width only, bus facts found in the program on the robot, read with the owner's approval
  (2026-12-14) and marked *(program)*. No code, names or text of it are here.

The hardware document records some pins from the board's schematic; they are facts about the board, and every one of them is
checked by measurement before the first run (bench tests B1 to B6 in [08-acceptance.md](08-acceptance.md)).

## Version

The open firmware reports version **2.0.0** (the number 200 on settings page 4, see [02-protocol.md](02-protocol.md#settings-pages)).
Major version 2 keeps every command and every page field of the project's reworked-firmware interface (major version 1, described in
[protocol.md](../devices/unicycle/protocol.md#reworked-firmware-private)) with the same meaning, and adds the commands marked *new*.
An app that knows only major version 1 can therefore start, stop, drive and read it, but will not use the new commands.

## Plan

| Session | Work | Robot |
|---|---|---|
| S2 | implement the firmware and the bootloader under CLEANROOM.md; host tests, replay tests, model tests | none |
| S3 | verify against every acceptance test that does not need the robot; an independent review against this specification | none |
| S4 | the open points, bench tests, then robot tests, one approval at a time | only with the owner's explicit approval for each flash and each run |
