# Dual-Reaction-Wheel Unicycle Robot

> **Preview, not yet v1.** The versions are 0.x on purpose: 1.0.0 is reserved for the showcase, when the robot drives and turns with the
> open firmware. Until then anything may change from one release to the next.

[![Download for Windows](docs/assets/download-for-windows.svg)](https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/releases/latest/download/BalanceControl.exe)

## Try it in the browser

[![The robot on its one wheel: two upright plates, two clear reaction wheels through them, leaning together like a roof](web/site/preview.jpg)](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/)

**[Drive the robot in your browser](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/)**: its own firmware on a model fitted to the real robot, and replays of real runs. Nothing to install.

## Download and run

1. **Download** [`BalanceControl.exe`](https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/releases/latest/download/BalanceControl.exe), always the newest version.
2. **Run** it: double-click, nothing to install. If Windows SmartScreen appears: **More info** > **Run anyway** (the exe is not signed).
3. **You need** Windows 10 (2004 or newer) or 11, 64-bit, and Bluetooth LE for a real robot.
4. **No robot?** Press **Try demo** on the first screen. Have one? Read the warning below first.

Older versions, the zip with the licence notices and `SHA256SUMS.txt`: [Releases](https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/releases).

## What it is

A robot that stands on one wheel and keeps itself upright with two reaction wheels, and everything needed to watch, drive and understand it:
a Windows app and a Python toolkit that talk to it over Bluetooth, its protocol and recordings, and an open firmware in the making. A
**self-balancing bicycle** with one reaction wheel is the second supported robot.

![Balance Control showing the "Release now" cue of the start guide](docs/screenshots/state-guide-4-release-now-light-100.png)

- **Balance Control** (`app/`): a native Windows 11 app with a start guide, live telemetry, balance health
  and driving by keyboard, mouse or gamepad. It has a **demo mode** with simulated robots, so you can try it
  without any hardware.
- **`stm32bc`** (`toolkit/`): a command line toolkit to find, record, decode and, within a fixed whitelist,
  command the robots.
- **Demo page** (`web/`): the robot in the browser, [here](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/).
- **Documentation** (`docs/`): protocols, findings with evidence, safety rules and methodology.

> [!WARNING]
> **These robots have fast, heavy, bare wheels, and their firmware has no timeout.** If Bluetooth drops, a
> robot keeps doing the last thing it was told, and no app can stop it.
>
> - **The power switch is the only sure stop.** Know where it is and keep it within reach. Use it first, look at the
>   screen afterwards.
> - Keep hands, hair, sleeves and cables away from the wheels. Never catch or hold a robot that misbehaves:
>   let it fall, then switch it off.
> - Never send anything to the bike's USB serial port: one byte freezes its firmware with the motors as they are.
> - Use it at your own risk. Read [docs/guides/safety.md](docs/guides/safety.md) first.

## Supported robots

| Robot | Status |
|---|---|
| **Dual-reaction-wheel unicycle**: STM32F103, reaction wheels A and B and a drive wheel, 22 V, Bluetooth LE | **Experimental.** Works with balance settings that the app puts into the robot's memory after each switch-on and that are gone at power-off. Start and movement only in "supervised verification", switched on in each session |
| **Self-balancing bicycle**: STM32F103, one reaction wheel, rear drive motor, steering servo, Bluetooth LE | **Verified.** Telemetry, balance health, start guide and driving, on the real bike |
| Second robot in demo mode | A simulated, monitor-only stand-in that shows how another robot type plugs in |

These are kit robots sold under several names. Yours may look the same and run different firmware. The app
checks what it can (telemetry format, battery, settings), but **check the protocol notes against your
robot before you send anything**. The app and the toolkit never change a robot's firmware: neither can write to a chip.
The project's own open firmware in [`firmware/`](firmware/README.md) is another matter: it is built here to be written to a chip, and it has been
written to our unicycle, over USB, each time after its owner's approval on the day. The tool that wrote it is not in this repository.

## Run from source

```powershell
.\Start-BalanceControl.ps1 -Demo    # simulated robots, nothing is sent anywhere
.\Start-BalanceControl.ps1          # the real robot, over Bluetooth
```

