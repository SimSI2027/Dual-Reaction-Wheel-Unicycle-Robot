# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project uses [Semantic Versioning](https://semver.org/).

**0.5.0 is the first public release.** The versions before it were internal steps.

## [Unreleased]

Tried in the simulator only, unless a line says otherwise.

### Added

- **The robot maps its own safe zone** (open firmware 3.9.1, built, not flown): before a flight the app says how much room the day needs ("I need 3.0 by 1.3 metres") and the robot walks the edge of that space by itself, slowly, the far side last. Enter, Backspace, the word "close" or a touch pull that side in by 10 cm for good; the zone is kept and used every day.
- **"Am I home and straight?"** between the blocks of a run: the arrow keys turn or move the robot by small steps, and Enter tells it that it stands at home, straight. Only that word lets its fence trust its place again.
- **The ring** (3.9.1): rounds on one circle of 40 to 15 cm, with a change of direction through the middle when the reaction wheels ask for it; the app says each round.
- **One run of up to 45 minutes** (flight 14's new plan): one start, every block with its question, left out once its answer is sure; after a fall the block that broke is begun again.
- **[Algorithms for Everyone](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/everyone/)**: how the robot stands, in one minute and without an equation to learn: a broom, the loop, the one line taken apart, the curve, the observer, and a replay of flight 13. Everything moves and can be touched.
- **The battery judged calm**: the app warns by the middle of the last 10 seconds' readings at low load, once at 23.0, 22.7 and 22.4 V. Dips under load are written down, not sounded; the screens show both numbers. Flights 11 to 13 replayed: 125, 16 and 158 sounds before, 1, 0 and 1 after.
- **Long runs in blocks** (open firmware 3.5.0; flown on flight 10): up to twelve minutes from one start, every block said aloud; after a fall the run goes on at its next block once the robot is stood up, and a block that broke off twice is left out.
- **More lean** (open firmware 3.3.0 or later): every flight pattern made for it may lean to 14° before the app stops the run; until flight 9 the hard stops had 8°, and the app switched off a robot that had already caught itself.
- **The algorithm's page** in the browser: push the simulated robot, hang a weight on it, see what the observer believes and which law has the robot; speed and radius against the lean. With six pictures made by script and [a guide for outside testers](docs/VERIFY.md).
- **Flight 4's five patterns** are the flight day (open firmware 2.7.0 or later): out and back, turns the same way, out and back fast, half and full turns, the wall. New for them: a drive by distance that the robot ends by itself, and half and full turns, in a flight pattern only.
  The app says in words what the robot tells of a drive, of a touch from the side and of what its filter learnt. After the five it flies "turns the same way" once more if the battery is above 23.8 V.
- **50 readings a second for a flight day**: the link is tested for a minute with the robot lying; clean, the day is flown at 50, otherwise at 25.
- **Lost data ends no run** (open firmware from 2.2.0 on): late or garbled readings are waited out; if frames go missing at 50 a second the app goes down to 25 by itself. One second without any sign of the robot is still a lost link and stops the run.
- **Come home** (experimental, with the open firmware 2.5.0, which is built and not yet on the robot): the robot itself keeps the place and the direction in which the hands let go. A button on the Drive page, and the last step of
  each flight 3 pattern, sends it home: it turns towards that place, drives there and turns to the direction it began in. A small map shows home, the robot and the way back, from what the robot tells.
- **Flight 3's four patterns** are the flight day: turns, there and back, the square, roam and the wall.
- **"Fly the day" says why** when it cannot start.
- **A flight that runs itself** (with the open firmware 2.4.0; no longer experimental since 2026-12-26): one typed sentence for the day, one click on "Fly the day", the checklist once. The app then says what comes, starts when the robot is stood up, plays the
  next pattern, fetches the black box, arms again once the robot lies still, and goes on until the list is flown or Space ends it. A run that broke off is not flown again (until flight 3 it was, once). Four joined patterns use a run's seven minutes.
  After a lost link it reconnects and goes on; a lost window focus no longer ends such a flight, and Space stops it from any window. It says aloud what it waits for, asks for the other battery when one is empty,
  and flies run 1 again while the battery lasts. It begins with the run chosen in the list. Used on the robot on 2026-12-24 (seven runs, none whole; the stops and the black boxes worked; going on to the next run by itself was not seen, because each flight was ended after its run). The simulated unicycle now plays 2.4.0 with its laws and its black box, and the simulated owner can fly a whole day.
- **A start without "hold still"** (open firmware 2.4.0): the app asks once when the robot is stood up, and the robot takes the moment in which it can be caught. On the robot: 7 starts of 7.
- **A demo page**: [drive the robot in the browser](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/), its own firmware on the fitted model, and watch six real runs. Choose its firmware, from 2.0.0 on, or put two versions side by side with the same commands; it measures how smooth each moves.
- **A Robot page**: the unicycle in three dimensions, leaning and turning as its readings say, with each axis in numbers. Any recording plays there too; the 120 s run of 20 December 2026 is built in. A setting shows the robot from behind.
- **The robot on the Drive page**, with all three axes under it and the run's time beside it. After a stop, the last run's card says who stopped it and why, and shows how the robot stood.
- **The wheel drawing, made again**: the robot to scale from its left side, each wheel turning the real way at its real speed.
- **A Firmware page**: which program the robot runs, whether it is on trial, and its own safety rules with their numbers. The app cannot install or save a firmware.
- **A first screen** with the robot used last, Find robots and the demo. Connecting shows its steps, and which one failed.
- **The end beep**: five beeps before a planned end, at 5, 4, 3, 2 and 1 seconds, each longer than the last, a long tone at the end, a low buzz when something stopped the run early. "Play end beeps" in Settings plays them all.
- **Recordings** say how long a run was and what ended it, have a timeline to drag, and two runs can be put side by side.
- **Experimental settings**, off by default, each with what was tried and where:
  - **Countdown start**: the voice says which way to lean, then three, two, one, go.
  - **Bench day**: stricter stops for somebody alone with the unicycle. It can only stop sooner. On in four real runs, where it never had to stop one.
  - **Fast data without the cable**: with open firmware 2.0.4, angles, heading, wheels and motor commands 50 times a second over Bluetooth.
- **The test conductor** shows its steps, what it heard, a bar for the ten-second holds and a summary.
- **Open firmware 2.x** for the unicycle ([firmware](firmware/README.md)): on the robot since 20 December 2026. 2.0.3 played a fixed test pattern three times out of three. 2.0.4 adds the fast data; **2.1.0 turns in sweeps instead of bursts, drives after a plan and stands more calmly**; 2.1.1 is 2.1.0 after its review, with one fault repaired, and tells in the fast data what its control law learned and wants. None of the three has run on a robot. In simulation a quarter turn takes 5 s instead of 9, with a third of the jerk ([findings](docs/firmware/history/S30-FINDINGS.md)).
- **The robot's 3D model**, with renders and a turntable ([model](model/README.md)). Its sizes are estimates, except the drive wheel's.
- `scripts/Check-Microphone.ps1` finds out whether the microphone hears anything, and keeps nothing.

### Changed

- **The algorithm's page** stands as calmly as the real robot (2.1 °/s front to back for 2.3 flown; 3.7 before), shows the recording of flight 13 beside the simulation, and lets you choose the algorithm of 3.8.0, which flew last, 3.9.0, which is built, or the old law.
- **The demo page** is shorter, and its buttons and lists fit every screen.
- **Space between two runs of a flight**, with the robot not armed, no longer ends the flight: in the app's window it still sends its stop, and typed into another window it is not taken. While the robot is armed or running,
  Space stops it from any window and ends the flight, as before. Esc, STOP and a spoken "stop" end the flight at any time.
- **Enter does nothing on a flight day** (once the day's sentence is typed).
- **The battery ends no run from the app**: it says "battery low" once and the run goes on; the robot's own stop (22.2 V for 5 s) stays. Arming needs 23.1 V, not 23.5.
- **The day's sentence for flight patterns holds until midnight**, also when the app is restarted.
- **The black box comes slot by slot** (open firmware 2.4.0), and a slot that broke off is asked for again.
- **Frames to the unicycle go without response**: a write its Bluetooth module does not answer can no longer hold back the next one, a stop included. Tried on the robot: three minutes lying at the full data rate, and one short start.
- **The easy start** (open firmware 2.2.0, not on the robot yet): hold the unicycle roughly upright (3.5° sideways, 4.5° front to back) and it starts in your hands, gently; a tone gets higher as you get nearer, two rising notes say "let go", and it catches itself. In simulation about three starts of four end standing, where it was one of ten.
- **Run again with Enter** (experimental, off by default): right after a run, Enter arms again from a keyboard at the robot, without the dialog.
- **A stop that always arrives**: a Bluetooth write that gets no answer is given up after 0.3 s and the link is made again; the open firmware 2.2.0 switches its motors off 1.0 s after the last frame (was 3.0 s). Fast data runs at 25 a second by default.
- A space typed into a text box while disarmed is a space, not an emergency stop.
- **Controls are black on white, or white on black.** Colour now always means an axis (sideways blue, front to back violet, turning teal) or a state. There is a new icon.
- **The balance point is kept**: it belongs to the robot, not to the day. Hold it again only after the robot was rebuilt.
- **Limits of the unicycle**: the app stops a run at a reaction wheel above 100, standing or turning (standing it was 60), and says so the same way everywhere; it arms from 23.5 V (was 24.0); runs may last 60, 120 or 420 s (30 was the longest).
- The wheels' directions are said as they are: "anticlockwise seen from its motor", "forward", "back".
- `build.ps1` and `push.ps1` are in `scripts/`.

### Fixed

- **The robot is the right way round in every picture**: the control board is at the back, the belt on the left.
- In a small window or at 200 %, sentences were cut off at the edge: "let it fall" in the start guide's cue, "stand still" in the steps after a fall, and the "Start by itself" box. They wrap now.
- The switches of the demo's Simulator page work with Narrator, which turned them over without anything happening.
- Changing the theme while the app runs no longer leaves parts of the window in the old one.
- The test pattern counts a turn only if the robot made it.
- After a run you stopped yourself, the app no longer says that the robot stopped by itself.
- The note of a stop that is still owed is written again when another program holds its file.
- The recorder no longer stumbles over the fourth settings page of firmware 1.x.

## [0.6.2] - 2026-12-16

The project's new name, recordings of every session, and two experimental settings: a test conductor that leads by voice, and support for the open
firmware 2.x. Tested in the simulator, with fakes and against earlier recordings. **Nothing new in it has run on a robot yet.**

### Added

- **Support for the project's open firmware 2.x, as an experimental setting, off by default.** With it on, and only for a robot that shows a 2.x
  version: all its warnings, its two drive belt settings (slack and largest change; until switch-off) and turns by 15, 45 or 90 degrees on the
  spot. The firmware has not run on a robot yet; this was tested with a simulated one ([decisions](docs/development/decisions.md) 43).
- **Test conductor, as an experimental setting, off by default**: leads through hands-on tests by voice, one short instruction at a time, with a
  large-text view for reading from the robot. It understands ready, done, repeat, skip, back, angle, wheels, status and stop, offline, with
  Windows' own speech engine. A spoken "stop" is an extra emergency stop. Nothing said can arm the robot or start a motor: checklist
  points can be confirmed by voice, arming needs the key. 13 scripts: bench tests and the standing tests U1 to U8
  ([guide](docs/guides/test-conductor.md), [decisions](docs/development/decisions.md) 44).
- **Every session with a robot is recorded by itself**, on this PC only: all telemetry as it arrived, every command and its result, safety events, test
  steps, words heard, firmware version and settings. A new page, Recordings, lists them, plays one in the simulator and writes a
  **sanitised export** in the form of the test-data pack: no clock times, names, addresses, device ids or paths. A switch turns it off
  ([guide](docs/guides/recordings.md), [format](protocol/recording-format.md), [decisions](docs/development/decisions.md) 45).
- **Toolkit: `stm32bc uni record <port>`** records the unicycle's 200 steps a second over USB, listen only; the app's export joins them.
- The simulator can run the open firmware 2.0.0 on its unicycle.
- The log says when a Space or Esc stop came right after the window was brought to the front. The stray emergency stop of 2026-12-14 is explained:
  a script had pulled the app to the front while the operator pressed Space in another window.

### Fixed

- **The automatic calibration** asks only once the reaction wheels stopped drifting (from 8 s into the run) and keeps any result the robot
  takes. Before, it asked after 1.5 s, which the robot refused, and it measured the result against a fixed target that was wrong.
- A page now opens at its top, not where the last page was scrolled to.
- **A held direction no longer stutters** on a firmware that lets it go after 0.6 s: it is repeated every 0.4 s.

### Changed

- **New name: Dual-Reaction-Wheel Unicycle Robot.** The repository, the documentation and the app's About page carry it; old links lead
  to the new address. The unicycle comes first now, the bicycle is the second supported robot. The app is still called Balance Control,
  and `BalanceControl.exe` keeps its name.
- The two big wheels of the unicycle are called **reaction wheel A and B** everywhere, not flywheels.
- The project says plainly that it is a preview: versions stay 0.x, and 1.0.0 is reserved for the showcase.

## [0.6.1] - 2026-12-14

Three fixes from the first standing runs of the reworked unicycle firmware, and its balance zero calibrated by the app. Tested in the
simulator and with fakes; the unicycle runs follow in the same session (see the [findings](docs/devices/unicycle/findings.md)).

### Changed

- **A unicycle turn ends when a flywheel has gained 30 since the turn began**, not when it reads 30. The flywheels often stood near 30
  against each other before a turn, and the app let go of it at once. The 0.6 s limit per turn and the flywheel limit of 100 while
  turning stay as they were. A turn that changes direction is measured afresh. The reworked firmware 1.0.0 keeps its own rule (it ends a
  turn at 30 absolute); with its zero calibrated the flywheels stand near 0, so that rule rarely matters
  ([decisions](docs/development/decisions.md) 42).
- **The app calibrates the reworked firmware's balance zero by itself**, once per connection, in the first supervised run, when the
  zeros the robot holds are more than 0.3° from where the owner measured it to balance (3.5° sideways, 1.0° front to back). It waits
  until the robot has balanced and its flywheels stayed calm for 1.5 s with the stick released, through the same checks as the button.
  A result more than 0.3° from that point is undone with "factory zeros" once it lies still; arming waits for that. RAM only, as before:
  the robot forgets it at switch-off, so the app does it again after each switch-on (owner's decision, 2026-12-14).

### Fixed

- **No false "refused the start"** while the robot balances: a start right on the balance point moved the flywheels so little in its
  first 1.2 s that the Bluetooth status lines showed at most 2, and the app stopped a robot that was balancing. A start now counts as
  refused only when every wheel reads exactly 0 for 2.5 s; with its motors off the firmware's wheels read 0 even when held and jolted.
- A robot that never saved settings is no longer called "saved block unreadable": the flag now reads "no saved settings (none saved
  yet, or unreadable)".

### Documentation

- The unicycle runs the private reworked firmware 1.0.0 since 2026-12-14 and it stays (owner, 2026-12-14). It balances for 30 s; on the
  robot its stop key, a damaged frame, a cut link (it stopped 3.0 s after the last frame) and its own flywheel-speed stop work. The stop on
  a frozen sensor is untested. The safety rules forbid flashing again; starts follow the normal arming flow. A script may tick the arm
  checklist, arm and start only after the owner, at the robot, confirmed every item for that run.

## [0.6.0] - 2026-12-14

A wheel display for the unicycle, steadier input, and support for a reworked unicycle firmware. Tested in the simulator and with fakes,
**not on either robot**. The reworked firmware is a private project and has **not been written to any robot**; to the stock firmware
the app sends exactly the frames 0.5.2 sent. The power switch is still the only sure stop.

### Added

- **Wheel display** for robots with flywheels, on the Drive page and the Dashboard: a drawing of the robot seen from the side, whose
  three wheels turn with their readings. Each wheel has a dial with a warning band and a stop band, a peak that is held until it is
  reset, and a trend of the last ten seconds on the same scale. Nothing turns when Windows animation effects are off; every band is also
  said in words, the drawing has a description for screen readers, and one sentence is announced when a wheel changes its band.
- **The Drive page says what happens to the input**: why a pressed direction moves nothing, how long ago the robot last accepted a
  frame, and the run time left as a bar.
- **A Firmware card**: what the robot's program said about itself in this connection: stock or reworked with its version, whether it
  stops by itself when the link is lost, the balance zeros in use, and its last report. Before it is read, the card promises nothing.
- **Support for a reworked unicycle firmware.** It is recognised by the version on its fourth settings page, in every connection anew
  and never assumed. The app then uses its balance zeros, tells in words why it refused a start or stopped by itself, shows its own
  wheel limits, and offers two commands that change only the robot's memory until switch-off: calibrate the balance zero (in a
  supervised run) and factory zeros (lying still). They cannot reach the stock firmware. Saving to the robot stays impossible.
  [Protocol](docs/devices/unicycle/protocol.md), [decisions](docs/development/decisions.md) 39.

### Changed

- **Input is shaped before it reaches the safety controller**, for both robots: a release counts at once, a press after 40 ms, the
  opposite direction after 150 ms and by way of "released". A diagonal no longer starts with one frame of the straight direction, and a
  stick held at its threshold no longer flips between two frames. A tap shorter than 40 ms moves nothing. The stop keys do not pass
  through it ([decisions](docs/development/decisions.md) 41).
- After each run on a reworked firmware the app turns the four settings pages once more to read why the run ended; arming waits about
  five seconds for that. Nothing is written.
## [0.5.2] - 2026-12-13

Safety and comfort, tested in the simulator and with fakes, **not yet on either robot**. The power switch is still the only sure stop.

### Added

- **The app remembers an unconfirmed stop across a crash or a power cut.** The next start warns in red and sends stop to that robot first.
- **One controlling program per robot.** The app runs once; a second start shows the first window. The app and `stm32bc` refuse a robot
  that the other one is controlling on the same PC.
- The app disarms after 5 minutes without input.
- The app follows the Windows text size.
- Pressing a direction while disarmed says why nothing moves.
- GitHub records which workflow run built the release files (`gh attestation verify`).
- [Starting the robots](docs/guides/starting-the-robots.md), and a list of all toolkit commands in [toolkit/README.md](toolkit/README.md).

### Fixed

- A link that died while it was being set up stayed "Connected". Now the app notices and reconnects.
- "Reconnecting" stayed up after cancelling or giving up, and blocked a new scan. Messages about the unicycle no longer say "bike".
- `stm32bc send` and `stm32bc drive` could send two frames less than 50 ms apart (36 ms at worst; the bike needs 20).
- `stm32bc uni --help` crashed.
- `monitor`, `drive` and `uni monitor` answer with one sentence when the robot is not there, and every command works in any folder.
- After one failed write, for example on a full disk, the log stayed silent until the next start. Exporting to a forbidden folder no
  longer fails without a word. Run files older than 90 days are removed.
- The unicycle's calm settings message says that the turn-rate I holds only until the first spin: the robot then changes it by itself
  ([findings](docs/devices/unicycle/findings.md)).
- "Open notices" works when only `BalanceControl.exe` was downloaded.
- The battery bar is readable in high contrast.
- Documents that contradicted the code: today's safety rules now come first, and the unicycle's protocol says for every table whether it
  describes the robot or the vendor's source.

### Changed

- Repository layout: the app is in `app/`, the Python toolkit in `toolkit/` (install with `pip install -e toolkit`), the
  documents are grouped under `docs/`.
- Local files go to `.local/`: build output (the built app is `.local/publish/BalanceControl.exe`), and the toolkit's captures,
  reports and firmware dumps.
- README and release notes start with a download link that always gives the newest `BalanceControl.exe`, and four steps to run it.

## [0.5.1] - 2026-12-13

Safety fixes, tested in the simulator and with fakes, **not yet on either robot**. The power switch is still the only sure stop.

### Changed

- **Space and Esc are the emergency stop at all times while a robot is connected**, armed or not, on every page and in dialogs.
  Before, they worked only while armed. Space therefore no longer presses the focused button while connected: use Enter, which now
  also ticks boxes. Esc still closes a dialog, after it has stopped.
- `stm32bc uni drive`: Space and Esc stop the robot at any time, also without `--supervised`.

### Fixed

- **The app could say that the unicycle "was stopped" while it was still balancing**: started with its own button, no direction pressed,
  then a lost link. Now a stop is owed for every run, the warning is red, and stop is the first thing sent after the reconnect. The
  same when the robot was balancing while the app was disarmed. "Stopped" appears only after an acknowledged stop.
- Pressing stop again and again no longer hides "Stop not confirmed".
- After a stop, wheels that only pass through zero no longer count as standing still.
- **`stm32bc uni drive` said that letting go stops the unicycle. It keeps balancing**; Space or Esc stops it. It also claimed that start
  and stop were never tested.
- `uni drive` now has the app's checks: it refuses to start without the calm settings or before the angles stood still, ends a
  run on garbled telemetry, treats a start with the robot's own button as a run, and keeps trying when a stop is not accepted.
- `stm32bc --help` names every command that transmits.
- A unicycle safety test could fail on a slow machine: its fake clock ran past the limit before the stop's confirmation came
  through. The app itself is unchanged. This stopped the 0.5.0 release workflow.
- Release workflow: `SHA256SUMS.txt` has Unix line endings, so `sha256sum -c` can read it.

### Added

- Release workflow: a dry run by hand (Actions > Release > Run workflow) that tests, builds and packs without publishing. It also
  runs the Python tests now.
- Demo mode: "Press its start button" for the simulated unicycle.

## [0.5.0] - 2026-12-13

First public release.

- **Balance Control**, a Windows app to watch and drive a self-balancing robot over Bluetooth: start guide, balance health,
  telemetry charts, event log, and a demo mode that needs no hardware.
- **`stm32bc`**, the Python toolkit that the protocols were found with.
- **Self-balancing bicycle: verified** on the real bike (last run on it with 0.3.0).
- **Flywheel unicycle: experimental.** It works with balance settings that the app puts into its RAM after each switch-on.

**Read the warning in the README first.** The wheels are fast and bare, the firmware of both robots has no timeout, and the
power switch is the only sure stop.

The exe is not signed, so Windows may ask before the first start. The list below is against the internal version 0.4.0.

### Fixed

- Settings: the key names were black on dark in dark mode.
- A second copy of the app (for example the demo) no longer leaves the first or second one without a log file.
- Unicycle: after a fast run, switching it off and on was not always recognised, and arming stayed blocked.
- Unicycle: no more "Battery low (0.0 V)" at every switch-on, and no repeated runaway warning while a flywheel hovers around the limit.
- The app could not connect to the real unicycle ("Could not connect", 0x80070016): its Bluetooth module does not answer
  when asked for a single service. The app now lists all services and picks the right one. Not yet retried on the bike.

### Added

- Unicycle: **calm settings by themselves**. After each switch-on, with the robot lying still, the app puts in the balance settings that
  ran best, reads every page back and says so on the Drive page. RAM only; values set by hand for a test are left alone. If the robot
  does not take them, nothing more is sent and arming is blocked.
- Unicycle: arming waits until the angles stand still. After switching on they are up to 17° off and creep to the right value; a start on
  them would be a tilted start.
- Unicycle: **start by itself**. A switch, off in each session: once the robot was lying down after arming and is then held within 2°
  of both zeros and still for 1 s, the app sends the start. Once per arming, within 2 minutes.
- `stm32bc uni tune <address> <gain> <value>`: changes one of 13 balance gains in RAM, at most 20 % per step and within half to 1.5 times
  the factory value, over the COM port or BLE, with a read-back. Replaces the two fixed damping values.
- Unicycle: every run is saved as a CSV file, with a line in the event log that says how well it balanced. The file also has the 5 seconds
  before the start and the distance from both zeros; the line says whether the drive wheel travelled.
- The unicycle can be started with its own button while the app is armed. The app treats it as a run, with the same time limit,
  stops and directions. Enter needs both angles within 1° for a second, which is hard to do by hand.
- The balance-point holds are kept for 12 hours, so restarting the app does not cost another round.
- The .NET runtime's own notice file is copied next to the exe.
- GitHub Actions: build and tests on every push, and a release build of the exe on a version tag.
- Code of conduct, issue and pull request templates, development log.

### Changed

- One version number for the app and `stm32bc`.
- Unicycle: the app lets go of a turn by itself once a flywheel reaches 30 in the turn's direction or after 0.6 s, and waits until the keys are released.
  A spin held 1.8 s ran the flywheels up to 112 on the robot (2026-12-13). Same in `stm32bc uni drive`.
- Unicycle: a start needs 1.5 s instead of 1 s within 1° of the zeros, and the angles may change by at most 0.6° from one status line to the
  next, so it cannot start while it tips through the zeros.
- Unicycle: "joystick released" is sent right after the start and then every 200 ms while no direction is held, in the app and in `uni drive`.
- Unicycle: letting go of a direction goes out faster. A held direction is repeated less often, so its release no longer waits for a repeat.
- Unicycle: it says so when the robot runs while the app is not armed.
- **Unicycle: letting go of a direction keeps it balancing** instead of stopping it, in the app and in `uni drive`. Several moves fit in
  one run. Space, the time limit, a fast flywheel, a lean and lost focus still stop it.
- Switching between demo mode and Bluetooth clears the balance-point holds, so simulated holds can no longer count for the real robot.
- The balance-point check averages 10 seconds per hold instead of 1, refuses a creeping angle and counts one hold only once.
  Its limits are the same: three holds within 1° of each other, no start beyond 2°.

## [0.4.0] - 2026-12-13

The unicycle part was built and tested against the simulator only; its start and joystick had not run on the
real robot yet (`docs/devices/unicycle/first-start-plan.md`).

### Added

- **The flywheel unicycle as a device** in Balance Control: connection over BLE, both angles, two flywheels, drive wheel,
  6-cell battery, health rules, a start guide, and start, stop and joystick from the screen, the keyboard or a controller.
- **Supervised verification**: the unicycle's start and joystick frames can be sent only after a confirmation in each
  session. Stop and released are always allowed. A run ends by itself after 3, 10 or 30 s.
- **Balance-point check**: three measurements against the stored zeros; no start when they are more than 2° off.
- **A simulated unicycle** with the limits of the robot's own program, its faults on the Simulator page.
- `stm32bc uni drive`: keyboard fallback for the app, start and joystick only with `--supervised`.
- Telemetry CSV: two new columns at the end, `pitch` and `wheel_b`.
- `stm32bc uni check`, and `uni monitor` and `uni send` over the unicycle's outgoing Bluetooth COM port.
- `stm32bc uni monitor` (unicycle status over BLE, read-only) and `stm32bc uni send` (the stop key
  or the released joystick, once, with live telemetry; nothing else can be loaded).
- `Start-BalanceControl.ps1` (starts the app, builds it first when needed, `-Demo`) and
  `build.ps1` (`-Test` runs the C# tests first).

### Changed

- The demo button on the first screen says "Try demo".
- Steering is 3.00 instead of 2.00, in the app and in `stm32bc` (owner approved).
- The "Release now" cue waits for three upright packets in a row (16-65 ms later on the bike).

### Fixed

- The status bar pills had black text in dark mode.
- Screenshot mode crashed at start.
- `uni send` and `uni drive` can no longer leave a cut frame on the COM port after Ctrl+C.

Found in the first hardware test of 0.3.0 (2026-12-12):

- The start guide gave up about 40 s after the bike was switched off. It now waits, and can begin with
  the bike already off.
- A bike held crooked got a false "Release now" tone.
- The guide said "Released too late" when the bike had been tilted, and "Not upright" for a start that
  went on to balance.
- A battery dip from before a restart stayed up over a good start.
- Switching a Windows contrast theme on or off while the app was open left parts of it unreadable.

## [0.3.0] - 2026-12-12

Built and tested against the simulator only when it was made; it ran on the bike the same day
(`docs/findings.md`).

### Added

- **Start guide with a "Release now" cue** (Dashboard and Drive page). Four steps: switch off,
  hold upright and switch on, keep still, release. The app detects the control loop starting
  (the first telemetry packet after the start) with the bike inside the balance band and shows
  and sounds the cue. Outcomes: balancing, released too late (runaway, with the fix), not
  upright, missed, fell, timed out. Receive only. `StartupCoach` in Core.
- **Balance health cards**: one quiet line when all is well; a card per finding with the cause
  and numbered steps; "Got it" for findings that need no action now (runaway and wound-up
  cannot be dismissed); a status bar pill; a warning tone on a runaway.
- **Robot picker and device profiles**: the profile now declares its summary, whether its
  commands are verified, its health rules and its start-up rules. Pages name no profile. Demo
  mode has a second, monitor-only robot to show a new type plugging in. A monitor-only robot
  has no transmit path at all.
- **Simulator**: power off and on with the real boot timing, hold and let go, runaway and fall
  after a late release, a simulated owner that follows the guide (or lets go too late).
- Settings: start cue and warning sounds (on by default) with a Play button.
- Event log: compact rows; level pills. Telemetry: "Fit to data". Window position remembered.
- `--screenshots <folder>` now captures every page and state in light, dark and high contrast
  at 100 %, 150 % and 200 %, and writes the UI Automation tree with a list of unnamed or
  unreachable controls (none).
- `docs/audit-2026-12.md`: a safety audit of Core, BLE, the app lifecycle and the Python
  transmit path.

### Changed (all stricter)

- An exception anywhere in the safety check now stops and disarms; a failing event log
  listener can no longer skip the dead-man stop.
- A stop that is not acknowledged is retried every second for as long as the link is up
  (it used to give up after three tries), and reconnecting continues past its time limit
  while a stop is owed.
- A stop owed to one device is never sent to, or confirmed by, another.
- The arm checklist is cleared whenever the link drops or changes.
- Closing the app with the stop unconfirmed shows a blocking warning first.
- `stm32bc`: every stop attempt has a time limit, so a hung Bluetooth write cannot block the
  stop sequence.
- Status bar pills are buttons that open their page; the navigation pane closes to icons in a
  narrow window; the roll dial leans the symbol instead of the horizon; "Find robots" wording;
  the arm dialog scrolls in a small window; many small layout and wording fixes.

### Fixed

- "Last frame sent" detail no longer truncates; the hint after focus loss says what to do;
  the Drive page no longer jumps between Disarmed and Armed.
- Screen readers: the caption and menu buttons and every list row now have plain names (rows
  used to be announced with their internal field list).

## [0.2.0] - 2026-12-11

### Added

- **Balance Control**, a Windows 11 desktop app (`gui/`, .NET 10, WPF with WPF UI):
  Dashboard (connection, roll dial, motion, battery, read-only balance settings), Drive
  (arm with a checklist, D-pad, keyboard, gamepad, live frame, large STOP), Telemetry
  charts with CSV recording, Event log with filters and CSV export, Settings (theme, keys,
  speed limit within the caps, demo mode, about and licences). Light, dark and high
  contrast; full keyboard use; screen-reader names.
- Safety core (`BalanceControl.Core`), unit-tested and the only path to the bike: whitelisted
  frame shapes, hard caps (speed 7.00, steering 2.00), no tuning tags, Bench and Floor arming,
  200 ms resend, 300 ms dead-man, e-stop, stop-then-disarm on any fault, keep-awake while
  armed, reconnect lands disarmed.
- Device profiles (`IDeviceProfile`), with the bike as the first profile, ready for a second
  device type.
- BLE transport (`BalanceControl.Ble`, WinRT), tested with fakes only.
- Simulated bike and demo mode with fault injection (link drop, stale or garbled telemetry,
  low battery, PID change, tipping over, failed writes).
- Shared test vectors (`protocol/test-vectors.json`) used by the Python and C# tests.
- Single-file `BalanceControl.exe` publish profile; `THIRD-PARTY-NOTICES.md`.
- Docs: design decisions, live test plan, screenshots.
- `stm32bc dump`: read-only STM32 ROM bootloader client (`bootloader.py`, AN3155/AN2606).
  Sync, Get, Get Version, Get ID and Read Memory only; byte-level guard against any other
  command; stops on readout protection; tries six DTR/RTS wirings; reads flash twice and
  compares; always resets to run mode. Saves to `Vendor/firmware/` (gitignored).
- Phase 3 safety rules.
- `dump --sequence manual` (now the default): bootloader entered by hand with the BOOT0
  jumper; DTR/RTS untouched.
- Phase 3 results: firmware dumped (chip ID 0x410, 64 KB, no readout protection) and the
  BLE command format reconstructed (`f:` drive frames, USART2 230400).
- `firmware` family in `protocol/candidates.yaml` (rank 1, not yet sent); the loader
  accepts `:`/`-` only in that exact frame shape, with speed and steering caps.
- `scripts/ghidra/`: headless Ghidra pre/post scripts for STM32F103 raw images.
- `stm32bc send`: the only transmit path. BLE `FFF2` only, frames only from
  `protocol/candidates.yaml` (closed set of action names, settings-like frames rejected),
  live-telemetry gate, battery and posture gates, 1 s dead-man stop, e-stop on Ctrl+C,
  PID/telemetry/behaviour watchdog, TX and RX logged together.
- `stm32bc monitor` (read-only live telemetry view) and `stm32bc candidates`.
- `protocol/candidates.yaml`: three candidate command families with sources.
- Tests with a fake BLE bike; the no-transmit test now pins the single BLE write site.
- `send --upright`: hands-free held-upright tests. Two beeps = lift; arms only after the
  bike was seen lying down and then held in the upright band for 1 s; one frame; LAY IT
  DOWN banner and beeps; a movement stops at once when roll leaves the band.
- Phase 2 live results: no candidate command family works; no setting changed.

### Changed

- Safety rules updated for Phase 2. USB serial remains receive-only.
- The dead-man hold is counted from the movement write and leaves 0.1 s for the stop write.
- New dependency: PyYAML.

## [0.1.0] - 2026-12-10

### Added

- Listen-only CLI `stm32bc`: `ports`, `bt-info`, `ble-inspect`, `baud-scan`, `log`,
  `diff`, `report`.
- Safety layer that opens serial ports with DTR/RTS inactive, with tests proving there is
  no transmit path.
- Protocol notes from static analysis of the vendor App Inventor app.
- Hardware, safety, pairing, methodology and roadmap documentation.
- Decoder for the bike's BLE telemetry (roll, gyro, reaction wheel, PID gains, battery),
  used by `diff` and `report`; `ble-inspect --label` saves a capture.

[Unreleased]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/compare/v0.6.2...HEAD
[0.6.2]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/compare/v0.6.1...v0.6.2
[0.6.1]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/compare/v0.5.2...v0.6.0
[0.5.2]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/compare/v0.5.1...v0.5.2
[0.5.1]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/releases/tag/v0.5.0
