# STM32-Balance-Control

[![Download for Windows](docs/assets/download-for-windows.svg)](https://github.com/SimSI2027/STM32-Balance-Control/releases/latest/download/BalanceControl.exe)

## Download and run

1. **Download** [`BalanceControl.exe`](https://github.com/SimSI2027/STM32-Balance-Control/releases/latest/download/BalanceControl.exe), always the newest version.
2. **Run** it: double-click, nothing to install. If Windows SmartScreen appears: **More info** > **Run anyway** (the exe is not signed).
3. **You need** Windows 10 (2004 or newer) or 11, 64-bit, and Bluetooth LE for a real robot.
4. **No robot?** Press **Try demo** on the first screen. Have one? Read the warning below first.

Older versions, the zip with the licence notices and `SHA256SUMS.txt`: [Releases](https://github.com/SimSI2027/STM32-Balance-Control/releases).

## What it is

A Windows app and a Python toolkit to watch and drive two small self-balancing robots over Bluetooth,
and the notes on how their undocumented protocols were worked out.

![Balance Control showing the "Release now" cue of the start guide](docs/screenshots/state-guide-4-release-now-light-100.png)

- **Balance Control** (`app/`): a native Windows 11 app with a start guide, live telemetry, balance health
  and driving by keyboard, mouse or gamepad. It has a **demo mode** with simulated robots, so you can try it
  without any hardware.
- **`stm32bc`** (`toolkit/`): a command line toolkit to find, record, decode and, within a fixed whitelist,
  command the robots.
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
| **Self-balancing bicycle**: STM32F103, reaction wheel, rear drive motor, steering servo, Bluetooth LE | **Verified.** Telemetry, balance health, start guide and driving, on the real bike |
| **Flywheel unicycle**: STM32F103, two flywheels and a drive wheel, 22 V, Bluetooth LE | **Experimental.** Works with balance settings that the app puts into the robot's memory after each switch-on and that are gone at power-off. Start and movement only in "supervised verification", switched on in each session |
| Second robot in demo mode | A simulated, monitor-only stand-in that shows how another robot type plugs in |

These are kit robots sold under several names. Yours may look the same and run different firmware. The app
checks what it can (telemetry format, battery, settings), but **check the protocol notes against your
robot before you send anything**. No firmware is changed, ever: nothing here can flash a chip.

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

### Bike

In the app: Dashboard > **Start guide**, and let go on "Release now". By hand:

1. Switch off. Stand the bike up and hold the frame lightly where it feels weightless.
2. Switch on and keep it still while its display shows the start-up messages (about 3.5 s).
3. **Let go the moment the normal screen (`voltage:`) appears.** Held any longer, the reaction wheel runs up to full
   speed within about a second and cannot recover.
4. If that happens: lay the bike down, switch off for a few seconds, start again.

Why, and what was ruled out: [docs/devices/bike/startup-procedure.md](docs/devices/bike/startup-procedure.md).

### Unicycle (experimental)

Soft mat, two metres clear, safety glasses, battery above 24 V. Read the
[unicycle safety rules](docs/devices/unicycle/safety.md) and follow the
[first start plan](docs/devices/unicycle/first-start-plan.md) the first time.

1. Lay it down, switch it on and take your hands off. Connect in the app and wait until the Drive page says that the
   calm settings are in and the angles stand still.
2. First time: hold it upright and record the balance point three times. The app refuses to start if it is off.
3. Lay it down again. Turn on **supervised verification**, choose a run length (3, 10 or 30 s), go through the checklist
   and arm.
4. Turn on **Start by itself** and hold the robot upright. Once it is within 2° and still for a second, the app starts
   it. **Let go at once and step back.**
5. Letting go of a direction keeps it balancing. Space or Esc stops it. **When it stops, it falls**: that is what the mat is for.

## The app

| | |
|---|---|
| ![Dashboard in dark mode](docs/screenshots/dashboard-dark-100.png) | ![Drive page while armed](docs/screenshots/state-armed-driving-light-100.png) |
| **Dashboard**: attitude, wheels, battery, settings (read only) | **Drive**: hold a key to move, let go to stop |
| ![Balance health card for a runaway](docs/screenshots/state-runaway-drive-page-light-100.png) | ![Unicycle on the Drive page](docs/screenshots/state-unicycle-running-dark-100.png) |
| **Balance health**: what is wrong and what to do | **Unicycle**: a supervised run |

Also: telemetry charts with CSV recording, an event log of every frame sent and every safety event, a robot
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
  long as the link is up, and the app says so.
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
```

| Command | What it does |
|---|---|
| `stm32bc ports`, `stm32bc bt-info` | List COM ports; check the Bluetooth adapter and scan |
| `stm32bc ble-inspect <address>` | List GATT services, read values, listen to notifications |
| `stm32bc baud-scan COM3`, `stm32bc log COM3` | Listen on a serial port, never write |
| `stm32bc diff a.json b.json`, `stm32bc report <file>` | Compare captures; write a report with masked addresses |
| `stm32bc monitor <address>` | Live view of the bike's telemetry (read only) |
| `stm32bc drive <address> [--floor]` | Keyboard controller for the bike: arrows drive and steer, Space stops, Esc quits |
| `stm32bc send <address> --family F --action A` | One whitelisted frame, followed by stop |
| `stm32bc dump <port>` | Read-only copy of the flash through the STM32 ROM bootloader |
| `stm32bc uni monitor <port or address>` | Live view of the unicycle (read only) |
| `stm32bc uni check`, `uni send`, `uni tune`, `uni drive` | Unicycle: prove the link, one safe frame, one gain in RAM, keyboard fallback (Space or Esc stops; letting go keeps it balancing) |

Every command has `--help`. `send` and `drive` can only use the frames in
[protocol/candidates.yaml](protocol/candidates.yaml).

## How it was reverse-engineered

In short, and in this order:

1. **Read** the vendor's Android apps. One was readable, but its protocol turned out not to be the bike's.
2. **Listen** to USB and Bluetooth with the robot in known positions, and compare the recordings. That gave the
   telemetry format.
3. **Try** three known command families from a fixed whitelist. Nothing moved, so the guessing ended there.
4. **Read the firmware**, without writing: a client for the STM32 ROM bootloader that can only read, then Ghidra, from the
   Bluetooth interrupt to the parser to the motors. That gave the command format and two hazards: no timeout, and
   a USB port that freezes the bike.
5. **Verify** on the robot, on its side first, every movement stopped within a second.
6. **Record and reproduce**: at 200 Hz, the unicycle's own formula reproduces its recorded motor commands, which
   showed the one gain that kept a 14 Hz vibration going.

The whole method: [docs/research/methodology.md](docs/research/methodology.md). What was tried and what it taught:
[docs/development/development-log.md](docs/development/development-log.md). No vendor code, app or firmware is in this repository.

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
build.ps1, Start-BalanceControl.ps1
```

Local files (build output, captures, reports, vendor material) go to `.local/`, which git ignores.

## Documentation

| | |
|---|---|
| Start here | [Safety](docs/guides/safety.md), [state of the project](docs/development/LEDGER.md), [roadmap](docs/development/roadmap.md) |
| Bike | [Protocol](docs/devices/bike/protocol.md), [hardware](docs/devices/bike/hardware.md), [start-up](docs/devices/bike/startup-procedure.md), [findings](docs/research/findings.md), [live test plan](docs/devices/bike/live-test-plan.md) |
| Unicycle | [Safety](docs/devices/unicycle/safety.md), [first start plan](docs/devices/unicycle/first-start-plan.md), [protocol](docs/devices/unicycle/protocol.md), [hardware](docs/devices/unicycle/hardware.md), [findings](docs/devices/unicycle/findings.md), [tuning](docs/devices/unicycle/tuning-plan.md) |
| How and why | [Methodology](docs/research/methodology.md), [development log](docs/development/development-log.md), [design decisions](docs/development/decisions.md), [safety audit](docs/development/audit-2026-12.md), [Bluetooth pairing](docs/guides/bluetooth-pairing.md) |

The full index: [docs/](docs/README.md).

## Roadmap

The project is paused at 0.5.1. Next, in this order:

1. **Driving tests** with the unicycle.
2. **Open firmware** for the unicycle: a backup and a rebuild first, then a rework with a command timeout, start
   checks and compensation for the sticking drive motor.
3. **The bike's battery** and charger: the voltage collapses while the reaction wheel runs fast.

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
