# Dual-Reaction-Wheel Unicycle Robot

<a href="https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="model/renders/robot-hero-dark.png">
    <img src="model/renders/robot-hero-light.png" width="520" alt="The robot on its one wheel: two upright plates, two clear reaction wheels that lean together like a roof, the belt drive on its left, the control board at the back">
  </picture>
</a>

## The algorithm

One law keeps the robot upright, drives it and leans it into curves. An observer estimates what the sensors show and what none of them shows (the drive's friction, the balance point), and the law answers with gains **computed from a model of the robot** instead of set by hand.
The model was fitted to the robot's own flights and tested on flights it never saw; the proof is one command, and it says where it fails.

```math
u = u_{ref} - K \, (\hat{x} - x_{ref}) \qquad\qquad \tan\varphi = \frac{v^2}{g \, R}
```

<a href="https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/algorithm/">
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/algorithm/curve-dark.png"><img src="docs/assets/algorithm/curve-light.png" width="830" alt="The robot seven times round one circle, leaning into it: tan(phi) = v squared over g R, 5.8 degrees at 0.5 m/s on a radius of 25 cm"></picture>
</a>

**[Push it and look inside, in your browser](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/algorithm/)** · **[Check it yourself, and try to break it](docs/VERIFY.md)** · [The derivation, for a student](docs/ALGORITHM.md)

**Flown**: the recordings behind the model, and ten curves that lie on the equation above within 0.6°. And the law itself, since 29 December 2026: in the robot's own comparison it beat the old law in seven of eight pairs, did 14 of 14 orders right (its first version 10), drove full circles of 15 to 20 cm and stood calmer than on any flight before (3 % jagged seconds for 25). **Not good yet**: the slalom at speed, 39 of 100.
**Not in it yet**: turning, which keeps older rules set by hand.

## See it move

**[Drive it in your browser](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/)**: the robot's own firmware on a model fitted to the real one, and replays of real runs. Nothing to install.
**[Use the app in your browser](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/app/)**: Balance Control, the Windows app, with that firmware behind it: let go, drive, come home, fly a whole flight day, take its link away, watch it dance, replay flight 4.

A robot that stands on one wheel and keeps itself upright with two reaction wheels, and everything to watch it, drive it and understand it: a Windows app, a Python toolkit, an open firmware, the protocol and the recordings.
A self-balancing bicycle with one reaction wheel is the second supported robot.

> [!WARNING]
> **These robots have fast, heavy, bare wheels. The power switch is the only sure stop.** Keep it within reach, use it first, look at the screen afterwards.
>
> - **If Bluetooth drops, no app can stop a robot.** The bike's firmware and the unicycle's original program have no timeout: they go on doing the last thing they were told.
>   Our open firmware ends the move after 1 second without a message, balances on in its place and switches the motors off after 63 seconds (from 2.9.1 on; older versions after 1 or 3 seconds). That is a backup; never rely on it.
> - Keep hands, hair, sleeves and cables away from the wheels. Never catch or hold a robot that misbehaves: let it fall, then switch it off.
> - Never send anything to the bike's USB port: one byte freezes its firmware with the motors as they are.
> - You do this at your own risk. Read the [safety rules](docs/guides/safety.md) before you connect a robot.

## Download

[![Download for Windows](docs/assets/download-for-windows.svg)](https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/releases/latest/download/BalanceControl.exe)

One file, nothing to install, for Windows 10 (2004 or newer) and 11, 64-bit. It is not signed: if SmartScreen appears, choose **More info**, then **Run anyway**. A real robot needs Bluetooth LE; **without one, press Try demo** on the first screen.
This is a preview, version 0.6.2: anything may change before 1.0.0. [All releases](https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/releases), with checksums.

## The app

| | |
|---|---|
| ![The Robot page: the robot in three dimensions with its three axes](docs/screenshots/state-replay-robot-light-100.png) | ![The Drive page during a supervised run](docs/screenshots/state-unicycle-running-dark-100.png) |
| **Robot**: both leans, the turning, and what the motors do about them | **Drive**: hold a key to move, let go to stand |
| ![The wheel drawing: the robot from its left, each reaction wheel along its axle](docs/screenshots/state-unicycle-wheels-light-100.png) | ![The dashboard](docs/screenshots/dashboard-dark-100.png) |
| **Wheels**: each one turns the real way at its real speed | **Dashboard**: lean, wheels, battery, settings |

It starts the robots with a guide, shows live telemetry and balance health, drives by keyboard, mouse or gamepad, and records every session on your PC to [play again or export](docs/guides/recordings.md). Light, dark and high contrast.
The pictures are from `main`; the Robot page and the new wheel drawing are not in 0.6.2 yet. [More pictures](docs/screenshots).

## Which robots

| Robot | State |
|---|---|
| **Dual-reaction-wheel unicycle**: STM32F103, two reaction wheels, a belt-driven wheel, 22 V | **Experimental.** Starts and drives only in "supervised verification", switched on in every session, with its owner beside it |
| **Self-balancing bicycle**: STM32F103, one reaction wheel, a drive motor, a steering servo | **Works** on the real bike: telemetry, start guide, driving |

These are kits sold under several names, and yours may run different firmware: **check the protocol ([unicycle](docs/devices/unicycle/protocol.md), [bike](docs/devices/bike/protocol.md)) against your robot before you send anything.**
[How to start them](docs/guides/starting-the-robots.md): clear floor, doors closed, stairs blocked, safety glasses.

## How it works

- **Balance.** The two reaction wheels catch a fall to the side: they speed up one way and push the body the other. The drive wheel catches a fall forward or back: it rolls under the body. Both reaction wheels together turn the robot.
- **One place owns safety in the app**: a single Bluetooth write, behind one safety controller, with a closed list of messages. Tests fail if a second way appears. Arming needs a checklist. Letting go of the keys, losing the window or 0.3 s without input ends a movement; Space and Esc always stop. ([Audit](docs/development/history/audit-2026-12.md))
- **The [open firmware](firmware/README.md)** is our own, written from a [specification](docs/firmware-spec/README.md) under [clean-room rules](docs/firmware-spec/CLEANROOM.md). It has its own limits and its own stop for a lost link. The app and the toolkit cannot write to a chip, and the tool that did is not published.
- **The protocol was read from the robots themselves**: [how](docs/research/methodology.md). No vendor code, app or firmware is in this repository.

## Where it stands

**Next is 3.6.0 ([F27](docs/firmware/F27-LOG.md), built and simulated, not flown; [flight 11's plan](docs/firmware/FLIGHT-11.md))**: it plans its speed by the room its wheel needs to catch the body, keeps its direction through a warming gyro and through the hands, and puts every arc of a drive under the law. The unicycle has run the open firmware since 20 December 2026 and has flown ten flight days with it: standing, drives by distance, quarter to full turns, "come home", curves, circles. On the robot is 3.5.0 since [flight 10](docs/firmware/history/FLIGHT-10-LOG.md) (30 December 2026): 26 minutes on its wheel, one run of eleven minutes whole, up to 0.6 m/s, stops from there in 0.6 to 0.8 s. Four runs ended early: twice it fell with its drive at the limit, twice it hit the wall, because it was not where it believed. After switch-on it brakes hard and reads its own lean ([3.4.0's set](docs/firmware/F25-LOG.md)); a set to choose steers an arc of a drive by a law computed from the model ([3.5.0](docs/firmware/F26-LOG.md)): its quarter curves ended within 1° of their heading, its slalom was no better than under the rules, its full circles worse. [The algorithm's first flight](docs/firmware/history/FLIGHT-9-LOG.md) was the day before. Turns on the spot, the way home and every stop are still rules written by hand.

[State of the project](docs/development/LEDGER.md) · [Roadmap](docs/development/roadmap.md) · [Changelog](CHANGELOG.md)

## Build it yourself

```powershell
.\Start-BalanceControl.ps1 -Demo    # simulated robots; builds the app first (needs the .NET 10 SDK)
.\scripts\build.ps1 -Test           # the C# tests, then the app
```

If Windows refuses to run a script: `powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1`. The Python toolkit `stm32bc` finds, records, decodes and drives the robots from a terminal: [toolkit](toolkit/README.md).

## More

- **[Documentation](docs/README.md)**: guides, both robots' hardware and protocols, findings with their evidence, design, research
- [Unicycle](docs/devices/unicycle/hardware.md) · [bike](docs/devices/bike/hardware.md) · [the robot's 3D model](model/README.md) · [the demo page](web/README.md) · [recorded runs](docs/research/data-pack/README.md)
- [Contributing](.github/CONTRIBUTING.md) · [code of conduct](.github/CODE_OF_CONDUCT.md) · [report a security or safety problem](.github/SECURITY.md)

[MIT licence](LICENSE), **without any warranty**; [third-party notices](THIRD-PARTY-NOTICES.md). This is an independent project, not affiliated with or endorsed by any robot, kit, app or chip vendor. Product names belong to their owners. Use it only on hardware you own.
