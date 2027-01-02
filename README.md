# Dual-Reaction-Wheel Unicycle Robot

**A robot that stands on one wheel and leans into its curves.** Its firmware, its app, the proof of its control law and the recordings of every flight are open, here.

**New here? Start with [Algorithms for Everyone](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/everyone/)**: how it stands on one wheel, in one minute, with pictures that move and can be touched.

<a href="https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/algorithm/">
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/flown/lean-dark.webp"><img src="docs/assets/flown/lean-light.webp" width="830" alt="The robot seen from behind as it drives off, leans 7.1 degrees into a tight left curve at 0.46 m/s, comes up again and stops; the numbers count along"></picture>
</a>

**Flown, not simulated**: every pose is a line of the recording the robot made on flight 11 (30 December 2026), and the lean is drawn as large as it was.

[![Push it in your browser](docs/assets/push-it.svg)](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/algorithm/) &nbsp; [![Drive it in your browser](docs/assets/drive-it.svg)](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/)

## How it works, in one minute

<p>
  <a href="https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/everyone/#t-loop"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/flown/loop-dark.webp"><img src="docs/assets/flown/loop-light.webp" width="410" alt="The loop: sense, estimate, compare, correct, move. A dot runs round the five in slow motion while the robot in the middle tips back a little and catches itself, with the numbers of flight 13"></picture></a>
  <a href="https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/everyone/#t-curve"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/flown/curve-dark.webp"><img src="docs/assets/flown/curve-light.webp" width="410" alt="The curve: a motorcycle leans 7 degrees at 25 km/h and 26 degrees at 50 on the same curve, the robot 5.8 degrees at 0.5 m/s on 25 cm; weight and the push of the curve meet where the wheel stands"></picture></a>
</p>

It looks, works out what is going on, compares it with what should be, and answers: 200 times a second. In a curve it leans like a motorcycle. **[Touch both, and take the formula apart](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/everyone/)**

## How far can it lean?

<a href="docs/ALGORITHM.md#the-catch-map">
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/algorithm/limits-dark.svg"><img src="docs/assets/algorithm/limits-light.svg" width="830" alt="Two fans of angles drawn as large as they are. Front to back: 15.0 degrees flown, the robot's own stop at 15, physics up to 28. Sideways: 15.5 degrees flown, 12 planned, physics 13 standing and 16.5 rolling"></picture>
</a>

**Flown**: on flight 12 (31 December 2026, firmware 3.7.0) the robot leant 15° front to back, on flight 13 (1 January 2027, firmware 3.8.0) 15.5° into a circle, and came upright again. On flight 12 it climbed ladders of harder and harder stops, leans and circles until it fell.
**What ends it** front to back is the motor: the wheel must outrun the fall, and it tops out at 0.73 to 0.79 m/s. A stop from full speed held at 12° and fell at 14 (12.4° leant); a stop from slow held at 17 told (15.0° leant) and fell at 20 (16.4° leant); sideways a circle of 15 cm came round at 13.7°. No ladder was ended by the body alone: three by the motor, one by the reaction wheels' purse, one by a rule ([the map](docs/firmware/history/FLIGHT-12-LOG.md#the-map-of-the-breaking-point)).
**Physics**, a linear program on the model fitted to flight 11, allows 28° front to back, 13° sideways on the spot and 16.5° in a curve at 0.5 m/s. That model's motor is too strong. [The catch map](docs/ALGORITHM.md#the-catch-map) has it by speed.
[The map of the breaking point](docs/firmware/history/FLIGHT-12-LOG.md#the-map-of-the-breaking-point), rung by rung.

## 43 minutes on one wheel

<a href="docs/firmware/history/FLIGHT-11-LOG.md">
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/algorithm/flight11-dark.svg"><img src="docs/assets/algorithm/flight11-light.svg" width="830" alt="Flight 11 second by second: speed up to 0.63 m/s, leans front to back up to 12 degrees and sideways up to 7, over 43 minutes in seven recordings"></picture>
</a>

Flight 11, flown: 237 m and 101 full turns in slaloms, curves, circles and hard stops, no fall. It touched a wall twice, because its sense of "forward" slowly moves. [The log](docs/firmware/history/FLIGHT-11-LOG.md) · [every recording](docs/research/data-pack/README.md)

## The robot in 3D

<a href="https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="model/renders/robot-hero-dark.png">
    <img src="model/renders/robot-hero-light.png" width="520" alt="The robot on its one wheel: two upright plates, two clear reaction wheels that lean together like a roof, the belt drive on its left, the control board at the back">
  </picture>
</a>

Two reaction wheels that lean together like a roof catch a fall to the side and turn the robot; the belt-driven wheel rolls under a fall forward or back. **[Turn it round and drive it in your browser](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/)**: the model is built from the robot's measured sizes ([how](model/README.md)).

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

**Flown**: the recordings behind the model, and ten curves that lie on the equation above within 0.6°. The law itself since 29 December 2026: in the robot's own comparison it beat the old law in seven of eight pairs. Curves under the law since flights 10 and 11:
84 of 100 slalom arcs ended within 4° of what was asked. **Not good yet**: tight curves (47 of 100 on flight 11) and full circles (one of four whole).
**Leaning as the way to move** (firmware 3.7.0, flight 12): a hard stop in 0.76 s at 9.7°, half the time of flight 11. One run left its course and went down the stairs.
**Tight circles** (firmware 3.8.0, [flight 13](docs/firmware/history/FLIGHT-13-LOG.md), 1 January 2027): 34 minutes, no fall in ordinary driving, and eight circles of 15 cm out of eight came round at the 8 to 14° they were told, left and right. The owner: the best flight so far.
**Not good yet**: its new fence (told its landing, the robot brakes before the edge, stands and comes home, also without the PC) never let it out, but spoke 31 times with no edge nearer than 38 cm, and ended every slalom; circles on end: one; and after a hard stop it shoves itself 4 cm back onto its mark, which it need not.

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

**On the robot is 3.8.0 since [flight 13](docs/firmware/history/FLIGHT-13-LOG.md) (1 January 2027)**: 34 minutes on its wheel, no fall in ordinary driving, eight tight circles of eight. Two starts fell, and two catches broke in the tests that look for its limit.
**Built and not flown: 3.9.0**, for [flight 14](docs/firmware/FLIGHT-14.md): it stays where it stands calmly, and flies a figure of eight on and on ([how](docs/firmware/history/F30-LOG.md); simulated so far). **Open questions**: a fence that speaks only when an edge is near, and a sense of "forward" that does not drift ([what could help](docs/research/RETURN-TO-START.md)).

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
