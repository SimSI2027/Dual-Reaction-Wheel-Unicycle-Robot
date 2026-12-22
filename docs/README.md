# Documentation: Dual-Reaction-Wheel Unicycle Robot

## Guides

- [Safety rules](guides/safety.md): read before anything is sent to a robot
- [Starting the robots](guides/starting-the-robots.md)
- [Bluetooth pairing](guides/bluetooth-pairing.md)
- [The test conductor](guides/test-conductor.md): hands-on tests by voice (experimental)
- [The countdown start](guides/countdown-start.md): the unicycle's start, counted in by voice (experimental)
- [Recordings](guides/recordings.md): what is recorded, the sanitised export, playing one

## Dual-reaction-wheel unicycle (experimental)

- [Safety rules](devices/unicycle/safety.md)
- [Hardware](devices/unicycle/hardware.md)
- [Protocol](devices/unicycle/protocol.md)
- [First contact](devices/unicycle/first-contact.md) and [first start plan](devices/unicycle/first-start-plan.md)
- [Tuning plan](devices/unicycle/tuning-plan.md)
- [Findings](devices/unicycle/findings.md)

## Self-balancing bicycle (second supported robot)

- [Hardware](devices/bike/hardware.md)
- [Protocol](devices/bike/protocol.md)
- [Start-up procedure](devices/bike/startup-procedure.md)
- [Live test plan](devices/bike/live-test-plan.md)

## Open firmware for the Dual-Reaction-Wheel Unicycle Robot

- [Specification](firmware-spec/README.md): hardware map, protocol, control, safety rules with acceptance tests, timing, storage, update bootloader
- [Clean-room rules](firmware-spec/CLEANROOM.md) for the session that implements it
- **[Status](firmware/STATUS.md)**: what works, what is missing, the road to the first standing test
- Implementation, on the robot since 2026-12-20 ([`firmware/`](../firmware/README.md)): [architecture](firmware/ARCHITECTURE.md), [bench day 7's findings](firmware/BD7-FINDINGS.md) ([log](firmware/BD7-LOG.md)), [review of the specification and terminology](firmware/REVIEW-S2.md), [review of 2.0.0 before its first start](firmware/REVIEW-F1.md) ([its studies](firmware/review-f1/README.md)), [work plan](firmware/WORKPLAN.md), [acceptance](firmware/ACCEPTANCE-S4.md), [control law](firmware/CONTROL.md), [gains](firmware/GAINS.md), [budget](firmware/BUDGET.md), [sines and cosines](firmware/TRIG-STUDY.md), [what the app needs](firmware/APP-CHANGES.md), session logs [S2](firmware/S2-LOG.md), [S3](firmware/S3-LOG.md), [S4](firmware/S4-LOG.md), [S5](firmware/S5-LOG.md), [S7](firmware/S7-LOG.md), [S9](firmware/S9-LOG.md), [S11](firmware/S11-LOG.md), [S12](firmware/S12-LOG.md), [S13](firmware/S13-LOG.md); at the robot: [bench guide](firmware/BENCH-GUIDE.md), **[bench day 8: the next one](firmware/BENCH-DAY-8.md)**, [bench day 7](firmware/BENCH-DAY-7.md), [bench day 6](firmware/BENCH-DAY-6.md) ([its findings](firmware/BD6-FINDINGS.md)), [bench day 4](firmware/BENCH-DAY-4.md), [bench day 3](firmware/BENCH-DAY-3.md), [bench day 2](firmware/BENCH-DAY-2.md), [log S21](firmware/S21-LOG.md), [log F2: the delay computed, starts by hand](firmware/F2-LOG.md), [log F3: 2.0.1](firmware/F3-LOG.md), [log S23: 2.0.2](firmware/S23-LOG.md), [log S25: the model after bench day 6, 2.0.3](firmware/S25-LOG.md), [log F4: data without the cable, 2.0.4](firmware/F4-LOG.md)
- Review F1 (2026-12-19): [bench day 2 reviewed, with the GO and NO GO list](firmware/BENCH-DAY-2-REVIEW-F1.md), [ready for the day?](firmware/BENCH-DAY-2-READINESS.md), [proposals from the robot's recorded runs](firmware-spec/PROPOSALS-F1.md), [the clean-room plan](firmware/PLAN-F1.md)

## Design

- [Brand](design/BRAND.md): names, tagline, voice, colour, type, the mark
- [Design system](design/DESIGN-SYSTEM.md): tokens, components, motion, themes, accessibility
- [Key screens](design/SCREENS.md): a spec for each, with the Robot page as the worked example
- [Work plan for the app, 0.7.0](design/WORKPLAN.md)
- [The robot's model](../model/README.md): a Blender script, renders and a turntable, from one file of sizes (each marked measured or assumed)

## Development

- [Ledger](development/LEDGER.md): state of the project and the next step
- [Roadmap](development/roadmap.md) and [improvement review](development/IMPROVEMENTS.md)
- [Development log](development/development-log.md)
- [Design decisions](development/decisions.md)
- [Safety audit](development/audit-2026-12.md)
- [The final review before a release](development/FINAL-REVIEW-F1.md): what is checked, and what stops a release

## Research

- [Methodology](research/methodology.md): how the robots were reverse-engineered
- [Findings](research/findings.md): dated observations of the bike
- [Unicycle test-data pack](research/data-pack/README.md): 30 recorded runs, the plant model, scripts for every table and figure
- [Ghidra scripts](research/ghidra) for raw STM32F103 images

## Project structure

```text
app/                   Balance Control, the Windows app (.NET 10, WPF)
  src/BalanceControl.Core        safety controller, protocols, device profiles, health rules
  src/BalanceControl.Ble         Bluetooth LE transport
  src/BalanceControl.Simulator   simulated robots for demo mode and the tests
  src/BalanceControl.App         pages, controls, themes
  tests/                         xUnit tests
toolkit/               the Python toolkit (stm32bc)
  src/stm32bc/                   the package
  tests/                         Python tests (fake serial port, fake Bluetooth, no hardware needed)
protocol/              transmit whitelists, and test vectors shared by both languages
docs/                  guides, one folder per robot, development notes, research (with the Ghidra scripts)
model/                 the robot built in Blender from one file of sizes: script, renders, exports for the app
build.ps1, Start-BalanceControl.ps1
```

Build output goes to `.local/`, which git ignores. Captures, reports and dumps go to the owner's private folder outside the repository, or to `.local/` where there is none ([clean-room rules](firmware-spec/CLEANROOM.md)).

[Screenshots](screenshots) of the app. Commands of the toolkit: [toolkit/README.md](../toolkit/README.md).