The script builds the app first when it is missing or older than its source. To build it yourself you need the
[.NET 10 SDK](https://dotnet.microsoft.com/download):

```powershell
.\build.ps1          # build .local\publish\BalanceControl.exe
.\build.ps1 -Test    # run the C# tests first, then build
```

If Windows refuses to run the scripts: `powershell -ExecutionPolicy Bypass -File .\build.ps1`.

## Starting the robots

Both fall over if they are started carelessly, so there is a short guide: [starting the robots](docs/guides/starting-the-robots.md).
In one line each:

- **Bike:** Dashboard > **Start guide**, hold it lightly, and let go on "Release now".
- **Unicycle** (experimental): soft mat, two metres clear, safety glasses. The app starts it by itself once it is held upright and still;
  let go at once and step back. **When it stops, it falls.**

## The app

| | |
|---|---|
| ![The first screen](docs/design/screens/connect-dark.png) | ![The Robot page](docs/screenshots/state-replay-robot-light-100.png) |
| **The first screen**: look for your robot, or try a simulated one | **Robot**: both leans, the turning, and what the motors do about them |
| ![Dashboard in dark mode](docs/screenshots/dashboard-dark-100.png) | ![Drive page while armed](docs/screenshots/state-armed-driving-light-100.png) |
| **Dashboard**: lean, wheels, battery, settings (read only) | **Drive**: hold a key to move, let go to stop |
| ![Balance health card for a runaway](docs/screenshots/state-runaway-drive-page-light-100.png) | ![Unicycle on the Drive page](docs/screenshots/state-unicycle-running-dark-100.png) |
| **Balance health**: what is wrong and what to do | **Unicycle**: a supervised run |
| ![Wheel display of the unicycle](docs/screenshots/state-unicycle-wheels-light-100.png) | ![Wheel display in high contrast](docs/screenshots/state-unicycle-wheels-contrast-100.png) |
| **Wheels**: the robot from its side, to scale; each wheel turns the real way at its real speed, with its limits and its peak | The same in **high contrast** |
| ![Large view of the test conductor](docs/screenshots/state-conductor-at-the-robot-light-100.png) | ![A recording being played](docs/screenshots/state-recordings-playing-light-100.png) |
| **Test conductor** (experimental): large text to read from the robot | **Recordings**: one is played in the simulator |

Every session is recorded on your PC and can be played again in the simulator or exported without anything personal in it
([recordings](docs/guides/recordings.md)). Four experimental settings, off by default: a [test conductor](docs/guides/test-conductor.md) that leads
hands-on tests by voice, a spoken [countdown start](docs/guides/countdown-start.md) for the unicycle, stricter stops for a
bench day alone with it, and support for the project's open firmware 2.x.

Also: telemetry charts with CSV recording, an event log of every command sent and every safety event, a robot
picker, light, dark and high contrast, full keyboard use and screen reader names.
[More screenshots](docs/screenshots).

### Safety model

The firmware does the last thing it was told, for ever. So the app owns safety, in one place (the
`SafetyController` in `BalanceControl.Core`):

- **One write path.** The code has a single Bluetooth write, reachable only through the safety controller. Tests fail
  if a second one appears.
- **A closed list of frames.** For the bike only drive frames, with fixed caps. For the unicycle stop, released,
  start, eight directions, the page key and three fixed pages of settings. There is no way to type a value or a byte.
- **Arming needs a checklist** and live checks: telemetry, battery, settings, posture.
- **Dead-man.** Releasing every key, 300 ms without input, losing window focus or leaving the Drive page stops a
  movement. On the unicycle, releasing a key ends the movement and it keeps balancing; the other three end the run.
- **Space and Esc always stop.** While a robot is connected they are the emergency stop on every page, armed or not.
  Enter presses buttons and ticks boxes.
- **No claim without evidence.** The app says "stopped" only after a stop was acknowledged. After a lost link it sends stop
  first if one is owed or the robot was still active.
- **Stop first.** Disarm, disconnect and closing the app send stop and wait for it. An unconfirmed stop is retried for as
  long as the link is up, and the app says so. It also remembers one across a crash: the next start warns and stops first.
- **One controlling program.** The app runs once, and the app and the toolkit never control the same robot together.
- **Trips.** Stale telemetry, low battery, a changed setting, too much lean or an internal error stop at once.

What it cannot do: stop a robot whose Bluetooth link has dropped. The [safety audit](docs/development/audit-2026-12.md) covers
this path.

## The Python toolkit

Python 3.11 or newer on Windows, no administrator rights needed.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r toolkit/requirements-dev.txt
pip install -e toolkit
stm32bc --help
```

It lists ports, records and compares telemetry, shows either robot live, drives them from the keyboard within the same limits as the app,
and copies a chip's program without ever writing to it. All commands: [toolkit/README.md](toolkit/README.md).

## How it was reverse-engineered

Read the vendor's apps, listen to the robot in known positions, try three known command families, and when nothing moved, read the
robot's own program through the chip's ROM bootloader (read-only) and follow it in Ghidra from the Bluetooth interrupt to the motors. The
[methodology](docs/research/methodology.md) has the whole story, the [development log](docs/development/development-log.md) what each step
taught. No vendor code, app or firmware is in this repository. The open firmware in [`firmware/`](firmware/README.md) is our
own work, written under [clean-room rules](docs/firmware-spec/CLEANROOM.md). It has run on our unicycle since 2026-12-20; version 2.0.3 is on it
since 2026-12-21 ([state of the project](docs/development/LEDGER.md)).

## Documentation

| | |
|---|---|
| Start here | [Safety](docs/guides/safety.md), [starting the robots](docs/guides/starting-the-robots.md), [state of the project](docs/development/LEDGER.md), [roadmap](docs/development/roadmap.md) |
| Bike | [Protocol](docs/devices/bike/protocol.md), [hardware](docs/devices/bike/hardware.md), [start-up](docs/devices/bike/startup-procedure.md), [findings](docs/research/findings.md), [live test plan](docs/devices/bike/live-test-plan.md) |
| Unicycle | [Safety](docs/devices/unicycle/safety.md), [first start plan](docs/devices/unicycle/first-start-plan.md), [protocol](docs/devices/unicycle/protocol.md), [hardware](docs/devices/unicycle/hardware.md), [findings](docs/devices/unicycle/findings.md), [tuning](docs/devices/unicycle/tuning-plan.md) |
| How and why | [Methodology](docs/research/methodology.md), [development log](docs/development/development-log.md), [design decisions](docs/development/decisions.md), [safety audit](docs/development/audit-2026-12.md), [Bluetooth pairing](docs/guides/bluetooth-pairing.md) |

The full index: [docs/](docs/README.md).

## Roadmap

The project is at 0.6.2, a preview; 1.0.0 is reserved for the showcase. Next, in this order:

1. **The open firmware on the unicycle.** Version 2.0.3 is on the robot since 2026-12-21 and played one fixed test pattern there three times
   out of three: stand, drive forward and back for 1 s each, turns by 90°, stand; no fall and no stop by a rule. Next is a bench day with 2.0.4,
   the same control law with fast data over Bluetooth, so that runs can be recorded without the USB cable, which caused most of the robot's twist.
2. **Longer drives.** In simulation a drive of 2 s still ends in a stop by the firmware about once in 80, and no recording has a drive longer
   than 1.1 s. Two recorded drives of 2 s come first, then the drive's law.
3. **Updates over Bluetooth**: a signing key and a program that sends them. Until then the firmware is written over USB, by its owner.
4. **The bike's battery** and charger: the voltage collapses while the reaction wheel runs fast.

Not released yet, on `main`: the robot drawn in three dimensions in the app, replays there, and the pages of 0.7.0.

Details and smaller open items: [docs/development/roadmap.md](docs/development/roadmap.md).

## Contributing

See [CONTRIBUTING.md](.github/CONTRIBUTING.md) and the [code of conduct](.github/CODE_OF_CONDUCT.md). Report security and safety problems as
described in [SECURITY.md](.github/SECURITY.md). Changes: [CHANGELOG.md](CHANGELOG.md).

```powershell
pytest
ruff check .
cd app; dotnet test
```

## Licence

[MIT](LICENSE). The app is built on .NET and WPF, [WPF UI](https://github.com/lepoco/wpfui),
[CommunityToolkit.Mvvm](https://github.com/CommunityToolkit/dotnet) and [ScottPlot](https://scottplot.net); the toolkit
on bleak, pyserial, rich and PyYAML. Full notices: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Disclaimer

This software and documentation come **without any warranty**, as the licence says. Working with fast wheels, motors and
lithium batteries can injure people and damage things; you do it **at your own risk**. This is an independent project. It
is **not affiliated with, endorsed by or supported by** any robot, kit, app or chip vendor. Product names and
trademarks belong to their owners. Use it only on hardware you own.
