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

- **[The algorithm](ALGORITHM.md)** (flown since flight 9; 3.5.0 on flight 10; 3.6.0, the room to catch itself, on flight 11; 3.7.0, which leans to move, on flight 12; 3.8.0, with the fence and circles that lean what they are told, on flight 13; 3.9.1, which walks its own safe zone and flies rounds on a ring, is built for flight 14 on 3.9.0, silk, which never flew alone): one law computed from a model of the robot, for a student: axes, equations, derivation, limits, objections; its proof is one command, `python scripts/verify_algorithm.py`
- **[Check it yourself](VERIFY.md)**: for outside testers: what to install, what each line proves, how to try to break it, how to report a fault
- [Specification](firmware-spec/README.md): hardware map, protocol, control, safety rules with acceptance tests, timing, storage, update bootloader
- [Clean-room rules](firmware-spec/CLEANROOM.md) for the session that implements it
- **[Current documents](firmware/README.md)**: the next bench day, architecture, control law, gains, budget, what the app needs
- [Code](../firmware/README.md), on the robot since 2026-12-20
- [History](firmware/history/README.md): bench days, session logs, reviews and plans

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
- [Safety audit](development/history/audit-2026-12.md)
- [History](development/history/README.md): the old ledger, session logs
- [The final review before a release](development/FINAL-REVIEW-F1.md): what is checked, and what stops a release

## Research

- [Methodology](research/methodology.md): how the robots were reverse-engineered
- [Where an algorithm can start](research/ALGORITHM-START.md): the data, the numbers, the scores and the choices for tuning by algorithm instead of by hand
- [How it can know where it started](research/RETURN-TO-START.md): what is wrong in numbers, how small drones do it with open source, what is proposed
- [Eyes](research/eyes.md): two small distance sensors looking sideways, simulated on the leaning robot on its landing: what they would know in centimetres and degrees, which to buy, where they go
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
firmware/              the open firmware for the unicycle, with its tests and tools
camera/                the camera tool: a webcam and a printed tag give the robot's true place; no picture is saved
web/                   the demo page
scripts/               build.ps1, push.ps1 (with the privacy scan), Check-Microphone.ps1
Start-BalanceControl.ps1         starts the app, and builds it first when needed
```

Build output goes to `.local/`, which git ignores. Captures, reports and dumps go to the owner's private folder outside the repository, or to `.local/` where there is none ([clean-room rules](firmware-spec/CLEANROOM.md)).

[Screenshots](screenshots) of the app. Commands of the toolkit: [toolkit/README.md](../toolkit/README.md).
